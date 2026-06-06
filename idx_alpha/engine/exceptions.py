class CapabilityEngineError(Exception):
    """Base exception for all capability engine errors."""
    pass

class CapabilityNotFoundError(CapabilityEngineError):
    """Raised when the requested capability is not found."""
    pass

class RoutingError(CapabilityEngineError):
    """Raised when the resolver fails to find a valid operation/provider pair."""
    pass

class ValidationFailureError(CapabilityEngineError):
    """Raised when input or output schema validation fails."""
    pass

class OperationExecutionError(CapabilityEngineError):
    """Raised when the operation crashes during execution."""
    pass

class ExecutionTimeoutError(CapabilityEngineError):
    """Raised when the execution exceeds the timeout."""
    pass
