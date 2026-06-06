import pytest
from unittest.mock import Mock, call
from idx_alpha.benchmark.benchmark_pipeline import BenchmarkPipeline
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.config import BenchmarkConfig
from idx_alpha.benchmark.benchmark_orchestrator import BenchmarkOrchestrator
from idx_alpha.benchmark.models import BenchmarkResult, BenchmarkManifest, RelativePerformance

@pytest.fixture
def mock_pipeline():
    return Mock(spec=BenchmarkPipeline)

@pytest.fixture
def mock_store():
    return Mock(spec=BenchmarkStore)

@pytest.fixture
def orchestrator(mock_pipeline, mock_store):
    return BenchmarkOrchestrator(mock_pipeline, mock_store)

@pytest.fixture
def config():
    return BenchmarkConfig("SPY")

def test_run_daily(orchestrator, mock_pipeline, mock_store, config):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_result = BenchmarkResult(manifest, Mock(spec=RelativePerformance))
    mock_pipeline.run.return_value = mock_result
    
    result = orchestrator.run_daily("2026-06-01", 0.05, config)
    
    assert result == mock_result
    mock_pipeline.run.assert_called_once_with("2026-06-01", 0.05, config)
    mock_store.save_benchmark.assert_called_once_with("2026-06-01", mock_result)

def test_rebuild(orchestrator, mock_pipeline, mock_store, config):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_result = BenchmarkResult(manifest, Mock(spec=RelativePerformance))
    mock_pipeline.run.return_value = mock_result
    
    returns_map = {
        "2026-06-01": 0.01,
        "2026-06-03": 0.03,
        "2026-06-02": 0.02,
        "2026-05-31": -0.01, # before start
        "2026-06-04": 0.04   # after end
    }
    
    orchestrator.rebuild("2026-06-01", "2026-06-03", returns_map, config)
    
    mock_store.delete_partitions_on_or_after.assert_called_once_with("2026-06-01")
    
    # Assert run called in sorted order
    expected_calls = [
        call("2026-06-01", 0.01, config),
        call("2026-06-02", 0.02, config),
        call("2026-06-03", 0.03, config)
    ]
    mock_pipeline.run.assert_has_calls(expected_calls)
    assert mock_pipeline.run.call_count == 3
    
    expected_save_calls = [
        call("2026-06-01", mock_result),
        call("2026-06-02", mock_result),
        call("2026-06-03", mock_result)
    ]
    mock_store.save_benchmark.assert_has_calls(expected_save_calls)
