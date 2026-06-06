import pytest
from unittest.mock import Mock, call
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.relative_calculator import RelativeCalculator
from idx_alpha.benchmark.config import BenchmarkConfig
from idx_alpha.benchmark.benchmark_pipeline import BenchmarkPipeline
from idx_alpha.benchmark.exceptions import BenchmarkReplayError
from idx_alpha.benchmark.models import BenchmarkResult, BenchmarkManifest, RelativePerformance
from idx_alpha.analytics.models import AnalyticsResult, AnalyticsManifest, DailyPerformance

@pytest.fixture
def mock_analytics_store():
    return Mock(spec=AnalyticsStore)

@pytest.fixture
def mock_benchmark_store():
    return Mock(spec=BenchmarkStore)

@pytest.fixture
def mock_calculator():
    return Mock(spec=RelativeCalculator)

@pytest.fixture
def pipeline(mock_analytics_store, mock_benchmark_store, mock_calculator):
    return BenchmarkPipeline(mock_analytics_store, mock_benchmark_store, mock_calculator)

@pytest.fixture
def config():
    return BenchmarkConfig("SPY")

def test_failed_analytics_topology(pipeline, mock_analytics_store, config):
    manifest = AnalyticsManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    mock_analytics_store.load_analytics.return_value = AnalyticsResult(manifest, None, None)
    
    result = pipeline.run("2026-06-01", 0.0, config)
    
    assert result.manifest.status == "FAILED"
    assert result.manifest.error_type == "Err"
    assert result.manifest.error_message == "Msg"
    assert result.performance is None

def test_benchmark_gap_detected(pipeline, mock_analytics_store, mock_benchmark_store, config):
    manifest = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_analytics_store.load_analytics.return_value = AnalyticsResult(manifest, Mock(spec=DailyPerformance), Mock())
    
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-30"  # GAP!
    
    with pytest.raises(BenchmarkReplayError, match="Benchmark gap detected"):
        pipeline.run("2026-06-01", 0.0, config)

def test_timestamp_linkage_validation_failed(pipeline, mock_analytics_store, mock_benchmark_store, config):
    manifest_t = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_analytics_store.load_analytics.side_effect = [
        AnalyticsResult(manifest_t, Mock(spec=DailyPerformance), Mock()),  # T
        AnalyticsResult(AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "NEW_TS"), Mock(spec=DailyPerformance), Mock())  # T-1
    ]
    
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    
    bench_manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "OLD_TS", "ts")
    mock_benchmark_store.load_benchmark.return_value = BenchmarkResult(bench_manifest, Mock(spec=RelativePerformance))
    
    with pytest.raises(BenchmarkReplayError, match="Timestamp linkage validation failed"):
        pipeline.run("2026-06-01", 0.0, config)

def test_config_hash_continuity_failed(pipeline, mock_analytics_store, mock_benchmark_store, config):
    manifest_t = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    mock_analytics_store.load_analytics.side_effect = [
        AnalyticsResult(manifest_t, Mock(spec=DailyPerformance), Mock()),
        AnalyticsResult(AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "OLD_TS"), Mock(spec=DailyPerformance), Mock())
    ]
    
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    
    bench_manifest = BenchmarkManifest("SUCCESS", "v1", "OLD_HASH", "OLD_TS", "ts")
    mock_benchmark_store.load_benchmark.return_value = BenchmarkResult(bench_manifest, Mock(spec=RelativePerformance))
    
    with pytest.raises(BenchmarkReplayError, match="Config hash continuity failed"):
        pipeline.run("2026-06-01", 0.0, config)

def test_day_0_bootstrap(pipeline, mock_analytics_store, mock_benchmark_store, mock_calculator, config):
    manifest_t = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    analytics_perf = Mock(spec=DailyPerformance)
    mock_analytics_store.load_analytics.return_value = AnalyticsResult(manifest_t, analytics_perf, Mock())
    
    mock_analytics_store.get_predecessor_date.return_value = None
    mock_benchmark_store.get_predecessor_date.return_value = None
    
    calc_perf = RelativePerformance("2026-06-01", 0.0, 0.0, 1.0, 1.0, 0.0)
    mock_calculator.calculate.return_value = calc_perf
    
    result = pipeline.run("2026-06-01", 0.02, config)
    
    assert result.manifest.status == "SUCCESS"
    assert result.performance == calc_perf
    mock_calculator.calculate.assert_called_once_with(
        benchmark_return_t=0.02,
        analytics_performance=analytics_perf,
        prev_performance=None
    )

def test_day_n_normal(pipeline, mock_analytics_store, mock_benchmark_store, mock_calculator, config):
    manifest_t = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    analytics_perf = Mock(spec=DailyPerformance)
    
    analytics_manifest_prev = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "OLD_TS")
    analytics_perf_prev = Mock(spec=DailyPerformance)
    
    bench_manifest = BenchmarkManifest("SUCCESS", "v1", config.generate_config_hash(), "OLD_TS", "ts")
    bench_perf_prev = Mock(spec=RelativePerformance)
    
    mock_analytics_store.load_analytics.side_effect = [
        AnalyticsResult(manifest_t, analytics_perf, Mock()),          # load_analytics(T) is called first!
        AnalyticsResult(analytics_manifest_prev, analytics_perf_prev, Mock()) # load_analytics(T-1)
    ]
    
    mock_benchmark_store.load_benchmark.return_value = BenchmarkResult(bench_manifest, bench_perf_prev)
    
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    mock_benchmark_store.get_predecessor_date.return_value = "2026-05-31"
    
    calc_perf = RelativePerformance("2026-06-01", 0.0, 0.0, 1.0, 1.0, 0.0)
    mock_calculator.calculate.return_value = calc_perf
    
    result = pipeline.run("2026-06-01", 0.05, config)
    
    assert result.manifest.status == "SUCCESS"
    assert result.performance == calc_perf
    mock_calculator.calculate.assert_called_once_with(
        benchmark_return_t=0.05,
        analytics_performance=analytics_perf,
        prev_performance=bench_perf_prev
    )
