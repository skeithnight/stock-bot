import logging
import time

from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher, JobManifest, FailureArtifact
from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.alpha.alpha_pipeline import AlphaPipeline
from idx_alpha.alpha.exceptions import BaseAlphaException

logger = logging.getLogger(__name__)

class AlphaOrchestrator:
    """
    Coordinates AlphaPipeline execution, watermarking, and Triple Commit.
    """
    def __init__(
        self,
        pipeline: AlphaPipeline,
        state_store: StateStore,
        artifact_publisher: ArtifactPublisher,
        feature_store: FeatureStore,
    ):
        self.pipeline = pipeline
        self.state_store = state_store
        self.artifact_publisher = artifact_publisher
        self.feature_store = feature_store
        self.watermark_key = f"alpha_pipeline_{self.pipeline.name}"

    def execute(self, feature_pipeline_name: str, feature_version: str, target_date: str, warmup_days: int) -> bool:
        start_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        job_id = f"job_{self.watermark_key}_{target_date}"
        
        try:
            df = self.feature_store.read_feature_set(feature_pipeline_name, feature_version, target_date)
            
            result = self.pipeline.execute(
                df=df,
                target_date=target_date,
                warmup_days=warmup_days,
                feature_pipeline_id=f"feat_{target_date}"
            )
            
            # Triple Commit
            # 1. Persist Outputs (Done inside pipeline)
            # 2. Publish JobManifest
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="SUCCESS",
                watermark_updated_to=target_date,
                provider_used="feature_store",
                records_fetched=result.manifest_metadata['execution_stats']['records_processed'],
                metadata=result.manifest_metadata
            )
            self.artifact_publisher.publish_manifest(manifest)
            
            # 3. Advance watermark
            self.state_store.update_watermark(self.watermark_key, target_date)
            
            return True
            
        except BaseAlphaException as e:
            # Domain Failure
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self.artifact_publisher.publish_failure(
                FailureArtifact(
                    execution_id=job_id,
                    failure_type=e.__class__.__name__,
                    traceback=str(e),
                    is_fatal=True
                )
            )
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="FAILED",
                watermark_updated_to="",
                provider_used="feature_store",
                records_fetched=0,
                metadata={"error": str(e)}
            )
            self.artifact_publisher.publish_manifest(manifest)
            return False
            
        except Exception as e:
            # System Failure
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self.artifact_publisher.publish_failure(
                FailureArtifact(
                    execution_id=job_id,
                    failure_type=e.__class__.__name__,
                    traceback=str(e),
                    is_fatal=True
                )
            )
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="FAILED",
                watermark_updated_to="",
                provider_used="feature_store",
                records_fetched=0,
                metadata={"error": str(e)}
            )
            self.artifact_publisher.publish_manifest(manifest)
            raise e

    def replay_execution(
        self,
        feature_pipeline_name: str,
        feature_version: str,
        target_date: str,
        warmup_days: int,
        historical_manifest: JobManifest
    ) -> bool:
        start_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        job_id = f"replay_{self.watermark_key}_{target_date}"
        
        try:
            df = self.feature_store.read_feature_set(feature_pipeline_name, feature_version, target_date)
            
            result = self.pipeline.execute(
                df=df,
                target_date=target_date,
                warmup_days=warmup_days,
                feature_pipeline_id=f"feat_{target_date}",
                replay_metadata=historical_manifest.metadata
            )
            
            result.manifest_metadata["replay"] = True
            result.manifest_metadata["original_execution_id"] = historical_manifest.execution_id
            
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="SUCCESS",
                watermark_updated_to="",
                provider_used="feature_store",
                records_fetched=result.manifest_metadata['execution_stats']['records_processed'],
                metadata=result.manifest_metadata
            )
            self.artifact_publisher.publish_manifest(manifest)
            return True
            
        except BaseAlphaException as e:
            # Domain Failure
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="FAILED",
                watermark_updated_to="",
                provider_used="feature_store",
                records_fetched=0,
                metadata={"error": str(e), "replay": True}
            )
            self.artifact_publisher.publish_manifest(manifest)
            return False
            
        except Exception as e:
            # System failure
            end_time_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            manifest = JobManifest(
                logical_job_id=self.watermark_key,
                execution_id=job_id,
                dataset_type="alpha_factors",
                start_time_iso=start_time_iso,
                end_time_iso=end_time_iso,
                status="FAILED",
                watermark_updated_to="",
                provider_used="feature_store",
                records_fetched=0,
                metadata={"error": str(e), "replay": True}
            )
            self.artifact_publisher.publish_manifest(manifest)
            raise e
