import pytest
from datetime import datetime, timezone
from idx_alpha.engine.models import CapabilityExecutionContext, ExecutionStatus, CapabilityError, CapabilityResult

def test_execution_context_creation():
    ctx = CapabilityExecutionContext(
        execution_id="e1",
        trace_id="t1",
        capability_id="c1",
        provider_id="p1",
        operation_id="o1",
        started_at=datetime.now(timezone.utc),
        timeout_seconds=10
    )
    assert ctx.execution_id == "e1"

def test_capability_result_creation():
    ctx = CapabilityExecutionContext(
        execution_id="e1",
        trace_id="t1",
        capability_id="c1",
        provider_id="p1",
        operation_id="o1",
        started_at=datetime.now(timezone.utc),
        timeout_seconds=10
    )
    error = CapabilityError(
        code="TEST",
        message="test error",
        retryable=True,
        provider_id="p1"
    )
    result = CapabilityResult(
        execution_context=ctx,
        status=ExecutionStatus.FAILED,
        capability_id="c1",
        schema_version="1.0.0",
        error=error
    )
    assert result.status == ExecutionStatus.FAILED
    assert result.error.retryable is True
