import pytest
import datetime
from unittest.mock import Mock, MagicMock
from idx_alpha.research.research_orchestrator import ResearchOrchestrator
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.config import ResearchConfig
from idx_alpha.research.models import ResearchResult, ResearchManifest
from idx_alpha.research.exceptions import ResearchStateError, ResearchReplayError

@pytest.fixture
def store(tmp_path):
    return ResearchStore(str(tmp_path))

@pytest.fixture
def config():
    return ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )

@pytest.fixture
def orchestrators():
    return {
        "execution_orch": Mock(),
        "execution_store": Mock(),
        "analytics_orch": Mock(),
        "analytics_store": Mock(),
        "benchmark_orch": Mock(),
        "benchmark_store": Mock(),
        "risk_orch": Mock(),
        "risk_store": Mock()
    }

def set_terminal_success(orchestrators):
    orchestrators["execution_store"].load_execution.return_value = (None, {"status": "SUCCESS"})
    
    mock_analytics_res = Mock()
    mock_analytics_res.manifest.status = "SUCCESS"
    orchestrators["analytics_store"].load_analytics.return_value = mock_analytics_res
    
    mock_benchmark_res = Mock()
    mock_benchmark_res.manifest.status = "SUCCESS"
    orchestrators["benchmark_store"].load_benchmark.return_value = mock_benchmark_res
    
    mock_risk_res = Mock()
    mock_risk_res.manifest.status = "SUCCESS"
    orchestrators["risk_store"].load_risk.return_value = mock_risk_res

def test_convert_abandoned(store, config):
    orch = ResearchOrchestrator(store)
    
    manifest = ResearchManifest("id1", config.generate_hash(), "RUNNING", "2026-06-01", "2026-06-30", "ts")
    store.save_experiment(ResearchResult(manifest))
    
    orch.convert_abandoned()
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "AbandonedExperiment"

def test_run_experiment_success(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    set_terminal_success(orchestrators)
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "SUCCESS"
    assert loaded.manifest.completion_timestamp is not None

def test_run_experiment_already_running(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    manifest = ResearchManifest("id1", config.generate_hash(), "RUNNING", "2026-06-01", "2026-06-30", "ts")
    store.save_experiment(ResearchResult(manifest))
    
    with pytest.raises(ResearchStateError, match="Experiment already running"):
        orch.run_experiment(
            "id1", config, "2026-06-01", "2026-06-30",
            orchestrators["execution_orch"], orchestrators["execution_store"], {},
            orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
            orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
            orchestrators["risk_orch"], orchestrators["risk_store"], {}
        )

def test_run_experiment_hash_drift(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    manifest = ResearchManifest("id1", "wrong_hash", "FAILED", "2026-06-01", "2026-06-30", "ts", "ts2", "Err", "Msg")
    store.save_experiment(ResearchResult(manifest))
    
    with pytest.raises(ResearchReplayError, match="Configuration drift detected"):
        orch.run_experiment(
            "id1", config, "2026-06-01", "2026-06-30",
            orchestrators["execution_orch"], orchestrators["execution_store"], {},
            orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
            orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
            orchestrators["risk_orch"], orchestrators["risk_store"], {}
        )

def test_run_experiment_domain_exception(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    
    class FakeDomainError(Exception): pass
    orchestrators["analytics_orch"].rebuild.side_effect = FakeDomainError("Analytics failed")
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "FakeDomainError"
    assert loaded.manifest.error_message == "Analytics failed"

def test_run_experiment_execution_returns_false(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    
    orchestrators["execution_orch"].rebuild.return_value = False
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "RuntimeError"

def test_run_experiment_incomplete_rebuild(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    set_terminal_success(orchestrators)
    
    # Simulate risk domain silently starving
    orchestrators["risk_store"].load_risk.return_value = None
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "IncompleteRebuild"
    assert "Risk silently aborted" in loaded.manifest.error_message

def test_run_experiment_incomplete_rebuild_execution(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    set_terminal_success(orchestrators)
    orchestrators["execution_store"].load_execution.return_value = (None, {"status": "FAILED"})
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "IncompleteRebuild"
    assert "Execution silently aborted" in loaded.manifest.error_message

def test_run_experiment_incomplete_rebuild_analytics(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    set_terminal_success(orchestrators)
    mock_res = Mock()
    mock_res.manifest.status = "FAILED"
    orchestrators["analytics_store"].load_analytics.return_value = mock_res
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "IncompleteRebuild"
    assert "Analytics silently aborted" in loaded.manifest.error_message

def test_run_experiment_incomplete_rebuild_benchmark(store, config, orchestrators):
    orch = ResearchOrchestrator(store)
    set_terminal_success(orchestrators)
    mock_res = Mock()
    mock_res.manifest.status = "FAILED"
    orchestrators["benchmark_store"].load_benchmark.return_value = mock_res
    
    orch.run_experiment(
        "id1", config, "2026-06-01", "2026-06-30",
        orchestrators["execution_orch"], orchestrators["execution_store"], {},
        orchestrators["analytics_orch"], orchestrators["analytics_store"], {},
        orchestrators["benchmark_orch"], orchestrators["benchmark_store"], {},
        orchestrators["risk_orch"], orchestrators["risk_store"], {}
    )
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "IncompleteRebuild"
    assert "Benchmark silently aborted" in loaded.manifest.error_message
