import pytest
import pandas as pd
from idx_alpha.analytics.models import (
    AnalyticsMetrics,
    DailyPerformance,
    AnalyticsManifest,
    AnalyticsResult
)

def test_analytics_metrics_valid():
    ret = pd.Series([0.01])
    pnl = pd.Series([10.0])
    w = pd.Series([0.05])
    metrics = AnalyticsMetrics(ret, pnl, w)
    assert metrics.asset_returns.iloc[0] == 0.01

def test_daily_performance_valid():
    perf = DailyPerformance(
        date="2026-06-01",
        gross_return=0.01,
        net_return=0.008,
        turnover=0.05,
        transaction_cost=0.001,
        slippage_cost=0.001,
        cumulative_return=1.008,
        high_water_mark=1.008,
        drawdown=0.0
    )
    assert perf.date == "2026-06-01"

def test_daily_performance_invalid():
    # Negative drawdown
    with pytest.raises(ValueError, match="drawdown must be <= 0"):
        DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.1)
        
    # Invalid cumulative return
    with pytest.raises(ValueError, match="cumulative_return must be >= 0"):
        DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, -1.0, 1.0, 0.0)
        
    # Invalid high water mark
    with pytest.raises(ValueError, match="high_water_mark must be >= 0"):
        DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, -1.0, 0.0)

def test_daily_performance_bankruptcy():
    perf = DailyPerformance(
        date="2026-06-01",
        gross_return=-1.0,
        net_return=-1.0,
        turnover=0.0,
        transaction_cost=0.0,
        slippage_cost=0.0,
        cumulative_return=0.0,
        high_water_mark=0.0,
        drawdown=0.0
    )
    assert perf.cumulative_return == 0.0
    assert perf.high_water_mark == 0.0

def test_analytics_manifest_valid_success():
    m = AnalyticsManifest(
        status="SUCCESS",
        analytics_version="v1.0.0",
        analytics_config_hash="abc",
        upstream_execution_timestamp="2026-06-01T00:00",
        execution_timestamp="2026-06-01T01:00"
    )
    assert m.status == "SUCCESS"

def test_analytics_manifest_valid_failed():
    m = AnalyticsManifest(
        status="FAILED",
        analytics_version="v1.0.0",
        analytics_config_hash="abc",
        upstream_execution_timestamp="2026-06-01T00:00",
        execution_timestamp="2026-06-01T01:00",
        error_type="AnalyticsReplayError",
        error_message="Hash mismatch"
    )
    assert m.status == "FAILED"

def test_analytics_manifest_invalid():
    # SUCCESS with error fields
    with pytest.raises(ValueError, match="SUCCESS status cannot contain error fields"):
        AnalyticsManifest("SUCCESS", "v1", "abc", "ts", "ts", "Error", "Msg")
        
    # FAILED without error fields
    with pytest.raises(ValueError, match="FAILED status must contain error_type and error_message"):
        AnalyticsManifest("FAILED", "v1", "abc", "ts", "ts")

def test_analytics_result_valid_success():
    ret = pd.Series([0.01])
    metrics = AnalyticsMetrics(ret, ret, ret)
    perf = DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)
    manifest = AnalyticsManifest("SUCCESS", "v1", "abc", "ts", "ts")
    
    result = AnalyticsResult(manifest, perf, metrics)
    assert result.performance.cumulative_return == 1.0

def test_analytics_result_valid_failed():
    manifest = AnalyticsManifest("FAILED", "v1", "abc", "ts", "ts", "Error", "Msg")
    result = AnalyticsResult(manifest)
    assert result.manifest.status == "FAILED"
    assert result.performance is None

def test_analytics_result_invalid():
    ret = pd.Series([0.01])
    metrics = AnalyticsMetrics(ret, ret, ret)
    perf = DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)
    manifest_success = AnalyticsManifest("SUCCESS", "v1", "abc", "ts", "ts")
    manifest_failed = AnalyticsManifest("FAILED", "v1", "abc", "ts", "ts", "Err", "Msg")
    
    with pytest.raises(ValueError, match="SUCCESS status requires populated performance and metrics"):
        AnalyticsResult(manifest_success)
        
    with pytest.raises(ValueError, match="FAILED status must have None performance and metrics"):
        AnalyticsResult(manifest_failed, perf, metrics)
