import pytest
import math
from idx_alpha.benchmark.models import RelativePerformance, BenchmarkManifest, BenchmarkResult

def test_relative_performance_valid():
    perf = RelativePerformance("2026-06-01", 0.05, 0.01, 1.10, 0.05, 0.05)
    assert perf.date == "2026-06-01"

def test_relative_performance_bankruptcy_accepted():
    perf = RelativePerformance("2026-06-01", -1.0, 1.0, 0.0, 0.0, -1.0)
    assert perf.cumulative_benchmark_return == 0.0

def test_relative_performance_rejects_nan():
    with pytest.raises(ValueError, match="All numeric values must be finite"):
        RelativePerformance("2026-06-01", math.nan, 0.0, 1.0, 1.0, 0.0)

def test_relative_performance_rejects_infinity():
    with pytest.raises(ValueError, match="All numeric values must be finite"):
        RelativePerformance("2026-06-01", 0.0, 0.0, math.inf, 1.0, 0.0)

def test_relative_performance_rejects_negative_cum_benchmark():
    with pytest.raises(ValueError, match="cumulative_benchmark_return cannot be negative"):
        RelativePerformance("2026-06-01", 0.0, 0.0, -0.1, 1.0, 0.0)

def test_relative_performance_rejects_negative_relative_wealth():
    with pytest.raises(ValueError, match="relative_wealth_ratio cannot be negative"):
        RelativePerformance("2026-06-01", 0.0, 0.0, 1.0, -0.5, 0.0)

def test_benchmark_manifest_success_valid():
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    assert manifest.status == "SUCCESS"

def test_benchmark_manifest_success_invalid():
    with pytest.raises(ValueError, match="SUCCESS status must not have error fields"):
        BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts", error_type="Err")

def test_benchmark_manifest_failed_valid():
    manifest = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "ErrType", "ErrMsg")
    assert manifest.status == "FAILED"

def test_benchmark_manifest_failed_invalid():
    with pytest.raises(ValueError, match="FAILED status must have error fields"):
        BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts")

def test_benchmark_manifest_invalid_status():
    with pytest.raises(ValueError, match="status must be SUCCESS or FAILED"):
        BenchmarkManifest("PENDING", "v1", "hash", "up_ts", "ts")

def test_benchmark_result_success_valid():
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.05, 0.01, 1.10, 0.05, 0.05)
    result = BenchmarkResult(manifest, perf)
    assert result.manifest.status == "SUCCESS"

def test_benchmark_result_success_invalid():
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    with pytest.raises(ValueError, match="SUCCESS status requires performance"):
        BenchmarkResult(manifest, None)

def test_benchmark_result_failed_valid():
    manifest = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    result = BenchmarkResult(manifest, None)
    assert result.manifest.status == "FAILED"

def test_benchmark_result_failed_invalid():
    manifest = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    perf = RelativePerformance("2026-06-01", 0.05, 0.01, 1.10, 0.05, 0.05)
    with pytest.raises(ValueError, match="FAILED status requires performance=None"):
        BenchmarkResult(manifest, perf)
