from typing import Protocol, Dict, Any
from idx_alpha.providers.models import ProviderHealth

class ProviderClient(Protocol):
    __slots__ = ()

    def provider_id(self) -> str:
        """Return the unique identifier for this provider."""
        ...
        
    def health(self) -> ProviderHealth:
        """Return current health status."""
        ...

