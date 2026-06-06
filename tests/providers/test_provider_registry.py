import pytest
from typing import Dict, Any
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.models import ProviderHealth, ProviderStatus
from idx_alpha.providers.exceptions import DuplicateProviderError, ProviderNotFoundError

class MockClient:
    __slots__ = ()

    def provider_id(self) -> str:
        return "test1"

    def health(self) -> ProviderHealth:
        return ProviderHealth(status=ProviderStatus.HEALTHY)

class MockClient2:
    __slots__ = ()

    def provider_id(self) -> str:
        return "test2"

    def health(self) -> ProviderHealth:
        return ProviderHealth(status=ProviderStatus.HEALTHY)

def test_registry_registration():
    registry = ProviderRegistry()
    registry.register("test1", MockClient)
    
    assert len(registry.list_all()) == 1
    assert registry.get("test1") == MockClient

def test_registry_duplicate():
    registry = ProviderRegistry()
    registry.register("test1", MockClient)
    
    with pytest.raises(DuplicateProviderError):
        registry.register("test1", MockClient)

def test_registry_not_found():
    registry = ProviderRegistry()
    with pytest.raises(ProviderNotFoundError):
        registry.get("unknown")

def test_registry_unregister():
    registry = ProviderRegistry()
    registry.register("test1", MockClient)
    registry.unregister("test1")
    assert len(registry.list_all()) == 0
    # unregistering unknown should not fail
    registry.unregister("unknown")
