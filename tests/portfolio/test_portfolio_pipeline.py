import pytest
import datetime
import pandas as pd
from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.portfolio.portfolio_pipeline import PortfolioPipeline
from idx_alpha.portfolio.risk_engine import RiskEngine
from idx_alpha.portfolio.optimizer import Optimizer
from idx_alpha.portfolio.models import RiskEngineConfig, OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.exceptions import PortfolioReplayError, PortfolioStateError, CoverageViolationError, OptimizationError

@pytest.fixture
def pipeline(tmp_path):
    store = PortfolioStore(str(tmp_path))
    
    risk_config = RiskEngineConfig("ewma", 20, 10, 0.5)
    risk_engine = RiskEngine(risk_config)
    
    opt_config = OptimizerConfig("volatility_scaling", 1e-5, 50)
    const_config = ConstraintConfig(max_position=0.10, max_turnover=0.05, gross_leverage=1.0)
    optimizer = Optimizer(opt_config, const_config)
    
    return PortfolioPipeline(store, risk_engine, optimizer, "v1.0.0")

def test_day_0_bootstrap(pipeline):
    target_date = datetime.date(2026, 6, 1)
    
    # Provide enough signals to avoid OptimizationError with gross=1.0 and max=0.10
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    
    # Construct 20 prices rows (min_periods is int(10*0.8) = 8, so we need 8+ days)
    # Using 10 rows to pass risk engine
    prices_data = {sym: [100.0 + j for j in range(10)] for sym in symbols}
    prices = pd.DataFrame(prices_data)
    
    result = pipeline.run(target_date, None, signals, prices)
    
    assert result.target_date == target_date
    assert result.pipeline_version == "v1.0.0"
    assert result.optimization_result.success is True
    assert len(result.optimization_result.weights.weights) == 20

def test_corrupted_store_day_0(pipeline):
    (pipeline.store.executions_path).mkdir(parents=True)
    (pipeline.store.executions_path / "orphaned_file.txt").touch()
    
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    with pytest.raises(RuntimeError, match="Corrupted store"):
        pipeline.run(datetime.date(2026, 6, 1), None, signals, prices)

def test_continuity_mismatch(pipeline):
    with pytest.raises(PortfolioReplayError, match="Calendar Gap"):
        pipeline.run(datetime.date(2026, 6, 2), datetime.date(2026, 6, 1), pd.Series(dtype=float), pd.DataFrame())

def test_valid_predecessor_chain_and_replay_mismatches(pipeline):
    # Setup T-1
    t1_date = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    prev_weights = pd.Series([0.05]*20, index=symbols)
    manifest = {
        "status": "SUCCESS",
        "pipeline_version": "v1.0.0",
        "config_hashes": {
            "risk_engine": pipeline.risk_engine.generate_config_hash(),
            "optimizer": pipeline.optimizer.generate_config_hash()
        }
    }
    pipeline.store.save_execution(t1_date, prev_weights, manifest)
    
    target_date = datetime.date(2026, 6, 2)
    signals = pd.Series([1.0]*20, index=symbols)
    prices = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    # 1. Valid chain
    result = pipeline.run(target_date, t1_date, signals, prices)
    assert result.target_date == target_date
    assert result.optimization_result.success is True
    
    # 2. Replay version mismatch
    bad_manifest_1 = dict(manifest)
    bad_manifest_1["pipeline_version"] = "v2.0.0"
    pipeline.store.save_execution(t1_date, prev_weights, bad_manifest_1)
    
    with pytest.raises(PortfolioReplayError, match="Pipeline version mismatch"):
        pipeline.run(target_date, t1_date, signals, prices)
        
    # 3. Risk config mismatch
    bad_manifest_2 = dict(manifest)
    bad_manifest_2["config_hashes"] = {
        "risk_engine": "bad_hash",
        "optimizer": pipeline.optimizer.generate_config_hash()
    }
    pipeline.store.save_execution(t1_date, prev_weights, bad_manifest_2)
    
    with pytest.raises(PortfolioReplayError, match="Risk engine config hash mismatch"):
        pipeline.run(target_date, t1_date, signals, prices)
        
    # 4. Opt config mismatch
    bad_manifest_3 = dict(manifest)
    bad_manifest_3["config_hashes"] = {
        "risk_engine": pipeline.risk_engine.generate_config_hash(),
        "optimizer": "bad_hash"
    }
    pipeline.store.save_execution(t1_date, prev_weights, bad_manifest_3)
    
    with pytest.raises(PortfolioReplayError, match="Optimizer config hash mismatch"):
        pipeline.run(target_date, t1_date, signals, prices)
        
    # 5. Missing T-1 files inside valid partition? (validate_execution_partition checks it)
    # But load_execution could fail if files were deleted after get_predecessor_date.
    # Let's forcefully remove weights.parquet and mock get_predecessor_date to bypass calendar check
    pipeline.store.save_execution(t1_date, prev_weights, manifest)
    (pipeline.store.executions_path / f"date={t1_date.isoformat()}" / "weights.parquet").unlink()
    
    # Mock get_predecessor_date to simulate race condition
    original_get = pipeline.store.get_predecessor_date
    pipeline.store.get_predecessor_date = lambda d: t1_date
    
    with pytest.raises(PortfolioStateError, match="Missing execution files for T-1"):
        pipeline.run(target_date, t1_date, signals, prices)
        
    pipeline.store.get_predecessor_date = original_get

def test_coverage_violation(pipeline):
    target_date = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    # Give all prices NaN to force coverage violation
    prices = pd.DataFrame({sym: [float("nan")]*10 for sym in symbols})
    
    with pytest.raises(CoverageViolationError):
        pipeline.run(target_date, None, signals, prices)

def test_optimization_error(pipeline):
    target_date = datetime.date(2026, 6, 1)
    symbols = ["S1"]
    signals = pd.Series([1.0], index=symbols)
    prices = pd.DataFrame({"S1": [100.0 + j for j in range(10)]})
    
    with pytest.raises(OptimizationError):
        pipeline.run(target_date, None, signals, prices)
