import pytest
import pandas as pd
import numpy as np
from idx_alpha.analytics.pnl_calculator import PnLCalculator
from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import DailyPerformance
from idx_alpha.analytics.exceptions import AnalyticsCalculationError

@pytest.fixture
def calc():
    return PnLCalculator()

@pytest.fixture
def config():
    return AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=5.0)

def test_day_0_bootstrap(calc, config):
    idx = ["AAPL", "MSFT"]
    rets = pd.Series([0.01, 0.02], index=idx)
    wt = pd.Series([0.6, 0.4], index=idx)
    wt_minus_1 = pd.Series([0.0, 0.0], index=idx) # Cash -> Weights
    
    metrics, perf = calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, None)
    
    assert perf.gross_return == 0.0
    assert perf.turnover == 1.0
    
    friction = 10.0 / 10000.0
    expected_net = -(1.0 * friction)
    
    assert perf.net_return == expected_net
    assert perf.cumulative_return == 1.0 * (1.0 + expected_net)
    assert perf.high_water_mark == max(1.0, perf.cumulative_return)
    assert perf.drawdown == min(0.0, (perf.cumulative_return / perf.high_water_mark) - 1.0)

def test_normal_portfolio_return(calc, config):
    idx = ["AAPL", "MSFT"]
    wt_minus_1 = pd.Series([0.6, 0.4], index=idx)
    rets = pd.Series([0.10, -0.05], index=idx)
    wt = pd.Series([0.6, 0.4], index=idx) # rebalance to same target
    
    prev_perf = DailyPerformance("2026-05-31", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)
    
    metrics, perf = calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, prev_perf)
    
    expected_gross = 0.6 * 0.10 + 0.4 * -0.05 # 0.06 - 0.02 = 0.04
    assert pytest.approx(perf.gross_return) == 0.04
    
    drifted_aapl = 0.6 * 1.10 / 1.04
    drifted_msft = 0.4 * 0.95 / 1.04
    
    assert pytest.approx(metrics.drifted_weights["AAPL"]) == drifted_aapl
    assert pytest.approx(metrics.drifted_weights["MSFT"]) == drifted_msft
    
    expected_turnover = abs(0.6 - drifted_aapl) + abs(0.4 - drifted_msft)
    assert pytest.approx(perf.turnover) == expected_turnover

def test_missing_prices(calc, config):
    idx = ["AAPL", "MSFT"]
    wt_minus_1 = pd.Series([0.6, 0.4], index=idx)
    rets = pd.Series([np.nan, -0.05], index=idx)
    wt = pd.Series([0.6, 0.4], index=idx)
    
    with pytest.raises(AnalyticsCalculationError, match="asset_returns contains NaN for asset with non-zero previous weight"):
        calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, None)

def test_nan_unheld_asset(calc, config):
    idx = ["AAPL", "MSFT"]
    wt_minus_1 = pd.Series([0.0, 1.0], index=idx)
    rets = pd.Series([np.nan, 0.10], index=idx)
    wt = pd.Series([0.0, 1.0], index=idx)
    
    metrics, perf = calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, None)
    assert perf.turnover == 1.0

def test_index_mismatch(calc, config):
    wt_minus_1 = pd.Series([1.0], index=["AAPL"])
    rets = pd.Series([0.1], index=["MSFT"])
    wt = pd.Series([1.0], index=["AAPL"])
    
    with pytest.raises(AnalyticsCalculationError, match="asset_returns and target_weights_t index mismatch"):
        calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, None)
        
    rets_correct = pd.Series([0.1], index=["AAPL"])
    wt_wrong = pd.Series([1.0], index=["MSFT"])
    with pytest.raises(AnalyticsCalculationError, match="target_weights_t and target_weights_t_minus_1 index mismatch"):
        calc.calculate("2026-06-01", rets_correct, wt_correct:=pd.Series([1.0], index=["AAPL"]), wt_wrong, config, None)

def test_denominator_protection(calc, config):
    idx = ["AAPL"]
    wt_minus_1 = pd.Series([1.0], index=idx)
    rets = pd.Series([-1.0], index=idx) # 100% loss -> Rp_t = -1.0 -> denominator 0
    wt = pd.Series([0.0], index=idx)
    prev_perf = DailyPerformance("2026-05-31", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)
    
    with pytest.raises(AnalyticsCalculationError, match="denominator \\(1 \\+ Rp_t\\) <= 0"):
        calc.calculate("2026-06-01", rets, wt, wt_minus_1, config, prev_perf)
