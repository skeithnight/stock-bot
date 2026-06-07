class CapabilityError(Exception):
    """Base exception for all capability-related errors."""
    pass

class CapabilityValidationError(CapabilityError):
    """Raised when a payload fails schema validation."""
    pass

class CapabilityRegistrationError(CapabilityError):
    """Raised when a capability cannot be registered (e.g. duplicate ID/version)."""
    pass

class CapabilityNotFoundError(CapabilityError):
    """Raised when a capability cannot be resolved."""
    pass
