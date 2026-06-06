from typing import Dict, Any, Optional
from datetime import datetime, timezone
from idx_alpha.capabilities.registry import registry as capability_registry, CapabilityRegistry
from idx_alpha.providers.resolver import CapabilityResolver
from idx_alpha.engine.models import CapabilityResult, ExecutionStatus, CapabilityError
from idx_alpha.engine.context import create_execution_context
from idx_alpha.engine.validators import validate_schema
from idx_alpha.engine.exceptions import (
    CapabilityNotFoundError,
    RoutingError,
    ValidationFailureError,
    OperationExecutionError,
    ExecutionTimeoutError
)
from idx_alpha.providers.exceptions import NoHealthyProviderError
from idx_alpha.observability.config import get_logger

_logger = get_logger("engine.executor")

class CapabilityEngine:
    def __init__(
        self,
        c_registry: CapabilityRegistry = capability_registry,
        resolver: CapabilityResolver = None
    ):
        self._c_registry = c_registry
        self._resolver = resolver or CapabilityResolver()

    def execute(self, capability_id: str, inputs: Dict[str, Any], trace_id: Optional[str] = None) -> CapabilityResult:
        started_at = datetime.now(timezone.utc)
        
        try:
            # 1. Load Capability
            capability = self._c_registry.get_latest(capability_id)
            if capability is None:
                raise CapabilityNotFoundError(f"Capability {capability_id} not found.")

            # 2. Validate Inputs
            validate_schema(inputs, capability.inputs_schema, "input")
            
            # 3. Resolve Operation + Provider
            try:
                operation_cls, provider_cls = self._resolver.resolve(capability)
            except NoHealthyProviderError as e:
                raise RoutingError(f"Routing failed for {capability_id}: {str(e)}") from e
                
            provider_id = operation_cls.provider_id()
            operation_id = operation_cls.__name__
            timeout_seconds = capability.execution.timeout_seconds
            
            # 4. Create Execution Context
            context = create_execution_context(
                capability_id=capability_id,
                provider_id=provider_id,
                operation_id=operation_id,
                timeout_seconds=timeout_seconds,
                trace_id=trace_id
            )
            
            _logger.info(
                "capability.execution.started",
                trace_id=context.trace_id,
                execution_id=context.execution_id,
                capability_id=capability_id,
                provider_id=provider_id,
                operation_id=operation_id
            )
            
            # 5 & 6. Instantiate Provider and Operation
            try:
                client = provider_cls()
                operation = operation_cls(client)
            except Exception as e:
                raise OperationExecutionError(f"Failed to instantiate operation/client: {str(e)}") from e
                
            # 7. Execute Operation
            try:
                result_data = operation.execute(inputs)
            except Exception as e:
                raise OperationExecutionError(f"Operation failed during execution: {str(e)}") from e
                
            # 8. Validate Output
            validate_schema(result_data, capability.outputs_schema, "output")
            
            # 9. Create Result
            result = CapabilityResult(
                execution_context=context,
                status=ExecutionStatus.SUCCESS,
                capability_id=capability_id,
                schema_version=capability.version,
                data=result_data,
                error=None
            )
            
            duration_ms = (datetime.now(timezone.utc) - started_at).total_seconds() * 1000
            _logger.info(
                "capability.execution.success",
                trace_id=context.trace_id,
                execution_id=context.execution_id,
                capability_id=capability_id,
                provider_id=provider_id,
                operation_id=operation_id,
                duration_ms=duration_ms
            )
            
            return result
            
        except CapabilityNotFoundError as e:
            return self._build_error_result(capability_id, trace_id, "NOT_FOUND", str(e), False)
        except ValidationFailureError as e:
            return self._build_error_result(capability_id, trace_id, "VALIDATION_FAILED", str(e), False)
        except RoutingError as e:
            return self._build_error_result(capability_id, trace_id, "ROUTING_FAILED", str(e), True)
        except OperationExecutionError as e:
            return self._build_error_result(capability_id, trace_id, "EXECUTION_FAILED", str(e), False)
        except ExecutionTimeoutError as e:
            return self._build_error_result(capability_id, trace_id, "TIMEOUT", str(e), True)
        except Exception as e:
            return self._build_error_result(capability_id, trace_id, "INTERNAL_ERROR", str(e), False)

    def _build_error_result(
        self, capability_id: str, trace_id: Optional[str], code: str, message: str, retryable: bool
    ) -> CapabilityResult:
        context = create_execution_context(
            capability_id=capability_id,
            provider_id="unknown",
            operation_id="unknown",
            timeout_seconds=0,
            trace_id=trace_id
        )
        
        error = CapabilityError(
            code=code,
            message=message,
            retryable=retryable,
            provider_id=None
        )
        
        _logger.error(
            "capability.execution.failed",
            trace_id=context.trace_id,
            execution_id=context.execution_id,
            capability_id=capability_id,
            error_code=code,
            error_message=message
        )
        
        return CapabilityResult(
            execution_context=context,
            status=ExecutionStatus.FAILED,
            capability_id=capability_id,
            schema_version="unknown",
            data=None,
            error=error
        )
