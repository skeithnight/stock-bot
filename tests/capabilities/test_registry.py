import pytest
from typing import Dict, Any

from idx_alpha.capabilities.models import CapabilityCoordinate, CapabilityMetadata
from idx_alpha.capabilities.base import CapabilityProxy, ExecutionContext
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.capabilities.exceptions import CapabilityRegistrationError, CapabilityNotFoundError

class MockProxy(CapabilityProxy):
    def __init__(self, id: str, version: str):
        self._metadata = CapabilityMetadata(
            coordinate=CapabilityCoordinate(
                id=id,
                version=version,
                commit_hash="abcdef"
            ),
            description="Mock capability",
            input_schema={"type": "object"}
        )
        
    @property
    def metadata(self) -> CapabilityMetadata:
        return self._metadata
        
    def execute(self, context: ExecutionContext, payload: Dict[str, Any]) -> Any:
        return "mock_result"

def test_registry_registration_and_resolution():
    registry = CapabilityRegistry()
    proxy_v1 = MockProxy("test.capability", "1.0.0")
    proxy_v2 = MockProxy("test.capability", "2.0.0")
    
    registry.register(proxy_v1)
    registry.register(proxy_v2)
    
    # Resolve exact version
    resolved_v1 = registry.resolve("test.capability", "1.0.0")
    assert resolved_v1.metadata.coordinate.version == "1.0.0"
    
    # Resolve highest version (default)
    resolved_latest = registry.resolve("test.capability")
    assert resolved_latest.metadata.coordinate.version == "2.0.0"

def test_registry_duplicate_registration_fails():
    registry = CapabilityRegistry()
    proxy = MockProxy("test.capability", "1.0.0")
    registry.register(proxy)
    
    with pytest.raises(CapabilityRegistrationError):
        registry.register(proxy)

def test_registry_not_found():
    registry = CapabilityRegistry()
    with pytest.raises(CapabilityNotFoundError):
        registry.resolve("nonexistent.capability")

def test_registry_list_capabilities():
    registry = CapabilityRegistry()
    registry.register(MockProxy("cap.a", "1.0.0"))
    registry.register(MockProxy("cap.a", "1.1.0"))
    registry.register(MockProxy("cap.b", "2.0.0"))
    
    caps = registry.list_capabilities()
    assert len(caps) == 2
    
    versions = [c.coordinate.version for c in caps]
    assert "1.1.0" in versions
    assert "2.0.0" in versions
