class ProviderRegistryError(Exception):
    """Base exception for provider registry errors."""
    pass

class DuplicateProviderError(ProviderRegistryError):
    """Raised when registering a provider with an existing ID."""
    pass

class ProviderNotFoundError(ProviderRegistryError):
    """Raised when looking up an unregistered provider ID."""
    pass

class ResolverError(Exception):
    """Base exception for resolution failures."""
    pass

class NoHealthyProviderError(ResolverError):
    """Raised when no healthy provider can satisfy a capability request."""
    pass

class UnsupportedCapabilityError(ResolverError):
    """Raised when a resolved provider explicitly does not support a capability."""
    pass
