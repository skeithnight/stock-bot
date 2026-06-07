from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from enum import Enum

class WorkerState(str, Enum):
    IDLE = "IDLE"
    BUSY = "BUSY"
    OFFLINE = "OFFLINE"

class WorkerStatus(BaseModel):
    worker_id: str
    state: WorkerState
    last_heartbeat_utc: datetime
    current_artifact_id: Optional[str] = None

class SystemHealthSummary(BaseModel):
    status: str
    uptime_seconds: float
    database_connected: bool
    capabilities_loaded: int
    providers_loaded: int

class ExecutionSummary(BaseModel):
    artifact_id: str
    capability_id: str
    status: str
    started_at: datetime
    assigned_worker_id: Optional[str] = None
