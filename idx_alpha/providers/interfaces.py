from typing import Protocol, Dict, Any
from idx_alpha.providers.models import ProviderHealth

class ProviderInterface(Protocol):
    def provider_id(self) -> str:
        """Return the unique identifier for this provider."""
        ...
        
    def supports(self, capability_id: str) -> bool:
        """Return True if this provider implements the given capability."""
        ...
        
    def health(self) -> ProviderHealth:
        """Return current health status."""
        ...
        
    def estimate_cost(self, request: Dict[str, Any]) -> float:
        """Return estimated USD cost for executing the request."""
        ...
        
    def execute(self, capability_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the capability and return standardized outputs."""
        ...
