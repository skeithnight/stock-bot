import pytest
from unittest.mock import Mock
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.risk_calculator import RiskCalculator
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.risk_pipeline import RiskPipeline
from idx_alpha.risk.exceptions import RiskReplayError
from idx_alpha.risk.models import RiskResult, RiskManifest, RollingRiskMetrics
from idx_alpha.benchmark.models import BenchmarkResult, BenchmarkManifest, RelativePerformance

@pytest.fixture
def mock_benchmark_store():
    return Mock(spec=BenchmarkStore)

@pytest.fixture
def mock_risk_store():
    return Mock(spec=RiskStore)

@pytest.fixture
def mock_calculator():
    return Mock(spec=RiskCalculator)

@pytest.fixture
def pipeline(mock_benchmark_store, mock_risk_store, mock_calculator):
    return RiskPipeline(mock_benchmark_store, mock_risk_store, mock_calculator)

@pytest.fixture
def config():
    return RiskConfig(0.0)

def test_missing_benchmark(pipeline, mock_benchmark_store, config):
    mock_benchmark_store.load_benchmark.return_value = None
    with pytest.raises(ValueError, match="Benchmark artifact not found"):
        pipeline.run("2026-06-01", [], [], config)

def test_failed_benchmark_topology(pipeline, mock_benchmark_store, config):
    manifest = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    mock_benchmark_store.load_benchmark.return_value = BenchmarkResult(manifest, None)
    
    result = pipeline.run("2026-06-01", [], [], config)
    
    assert result.manifest.status == "FAILED"
    assert result.manifest.error_type == "Err"
    assert result.manifest.error_message == "Msg"
    assert result.metrics is None

def test_risk_gap_detected(pipeline, mock_benchmark_store, mock_risk_store, config):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_benchmark_store.load_benchmark.return_value = BenchmarkResult(manifest, Mock(spec=RelativePerformance))
    
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    mock_risk_store.get_predecessor_date.return_value = "2026-05-30"  # GAP!
    
    with pytest.raises(RiskReplayError, match="Risk gap detected"):
        pipeline.run("2026-06-01", [0.01], [0.01], config)

def test_timestamp_linkage_validation_failed(pipeline, mock_benchmark_store, mock_risk_store, config):
    manifest_t = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_benchmark_store.load_benchmark.side_effect = [
        BenchmarkResult(manifest_t, Mock(spec=RelativePerformance)),  # T
        BenchmarkResult(BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "NEW_TS"), Mock(spec=RelativePerformance))  # T-1
    ]
    
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    mock_risk_store.get_predecessor_date.return_value = "2026-05-31"
    
    risk_manifest = RiskManifest("SUCCESS", "v1", config.generate_config_hash(), "OLD_TS", "ts")
    mock_risk_store.load_risk.return_value = RiskResult(risk_manifest, Mock(spec=RollingRiskMetrics))
    
    with pytest.raises(RiskReplayError, match="Timestamp linkage validation failed"):
        pipeline.run("2026-06-01", [0.01], [0.01], config)

def test_config_hash_continuity_failed(pipeline, mock_benchmark_store, mock_risk_store, config):
    manifest_t = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_benchmark_store.load_benchmark.side_effect = [
        BenchmarkResult(manifest_t, Mock(spec=RelativePerformance)),
        BenchmarkResult(BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "OLD_TS"), Mock(spec=RelativePerformance))
    ]
    
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    mock_risk_store.get_predecessor_date.return_value = "2026-05-31"
    
    risk_manifest = RiskManifest("SUCCESS", "v1", "OLD_HASH", "OLD_TS", "ts")
    mock_risk_store.load_risk.return_value = RiskResult(risk_manifest, Mock(spec=RollingRiskMetrics))
    
    with pytest.raises(RiskReplayError, match="Config hash continuity failed"):
        pipeline.run("2026-06-01", [0.01], [0.01], config)

def test_day_n_normal(pipeline, mock_benchmark_store, mock_risk_store, mock_calculator, config):
    manifest_t = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    b_perf = Mock(spec=RelativePerformance)
    
    manifest_prev = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "OLD_TS")
    b_perf_prev = Mock(spec=RelativePerformance)
    
    risk_manifest = RiskManifest("SUCCESS", "v1", config.generate_config_hash(), "OLD_TS", "ts")
    risk_perf_prev = Mock(spec=RollingRiskMetrics)
    
    mock_benchmark_store.load_benchmark.side_effect = [
        BenchmarkResult(manifest_t, b_perf),          # T
        BenchmarkResult(manifest_prev, b_perf_prev)   # T-1
    ]
    
    mock_risk_store.load_risk.return_value = RiskResult(risk_manifest, risk_perf_prev)
    
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    mock_risk_store.get_predecessor_date.return_value = "2026-05-31"
    
    calc_perf = Mock(spec=RollingRiskMetrics)
    mock_calculator.calculate.return_value = calc_perf
    
    result = pipeline.run("2026-06-01", [0.01], [0.01], config)
    
    assert result.manifest.status == "SUCCESS"
    assert result.metrics == calc_perf
    mock_calculator.calculate.assert_called_once_with("2026-06-01", [0.01], [0.01], config)
