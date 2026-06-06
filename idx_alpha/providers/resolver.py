from typing import List, Tuple, Type
from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState
from idx_alpha.operations.interfaces import OperationInterface
from idx_alpha.providers.interfaces import ProviderClient
from idx_alpha.providers.registry import provider_registry, ProviderRegistry
from idx_alpha.operations.registry import operation_registry, OperationRegistry
from idx_alpha.operations.exceptions import OperationNotFoundError
from idx_alpha.providers.models import ProviderStatus, RoutingStrategy
from idx_alpha.providers.exceptions import (
    NoHealthyProviderError,
    UnsupportedCapabilityError,
    ProviderNotFoundError
)
from idx_alpha.observability.config import get_logger

_logger = get_logger("providers.resolver")

class CapabilityResolver:
    def __init__(
        self, 
        p_registry: ProviderRegistry = provider_registry,
        o_registry: OperationRegistry = operation_registry
    ):
        self._p_registry = p_registry
        self._o_registry = o_registry

    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type[OperationInterface], Type[ProviderClient]]:
        if capability.lifecycle == LifecycleState.REMOVED:
            raise UnsupportedCapabilityError(f"Capability {capability.capability_id} is removed.")

        routing_meta = capability.routing
        strategy = RoutingStrategy(routing_meta.strategy)
        
        provider_candidates = routing_meta.providers
        
        # Split into primary and fallback tiers
        primary_ids = [p.id for p in provider_candidates if p.tier == "primary"]
        secondary_ids = [p.id for p in provider_candidates if p.tier == "secondary"]
        
        if strategy == RoutingStrategy.PRIMARY_ONLY:
            return self._resolve_from_tier(primary_ids, capability.capability_id)
            
        elif strategy == RoutingStrategy.FALLBACK:
            try:
                return self._resolve_from_tier(primary_ids, capability.capability_id)
            except NoHealthyProviderError:
                _logger.warning("Primary tier degraded, failing over to secondary tier", capability_id=capability.capability_id)
                return self._resolve_from_tier(secondary_ids, capability.capability_id)
        
        # Cheapest/Fastest not fully implemented in this sprint, default to fallback logic for now if asked
        raise NotImplementedError(f"Strategy {strategy} is not fully implemented yet.")

    def _resolve_from_tier(self, provider_ids: List[str], capability_id: str) -> Tuple[Type[OperationInterface], Type[ProviderClient]]:
        for p_id in provider_ids:
            try:
                provider_cls = self._p_registry.get(p_id)
                operation_cls = self._o_registry.get(capability_id, p_id)
            except (ProviderNotFoundError, OperationNotFoundError):
                continue

            try:
                client = provider_cls()
                health = client.health()
            except Exception as e:
                _logger.error(f"Failed to check health for provider {p_id}", error=str(e))
                continue
                
            if health.status == ProviderStatus.HEALTHY:
                return (operation_cls, provider_cls)
                
        raise NoHealthyProviderError(f"No healthy provider/operation found for capability {capability_id} in tier")
