import pytest
from typing import Dict, Any, Tuple, Type
from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState, CapabilityCategory, OwnershipMetadata, AiDiscoveryMetadata, ExecutionMetadata, RoutingMetadata, ProviderRouting
from idx_alpha.engine.executor import CapabilityEngine
from idx_alpha.engine.models import ExecutionStatus
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.providers.resolver import CapabilityResolver
from idx_alpha.providers.exceptions import NoHealthyProviderError
from idx_alpha.providers.models import ProviderHealth, ProviderStatus

class MockClient:
    __slots__ = ()
    def provider_id(self) -> str: return "mock_p"
    def health(self) -> ProviderHealth: return ProviderHealth(status=ProviderStatus.HEALTHY)

class MockOperationCrash:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls): return "test.cap"
    @classmethod
    def provider_id(cls): return "mock_p"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): raise ValueError("Crash!")

class MockOperationBadOutput:
    __slots__ = ("_client",)
    def __init__(self, client): self._client = client
    @classmethod
    def capability_id(cls): return "test.cap"
    @classmethod
    def provider_id(cls): return "mock_p"
    def estimate_cost(self, inputs): return 0.0
    def execute(self, inputs): return {"wrong_key": 1}

class MockResolverFail(CapabilityResolver):
    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type, Type]:
        raise NoHealthyProviderError("No providers")

class MockResolverCrashOp(CapabilityResolver):
    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type, Type]:
        return (MockOperationCrash, MockClient)

class MockResolverBadOutput(CapabilityResolver):
    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type, Type]:
        return (MockOperationBadOutput, MockClient)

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
        outputs_schema={"type": "object", "properties": {"result": {"type": "string"}}, "required": ["result"]}
    )

class MockRegistry:
    def __init__(self, cap=None):
        self.cap = cap
    def get_latest(self, capability_id: str):
        if self.cap is None:
            return None
        return self.cap

def test_engine_missing_capability():
    c_registry = MockRegistry()
    engine = CapabilityEngine(c_registry=c_registry)
    result = engine.execute("unknown", {})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "NOT_FOUND"
    assert result.error.retryable is False

def test_engine_invalid_input():
    cap = create_cap_def()
    cap.inputs_schema["required"] = ["in"]
    c_registry = MockRegistry(cap)
    engine = CapabilityEngine(c_registry=c_registry)
    
    result = engine.execute("test.cap", {})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "VALIDATION_FAILED"
    assert result.error.retryable is False

def test_engine_routing_error():
    c_registry = MockRegistry(create_cap_def())
    engine = CapabilityEngine(c_registry=c_registry, resolver=MockResolverFail())
    
    result = engine.execute("test.cap", {"in": "data"})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "ROUTING_FAILED"
    assert result.error.retryable is True

def test_engine_operation_crash():
    c_registry = MockRegistry(create_cap_def())
    engine = CapabilityEngine(c_registry=c_registry, resolver=MockResolverCrashOp())
    
    result = engine.execute("test.cap", {"in": "data"})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "EXECUTION_FAILED"
    assert result.error.retryable is False

def test_engine_invalid_output():
    c_registry = MockRegistry(create_cap_def())
    engine = CapabilityEngine(c_registry=c_registry, resolver=MockResolverBadOutput())
    
    result = engine.execute("test.cap", {"in": "data"})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "VALIDATION_FAILED"
    assert result.error.retryable is False

class MockResolverCrashInst(CapabilityResolver):
    def resolve(self, capability: CapabilityDefinition) -> Tuple[Type, Type]:
        class CrashClient:
            __slots__ = ()
            def __init__(self):
                raise ValueError("Crash instantiate")
            def provider_id(self): return "mock_p"
        return (MockOperationCrash, CrashClient)

def test_engine_instantiation_crash():
    c_registry = MockRegistry(create_cap_def())
    engine = CapabilityEngine(c_registry=c_registry, resolver=MockResolverCrashInst())
    
    result = engine.execute("test.cap", {"in": "data"})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "EXECUTION_FAILED"

def test_engine_unknown_exception(monkeypatch):
    import idx_alpha.engine.executor
    def mock_validate(*args, **kwargs):
        raise RuntimeError("Unknown Error")
    monkeypatch.setattr(idx_alpha.engine.executor, "validate_schema", mock_validate)
    
    c_registry = MockRegistry(create_cap_def())
    engine = CapabilityEngine(c_registry=c_registry)
    result = engine.execute("test.cap", {"in": "data"})
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "INTERNAL_ERROR"
