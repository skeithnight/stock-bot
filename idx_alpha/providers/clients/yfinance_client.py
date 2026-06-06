from idx_alpha.providers.interfaces import ProviderClient
from idx_alpha.providers.models import ProviderHealth, ProviderStatus

class YFinanceClient:
    __slots__ = ()

    def provider_id(self) -> str:
        return "yfinance"

    def health(self) -> ProviderHealth:
        # Simplistic proof-of-concept health check
        return ProviderHealth(status=ProviderStatus.HEALTHY, latency_ms=10.0, message="OK")
