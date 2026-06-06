import pytest
from typing import Dict, Any, Type
from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState, CapabilityCategory, OwnershipMetadata, AiDiscoveryMetadata, ExecutionMetadata, RoutingMetadata, ProviderRouting
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.operations.registry import OperationRegistry
from idx_alpha.providers.resolver import CapabilityResolver
from idx_alpha.providers.models import ProviderHealth, ProviderStatus
from idx_alpha.operations.interfaces import OperationInterface
from idx_alpha.providers.exceptions import NoHealthyProviderError, UnsupportedCapabilityError, ProviderNotFoundError

class MockHealthyClient:
    __slots__ = ()
    def provider_id(self) -> str: return "p1"
    def health(self) -> ProviderHealth: return ProviderHealth(status=ProviderStatus.HEALTHY)

class MockDegradedClient:
    __slots__ = ()
    def provider_id(self) -> str: return "p1_degraded"
    def health(self) -> ProviderHealth: return ProviderHealth(status=ProviderStatus.DEGRADED)

class MockSecondaryClient:
    __slots__ = ()
    def provider_id(self) -> str: return "p2"
    def health(self) -> ProviderHealth: return ProviderHealth(status=ProviderStatus.HEALTHY)

class MockOperation:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls) -> str: return "test.cap"
    @classmethod
    def provider_id(cls) -> str: return "p1"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): return {}

class MockOperationDegraded:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls) -> str: return "test.cap"
    @classmethod
    def provider_id(cls) -> str: return "p1_degraded"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): return {}

class MockOperationSecondary:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls) -> str: return "test.cap"
    @classmethod
    def provider_id(cls) -> str: return "p2"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): return {}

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
    p_registry = ProviderRegistry()
    o_registry = OperationRegistry()
    p_registry.register("p1", MockHealthyClient)
    o_registry.register(MockOperation)
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(p_registry, o_registry)
    
    op_cls, p_cls = resolver.resolve(cap)
    assert op_cls == MockOperation
    assert p_cls == MockHealthyClient

def test_resolve_primary_degraded_fallback():
    p_registry = ProviderRegistry()
    o_registry = OperationRegistry()
    p_registry.register("p1_degraded", MockDegradedClient)
    o_registry.register(MockOperationDegraded)
    p_registry.register("p2", MockSecondaryClient)
    o_registry.register(MockOperationSecondary)
    
    cap = create_cap_def("fallback", [
        ProviderRouting(id="p1_degraded", tier="primary"),
        ProviderRouting(id="p2", tier="secondary")
    ])
    resolver = CapabilityResolver(p_registry, o_registry)
    
    op_cls, p_cls = resolver.resolve(cap)
    assert p_cls == MockSecondaryClient
    assert op_cls == MockOperationSecondary

def test_resolve_removed_capability():
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    d = cap.model_dump() if hasattr(cap, "model_dump") else cap.dict()
    d["lifecycle"] = LifecycleState.REMOVED
    cap_removed = CapabilityDefinition(**d)
    
    resolver = CapabilityResolver(ProviderRegistry(), OperationRegistry())
    with pytest.raises(UnsupportedCapabilityError):
        resolver.resolve(cap_removed)

def test_resolve_no_healthy_providers():
    p_registry = ProviderRegistry()
    o_registry = OperationRegistry()
    p_registry.register("p1_degraded", MockDegradedClient)
    o_registry.register(MockOperationDegraded)
    
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1_degraded", tier="primary")])
    resolver = CapabilityResolver(p_registry, o_registry)
    
    with pytest.raises(NoHealthyProviderError):
        resolver.resolve(cap)

def test_resolve_unsupported_strategy():
    cap = create_cap_def("fastest", [])
    resolver = CapabilityResolver(ProviderRegistry(), OperationRegistry())
    
    with pytest.raises(NotImplementedError):
        resolver.resolve(cap)

def test_resolve_provider_missing():
    p_registry = ProviderRegistry()
    o_registry = OperationRegistry()
    cap = create_cap_def("primary_only", [ProviderRouting(id="p1", tier="primary")])
    resolver = CapabilityResolver(p_registry, o_registry)
    
    with pytest.raises(NoHealthyProviderError):
        resolver.resolve(cap)
