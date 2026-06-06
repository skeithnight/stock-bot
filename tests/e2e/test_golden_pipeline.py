import os
import json
import datetime
import math
import shutil
import pytest
import pandas as pd

from idx_alpha.research.config import ResearchConfig
from idx_alpha.research.research_orchestrator import ResearchOrchestrator
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.portfolio.portfolio_orchestrator import PortfolioOrchestrator
from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.portfolio.portfolio_pipeline import PortfolioPipeline
from idx_alpha.portfolio.watermark import WatermarkStore
from idx_alpha.portfolio.risk_engine import RiskEngine
from idx_alpha.portfolio.optimizer import Optimizer
from idx_alpha.analytics.analytics_orchestrator import AnalyticsOrchestrator
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.analytics_pipeline import AnalyticsPipeline
from idx_alpha.benchmark.benchmark_orchestrator import BenchmarkOrchestrator
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.benchmark_pipeline import BenchmarkPipeline
from idx_alpha.risk.risk_orchestrator import RiskOrchestrator
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.risk_pipeline import RiskPipeline

from idx_alpha.portfolio.models import RiskEngineConfig, OptimizerConfig, ConstraintConfig
from idx_alpha.analytics.pnl_calculator import PnLCalculator
from idx_alpha.benchmark.relative_calculator import RelativeCalculator
from idx_alpha.risk.risk_calculator import RiskCalculator
from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.benchmark.config import BenchmarkConfig
from idx_alpha.risk.config import RiskConfig


def is_close_enough(val_a, val_b):
    if val_a is None and val_b is None:
        return True
    if val_a is None or val_b is None:
        return False
    return math.isclose(val_a, val_b, rel_tol=1e-8, abs_tol=1e-6)

@pytest.fixture(scope="module")
def golden_data():
    fixture_path = os.path.join(os.path.dirname(__file__), "golden", "tier_a.json")
    with open(fixture_path, "r") as f:
        return json.load(f)

def test_golden_pipeline_tier_a(golden_data):
    inputs = golden_data["inputs"]
    expected = golden_data["expected_outputs"]
    
    dates = inputs["dates"]
    start_date = dates[0]
    end_date = dates[-1]
    
    # Set up isolation directory
    base_path = "/tmp/test_golden_run"
    if os.path.exists(base_path):
        shutil.rmtree(base_path)
    os.makedirs(base_path)
    
    exp_id = "test_tier_a"
    research_store = ResearchStore(base_path)
    orch = ResearchOrchestrator(research_store)
    
    sandbox_path = os.path.join(base_path, "sandbox", exp_id)
    os.makedirs(sandbox_path, exist_ok=True)
    
    config = ResearchConfig(
        strategy_name="GoldenStrat",
        parameter_set={"weight_max": 0.5},
        universe=["AAPL", "MSFT", "GOOGL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.02,
        schema_version="1.0"
    )
    
    # Portfolio Setup
    exec_store = PortfolioStore(os.path.join(sandbox_path, "execution"))
    risk_config = RiskEngineConfig(method="historical", span=252, warmup_days=10, min_coverage_ratio=0.8)
    opt_config = OptimizerConfig(method="equal_weight", convergence_tolerance=1e-6, max_iterations=100)
    constraint_config = ConstraintConfig(max_position=0.5, max_turnover=1.0, gross_leverage=1.0)
    exec_pipeline = PortfolioPipeline(exec_store, RiskEngine(risk_config), Optimizer(opt_config, constraint_config), "1.0")
    exec_orch = PortfolioOrchestrator(exec_store, exec_pipeline, WatermarkStore(sandbox_path))
    
    def execution_generator():
        # Reconstruct full prices_df
        prices_list = []
        date_index = []
        for d in dates:
            prices_list.append(inputs["prices"][d])
            date_index.append(datetime.date.fromisoformat(d))
        full_prices_df = pd.DataFrame(prices_list, index=date_index)
        
        for d in dates:
            sig_dict = inputs["signals"][d]
            sig_s = pd.Series(sig_dict)
            yield datetime.date.fromisoformat(d), sig_s, full_prices_df
            
    # Analytics Setup
    analytics_store = AnalyticsStore(os.path.join(sandbox_path, "analytics"))
    analytics_pipeline = AnalyticsPipeline(exec_store, analytics_store, PnLCalculator())
    analytics_orch = AnalyticsOrchestrator(analytics_pipeline, analytics_store)
    analytics_cfg = AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=2.0)
    
    # Calculate returns_map properly since the input prices was cumulative return prices
    returns_map = {}
    prev_prices = None
    for d in dates:
        curr_prices = pd.Series(inputs["prices"][d])
        if prev_prices is None:
            returns_map[d] = pd.Series(0.0, index=curr_prices.index)
        else:
            returns_map[d] = (curr_prices - prev_prices) / prev_prices
        prev_prices = curr_prices

    # Benchmark Setup
    benchmark_store = BenchmarkStore(os.path.join(sandbox_path, "benchmark"))
    benchmark_pipeline = BenchmarkPipeline(analytics_store, benchmark_store, RelativeCalculator())
    benchmark_orch = BenchmarkOrchestrator(benchmark_pipeline, benchmark_store)
    benchmark_cfg = BenchmarkConfig(benchmark_symbol="SPY")
    
    bm_returns_map = {}
    prev_bm = None
    for d in dates:
        curr_bm = inputs["benchmark_prices"][d]
        if prev_bm is None:
            bm_returns_map[d] = 0.0
        else:
            bm_returns_map[d] = (curr_bm - prev_bm) / prev_bm
        prev_bm = curr_bm

    # Risk Setup
    risk_store = RiskStore(os.path.join(sandbox_path, "risk"))
    risk_pipeline = RiskPipeline(benchmark_store, risk_store, RiskCalculator())
    risk_orch = RiskOrchestrator(risk_pipeline, risk_store, benchmark_store)
    risk_cfg = RiskConfig(risk_free_rate=0.02)
    
    # Run Orchestrator
    orch.run_experiment(
        exp_id, config, start_date, end_date,
        exec_orch, exec_store, {"daily_inputs_generator": execution_generator()},
        analytics_orch, analytics_store, {"returns_map": returns_map, "current_config": analytics_cfg},
        benchmark_orch, benchmark_store, {"returns_map": bm_returns_map, "current_config": benchmark_cfg},
        risk_orch, risk_store, {"current_config": risk_cfg}
    )
    
    # Assert SUCCESS status
    exp_res = research_store.load_experiment(exp_id)
    assert exp_res is not None, "Experiment not found"
    assert exp_res.manifest.status == "SUCCESS", f"Experiment failed: {exp_res.manifest.error_type} - {exp_res.manifest.error_message}"
    
    # Verify exact numeric matches using our tolerance requirements
    for d in dates:
        d_iso = d
        
        # 1. Execution weights
        if d_iso in expected["execution"]:
            res_exec = exec_store.load_execution(d_iso)
            assert res_exec[1].get("status") == "SUCCESS", f"Execution failed for {d_iso}"
            actual_w = res_exec[0].to_dict()
            exp_w = expected["execution"][d_iso]
            for asset, val in exp_w.items():
                assert is_close_enough(actual_w.get(asset), val), f"Execution weight mismatch for {asset} on {d_iso}"
        
        # 2. Analytics return
        if d_iso in expected["analytics"]:
            res_ana = analytics_store.load_analytics(d_iso)
            assert res_ana.manifest.status == "SUCCESS", f"Analytics failed for {d_iso}"
            actual_ret = res_ana.performance.net_return
            exp_ret = expected["analytics"][d_iso]
            assert is_close_enough(actual_ret, exp_ret), f"Analytics return mismatch on {d_iso}"
            
        # 3. Benchmark relative
        if d_iso in expected["benchmark"]:
            res_bm = benchmark_store.load_benchmark(d_iso)
            assert res_bm.manifest.status == "SUCCESS", f"Benchmark failed for {d_iso}"
            actual_ar = res_bm.performance.active_daily_return
            exp_ar = expected["benchmark"][d_iso]["active_return"]
            assert is_close_enough(actual_ar, exp_ar), f"Benchmark active_return mismatch on {d_iso}"
            
            actual_rw = res_bm.performance.relative_wealth_ratio
            exp_rw = expected["benchmark"][d_iso]["relative_wealth_ratio"]
            assert is_close_enough(actual_rw, exp_rw), f"Benchmark relative_wealth mismatch on {d_iso}"
            
        # 4. Risk metrics
        if d_iso in expected["risk"]:
            res_risk = risk_store.load_risk(d_iso)
            assert res_risk.manifest.status == "SUCCESS", f"Risk failed for {d_iso}"
            if res_risk.metrics:
                actual_vol = res_risk.metrics.volatility_252d
                exp_vol = expected["risk"][d_iso].get("volatility_252d")
                assert is_close_enough(actual_vol, exp_vol), f"Risk vol mismatch on {d_iso}"
                
                actual_sharpe = res_risk.metrics.sharpe_ratio_252d
                exp_sharpe = expected["risk"][d_iso].get("sharpe_ratio_252d")
                assert is_close_enough(actual_sharpe, exp_sharpe), f"Risk sharpe mismatch on {d_iso}"

