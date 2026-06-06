import pytest
from idx_alpha.operations.registry import OperationRegistry
from idx_alpha.operations.exceptions import DuplicateOperationError, OperationNotFoundError

class MockOperation:
    __slots__ = ()
    @classmethod
    def capability_id(cls) -> str: return "cap1"
    @classmethod
    def provider_id(cls) -> str: return "p1"

class MockOperation2:
    __slots__ = ()
    @classmethod
    def capability_id(cls) -> str: return "cap1"
    @classmethod
    def provider_id(cls) -> str: return "p2"

def test_registry_registration():
    registry = OperationRegistry()
    registry.register(MockOperation)
    assert registry.get("cap1", "p1") == MockOperation

def test_registry_duplicate():
    registry = OperationRegistry()
    registry.register(MockOperation)
    with pytest.raises(DuplicateOperationError):
        registry.register(MockOperation)

def test_registry_not_found():
    registry = OperationRegistry()
    with pytest.raises(OperationNotFoundError):
        registry.get("unknown", "unknown")

def test_find_supporting():
    registry = OperationRegistry()
    registry.register(MockOperation)
    registry.register(MockOperation2)
    supporting = registry.find_supporting("cap1")
    assert len(supporting) == 2
    assert MockOperation in supporting
    assert MockOperation2 in supporting
