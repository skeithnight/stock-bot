import os
import pytest
from typing import Dict, Any

from idx_alpha.capabilities.registry import registry as capability_registry
from idx_alpha.providers.registry import provider_registry
from idx_alpha.operations.registry import operation_registry
from idx_alpha.engine.executor import CapabilityEngine
from idx_alpha.engine.models import ExecutionStatus
from idx_alpha.providers.models import ProviderStatus

from idx_alpha.providers.clients.internal_research_provider import InternalResearchProvider
from idx_alpha.operations.implementations.internal_backtest_operation import InternalBacktestOperation

@pytest.fixture(autouse=True)
def setup_registries(tmp_path):
    os.environ["IDX_RESEARCH_DIR"] = str(tmp_path)
    
    # 1. Discover capabilities
    base_path = os.path.join(os.path.dirname(__file__), "../../idx_alpha/capabilities/definitions")
    capability_registry._is_discovered = False
    capability_registry._cache.clear()
    capability_registry.discover_all(base_path)
    
    # 2. Register Provider
    if "internal_research" not in provider_registry._providers:
        provider_registry.register("internal_research", InternalResearchProvider)
        
    # 3. Register Operation
    if "research.backtest" not in operation_registry._operations or "internal_research" not in operation_registry._operations["research.backtest"]:
        operation_registry.register(InternalBacktestOperation)
        
    yield
    
    # Cleanup (optional but good practice)
    # We will leave them registered for other tests or just clear them if isolated
    if "internal_research" in provider_registry._providers:
        provider_registry.unregister("internal_research")
    if "research.backtest" in operation_registry._operations:
        del operation_registry._operations["research.backtest"]

def test_internal_research_provider():
    provider = InternalResearchProvider()
    assert provider.provider_id() == "internal_research"
    health = provider.health()
    assert health.status == ProviderStatus.HEALTHY

def test_internal_backtest_operation_cost():
    provider = InternalResearchProvider()
    operation = InternalBacktestOperation(provider)
    assert operation.estimate_cost({}) == 0.0

def test_internal_backtest_operation_unknown_status(monkeypatch):
    provider = InternalResearchProvider()
    operation = InternalBacktestOperation(provider)
    
    # Mock to simulate no result found
    import idx_alpha.research.research_store
    def mock_load(*args, **kwargs):
        return None
    monkeypatch.setattr(idx_alpha.research.research_store.ResearchStore, "load_experiment", mock_load)
    
    inputs = {
        "universe": ["AAPL"],
        "start_date": "2026-01-01",
        "end_date": "2026-01-31"
    }
    result = operation.execute(inputs)
    assert result["status"] == "UNKNOWN"

def test_internal_backtest_operation_error_type(monkeypatch):
    provider = InternalResearchProvider()
    operation = InternalBacktestOperation(provider)
    
    import idx_alpha.research.research_store
    def mock_load(*args, **kwargs):
        from idx_alpha.research.models import ResearchResult, ResearchManifest
        manifest = ResearchManifest(
            experiment_id="exp_id",
            experiment_hash="d7560a16ba481358d7c07b38d3ad48e35905d62b66ba33f20d5c4146a2ee1a3b", # dummy hash
            status="FAILED",
            start_date="2026-01-01",
            end_date="2026-01-31",
            execution_timestamp="ts",
            error_type="SomeError",
            error_message="Some message"
        )
        return ResearchResult(manifest)
    monkeypatch.setattr(idx_alpha.research.research_store.ResearchStore, "load_experiment", mock_load)
    
    # Also mock config.generate_hash to match
    monkeypatch.setattr("idx_alpha.research.config.ResearchConfig.generate_hash", lambda self: "d7560a16ba481358d7c07b38d3ad48e35905d62b66ba33f20d5c4146a2ee1a3b")
    
    inputs = {
        "universe": ["AAPL"],
        "start_date": "2026-01-01",
        "end_date": "2026-01-31"
    }
    result = operation.execute(inputs)
    assert result["status"] == "FAILED"
    assert result["error_type"] == "SomeError"
    assert result["error_message"] == "Some message"

def test_internal_backtest_operation_metadata():
    assert InternalBacktestOperation.capability_id() == "research.backtest"
    assert InternalBacktestOperation.provider_id() == "internal_research"

def test_engine_execution_success():
    engine = CapabilityEngine()
    
    inputs = {
        "universe": ["AAPL", "MSFT"],
        "start_date": "2026-01-01",
        "end_date": "2026-01-31"
    }
    
    result = engine.execute(
        capability_id="research.backtest",
        inputs=inputs
    )
    
    assert result.status == ExecutionStatus.SUCCESS
    assert result.data is not None
    assert "experiment_id" in result.data
    assert result.data["status"] == "SUCCESS"

def test_engine_execution_validation_failure():
    engine = CapabilityEngine()
    
    # Missing universe
    inputs = {
        "start_date": "2026-01-01",
        "end_date": "2026-01-31"
    }
    
    result = engine.execute(
        capability_id="research.backtest",
        inputs=inputs
    )
    
    assert result.status == ExecutionStatus.FAILED
    assert result.error.code == "VALIDATION_FAILED"
