import pytest
import datetime
import pandas as pd
from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.portfolio.watermark import WatermarkStore
from idx_alpha.portfolio.portfolio_pipeline import PortfolioPipeline
from idx_alpha.portfolio.portfolio_orchestrator import PortfolioOrchestrator
from idx_alpha.portfolio.models import RiskEngineConfig, OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.risk_engine import RiskEngine
from idx_alpha.portfolio.optimizer import Optimizer
from idx_alpha.portfolio.exceptions import CoverageViolationError

@pytest.fixture
def orchestrator(tmp_path):
    store = PortfolioStore(str(tmp_path / "store"))
    watermark_store = WatermarkStore(str(tmp_path / "watermark"))
    risk_config = RiskEngineConfig("ewma", 20, 10, 0.5)
    risk_engine = RiskEngine(risk_config)
    opt_config = OptimizerConfig("volatility_scaling", 1e-5, 50)
    const_config = ConstraintConfig(max_position=0.10, max_turnover=0.05, gross_leverage=1.0)
    optimizer = Optimizer(opt_config, const_config)
    pipeline = PortfolioPipeline(store, risk_engine, optimizer, "v1.0.0")
    return PortfolioOrchestrator(store, pipeline, watermark_store)

def test_run_daily_success(orchestrator):
    target_date = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    assert orchestrator.run_daily(target_date, signals, prices) is True
    
    # Check watermark
    assert orchestrator.watermark_store.get_watermark() == target_date
    
    # Check manifest
    weights, manifest = orchestrator.store.load_execution(target_date)
    assert manifest["status"] == "SUCCESS"
    assert manifest["error_type"] is None
    assert weights is not None

def test_run_daily_domain_failure(orchestrator):
    target_date = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    # NaN prices will trigger CoverageViolationError
    prices = pd.DataFrame({sym: [float("nan")]*10 for sym in symbols})
    
    assert orchestrator.run_daily(target_date, signals, prices) is False
    
    # Watermark should NOT advance
    assert orchestrator.watermark_store.get_watermark() is None
    
    # FAILED Manifest SHOULD exist
    weights, manifest = orchestrator.store.load_execution(target_date)
    assert manifest["status"] == "FAILED"
    assert manifest["error_type"] == "CoverageViolationError"
    assert weights is None

def test_run_daily_halted_predecessor(orchestrator):
    # Day 1 fails
    t1 = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices_fail = pd.DataFrame({sym: [float("nan")]*10 for sym in symbols})
    assert orchestrator.run_daily(t1, signals, prices_fail) is False
    
    # Day 2 should halt because Day 1 failed
    t2 = datetime.date(2026, 6, 2)
    prices_success = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    assert orchestrator.run_daily(t2, signals, prices_success) is False
    
    # Check that T2 did NOT write a manifest
    assert orchestrator.store.validate_execution_partition(t2) is False

def test_system_failure_bubbles_up(orchestrator, monkeypatch):
    target_date = datetime.date(2026, 6, 1)
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    def mock_save(*args, **kwargs):
        raise OSError("Disk full")
        
    monkeypatch.setattr(orchestrator.store, "save_execution", mock_save)
    
    with pytest.raises(OSError, match="Disk full"):
        orchestrator.run_daily(target_date, signals, prices)
        
    assert orchestrator.watermark_store.get_watermark() is None

def test_rebuild(orchestrator):
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    
    def inputs_gen():
        yield datetime.date(2026, 6, 1), signals, prices
        yield datetime.date(2026, 6, 2), signals, prices
        
    assert orchestrator.rebuild(datetime.date(2026, 6, 1), datetime.date(2026, 6, 2), inputs_gen()) is True
    
    assert orchestrator.store.validate_execution_partition(datetime.date(2026, 6, 1)) is True
    assert orchestrator.store.validate_execution_partition(datetime.date(2026, 6, 2)) is True

def test_rebuild_domain_failure_breaks_loop(orchestrator):
    symbols = [f"S{i}" for i in range(20)]
    signals = pd.Series([1.0]*20, index=symbols)
    prices_success = pd.DataFrame({sym: [100.0 + j for j in range(10)] for sym in symbols})
    prices_fail = pd.DataFrame({sym: [float("nan")]*10 for sym in symbols})
    
    def inputs_gen():
        yield datetime.date(2026, 6, 1), signals, prices_success
        yield datetime.date(2026, 6, 2), signals, prices_fail # Fails here
        yield datetime.date(2026, 6, 3), signals, prices_success # Should not run
        
    assert orchestrator.rebuild(datetime.date(2026, 6, 1), datetime.date(2026, 6, 3), inputs_gen()) is False
    
    assert orchestrator.store.validate_execution_partition(datetime.date(2026, 6, 1)) is True
    
    # T2 should be FAILED
    weights, m2 = orchestrator.store.load_execution(datetime.date(2026, 6, 2))
    assert weights is None
    assert m2["status"] == "FAILED"
    
    # T3 should NOT exist
    assert orchestrator.store.validate_execution_partition(datetime.date(2026, 6, 3)) is False
