import pytest
from typing import Dict, Any, Tuple, Type
from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState, CapabilityCategory, OwnershipMetadata, AiDiscoveryMetadata, ExecutionMetadata, RoutingMetadata, ProviderRouting
from idx_alpha.engine.executor import CapabilityEngine
from idx_alpha.engine.models import ExecutionStatus
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.providers.resolver import CapabilityResolver
from idx_alpha.providers.models import ProviderHealth, ProviderStatus

class MockClient:
    __slots__ = ()
    def provider_id(self) -> str: return "mock_p"
    def health(self) -> ProviderHealth: return ProviderHealth(status=ProviderStatus.HEALTHY)

class MockOperation:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls): return "test.cap"
    @classmethod
    def provider_id(cls): return "mock_p"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): return {"result": "ok"}

class MockResolver(CapabilityResolver):
    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type, Type]:
        return (MockOperation, MockClient)

def create_cap_def() -> CapabilityDefinition:
    return CapabilityDefinition(
        capability_id="test.cap",
        version="1.0.0",
        category=CapabilityCategory.MARKET_DATA,
        lifecycle=LifecycleState.ACTIVE,
        ownership=OwnershipMetadata(team="test", maintainer="test"),
        ai_discovery=AiDiscoveryMetadata(description="desc", context="ctx", examples=[]),
        execution=ExecutionMetadata(timeout_seconds=10, retry_policy="none", max_retries=0, idempotent=True),
        routing=RoutingMetadata(strategy="primary_only", providers=[ProviderRouting(id="mock_p", tier="primary")]),
        inputs_schema={"type": "object", "properties": {"in": {"type": "string"}}},
        outputs_schema={"type": "object", "properties": {"result": {"type": "string"}}}
    )

class MockRegistry:
    def __init__(self, cap=None):
        self.cap = cap
    def get_latest(self, capability_id: str):
        if self.cap is None:
            from idx_alpha.capabilities.exceptions import CapabilityNotFoundError as RegistryCapabilityNotFoundError
            raise RegistryCapabilityNotFoundError("Not found")
        return self.cap

def test_engine_execute_success():
    cap = create_cap_def()
    c_registry = MockRegistry(cap)
    
    engine = CapabilityEngine(c_registry=c_registry, resolver=MockResolver())
    
    result = engine.execute("test.cap", {"in": "data"}, trace_id="trace_1")
    
    assert result.status == ExecutionStatus.SUCCESS
    assert result.data["result"] == "ok"
    assert result.execution_context.trace_id == "trace_1"
    assert result.execution_context.operation_id == "MockOperation"
    assert result.execution_context.provider_id == "mock_p"
