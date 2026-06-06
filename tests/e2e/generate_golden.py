import json
import datetime
import numpy as np
import pandas as pd
import os
import shutil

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

# Tier A Parameters
NUM_DAYS = 255
START_DATE = "2025-01-01"
ASSETS = ["AAPL", "MSFT", "GOOGL"]

def generate_inputs():
    np.random.seed(42)
    start_d = datetime.date.fromisoformat(START_DATE)
    dates = [start_d + datetime.timedelta(days=i) for i in range(NUM_DAYS)]
    
    prices = pd.DataFrame(np.random.normal(0.001, 0.02, size=(NUM_DAYS, len(ASSETS))), columns=ASSETS, index=dates)
    prices = (1 + prices).cumprod() * 100.0
    
    bm_prices = pd.Series(np.random.normal(0.0005, 0.015, size=NUM_DAYS), index=dates)
    bm_prices = (1 + bm_prices).cumprod() * 100.0
    
    signals = pd.DataFrame(np.random.uniform(-1, 1, size=(NUM_DAYS, len(ASSETS))), columns=ASSETS, index=dates)
    
    return dates, prices, bm_prices, signals

def create_golden_snapshot():
    dates, prices_df, bm_prices_s, signals_df = generate_inputs()
    end_date = dates[-1].isoformat()
    
    # Dump inputs
    inputs_payload = {
        "dates": [d.isoformat() for d in dates],
        "prices": {d.isoformat(): prices_df.loc[d].to_dict() for d in dates},
        "benchmark_prices": {d.isoformat(): float(bm_prices_s.loc[d]) for d in dates},
        "signals": {d.isoformat(): signals_df.loc[d].to_dict() for d in dates}
    }
    
    # We will simulate the backtest using ResearchOrchestrator to get the golden outputs
    base_path = "/tmp/golden_run"
    if os.path.exists(base_path):
        shutil.rmtree(base_path)
    os.makedirs(base_path)
    
    research_store = ResearchStore(base_path)
    orch = ResearchOrchestrator(research_store)
    
    config = ResearchConfig(
        strategy_name="GoldenStrat",
        parameter_set={"weight_max": 0.5},
        universe=ASSETS,
        benchmark_symbol="SPY",
        risk_free_rate=0.02,
        schema_version="1.0"
    )
    
    exp_id = "golden_tier_a"
    sandbox_path = os.path.join(base_path, "sandbox", exp_id)
    
    # Setup instances
    exec_store = PortfolioStore(os.path.join(sandbox_path, "execution"))
    from idx_alpha.portfolio.models import RiskEngineConfig, OptimizerConfig, ConstraintConfig
    
    risk_config = RiskEngineConfig(method="historical", span=252, warmup_days=10, min_coverage_ratio=0.8)
    opt_config = OptimizerConfig(method="equal_weight", convergence_tolerance=1e-6, max_iterations=100)
    constraint_config = ConstraintConfig(max_position=0.5, max_turnover=1.0, gross_leverage=1.0)
    
    exec_pipeline = PortfolioPipeline(exec_store, RiskEngine(risk_config), Optimizer(opt_config, constraint_config), "1.0")
    watermark_store = WatermarkStore(sandbox_path)
    exec_orch = PortfolioOrchestrator(exec_store, exec_pipeline, watermark_store)
    
    from idx_alpha.analytics.pnl_calculator import PnLCalculator
    from idx_alpha.benchmark.relative_calculator import RelativeCalculator
    from idx_alpha.risk.risk_calculator import RiskCalculator
    
    analytics_store = AnalyticsStore(os.path.join(sandbox_path, "analytics"))
    analytics_pipeline = AnalyticsPipeline(exec_store, analytics_store, PnLCalculator())
    analytics_orch = AnalyticsOrchestrator(analytics_pipeline, analytics_store)
    
    benchmark_store = BenchmarkStore(os.path.join(sandbox_path, "benchmark"))
    benchmark_pipeline = BenchmarkPipeline(analytics_store, benchmark_store, RelativeCalculator())
    benchmark_orch = BenchmarkOrchestrator(benchmark_pipeline, benchmark_store)
    
    risk_store = RiskStore(os.path.join(sandbox_path, "risk"))
    risk_pipeline = RiskPipeline(benchmark_store, risk_store, RiskCalculator())
    risk_orch = RiskOrchestrator(risk_pipeline, risk_store, benchmark_store)
    
    def execution_generator():
        print(f"execution_generator called. len(dates)={len(dates)}")
        for i, d in enumerate(dates):
            if i == 0: print(f"YIELDING FIRST DATE: {d}")
            yield d, signals_df.loc[d], prices_df
            
    # Calculate daily returns for analytics
    returns_df = prices_df.pct_change().fillna(0.0)
    returns_map = {d.isoformat(): returns_df.loc[d] for d in dates}
    
    bm_returns_s = bm_prices_s.pct_change().fillna(0.0)
    bm_returns_map = {d.isoformat(): float(bm_returns_s.loc[d]) for d in dates}
    
    # Mocking config objects to pass into orchestrators
    from idx_alpha.analytics.config import AnalyticsConfig
    from idx_alpha.benchmark.config import BenchmarkConfig
    from idx_alpha.risk.config import RiskConfig
    
    analytics_cfg = AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=2.0)
    benchmark_cfg = BenchmarkConfig(benchmark_symbol="SPY")
    risk_cfg = RiskConfig(risk_free_rate=0.02)
    
    import traceback
    try:
        orch.run_experiment(
            exp_id, config, START_DATE, end_date,
            exec_orch, exec_store, {"daily_inputs_generator": execution_generator()},
            analytics_orch, analytics_store, {"returns_map": returns_map, "current_config": analytics_cfg},
            benchmark_orch, benchmark_store, {"returns_map": bm_returns_map, "current_config": benchmark_cfg},
            risk_orch, risk_store, {"current_config": risk_cfg}
        )
    except Exception as e:
        traceback.print_exc()

    res_exp = research_store.load_experiment(exp_id)
    if res_exp and res_exp.manifest.status == "FAILED":
        print(f"EXPERIMENT FAILED: {res_exp.manifest.error_type} - {res_exp.manifest.error_message}")
        
    outputs = {
        "execution": {},
        "analytics": {},
        "benchmark": {},
        "risk": {}
    }
    
    for d in dates:
        d_str = d.isoformat()
        res_exec = exec_store.load_execution(d)
        if res_exec[1].get("status") == "SUCCESS" and res_exec[0] is not None:
            outputs["execution"][d_str] = res_exec[0].to_dict()
            
        res_ana = analytics_store.load_analytics(d_str)
        if res_ana and res_ana.manifest.status == "SUCCESS":
            outputs["analytics"][d_str] = res_ana.performance.net_return
            
        res_bm = benchmark_store.load_benchmark(d_str)
        if res_bm and res_bm.manifest.status == "SUCCESS":
            outputs["benchmark"][d_str] = {
                "active_return": res_bm.performance.active_daily_return,
                "relative_wealth_ratio": res_bm.performance.relative_wealth_ratio
            }
            
        res_risk = risk_store.load_risk(d_str)
        if res_risk and res_risk.manifest.status == "SUCCESS" and res_risk.metrics:
            outputs["risk"][d_str] = {
                "volatility_252d": res_risk.metrics.volatility_252d,
                "sharpe_ratio_252d": res_risk.metrics.sharpe_ratio_252d
            }
            
    golden_fixture = {
        "inputs": inputs_payload,
        "expected_outputs": outputs
    }
    
    with open("tests/e2e/golden/tier_a.json", "w") as f:
        json.dump(golden_fixture, f, indent=2)
        
    print("Golden Dataset Tier A Generated Successfully.")

if __name__ == "__main__":
    create_golden_snapshot()
