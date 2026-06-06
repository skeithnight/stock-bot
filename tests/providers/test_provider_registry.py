import pytest
from typing import Dict, Any
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.models import ProviderHealth, ProviderStatus
from idx_alpha.providers.exceptions import DuplicateProviderError, ProviderNotFoundError

class MockProvider:
    def __init__(self, pid: str, supports_cap: str):
        self._pid = pid
        self._cap = supports_cap

    def provider_id(self) -> str:
        return self._pid

    def supports(self, capability_id: str) -> bool:
        return capability_id == self._cap

    def health(self) -> ProviderHealth:
        return ProviderHealth(status=ProviderStatus.HEALTHY)

    def estimate_cost(self, request: Dict[str, Any]) -> float:
        return 0.0

    def execute(self, capability_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        return {}

def test_registry_registration():
    registry = ProviderRegistry()
    provider = MockProvider("test1", "cap1")
    registry.register(provider)
    
    assert len(registry.list_all()) == 1
    assert registry.get("test1") == provider

def test_registry_duplicate():
    registry = ProviderRegistry()
    provider = MockProvider("test1", "cap1")
    registry.register(provider)
    
    with pytest.raises(DuplicateProviderError):
        registry.register(provider)

def test_registry_not_found():
    registry = ProviderRegistry()
    with pytest.raises(ProviderNotFoundError):
        registry.get("unknown")

def test_registry_unregister():
    registry = ProviderRegistry()
    provider = MockProvider("test1", "cap1")
    registry.register(provider)
    registry.unregister("test1")
    assert len(registry.list_all()) == 0
    # unregistering unknown should not fail
    registry.unregister("unknown")

def test_find_supporting():
    registry = ProviderRegistry()
    registry.register(MockProvider("p1", "cap1"))
    registry.register(MockProvider("p2", "cap2"))
    registry.register(MockProvider("p3", "cap1"))
    
    supporting = registry.find_supporting("cap1")
    assert len(supporting) == 2
    assert {"p1", "p3"} == {p.provider_id() for p in supporting}
