import pytest
from typing import Dict, Any
from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState, CapabilityCategory, OwnershipMetadata, AiDiscoveryMetadata, ExecutionMetadata, RoutingMetadata, ProviderRouting
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.resolver import CapabilityResolver
from idx_alpha.providers.models import ProviderHealth, ProviderStatus
from idx_alpha.providers.exceptions import NoHealthyProviderError, UnsupportedCapabilityError, ProviderNotFoundError

class MockProvider:
    def __init__(self, pid: str, status: ProviderStatus, supports_cap: bool = True):
        self._pid = pid
        self._status = status
        self._supports = supports_cap

    def provider_id(self) -> str:
        return self._pid

    def supports(self, capability_id: str) -> bool:
        return self._supports

    def health(self) -> ProviderHealth:
        return ProviderHealth(status=self._status)

    def estimate_cost(self, request: Dict[str, Any]) -> float:
        return 0.0

    def execute(self, capability_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        return {}

def create_cap_def(strategy: str, providers: list) -> CapabilityDefinition:
    return CapabilityDefinition(
        capability_id="test.cap",
        version="1.0.0",
        category=CapabilityCategory.MARKET_DATA,
        lifecycle=LifecycleState.ACTIVE,
        ownership=OwnershipMetadata(team="test", maintainer="test"),
        ai_discovery=AiDiscoveryMetadata(description="desc", context="ctx", examples=[]),
        execution=ExecutionMetadata(timeout_seconds=10, retry_policy="none", max_retries=0, idempotent=True),
        routing=RoutingMetadata(strategy=strategy, providers=providers),
        inputs_schema={},
        outputs_schema={}
    )

def test_resolve_primary_healthy():
    registry = ProviderRegistry()
    registry.register(MockProvider("p1", ProviderStatus.HEALTHY))
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(registry)
    
    resolved = resolver.resolve(cap)
    assert resolved.provider_id() == "p1"

def test_resolve_primary_degraded_fallback():
    registry = ProviderRegistry()
    registry.register(MockProvider("p1", ProviderStatus.DEGRADED))
    registry.register(MockProvider("p2", ProviderStatus.HEALTHY))
    
    cap = create_cap_def("fallback", [
        ProviderRouting(id="p1", tier="primary"),
        ProviderRouting(id="p2", tier="secondary")
    ])
    resolver = CapabilityResolver(registry)
    
    resolved = resolver.resolve(cap)
    assert resolved.provider_id() == "p2"

def test_resolve_removed_capability():
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    d = cap.model_dump() if hasattr(cap, "model_dump") else cap.dict()
    d["lifecycle"] = LifecycleState.REMOVED
    cap_removed = CapabilityDefinition(**d)
    
    resolver = CapabilityResolver(ProviderRegistry())
    with pytest.raises(UnsupportedCapabilityError):
        resolver.resolve(cap_removed)

def test_resolve_no_healthy_providers():
    registry = ProviderRegistry()
    registry.register(MockProvider("p1", ProviderStatus.DEGRADED))
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(registry)
    
    with pytest.raises(NoHealthyProviderError):
        resolver.resolve(cap)

def test_resolve_unsupported_strategy():
    registry = ProviderRegistry()
    cap = create_cap_def("fastest", [])
    resolver = CapabilityResolver(registry)
    
    with pytest.raises(NotImplementedError):
        resolver.resolve(cap)

def test_resolve_provider_unsupported_capability():
    registry = ProviderRegistry()
    # Provider is healthy but does not support the capability
    registry.register(MockProvider("p1", ProviderStatus.HEALTHY, supports_cap=False))
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(registry)
    
    with pytest.raises(NoHealthyProviderError):
        resolver.resolve(cap)

def test_resolve_provider_missing():
    registry = ProviderRegistry()
    # Provider p1 is not registered
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(registry)
    
    with pytest.raises(NoHealthyProviderError):
        resolver.resolve(cap)
