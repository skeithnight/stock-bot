from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class CapabilityExecutionContext(BaseModel):
    execution_id: str
    trace_id: str
    capability_id: str
    provider_id: str
    operation_id: str
    started_at: datetime
    timeout_seconds: int
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"

class CapabilityError(BaseModel):
    code: str
    message: str
    retryable: bool
    provider_id: Optional[str] = None

class CapabilityResult(BaseModel):
    execution_context: CapabilityExecutionContext
    status: ExecutionStatus
    capability_id: str
    schema_version: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[CapabilityError] = None
