from typing import Dict, List
from idx_alpha.providers.base import MarketDataProvider
from idx_alpha.providers.models import ProviderCapability, ProviderMetadata, HealthMetadata, AvailabilityState
from idx_alpha.providers.exceptions import ProviderError

class ProviderRegistry:
    def __init__(self):
        self._providers: Dict[str, MarketDataProvider] = {}

    def register(self, provider: MarketDataProvider) -> None:
        if provider.metadata.id in self._providers:
            raise ProviderError(f"Provider {provider.metadata.id} already registered.")
        self._providers[provider.metadata.id] = provider

    def _resolve(self, id: str) -> MarketDataProvider:
        if id not in self._providers:
            raise ProviderError(f"Provider {id} not found.")
        return self._providers[id]
        
    def _resolve_by_capability(self, capability: ProviderCapability) -> List[MarketDataProvider]:
        matches = []
        for p in self._providers.values():
            if capability in p.metadata.supported_capabilities:
                matches.append(p)
        return matches

    def list_providers(self) -> List[ProviderMetadata]:
        return [p.metadata for p in self._providers.values()]

    def get_provider_health(self) -> List[HealthMetadata]:
        healths = []
        for p in self._providers.values():
            if hasattr(p, "get_health_metadata"):
                healths.append(p.get_health_metadata())
            else:
                # If a raw adapter was registered without the HealthProxy, fallback to UNKNOWN
                healths.append(HealthMetadata(
                    provider_id=p.metadata.id,
                    availability=AvailabilityState.UNKNOWN,
                    success_count=0,
                    error_count=0,
                    last_latency_ms=0.0,
                    last_call_time_utc=None
                ))
        return healths
