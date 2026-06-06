from typing import Dict, List, Type
from idx_alpha.providers.interfaces import ProviderClient
from idx_alpha.providers.exceptions import DuplicateProviderError, ProviderNotFoundError

class ProviderRegistry:
    def __init__(self):
        self._providers: Dict[str, Type[ProviderClient]] = {}

    def register(self, provider_id: str, provider_cls: Type[ProviderClient]) -> None:
        if provider_id in self._providers:
            raise DuplicateProviderError(f"Provider {provider_id} is already registered.")
        self._providers[provider_id] = provider_cls

    def unregister(self, provider_id: str) -> None:
        if provider_id in self._providers:
            del self._providers[provider_id]

    def get(self, provider_id: str) -> Type[ProviderClient]:
        if provider_id not in self._providers:
            raise ProviderNotFoundError(f"Provider {provider_id} not found in registry.")
        return self._providers[provider_id]

    def list_all(self) -> List[Type[ProviderClient]]:
        # Return a new list to prevent mutation of the internal values view
        return list(self._providers.values())

provider_registry = ProviderRegistry()
