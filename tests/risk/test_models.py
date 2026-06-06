import pytest
import math
from idx_alpha.risk.models import RollingRiskMetrics, RiskManifest, RiskResult

def test_rolling_risk_metrics_valid():
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=0.1, volatility_90d=0.12, volatility_252d=0.15,
        tracking_error_30d=0.04, tracking_error_90d=0.05, tracking_error_252d=0.06,
        sharpe_ratio_30d=1.0, sharpe_ratio_90d=1.1, sharpe_ratio_252d=1.2,
        information_ratio_30d=0.5, information_ratio_90d=0.6, information_ratio_252d=0.7
    )
    assert metrics.date == "2026-06-01"

def test_rolling_risk_metrics_with_none():
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=None, volatility_90d=None, volatility_252d=None,
        tracking_error_30d=None, tracking_error_90d=None, tracking_error_252d=None,
        sharpe_ratio_30d=None, sharpe_ratio_90d=None, sharpe_ratio_252d=None,
        information_ratio_30d=None, information_ratio_90d=None, information_ratio_252d=None
    )
    assert metrics.date == "2026-06-01"
    assert metrics.volatility_30d is None

def test_rolling_risk_metrics_invalid():
    with pytest.raises(ValueError, match="finite"):
        RollingRiskMetrics(
            date="2026-06-01",
            volatility_30d=math.nan, volatility_90d=0.12, volatility_252d=0.15,
            tracking_error_30d=0.04, tracking_error_90d=0.05, tracking_error_252d=0.06,
            sharpe_ratio_30d=1.0, sharpe_ratio_90d=1.1, sharpe_ratio_252d=1.2,
            information_ratio_30d=0.5, information_ratio_90d=0.6, information_ratio_252d=0.7
        )

def test_risk_manifest_success():
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    assert manifest.status == "SUCCESS"

def test_risk_manifest_failed_valid():
    manifest = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    assert manifest.status == "FAILED"

def test_risk_manifest_failed_invalid():
    with pytest.raises(ValueError, match="FAILED status requires error_type"):
        RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", None, "Msg")

def test_risk_manifest_invalid_status():
    with pytest.raises(ValueError, match="Invalid status"):
        RiskManifest("PENDING", "v1", "hash", "up_ts", "ts")

def test_risk_result_success_valid():
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=0.1, volatility_90d=0.12, volatility_252d=0.15,
        tracking_error_30d=0.04, tracking_error_90d=0.05, tracking_error_252d=0.06,
        sharpe_ratio_30d=1.0, sharpe_ratio_90d=1.1, sharpe_ratio_252d=1.2,
        information_ratio_30d=0.5, information_ratio_90d=0.6, information_ratio_252d=0.7
    )
    result = RiskResult(manifest, metrics)
    assert result.manifest.status == "SUCCESS"
    assert result.metrics is not None

def test_risk_result_success_invalid():
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    with pytest.raises(ValueError, match="SUCCESS status requires metrics"):
        RiskResult(manifest, None)

def test_risk_result_failed_valid():
    manifest = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    result = RiskResult(manifest, None)
    assert result.manifest.status == "FAILED"
    assert result.metrics is None

def test_risk_result_failed_invalid():
    manifest = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=0.1, volatility_90d=0.12, volatility_252d=0.15,
        tracking_error_30d=0.04, tracking_error_90d=0.05, tracking_error_252d=0.06,
        sharpe_ratio_30d=1.0, sharpe_ratio_90d=1.1, sharpe_ratio_252d=1.2,
        information_ratio_30d=0.5, information_ratio_90d=0.6, information_ratio_252d=0.7
    )
    with pytest.raises(ValueError, match="FAILED status must not contain metrics"):
        RiskResult(manifest, metrics)
