import os
import uuid
import json
import logging
import traceback
import datetime
import threading
from typing import Optional, Tuple, Any

from idx_alpha.ingestion.config.config import IngestionConfig
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.persistence.storage_writer import StorageWriter
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher, ArtifactPublisherError
from idx_alpha.ingestion.providers.provider_selector import ProviderSelector
from idx_alpha.ingestion.exceptions import (
    StateStoreLockError,
    StateStoreError,
    StorageWriterError,
    AuthError,
    SchemaDriftError,
    TransientNetworkError,
    FatalProviderError
)
from idx_alpha.ingestion.models import JobManifest, FailureArtifact
from idx_alpha.data.validation_engine import ValidationEngine

logger = logging.getLogger(__name__)

class DatasetExecutionRegistry:
    """In-memory thread-safe lock to prevent overlapping executions for the same dataset."""
    def __init__(self):
        self._active = set()
        self._lock = threading.Lock()

    def acquire_lock(self, dataset_type: str) -> bool:
        with self._lock:
            if dataset_type in self._active:
                return False
            self._active.add(dataset_type)
            return True

    def release_lock(self, dataset_type: str) -> None:
        with self._lock:
            self._active.discard(dataset_type)

    def is_locked(self, dataset_type: str) -> bool:
        with self._lock:
            return dataset_type in self._active


class IngestionOrchestrator:
    def __init__(
        self,
        config: IngestionConfig,
        state_store: StateStore,
        storage_writer: StorageWriter,
        artifact_publisher: ArtifactPublisher,
        provider_selector: ProviderSelector,
        validation_config_path: str = "config/validation_config.yaml"
    ):
        self.config = config
        self.state_store = state_store
        self.storage_writer = storage_writer
        self.artifact_publisher = artifact_publisher
        self.provider_selector = provider_selector
        self.registry = DatasetExecutionRegistry()
        self.validation_engine = ValidationEngine(validation_config_path)
        self.validation_version = self.validation_engine.config.get("validation", {}).get("version", "1.0")

    def _generate_exec_id(self) -> str:
        return str(uuid.uuid4())

    def _now_iso(self) -> str:
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def _get_target_date(self, dataset_type: str) -> str:
        # Simplistic start_date resolution for demonstration.
        # If no watermark, fetch today. If watermark, fetch tomorrow.
        # This implementation simply uses 'current_date' for the example.
        wm = self.state_store.get_watermark(dataset_type)
        if not wm:
            return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        else:
            # Advance by 1 day
            dt = datetime.datetime.strptime(wm, "%Y-%m-%d")
            dt += datetime.timedelta(days=1)
            return dt.strftime("%Y-%m-%d")

    def _fetch_from_provider(self, dataset_type: str, date_str: str) -> Tuple[dict, Any, str, str]:
        # Returns: raw_json, dataframe, strategy_name, strategy_version
        from idx_alpha.ingestion.providers.http_client import HTTPClientWrapper
        
        primary_cfg, primary_strat = self.provider_selector.get_primary(dataset_type)
        endpoint, params = primary_strat.format_request(date_str, date_str)
        
        try:
            with HTTPClientWrapper(primary_cfg, self.config.resilience) as client:
                raw_json = client.fetch(endpoint, params)
                df = primary_strat.parse_response(raw_json)
                return raw_json, df, primary_cfg.name, primary_strat.version
        except (TransientNetworkError, FatalProviderError) as e:
            if isinstance(e, (AuthError, SchemaDriftError)):
                raise e # Bypass failover for these
            
            # Failover
            logger.warning(f"Primary provider failed for {dataset_type}, failing over: {e}")
            sec_cfg, sec_strat = self.provider_selector.get_secondary(dataset_type)
            sec_endpoint, sec_params = sec_strat.format_request(date_str, date_str)
            with HTTPClientWrapper(sec_cfg, self.config.resilience) as client:
                raw_json = client.fetch(sec_endpoint, sec_params)
                df = sec_strat.parse_response(raw_json)
                return raw_json, df, sec_cfg.name, sec_strat.version

    def run_dataset(self, dataset_type: str) -> None:
        if not self.registry.acquire_lock(dataset_type):
            logger.warning(f"Dataset {dataset_type} is already running. Skipping execution.")
            return

        execution_id = self._generate_exec_id()
        logical_job_id = f"job_{dataset_type}"
        start_time = self._now_iso()
        success_flag = False
        target_date = ""
        provider_used = "unknown"
        strategy_version = "unknown"
        validation_version = self.validation_version

        try:
            target_date = self._get_target_date(dataset_type)
            
            # Network Fetch & Parse
            raw_json, df, provider_used, strategy_version = self._fetch_from_provider(dataset_type, target_date)
            
            # Write Raw
            self.storage_writer.write_raw(dataset_type, target_date, raw_json)
            
            # Validation
            val_result = self.validation_engine.validate(df, dataset_type)
            if val_result.status == "FAILED":
                self.storage_writer.write_failed(dataset_type, execution_id, df)
                fail_artifact = FailureArtifact(
                    execution_id=execution_id,
                    failure_type="ValidationError",
                    traceback="Validation failed",
                    is_fatal=False
                )
                self.artifact_publisher.publish_failure(fail_artifact)
                manifest = JobManifest(
                    logical_job_id=logical_job_id, execution_id=execution_id, dataset_type=dataset_type,
                    start_time_iso=start_time, end_time_iso=self._now_iso(), status="FAILED",
                    watermark_updated_to=None, provider_used=provider_used, records_fetched=len(df),
                    strategy_name=provider_used, strategy_version=strategy_version, validation_version=validation_version
                )
                self.artifact_publisher.publish_manifest(manifest)
                return
            
            # Validated write
            self.storage_writer.write_validated(dataset_type, target_date, df)
            
            # Manifest
            manifest = JobManifest(
                logical_job_id=logical_job_id, execution_id=execution_id, dataset_type=dataset_type,
                start_time_iso=start_time, end_time_iso=self._now_iso(), status="PASSED",
                watermark_updated_to=target_date, provider_used=provider_used, records_fetched=len(df),
                strategy_name=provider_used, strategy_version=strategy_version, validation_version=validation_version
            )
            self.artifact_publisher.publish_manifest(manifest)
            
            success_flag = True

        except StateStoreLockError as e:
            logger.warning(f"Concurrency lock: {e}")
            return
            
        except AuthError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, False)
        except SchemaDriftError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, False)
        except TransientNetworkError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, False)
        except FatalProviderError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, False)
            
        except StateStoreError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, True)
        except StorageWriterError as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, True)
        except ArtifactPublisherError as e:
            raise e
        except Exception as e:
            self._handle_domain_error(e, execution_id, logical_job_id, dataset_type, start_time, provider_used, strategy_version, validation_version, True)
            
        finally:
            if success_flag and target_date:
                self.state_store.update_watermark(dataset_type, target_date)
            self.registry.release_lock(dataset_type)

    def _handle_domain_error(self, e: Exception, exec_id, logical_job_id, dataset_type, start_time, provider, strat_version, val_version, re_raise: bool):
        fail_artifact = FailureArtifact(
            execution_id=exec_id,
            failure_type=e.__class__.__name__,
            traceback=traceback.format_exc(),
            is_fatal=re_raise
        )
        self.artifact_publisher.publish_failure(fail_artifact)
        manifest = JobManifest(
            logical_job_id=logical_job_id, execution_id=exec_id, dataset_type=dataset_type,
            start_time_iso=start_time, end_time_iso=self._now_iso(), status="FAILED",
            watermark_updated_to=None, provider_used=provider, records_fetched=0,
            strategy_name=provider, strategy_version=strat_version, validation_version=val_version
        )
        self.artifact_publisher.publish_manifest(manifest)
        if re_raise:
            raise e

    def replay_execution(self, original_exec_id: str, dataset_type: str, date_str: str) -> None:
        if not self.registry.acquire_lock(dataset_type):
            logger.warning(f"Dataset {dataset_type} is already running. Skipping replay.")
            return

        replay_exec_id = self._generate_exec_id()
        logical_job_id = f"job_{dataset_type}"
        start_time = self._now_iso()
        
        try:
            # Replay requires reading the old manifest and raw json
            manifest_path = os.path.join(self.config.storage.manifests_path, f"{logical_job_id}_{original_exec_id}.json")
            if not os.path.exists(manifest_path):
                raise FileNotFoundError(f"Manifest not found: {manifest_path}")
            
            with open(manifest_path, "r") as f:
                old_manifest = json.load(f)
            
            primary_cfg, primary_strat = self.provider_selector.get_primary(dataset_type)
            
            if old_manifest.get("strategy_version") != primary_strat.version:
                logger.warning("ReplayWarning: strategy_version mismatch")
            if old_manifest.get("validation_version") != self.validation_version:
                logger.warning("ReplayWarning: validation_version mismatch")
                
            raw_path = os.path.join(self.config.storage.raw_path, dataset_type, f"{dataset_type}_{date_str}.json")
            if not os.path.exists(raw_path):
                raise FileNotFoundError(f"Raw JSON not found: {raw_path}")
                
            with open(raw_path, "r") as f:
                raw_json = json.load(f)
                
            df = primary_strat.parse_response(raw_json)
            
            val_result = self.validation_engine.validate(df, dataset_type)
            if val_result.status == "FAILED":
                self.storage_writer.write_failed(dataset_type, replay_exec_id, df)
                fail_artifact = FailureArtifact(
                    execution_id=replay_exec_id, failure_type="ValidationError",
                    traceback="Validation failed on replay", is_fatal=False
                )
                self.artifact_publisher.publish_failure(fail_artifact)
                manifest = JobManifest(
                    logical_job_id=logical_job_id, execution_id=replay_exec_id, dataset_type=dataset_type,
                    start_time_iso=start_time, end_time_iso=self._now_iso(), status="FAILED",
                    watermark_updated_to=None, provider_used=primary_cfg.name, records_fetched=len(df),
                    strategy_name=primary_cfg.name, strategy_version=primary_strat.version, validation_version=self.validation_version,
                    original_execution_id=original_exec_id
                )
                self.artifact_publisher.publish_manifest(manifest)
                return
                
            self.storage_writer.write_validated(dataset_type, date_str, df)
            
            manifest = JobManifest(
                logical_job_id=logical_job_id, execution_id=replay_exec_id, dataset_type=dataset_type,
                start_time_iso=start_time, end_time_iso=self._now_iso(), status="PASSED",
                watermark_updated_to=None, # Strictly None
                provider_used=primary_cfg.name, records_fetched=len(df),
                strategy_name=primary_cfg.name, strategy_version=primary_strat.version, validation_version=self.validation_version,
                original_execution_id=original_exec_id
            )
            self.artifact_publisher.publish_manifest(manifest)
            
        finally:
            self.registry.release_lock(dataset_type)
