from typing import Dict, Any
from idx_alpha.providers.interfaces import ProviderInterface
from idx_alpha.providers.models import ProviderHealth, ProviderStatus

class YFinanceProvider:
    def provider_id(self) -> str:
        return "yfinance"

    def supports(self, capability_id: str) -> bool:
        return capability_id in ["market.price.historical"]

    def health(self) -> ProviderHealth:
        # Simplistic proof-of-concept health check
        return ProviderHealth(status=ProviderStatus.HEALTHY, latency_ms=10.0, message="OK")

    def estimate_cost(self, request: Dict[str, Any]) -> float:
        return 0.0

    def execute(self, capability_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        if not self.supports(capability_id):
            raise ValueError(f"Unsupported capability: {capability_id}")
            
        # Proof-of-concept execution
        symbol = inputs.get("symbol", "UNKNOWN")
        return {
            "symbol": symbol,
            "data": [
                {"date": "2023-01-01", "adjusted_close": 150.0}
            ]
        }
