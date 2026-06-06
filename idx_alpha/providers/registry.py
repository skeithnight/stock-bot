from typing import Dict, List, Optional
from idx_alpha.providers.interfaces import ProviderInterface
from idx_alpha.providers.exceptions import DuplicateProviderError, ProviderNotFoundError

class ProviderRegistry:
    def __init__(self):
        self._providers: Dict[str, ProviderInterface] = {}

    def register(self, provider: ProviderInterface) -> None:
        provider_id = provider.provider_id()
        if provider_id in self._providers:
            raise DuplicateProviderError(f"Provider {provider_id} is already registered.")
        self._providers[provider_id] = provider

    def unregister(self, provider_id: str) -> None:
        if provider_id in self._providers:
            del self._providers[provider_id]

    def get(self, provider_id: str) -> ProviderInterface:
        if provider_id not in self._providers:
            raise ProviderNotFoundError(f"Provider {provider_id} not found in registry.")
        return self._providers[provider_id]

    def list_all(self) -> List[ProviderInterface]:
        # Return a new list to prevent mutation of the internal values view
        return list(self._providers.values())

    def find_supporting(self, capability_id: str) -> List[ProviderInterface]:
        return [p for p in self.list_all() if p.supports(capability_id)]

provider_registry = ProviderRegistry()
