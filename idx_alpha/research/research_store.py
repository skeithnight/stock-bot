import os
import json
import shutil
import uuid
import datetime
from typing import Optional, List
from idx_alpha.research.models import ResearchResult, ResearchManifest
from idx_alpha.research.exceptions import ResearchStateError

class ResearchStore:
    def __init__(self, base_path: str):
        self.base_path = base_path

    def _get_experiment_path(self, experiment_id: str) -> str:
        return os.path.join(self.base_path, "sandbox", experiment_id)

    def save_experiment(self, result: ResearchResult) -> None:
        final_path = self._get_experiment_path(result.manifest.experiment_id)
        tmp_path = f"{final_path}.tmp_{uuid.uuid4().hex}"
        
        os.makedirs(tmp_path, exist_ok=True)
        manifest_path = os.path.join(tmp_path, "manifest.json")
        
        payload = {
            "experiment_id": result.manifest.experiment_id,
            "experiment_hash": result.manifest.experiment_hash,
            "status": result.manifest.status,
            "start_date": result.manifest.start_date,
            "end_date": result.manifest.end_date,
            "execution_timestamp": result.manifest.execution_timestamp,
        }
        
        if result.manifest.completion_timestamp is not None:
            payload["completion_timestamp"] = result.manifest.completion_timestamp
        if result.manifest.error_type is not None:
            payload["error_type"] = result.manifest.error_type
        if result.manifest.error_message is not None:
            payload["error_message"] = result.manifest.error_message

        with open(manifest_path, "w") as f:
            json.dump(payload, f, indent=4)
            
        if not os.path.exists(final_path):
            os.makedirs(final_path, exist_ok=True)
            
        final_manifest = os.path.join(final_path, "manifest.json")
        os.replace(manifest_path, final_manifest)
        shutil.rmtree(tmp_path)

    def load_experiment(self, experiment_id: str) -> Optional[ResearchResult]:
        partition_path = self._get_experiment_path(experiment_id)
        manifest_path = os.path.join(partition_path, "manifest.json")
        
        if not os.path.exists(manifest_path):
            return None
            
        with open(manifest_path, "r") as f:
            data = json.load(f)
            
        manifest = ResearchManifest(
            experiment_id=data["experiment_id"],
            experiment_hash=data["experiment_hash"],
            status=data["status"],
            start_date=data["start_date"],
            end_date=data["end_date"],
            execution_timestamp=data["execution_timestamp"],
            completion_timestamp=data.get("completion_timestamp"),
            error_type=data.get("error_type"),
            error_message=data.get("error_message")
        )
        
        return ResearchResult(manifest)

    def validate_experiment(self, experiment_id: str) -> bool:
        partition_path = self._get_experiment_path(experiment_id)
        manifest_path = os.path.join(partition_path, "manifest.json")
        
        if not os.path.exists(manifest_path):
            return False
            
        try:
            with open(manifest_path, "r") as f:
                data = json.load(f)
            if "status" not in data or "experiment_id" not in data or "experiment_hash" not in data:
                return False
            if data["status"] not in ["PENDING", "RUNNING", "SUCCESS", "FAILED"]:
                return False
        except (json.JSONDecodeError, IOError):
            return False
            
        return True

    def delete_experiment(self, experiment_id: str) -> None:
        partition_path = self._get_experiment_path(experiment_id)
        
        if not os.path.exists(partition_path):
            return
            
        manifest_path = os.path.join(partition_path, "manifest.json")
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, "r") as f:
                    data = json.load(f)
                if data.get("status") == "RUNNING":
                    raise ResearchStateError(f"Cannot delete active RUNNING experiment {experiment_id}")
            except (json.JSONDecodeError, IOError):
                pass # If corrupted, allow deletion
                
        shutil.rmtree(partition_path)

    def list_experiments(self) -> List[str]:
        sandbox_dir = os.path.join(self.base_path, "sandbox")
        if not os.path.exists(sandbox_dir):
            return []
            
        experiments = []
        for d in os.listdir(sandbox_dir):
            if not d.startswith(".tmp_") and os.path.isdir(os.path.join(sandbox_dir, d)):
                if self.validate_experiment(d):
                    experiments.append(d)
                    
        return sorted(experiments)
