from enum import Enum
from dataclasses import dataclass
from typing import Dict, Any, Optional
from datetime import datetime

class ArtifactType(str, Enum):
    DATASET = "DATASET"
    SIGNAL = "SIGNAL"
    EVALUATION = "EVALUATION"
    BACKTEST = "BACKTEST"

class ArtifactStatus(str, Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    BLOCKED = "BLOCKED"
    BUILDING = "BUILDING"
    READY = "READY"
    FAILED = "FAILED"
    ABORTED = "ABORTED"
    CANCELED = "CANCELED"
    DEPRECATED = "DEPRECATED"
    ORPHANED = "ORPHANED"

class ExecutionStatus(str, Enum):
    BUILDING = "BUILDING"
    READY = "READY"
    FAILED = "FAILED"
    CANCELED = "CANCELED"

@dataclass(frozen=True)
class ExecutionRecord:
    execution_id: str
    artifact_id: str
    worker_id: str
    status: ExecutionStatus
    error_log: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]

@dataclass(frozen=True)
class ArtifactMetadata:
    artifact_id: str
    type: ArtifactType
    status: ArtifactStatus
    spec_hash: str
    metadata_payload: Dict[str, Any]
    storage_path: str
    created_at: datetime
    updated_at: datetime
    assigned_worker_id: Optional[str] = None

@dataclass(frozen=True)
class ArtifactEdge:
    parent_id: str
    child_id: str
    relationship: str
