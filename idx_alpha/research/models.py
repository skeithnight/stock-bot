from typing import Optional
from dataclasses import dataclass
from idx_alpha.research.exceptions import ResearchStateError

@dataclass(frozen=True)
class ResearchManifest:
    experiment_id: str
    experiment_hash: str
    status: str
    start_date: str
    end_date: str
    execution_timestamp: str
    completion_timestamp: Optional[str] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        valid_statuses = ["PENDING", "RUNNING", "SUCCESS", "FAILED"]
        if self.status not in valid_statuses:
            raise ValueError(f"status must be one of {valid_statuses}")
            
        if self.status == "SUCCESS":
            if self.error_type is not None or self.error_message is not None:
                raise ValueError("SUCCESS status must not have error fields")
        elif self.status == "FAILED":
            if self.error_type is None or self.error_message is None:
                raise ValueError("FAILED status must have error fields")
                
        if self.status in ["PENDING", "RUNNING"]:
            if self.completion_timestamp is not None:
                raise ValueError(f"{self.status} status must have completion_timestamp=None")

@dataclass(frozen=True)
class ResearchResult:
    manifest: ResearchManifest
