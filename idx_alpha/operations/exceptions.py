class OperationRegistryError(Exception):
    """Base exception for operation registry errors."""
    pass

class DuplicateOperationError(OperationRegistryError):
    """Raised when registering an operation with an existing capability/provider combination."""
    pass

class OperationNotFoundError(OperationRegistryError):
    """Raised when looking up an unregistered operation."""
    pass
