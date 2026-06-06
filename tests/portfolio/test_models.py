import pytest
import pandas as pd
from dataclasses import FrozenInstanceError
from idx_alpha.portfolio.models import (
    RiskEngineConfig,
    OptimizerConfig,
    ConstraintConfig,
    PortfolioWeights,
    ExposureReport,
    OptimizationResult,
)

def test_risk_engine_config_immutability():
    config = RiskEngineConfig(method="ewma", span=60, warmup_days=60, min_coverage_ratio=0.9)
    assert config.method == "ewma"
    assert config.span == 60
    assert config.warmup_days == 60
    assert config.min_coverage_ratio == 0.9

    with pytest.raises(FrozenInstanceError):
        config.method = "new_method"

def test_optimizer_config_immutability():
    config = OptimizerConfig(method="volatility_scaling", convergence_tolerance=1e-5, max_iterations=50)
    assert config.method == "volatility_scaling"
    assert config.max_iterations == 50

    with pytest.raises(FrozenInstanceError):
        config.method = "new"

def test_constraint_config_immutability():
    config = ConstraintConfig(max_position=0.05, max_turnover=0.1, gross_leverage=1.0)
    assert config.max_position == 0.05
    assert config.max_turnover == 0.1
    assert config.gross_leverage == 1.0

    with pytest.raises(FrozenInstanceError):
        config.gross_leverage = 2.0

def test_portfolio_weights_immutability():
    df = pd.DataFrame({"symbol": ["AAPL"], "weight": [0.05]})
    weights = PortfolioWeights(date="2026-01-01", weights=df)
    assert weights.date == "2026-01-01"
    pd.testing.assert_frame_equal(weights.weights, df)

    with pytest.raises(FrozenInstanceError):
        weights.date = "2026-01-02"

def test_exposure_report_immutability():
    report = ExposureReport(
        date="2026-01-01",
        gross_exposure=1.0,
        net_exposure=0.0,
        long_exposure=0.5,
        short_exposure=-0.5
    )
    assert report.gross_exposure == 1.0
    assert report.net_exposure == 0.0

    with pytest.raises(FrozenInstanceError):
        report.net_exposure = 0.1

def test_optimization_result_immutability():
    df = pd.DataFrame({"symbol": ["AAPL"], "weight": [0.05]})
    weights = PortfolioWeights(date="2026-01-01", weights=df)
    report = ExposureReport(
        date="2026-01-01",
        gross_exposure=1.0,
        net_exposure=0.0,
        long_exposure=0.5,
        short_exposure=-0.5
    )
    res = OptimizationResult(
        success=True,
        weights=weights,
        exposures=report,
        metrics={"iterations": 10}
    )
    
    assert res.success is True
    assert res.metrics["iterations"] == 10
    
    with pytest.raises(FrozenInstanceError):
        res.success = False

def test_equality_behavior():
    config1 = RiskEngineConfig(method="ewma", span=60, warmup_days=60, min_coverage_ratio=0.9)
    config2 = RiskEngineConfig(method="ewma", span=60, warmup_days=60, min_coverage_ratio=0.9)
    config3 = RiskEngineConfig(method="ewma", span=60, warmup_days=120, min_coverage_ratio=0.9)
    
    assert config1 == config2
    assert config1 != config3
    # Verify it can be hashed (even though dataframes can't be hashed directly, simple configs can)
    assert hash(config1) == hash(config2)
    assert hash(config1) != hash(config3)
