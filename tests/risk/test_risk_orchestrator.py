import pytest
from unittest.mock import Mock, call, patch
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.risk_pipeline import RiskPipeline
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.risk_orchestrator import RiskOrchestrator
from idx_alpha.risk.models import RiskResult, RiskManifest
from idx_alpha.benchmark.models import BenchmarkResult, BenchmarkManifest, RelativePerformance

@pytest.fixture
def mock_pipeline():
    return Mock(spec=RiskPipeline)

@pytest.fixture
def mock_store():
    return Mock(spec=RiskStore)

@pytest.fixture
def mock_benchmark_store():
    return Mock(spec=BenchmarkStore)

@pytest.fixture
def orchestrator(mock_pipeline, mock_store, mock_benchmark_store):
    return RiskOrchestrator(mock_pipeline, mock_store, mock_benchmark_store)

@pytest.fixture
def config():
    return RiskConfig(0.0)

def test_run_daily(orchestrator, mock_pipeline, mock_store, mock_benchmark_store, config):
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_result = RiskResult(manifest, Mock())
    mock_pipeline.run.return_value = mock_result
    
    mock_benchmark_store.get_predecessor_date.side_effect = lambda x: None if x == "2026-05-30" else "2026-05-30"
    
    b_manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    b_perf1 = RelativePerformance("2026-05-30", 0.01, 0.02, 1.0, 1.0, 0.0)
    b_perf2 = RelativePerformance("2026-06-01", 0.03, 0.04, 1.0, 1.0, 0.0)
    
    def mock_load_b(d):
        if d == "2026-05-30":
            return BenchmarkResult(b_manifest, b_perf1)
        return BenchmarkResult(b_manifest, b_perf2)
        
    mock_benchmark_store.load_benchmark.side_effect = mock_load_b
    
    result = orchestrator.run_daily("2026-06-01", config)
    
    assert result == mock_result
    mock_pipeline.run.assert_called_once_with("2026-06-01", [0.01, 0.03], [0.02, 0.04], config)
    mock_store.save_risk.assert_called_once_with("2026-06-01", mock_result)

@patch("os.path.exists")
@patch("os.listdir")
def test_rebuild(mock_listdir, mock_exists, orchestrator, mock_pipeline, mock_store, mock_benchmark_store, config):
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_result = RiskResult(manifest, Mock())
    mock_pipeline.run.return_value = mock_result
    
    mock_exists.return_value = True
    mock_listdir.return_value = ["date=2026-06-01", "date=2026-06-02", "date=2026-06-03"]
    
    mock_benchmark_store.base_path = "/tmp"
    
    mock_benchmark_store.get_predecessor_date.side_effect = lambda x: None if x == "2026-05-30" else "2026-05-30"
    
    b_manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    b_perf0 = RelativePerformance("2026-05-30", 0.0, 0.0, 1.0, 1.0, 0.0)
    b_perf1 = RelativePerformance("2026-06-01", 0.01, 0.02, 1.0, 1.0, 0.0)
    b_perf2 = RelativePerformance("2026-06-02", 0.03, 0.04, 1.0, 1.0, 0.0)
    b_perf3 = RelativePerformance("2026-06-03", 0.05, 0.06, 1.0, 1.0, 0.0)
    
    def mock_load_b(d):
        if d == "2026-05-30":
            return BenchmarkResult(b_manifest, b_perf0)
        elif d == "2026-06-01":
            return BenchmarkResult(b_manifest, b_perf1)
        elif d == "2026-06-02":
            return BenchmarkResult(b_manifest, b_perf2)
        elif d == "2026-06-03":
            return BenchmarkResult(b_manifest, b_perf3)
        return None
        
    mock_benchmark_store.load_benchmark.side_effect = mock_load_b
    
    orchestrator.rebuild("2026-06-01", "2026-06-03", config)
    
    mock_store.delete_partitions_on_or_after.assert_called_once_with("2026-06-01")
    
    assert mock_pipeline.run.call_count == 3
    expected_calls = [
        call("2026-06-01", [0.0, 0.01], [0.0, 0.02], config),
        call("2026-06-02", [0.0, 0.01, 0.03], [0.0, 0.02, 0.04], config),
        call("2026-06-03", [0.0, 0.01, 0.03, 0.05], [0.0, 0.02, 0.04, 0.06], config)
    ]
    mock_pipeline.run.assert_has_calls(expected_calls)
    
    expected_save_calls = [
        call("2026-06-01", mock_result),
        call("2026-06-02", mock_result),
        call("2026-06-03", mock_result)
    ]
    mock_store.save_risk.assert_has_calls(expected_save_calls)
