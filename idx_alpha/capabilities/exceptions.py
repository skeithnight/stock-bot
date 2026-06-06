class CapabilityRegistryError(Exception):
    """Base exception for capability registry errors."""
    pass

class DuplicateCapabilityError(CapabilityRegistryError):
    """Raised when discovering a duplicate capability ID + version."""
    pass

class CapabilityValidationError(CapabilityRegistryError):
    """Raised when a capability definition fails schema validation."""
    pass

class InvalidLifecycleError(CapabilityRegistryError):
    """Raised when a capability specifies an unknown lifecycle state."""
    pass
