import os
import json
from idx_alpha.ingestion.models import StorageConfig, JobManifest, FailureArtifact

class ArtifactPublisherError(Exception):
    pass

class ArtifactPublisher:
    """Handles atomic writes to the filesystem for Manifests and Failure Artifacts."""
    
    def __init__(self, config: StorageConfig):
        self.config = config
        
    def _atomic_write(self, data: dict, target_path: str):
        tmp_path = f"{target_path}.tmp"
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        try:
            with open(tmp_path, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, target_path)
        except Exception as e:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise ArtifactPublisherError(f"Failed to publish artifact to {target_path}: {e}")

    def publish_manifest(self, manifest: JobManifest):
        """Write JobManifest to manifests path."""
        file_name = f"{manifest.logical_job_id}_{manifest.execution_id}.json"
        target_path = os.path.join(self.config.manifests_path, file_name)
        self._atomic_write(manifest.to_dict(), target_path)

    def publish_failure(self, artifact: FailureArtifact):
        """Write FailureArtifact to failed path."""
        file_name = f"{artifact.execution_id}_failure.json"
        # Using failed_path for failure artifacts alongside failed parquet
        target_path = os.path.join(self.config.failed_path, file_name)
        self._atomic_write(artifact.to_dict(), target_path)
