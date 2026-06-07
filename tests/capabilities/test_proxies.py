import pytest
from typing import Dict, Any

from idx_alpha.artifacts.models import ArtifactMetadata, ArtifactStatus, ArtifactType
from idx_alpha.capabilities.base import ExecutionContext
from idx_alpha.capabilities.exceptions import CapabilityValidationError
from idx_alpha.capabilities.proxies import DatasetBuildProxy

class MockArtifactRegistry:
    def __init__(self):
        self.metadata = ArtifactMetadata(
            artifact_id="test_id",
            type=ArtifactType.DATASET,
            status=ArtifactStatus.READY,
            spec_hash="hash",
            metadata_payload={"original": "data"},
            storage_path="/path",
            created_at=None,
            updated_at=None
        )

    def get_artifact(self, artifact_id: str):
        return self.metadata

    def update_artifact_metadata(self, artifact_id: str, new_payload: Dict[str, Any], path: str):
        self.updated_payload = new_payload

class MockOperation:
    def execute(self, spec):
        return "test_id"

def test_dataset_build_proxy_success():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = DatasetBuildProxy(operation)

    payload = {
        "namespaces": ["test_ns"],
        "start_date": "2020-01-01",
        "end_date": "2020-12-31",
        "provider_id": "test",
        "universe": ["test_univ"],
        "resolution": "1d",
        "adjustment_methodology": "split",
        "schema_version": "1.0",
        "builder_version": "1.0",
        "snapshot_id": "snap_123"
    }

    result = proxy.execute(context, payload)
    
    assert result == "test_id"
    assert "capability_coordinate" in registry.updated_payload
    assert registry.updated_payload["capability_coordinate"]["id"] == "dataset.build"
    assert registry.updated_payload["original"] == "data"

def test_dataset_build_proxy_validation_failure():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = DatasetBuildProxy(operation)

    # Missing namespaces
    payload = {
        "start_date": "2020-01-01"
    }

    with pytest.raises(CapabilityValidationError):
        proxy.execute(context, payload)

from idx_alpha.capabilities.proxies import SignalGenerateProxy, SignalEvaluateProxy

def test_signal_generate_proxy_success():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = SignalGenerateProxy(operation)

    payload = {
        "dataset_id": "dataset_123",
        "execution_model": "EXPRESSION_DSL",
        "logic": "signal = df * 2",
        "author": "test_user",
        "logic_ast": {"op": "add"}
    }

    result = proxy.execute(context, payload)
    
    assert result == "test_id"
    assert "capability_coordinate" in registry.updated_payload
    assert registry.updated_payload["capability_coordinate"]["id"] == "research.signal.generate"
    assert registry.updated_payload["original"] == "data"

def test_signal_generate_proxy_validation_failure():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = SignalGenerateProxy(operation)

    # Missing dataset_id
    payload = {
        "logic_ast": {"op": "add"}
    }

    with pytest.raises(CapabilityValidationError):
        proxy.execute(context, payload)

def test_signal_evaluate_proxy_success():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = SignalEvaluateProxy(operation)

    payload = {
        "dataset_id": "dataset_123",
        "signal_id": "signal_123"
    }

    result = proxy.execute(context, payload)
    
    assert result == "test_id"
    assert "capability_coordinate" in registry.updated_payload
    assert registry.updated_payload["capability_coordinate"]["id"] == "research.signal.evaluate"
    assert registry.updated_payload["original"] == "data"

def test_signal_evaluate_proxy_validation_failure():
    registry = MockArtifactRegistry()
    context = ExecutionContext(registry=registry)
    operation = MockOperation()
    proxy = SignalEvaluateProxy(operation)

    # Missing dataset_id
    payload = {
        "signal_id": "signal_123"
    }

    with pytest.raises(CapabilityValidationError):
        proxy.execute(context, payload)
