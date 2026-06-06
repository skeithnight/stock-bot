import pytest
import math
from idx_alpha.benchmark.relative_calculator import RelativeCalculator
from idx_alpha.analytics.models import DailyPerformance
from idx_alpha.benchmark.models import RelativePerformance
from idx_alpha.benchmark.exceptions import BenchmarkCalculationError

@pytest.fixture
def calculator():
    return RelativeCalculator()

@pytest.fixture
def dummy_perf():
    return DailyPerformance(
        date="2026-06-01",
        gross_return=0.05,
        net_return=0.04,
        turnover=0.1,
        transaction_cost=0.005,
        slippage_cost=0.005,
        cumulative_return=1.04,
        high_water_mark=1.04,
        drawdown=0.0
    )

def test_day_0_bootstrap(calculator, dummy_perf):
    res = calculator.calculate(0.02, dummy_perf, None)
    assert res.benchmark_daily_return == 0.02
    assert res.active_daily_return == pytest.approx(0.04 - 0.02)
    assert res.cumulative_benchmark_return == 1.02
    assert res.relative_wealth_ratio == pytest.approx(1.04 / 1.02)
    assert res.cumulative_active_return == pytest.approx((1.04 / 1.02) - 1.0)

def test_day_n_compounding(calculator):
    prev_bench = RelativePerformance("2026-05-31", 0.0, 0.0, 1.10, 1.0, 0.0)
    perf = DailyPerformance(
        date="2026-06-01",
        gross_return=0.0,
        net_return=0.05,
        turnover=0.0,
        transaction_cost=0.0,
        slippage_cost=0.0,
        cumulative_return=1.20,
        high_water_mark=1.20,
        drawdown=0.0
    )
    
    res = calculator.calculate(0.02, perf, prev_bench)
    assert res.cumulative_benchmark_return == pytest.approx(1.10 * 1.02)
    assert res.relative_wealth_ratio == pytest.approx(1.20 / (1.10 * 1.02))

def test_positive_and_negative_benchmark(calculator, dummy_perf):
    # positive
    res_pos = calculator.calculate(0.05, dummy_perf, None)
    assert res_pos.benchmark_daily_return == 0.05
    assert res_pos.active_daily_return == pytest.approx(0.04 - 0.05)
    
    # negative
    res_neg = calculator.calculate(-0.02, dummy_perf, None)
    assert res_neg.benchmark_daily_return == -0.02
    assert res_neg.active_daily_return == pytest.approx(0.04 - (-0.02))

def test_active_outperformance_underperformance(calculator, dummy_perf):
    # outperformance
    res_out = calculator.calculate(0.02, dummy_perf, None)
    assert res_out.active_daily_return > 0
    
    # underperformance
    res_under = calculator.calculate(0.06, dummy_perf, None)
    assert res_under.active_daily_return < 0

def test_invalid_benchmark_return(calculator, dummy_perf):
    with pytest.raises(BenchmarkCalculationError, match="must be finite"):
        calculator.calculate(math.nan, dummy_perf, None)
        
    with pytest.raises(BenchmarkCalculationError, match="must be finite"):
        calculator.calculate(math.inf, dummy_perf, None)

def test_benchmark_bankruptcy(calculator, dummy_perf):
    with pytest.raises(BenchmarkCalculationError, match="Benchmark bankruptcy detected"):
        calculator.calculate(-1.0, dummy_perf, None)
        
    prev = RelativePerformance("2026-05-31", 0.0, 0.0, 1.0, 1.0, 0.0)
    with pytest.raises(BenchmarkCalculationError, match="Benchmark bankruptcy detected"):
        calculator.calculate(-1.1, dummy_perf, prev)
