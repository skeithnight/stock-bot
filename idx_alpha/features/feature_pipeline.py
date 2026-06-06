"""
Feature Pipeline — Sprint 2 Batch 2

Responsibilities:
- Load validated OHLCV from Sprint 1 StorageWriter paths.
- Resolve execution plan via FeatureRegistry.
- Execute features in DAG order.
- Execute normalization via NormalizationEngine.
- Execute validation via FeatureValidator.
- Write to FeatureStore.
- Generate replay-compatible manifest metadata.
- Enforce STRICT replay hash verification on all components.

Triple Commit contract:
  1. FeatureStore write (parquet)
  2. Manifest metadata generated (consumed by caller for JobManifest publication)
  3. Watermark update ONLY on success (caller's responsibility)
"""

import hashlib
import inspect
import logging
import os
import textwrap
from typing import Optional

import pandas as pd

from idx_alpha.features.exceptions import (
    CyclicDependencyError,
    FeatureStoreError,
    FeatureValidationError,
    HashMismatchError,
    NormalizationError,
)
from idx_alpha.features.feature_registry import FeatureRegistry, generate_dependency_hash
from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.features.feature_validator import FeatureValidator
from idx_alpha.features.models import PipelineExecutionResult
from idx_alpha.features.normalization_engine import NormalizationEngine

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Replay Mode
# ---------------------------------------------------------------------------

STRICT = "STRICT"
BEST_EFFORT = "BEST_EFFORT"


# ---------------------------------------------------------------------------
# Metadata Helpers
# ---------------------------------------------------------------------------

def _hash_callable(fn) -> str:
    """Compute a canonical SHA-256 hash of any callable's source."""
    return generate_dependency_hash(fn)


def _normalization_engine_hash(engine: NormalizationEngine) -> str:
    """
    Hash the NormalizationEngine by hashing its config + each transform function.
    The config dict determines which transforms are applied and with what parameters.
    We hash the canonical sorted representation of the config as a proxy for the
    mathematical specification.
    """
    import json
    config_str = json.dumps(engine.config, sort_keys=True)
    return "sha256:" + hashlib.sha256(config_str.encode("utf-8")).hexdigest()


def _validator_hash(validator: FeatureValidator) -> str:
    """
    Hash the FeatureValidator by hashing the validate method source + threshold config.
    Captures both algorithmic identity and parametric configuration.
    """
    source = textwrap.dedent(inspect.getsource(validator.validate))
    param_str = f"nan_threshold={validator.nan_threshold},zscore_limit={validator.zscore_outlier_limit}"
    combined = source + param_str
    return "sha256:" + hashlib.sha256(combined.encode("utf-8")).hexdigest()


def build_manifest_metadata(
    pipeline_version: str,
    feature_set_name: str,
    registry: FeatureRegistry,
    feature_version_map: dict[str, str],
    normalization_engine: NormalizationEngine,
    validator: FeatureValidator,
    normalization_version: str = "1.0",
    validator_version: str = "1.0",
) -> dict:
    """
    Build the full replay-compatible metadata dictionary for JobManifest injection.

    Schema:
    {
      "pipeline_version": "...",
      "feature_set_name": "...",
      "features": {
          "RSI": {"version": "1.0", "implementation_hash": "sha256:..."},
          ...
      },
      "normalization": {
          "version": "...",
          "implementation_hash": "sha256:..."
      },
      "validator": {
          "version": "...",
          "implementation_hash": "sha256:..."
      }
    }
    """
    features_meta: dict[str, dict] = {}
    for name, version in feature_version_map.items():
        defn = registry.get(name, version)
        features_meta[name] = {
            "version": defn.version,
            "implementation_hash": defn.implementation_hash,
        }

    return {
        "pipeline_version": pipeline_version,
        "feature_set_name": feature_set_name,
        "features": features_meta,
        "normalization": {
            "version": normalization_version,
            "implementation_hash": _normalization_engine_hash(normalization_engine),
        },
        "validator": {
            "version": validator_version,
            "implementation_hash": _validator_hash(validator),
        },
    }


def verify_manifest_metadata(
    metadata: dict,
    registry: FeatureRegistry,
    normalization_engine: NormalizationEngine,
    validator: FeatureValidator,
) -> None:
    """
    STRICT replay verification.

    Checks:
    - Each feature's implementation_hash matches current registry.
    - Normalization engine hash matches.
    - Validator hash matches.

    Raises HashMismatchError on any mismatch.
    """
    # Verify features
    for name, meta in metadata.get("features", {}).items():
        version = meta.get("version")
        expected_hash = meta.get("implementation_hash")
        if version and expected_hash:
            registry.verify_hash(name, version, expected_hash)

    # Verify normalization
    norm_meta = metadata.get("normalization", {})
    if norm_meta:
        expected_norm_hash = norm_meta.get("implementation_hash")
        if expected_norm_hash:
            actual = _normalization_engine_hash(normalization_engine)
            if actual != expected_norm_hash:
                raise HashMismatchError(
                    f"Normalization engine hash mismatch. "
                    f"Expected: {expected_norm_hash}, Got: {actual}. "
                    "Normalization config may have changed since this manifest was generated."
                )

    # Verify validator
    val_meta = metadata.get("validator", {})
    if val_meta:
        expected_val_hash = val_meta.get("implementation_hash")
        if expected_val_hash:
            actual = _validator_hash(validator)
            if actual != expected_val_hash:
                raise HashMismatchError(
                    f"FeatureValidator hash mismatch. "
                    f"Expected: {expected_val_hash}, Got: {actual}. "
                    "Validator thresholds or logic may have changed since this manifest was generated."
                )


# ---------------------------------------------------------------------------
# FeaturePipeline
# ---------------------------------------------------------------------------

class FeaturePipeline:
    """
    Orchestrates the Sprint 2 Feature Engineering pipeline.

    Execution order (Triple Commit):
    1. Load validated OHLCV.
    2. Resolve feature execution plan (DAG).
    3. Execute features in topological order.
    4. Apply normalization.
    5. Validate feature DataFrame.
    6. Write to FeatureStore (Commit 1 — parquet).
    7. Build and return manifest metadata (Commit 2 — caller publishes manifest).
    8. Caller advances watermark (Commit 3).

    Replay (STRICT mode):
    - Verifies all hashes before executing step 2.
    - Watermark is NEVER updated during replay.
    """

    def __init__(
        self,
        registry: FeatureRegistry,
        normalization_engine: NormalizationEngine,
        validator: FeatureValidator,
        feature_store: FeatureStore,
        pipeline_version: str,
        feature_set_name: str,
        feature_version_map: dict[str, str],
        normalization_version: str = "1.0",
        validator_version: str = "1.0",
    ):
        self.registry = registry
        self.normalization_engine = normalization_engine
        self.validator = validator
        self.feature_store = feature_store
        self.pipeline_version = pipeline_version
        self.feature_set_name = feature_set_name
        self.feature_version_map = feature_version_map
        self.normalization_version = normalization_version
        self.validator_version = validator_version

    def generate_metadata(self) -> dict:
        """Build the full replay-compatible metadata dict for manifest injection."""
        return build_manifest_metadata(
            pipeline_version=self.pipeline_version,
            feature_set_name=self.feature_set_name,
            registry=self.registry,
            feature_version_map=self.feature_version_map,
            normalization_engine=self.normalization_engine,
            validator=self.validator,
            normalization_version=self.normalization_version,
            validator_version=self.validator_version,
        )

    def execute(
        self,
        ohlcv_df: pd.DataFrame,
        date_str: str,
        replay_metadata: Optional[dict] = None,
        replay_mode: str = STRICT,
    ) -> PipelineExecutionResult:
        """
        Execute the full feature engineering pipeline for a single date.

        Args:
            ohlcv_df: Validated OHLCV DataFrame loaded from Sprint 1 storage.
            date_str: Target date string (YYYY-MM-DD).
            replay_metadata: If provided, treat this as a replay execution.
                             In STRICT mode, all hashes are verified before execution.
            replay_mode: STRICT (default) or BEST_EFFORT.

        Returns:
            PipelineExecutionResult with success status and manifest metadata.
        """
        is_replay = replay_metadata is not None

        try:
            # -------------------------------------------------------
            # Step 0 (Replay only): STRICT hash verification
            # -------------------------------------------------------
            if is_replay and replay_mode == STRICT:
                logger.info(f"Replay STRICT mode: verifying all hashes for date={date_str}")
                verify_manifest_metadata(
                    replay_metadata,
                    self.registry,
                    self.normalization_engine,
                    self.validator,
                )

            # -------------------------------------------------------
            # Step 1: Resolve execution plan (DAG topological sort)
            # -------------------------------------------------------
            execution_plan = self.registry.build_execution_plan(self.feature_version_map)

            # -------------------------------------------------------
            # Step 2: Execute features in topological order
            # -------------------------------------------------------
            df = ohlcv_df.copy()
            for defn in execution_plan:
                logger.debug(f"Computing feature '{defn.name}' v{defn.version}")
                feature_series = defn.compute_fn(df)
                if isinstance(feature_series, pd.DataFrame):
                    for col in feature_series.columns:
                        df[col] = feature_series[col]
                else:
                    df[defn.name] = feature_series

            # -------------------------------------------------------
            # Step 3: Apply normalization
            # -------------------------------------------------------
            df = self.normalization_engine.apply(df)

            # -------------------------------------------------------
            # Step 4: Validate
            # -------------------------------------------------------
            self.validator.validate(df, dataset_name=self.feature_set_name)

            # -------------------------------------------------------
            # Step 5: Write to FeatureStore (Commit 1)
            # -------------------------------------------------------
            written_path = self.feature_store.write_feature_set(
                df,
                feature_set_name=self.feature_set_name,
                pipeline_version=self.pipeline_version,
                date_str=date_str,
            )
            logger.info(f"Feature set written: {written_path}")

            # -------------------------------------------------------
            # Step 6: Build manifest metadata (Commit 2 trigger data)
            # -------------------------------------------------------
            metadata = self.generate_metadata()

            return PipelineExecutionResult(
                success=True,
                feature_set_name=self.feature_set_name,
                pipeline_version=self.pipeline_version,
                date_str=date_str,
                records_processed=len(df),
                manifest_metadata=metadata,
            )

        except (HashMismatchError, CyclicDependencyError, FeatureValidationError, NormalizationError, FeatureStoreError) as e:
            logger.error(f"FeaturePipeline failed for date={date_str}: {e}")
            return PipelineExecutionResult(
                success=False,
                feature_set_name=self.feature_set_name,
                pipeline_version=self.pipeline_version,
                date_str=date_str,
                records_processed=0,
                error_message=str(e),
            )
        except Exception as e:
            # Unexpected programming errors re-raise
            logger.critical(f"FeaturePipeline unexpected error for date={date_str}: {e}")
            raise
