import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from idx_alpha.engine.models import CapabilityExecutionContext

def create_execution_context(
    capability_id: str,
    provider_id: str,
    operation_id: str,
    timeout_seconds: int,
    trace_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> CapabilityExecutionContext:
    """Generate an immutable execution context for a capability run."""
    return CapabilityExecutionContext(
        execution_id=str(uuid.uuid4()),
        trace_id=trace_id or str(uuid.uuid4()),
        capability_id=capability_id,
        provider_id=provider_id,
        operation_id=operation_id,
        started_at=datetime.now(timezone.utc),
        timeout_seconds=timeout_seconds,
        metadata=metadata or {}
    )
