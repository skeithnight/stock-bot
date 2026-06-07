from typing import Dict
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.models import ProviderCapability
from idx_alpha.providers.base import MarketDataProvider
from idx_alpha.providers.exceptions import ProviderError

class ProviderSelectionPolicy:
    def __init__(self, registry: ProviderRegistry, routing_rules: Dict[ProviderCapability, str]):
        self._registry = registry
        self._routing_rules = routing_rules
        
    def resolve(self, capability: ProviderCapability) -> MarketDataProvider:
        if capability not in self._routing_rules:
            raise ProviderError(f"No routing rule for capability {capability}.")
            
        provider_id = self._routing_rules[capability]
        provider = self._registry._resolve(provider_id)
        
        if capability not in provider.metadata.supported_capabilities:
            raise ProviderError(f"Configured provider {provider_id} does not support {capability}.")
            
        return provider

    def get_policy_rule(self, capability: ProviderCapability) -> str:
        if capability in self._routing_rules:
            return f"ROUTED_{capability.value}_TO_{self._routing_rules[capability]}"
        return "UNKNOWN_RULE"
