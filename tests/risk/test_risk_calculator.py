import pytest
import math
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.risk_calculator import RiskCalculator

@pytest.fixture
def config():
    return RiskConfig(risk_free_rate=0.05)

@pytest.fixture
def calculator():
    return RiskCalculator()

def test_calculate_volatility_insufficient_data(calculator):
    assert calculator.calculate_volatility([0.01] * 29, 30) is None

def test_calculate_volatility_zero_variance(calculator):
    vol = calculator.calculate_volatility([0.01] * 30, 30)
    assert vol == 0.0

def test_calculate_volatility_normal(calculator):
    # known standard deviation
    returns = [0.01, -0.02, 0.03, -0.01] * 8 # 32 items
    vol = calculator.calculate_volatility(returns, 30)
    assert vol is not None
    assert vol > 0.0

def test_calculate_sharpe_ratio_insufficient_data(calculator, config):
    assert calculator.calculate_sharpe_ratio([0.01] * 29, 30, config) is None

def test_calculate_sharpe_ratio_zero_volatility(calculator, config):
    assert calculator.calculate_sharpe_ratio([0.01] * 30, 30, config) is None

def test_calculate_sharpe_ratio_normal(calculator, config):
    returns = [0.01, -0.02, 0.03, -0.01] * 8 
    sharpe = calculator.calculate_sharpe_ratio(returns, 30, config)
    assert sharpe is not None

def test_calculate_information_ratio_insufficient_data(calculator):
    assert calculator.calculate_information_ratio([0.01] * 29, 30) is None

def test_calculate_information_ratio_zero_tracking_error(calculator):
    assert calculator.calculate_information_ratio([0.0] * 30, 30) is None

def test_calculate_information_ratio_normal(calculator):
    active_returns = [0.01, -0.01, 0.02, -0.02] * 8
    ir = calculator.calculate_information_ratio(active_returns, 30)
    assert ir is not None

def test_calculate_full_metrics(calculator, config):
    returns = [0.01, -0.01, 0.02, -0.02] * 70  # 280 items
    active_returns = [0.005, -0.005, 0.01, -0.01] * 70
    
    metrics = calculator.calculate("2026-06-01", returns, active_returns, config)
    
    assert metrics.date == "2026-06-01"
    assert metrics.volatility_30d is not None
    assert metrics.volatility_90d is not None
    assert metrics.volatility_252d is not None
    assert metrics.tracking_error_30d is not None
    assert metrics.tracking_error_90d is not None
    assert metrics.tracking_error_252d is not None
    assert metrics.sharpe_ratio_30d is not None
    assert metrics.sharpe_ratio_90d is not None
    assert metrics.sharpe_ratio_252d is not None
    assert metrics.information_ratio_30d is not None
    assert metrics.information_ratio_90d is not None
    assert metrics.information_ratio_252d is not None

def test_calculate_partial_metrics(calculator, config):
    returns = [0.01, -0.01, 0.02, -0.02] * 10  # 40 items
    active_returns = [0.005, -0.005, 0.01, -0.01] * 10
    
    metrics = calculator.calculate("2026-06-01", returns, active_returns, config)
    
    assert metrics.date == "2026-06-01"
    assert metrics.volatility_30d is not None
    assert metrics.volatility_90d is None
    assert metrics.volatility_252d is None
    assert metrics.tracking_error_30d is not None
    assert metrics.tracking_error_90d is None
    assert metrics.tracking_error_252d is None
    assert metrics.sharpe_ratio_30d is not None
    assert metrics.sharpe_ratio_90d is None
    assert metrics.sharpe_ratio_252d is None
    assert metrics.information_ratio_30d is not None
    assert metrics.information_ratio_90d is None
    assert metrics.information_ratio_252d is None
