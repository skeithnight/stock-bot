"""
Feature Orchestrator — Sprint 2 Batch 4

Responsibilities:
- Load feature watermark from StateStore (dedicated feature watermarks).
- Discover the target date (watermark + 1 business day or explicit override).
- Load validated OHLCV parquet from Sprint 1 StorageWriter paths.
- Execute FeaturePipeline.
- Publish FailureArtifact on any failure.
- Publish JobManifest on success or failure.
- Update StateStore watermark only after successful parquet + manifest commits.

Triple Commit ordering (strict):
  1. FeatureStore parquet write   (inside FeaturePipeline.execute)
  2. ArtifactPublisher manifest   (publish_manifest)
  3. StateStore watermark update  (update_watermark)

Failure routing:
  Domain failures  → publish FailureArtifact + FAILED manifest, do NOT re-raise.
  System failures  → publish FailureArtifact + FAILED manifest, THEN re-raise.

Watermark namespace:
  "feature_{feature_set_name}" — never overlaps with ingestion watermarks.
"""

import logging
import os
import traceback
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import pandas as pd

from idx_alpha.ingestion.exceptions import StateStoreError
from idx_alpha.ingestion.models import FailureArtifact, JobManifest, StorageConfig
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.features.exceptions import (
    CyclicDependencyError,
    FeatureStoreError,
    FeatureValidationError,
    HashMismatchError,
    LeakageDetectedError,
    NormalizationError,
)
from idx_alpha.features.feature_pipeline import FeaturePipeline, STRICT, BEST_EFFORT
from idx_alpha.features.feature_store import FeatureStore

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Domain exception set — caught, published, NOT re-raised
# ---------------------------------------------------------------------------
_DOMAIN_EXCEPTIONS = (
    CyclicDependencyError,
    FeatureValidationError,
    HashMismatchError,
    LeakageDetectedError,
    NormalizationError,
)

# ---------------------------------------------------------------------------
# Watermark key prefix — isolation from ingestion watermarks
# ---------------------------------------------------------------------------
_WATERMARK_PREFIX = "feature_"


def _feature_watermark_key(feature_set_name: str) -> str:
    return f"{_WATERMARK_PREFIX}{feature_set_name}"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _next_date(date_str: str) -> str:
    """Return the calendar next day from a YYYY-MM-DD string."""
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return (dt + timedelta(days=1)).strftime("%Y-%m-%d")


def _ohlcv_path(storage_config: StorageConfig, dataset_type: str, date_str: str) -> str:
    """Reconstruct the Sprint 1 StorageWriter validated parquet path."""
    return os.path.join(
        storage_config.validated_path,
        dataset_type,
        f"{dataset_type}_{date_str}.parquet",
    )


class FeatureOrchestrator:
    """
    Production orchestrator for the Sprint 2 Feature Engineering pipeline.

    Integrates FeaturePipeline with Sprint 1 persistence contracts:
      - StateStore   — feature watermark management
      - ArtifactPublisher — JobManifest + FailureArtifact publication
      - FeatureStore — already managed inside FeaturePipeline

    Watermark keys are isolated from ingestion watermarks via the
    "feature_{feature_set_name}" namespace.
    """

    def __init__(
        self,
        pipeline: FeaturePipeline,
        feature_store: FeatureStore,
        state_store: StateStore,
        artifact_publisher: ArtifactPublisher,
        storage_config: StorageConfig,
        ohlcv_dataset_type: str = "ohlcv",
        logical_job_id: str = "feature_pipeline",
    ):
        self.pipeline = pipeline
        self.feature_store = feature_store
        self.state_store = state_store
        self.artifact_publisher = artifact_publisher
        self.storage_config = storage_config
        self.ohlcv_dataset_type = ohlcv_dataset_type
        self.logical_job_id = logical_job_id

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _watermark_key(self) -> str:
        return _feature_watermark_key(self.pipeline.feature_set_name)

    def _new_execution_id(self) -> str:
        return str(uuid.uuid4())

    def _load_ohlcv(self, date_str: str) -> pd.DataFrame:
        """Load Sprint 1 validated OHLCV parquet for the target date."""
        path = _ohlcv_path(self.storage_config, self.ohlcv_dataset_type, date_str)
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"OHLCV parquet not found at {path}. "
                f"Ensure Sprint 1 ingestion has completed for date={date_str}."
            )
        return pd.read_parquet(path, engine="pyarrow")

    def _publish_failure(
        self,
        execution_id: str,
        error: Exception,
        is_fatal: bool,
    ) -> None:
        failure = FailureArtifact(
            execution_id=execution_id,
            failure_type=type(error).__name__,
            traceback=traceback.format_exc(),
            is_fatal=is_fatal,
        )
        try:
            self.artifact_publisher.publish_failure(failure)
        except Exception as pub_err:
            logger.error(f"Failed to publish FailureArtifact for {execution_id}: {pub_err}")

    def _publish_manifest(
        self,
        execution_id: str,
        date_str: str,
        status: str,
        start_iso: str,
        records_processed: int = 0,
        metadata: Optional[dict] = None,
        original_execution_id: Optional[str] = None,
        watermark_updated_to: str = "",
    ) -> None:
        manifest = JobManifest(
            logical_job_id=self.logical_job_id,
            execution_id=execution_id,
            dataset_type=self._watermark_key(),
            start_time_iso=start_iso,
            end_time_iso=_utc_now_iso(),
            status=status,
            watermark_updated_to=watermark_updated_to,
            provider_used="feature_pipeline",
            records_fetched=records_processed,
            strategy_name=self.pipeline.feature_set_name,
            strategy_version=self.pipeline.pipeline_version,
            original_execution_id=original_execution_id,
            schema_version="1.0",
            metadata=metadata or {},
        )
        self.artifact_publisher.publish_manifest(manifest)

    def _build_execution_metadata(
        self,
        pipeline_metadata: dict,
        records_processed: int,
    ) -> dict:
        """Enrich pipeline metadata with execution stats."""
        meta = dict(pipeline_metadata)
        meta["execution_stats"] = {
            "records_processed": records_processed,
            "feature_count": len(self.pipeline.feature_version_map),
        }
        meta["feature_set"] = self.pipeline.feature_set_name
        return meta

    # ------------------------------------------------------------------
    # Primary Execution
    # ------------------------------------------------------------------

    def execute(self, target_date: Optional[str] = None) -> bool:
        """
        Execute the feature pipeline for the next unprocessed date.

        Args:
            target_date: Override target date (YYYY-MM-DD). If None, derived
                         from watermark + 1 day.

        Returns:
            True on full success (all three commits). False on domain failure.

        Raises:
            StateStoreError, FileNotFoundError, and other system errors.
        """
        execution_id = self._new_execution_id()
        start_iso = _utc_now_iso()
        watermark_key = self._watermark_key()

        # ---------------------------------------------------------------
        # Determine target date
        # ---------------------------------------------------------------
        if target_date is None:
            current_watermark = self.state_store.get_watermark(watermark_key)
            if current_watermark is None:
                raise ValueError(
                    f"No watermark found for '{watermark_key}' and no target_date provided. "
                    "Provide an explicit target_date for the first run."
                )
            target_date = _next_date(current_watermark)

        logger.info(
            f"FeatureOrchestrator [{self.pipeline.feature_set_name}] "
            f"execution_id={execution_id} target_date={target_date}"
        )

        # ---------------------------------------------------------------
        # Load OHLCV
        # ---------------------------------------------------------------
        try:
            ohlcv_df = self._load_ohlcv(target_date)
        except FileNotFoundError as e:
            # System failure — OHLCV not ready
            self._publish_failure(execution_id, e, is_fatal=True)
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                metadata={"error": str(e)},
            )
            raise

        # ---------------------------------------------------------------
        # Execute FeaturePipeline
        # ---------------------------------------------------------------
        try:
            pipeline_result = self.pipeline.execute(ohlcv_df, target_date)
        except Exception as e:
            # Unexpected programming error in pipeline itself
            self._publish_failure(execution_id, e, is_fatal=True)
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                metadata={"error": str(e)},
            )
            raise

        # ---------------------------------------------------------------
        # Domain failure from pipeline result
        # ---------------------------------------------------------------
        if not pipeline_result.success:
            self._publish_failure(
                execution_id,
                RuntimeError(pipeline_result.error_message),
                is_fatal=False,
            )
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                records_processed=0,
                metadata={"error": pipeline_result.error_message},
            )
            logger.warning(
                f"FeatureOrchestrator [{self.pipeline.feature_set_name}] "
                f"DOMAIN FAILURE date={target_date}: {pipeline_result.error_message}"
            )
            return False

        # ---------------------------------------------------------------
        # Commit 2: Publish SUCCESS manifest
        # ---------------------------------------------------------------
        enriched_meta = self._build_execution_metadata(
            pipeline_result.manifest_metadata,
            pipeline_result.records_processed,
        )
        try:
            self._publish_manifest(
                execution_id, target_date, "SUCCESS", start_iso,
                records_processed=pipeline_result.records_processed,
                metadata=enriched_meta,
                watermark_updated_to=target_date,
            )
        except Exception as e:
            # Manifest publish failure is system-level
            self._publish_failure(execution_id, e, is_fatal=True)
            raise

        # ---------------------------------------------------------------
        # Commit 3: Update watermark (ONLY after parquet + manifest success)
        # ---------------------------------------------------------------
        try:
            self.state_store.update_watermark(watermark_key, target_date)
        except StateStoreError as e:
            # Watermark failure is system-level; data is already written
            self._publish_failure(execution_id, e, is_fatal=True)
            raise

        logger.info(
            f"FeatureOrchestrator [{self.pipeline.feature_set_name}] "
            f"SUCCESS date={target_date} records={pipeline_result.records_processed} "
            f"watermark→{target_date}"
        )
        return True

    # ------------------------------------------------------------------
    # Replay Execution
    # ------------------------------------------------------------------

    def replay_execution(
        self,
        target_date: str,
        replay_manifest_metadata: dict,
        original_execution_id: str,
        replay_mode: str = STRICT,
    ) -> bool:
        """
        Replay the feature pipeline for a historical date.

        Contract:
        - Reads replay_manifest_metadata from the caller (loaded from historical manifest).
        - Runs FeaturePipeline in STRICT hash verification mode.
        - Overwrites existing FeatureStore partition (idempotent).
        - Publishes replay manifest (original_execution_id preserved).
        - NEVER updates watermark.

        Args:
            target_date: Historical date to replay (YYYY-MM-DD).
            replay_manifest_metadata: Historical manifest metadata dict.
            original_execution_id: Execution ID from the original run.
            replay_mode: STRICT (default) or BEST_EFFORT.

        Returns:
            True on success. False on domain failure.
        """
        execution_id = self._new_execution_id()
        start_iso = _utc_now_iso()

        logger.info(
            f"FeatureOrchestrator REPLAY [{self.pipeline.feature_set_name}] "
            f"execution_id={execution_id} target_date={target_date} "
            f"original_id={original_execution_id} mode={replay_mode}"
        )

        # Load OHLCV
        try:
            ohlcv_df = self._load_ohlcv(target_date)
        except FileNotFoundError as e:
            self._publish_failure(execution_id, e, is_fatal=True)
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                metadata={"error": str(e), "replay": True},
                original_execution_id=original_execution_id,
            )
            raise

        # Execute pipeline with replay metadata
        try:
            pipeline_result = self.pipeline.execute(
                ohlcv_df,
                target_date,
                replay_metadata=replay_manifest_metadata,
                replay_mode=replay_mode,
            )
        except Exception as e:
            self._publish_failure(execution_id, e, is_fatal=True)
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                metadata={"error": str(e), "replay": True},
                original_execution_id=original_execution_id,
            )
            raise

        if not pipeline_result.success:
            self._publish_failure(
                execution_id,
                RuntimeError(pipeline_result.error_message),
                is_fatal=False,
            )
            self._publish_manifest(
                execution_id, target_date, "FAILED", start_iso,
                metadata={"error": pipeline_result.error_message, "replay": True},
                original_execution_id=original_execution_id,
            )
            logger.warning(
                f"FeatureOrchestrator REPLAY [{self.pipeline.feature_set_name}] "
                f"FAILED date={target_date}: {pipeline_result.error_message}"
            )
            return False

        # Publish replay manifest — watermark NOT updated
        enriched_meta = self._build_execution_metadata(
            pipeline_result.manifest_metadata,
            pipeline_result.records_processed,
        )
        enriched_meta["replay"] = True
        enriched_meta["original_execution_id"] = original_execution_id

        self._publish_manifest(
            execution_id, target_date, "SUCCESS", start_iso,
            records_processed=pipeline_result.records_processed,
            metadata=enriched_meta,
            original_execution_id=original_execution_id,
            # watermark_updated_to intentionally left empty — replay never advances watermark
        )

        logger.info(
            f"FeatureOrchestrator REPLAY [{self.pipeline.feature_set_name}] "
            f"SUCCESS date={target_date} records={pipeline_result.records_processed}"
        )
        return True
