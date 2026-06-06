import pytest
import pandas as pd
import numpy as np
import json
import hashlib

from idx_alpha.portfolio.models import RiskEngineConfig
from idx_alpha.portfolio.exceptions import CoverageViolationError
from idx_alpha.portfolio.risk_engine import RiskEngine

@pytest.fixture
def config():
    return RiskEngineConfig(
        method="ewma",
        span=10,
        warmup_days=20,
        min_coverage_ratio=0.8
    )

@pytest.fixture
def risk_engine(config):
    return RiskEngine(config)

def test_risk_engine_config_hash(risk_engine):
    expected_dict = {
        "method": "ewma",
        "span": 10,
        "warmup_days": 20,
        "min_coverage_ratio": 0.8,
        "return_type": "log",
        "adjust": True,
        "ignore_na": False,
        "min_periods_ratio": 0.8
    }
    expected_hash = hashlib.sha256(json.dumps(expected_dict, sort_keys=True).encode("utf-8")).hexdigest()
    assert risk_engine.generate_config_hash() == expected_hash

def test_compute_volatility_success(risk_engine):
    # Setup standard price dataframe
    dates = pd.date_range("2026-01-01", periods=25)
    prices = pd.DataFrame(index=dates, columns=["A", "B"])
    np.random.seed(42)
    # Exponential growth with noise to create non-zero volatility
    prices["A"] = np.exp(np.linspace(0, 1, 25) + np.random.normal(0, 0.1, 25))
    # Oscillating to create standard dev
    prices["B"] = np.exp(np.sin(np.linspace(0, 5, 25)))
    
    signals = pd.Series([1, -1], index=["A", "B"])
    
    vol = risk_engine.compute_volatility(prices, signals)
    
    assert isinstance(vol, pd.Series)
    assert len(vol) == 2
    assert "A" in vol.index
    assert "B" in vol.index
    assert vol.index.name == "symbol"
    assert not vol.isna().any()

def test_bankruptcy_scenario(risk_engine):
    # Prices go to 0
    dates = pd.date_range("2026-01-01", periods=25)
    prices = pd.DataFrame(index=dates, columns=["A"])
    # Gradually drops, then hits 0
    prices["A"] = np.linspace(100, 0, 25)
    
    signals = pd.Series([1], index=["A"])
    
    vol = risk_engine.compute_volatility(prices, signals)
    # The return at the point it hits 0 would normally be ln(0) = -Inf
    # Our clipping np.maximum(price, 1e-8) prevents -Inf and correctly measures extreme vol
    assert not vol.isna().any()
    assert np.isfinite(vol.iloc[0])

def test_flat_asset_scenario(risk_engine):
    # Prices are completely flat
    dates = pd.date_range("2026-01-01", periods=25)
    prices = pd.DataFrame(index=dates, columns=["A", "B"])
    prices["A"] = 10.0
    # B has valid prices
    prices["B"] = np.exp(np.sin(np.linspace(0, 5, 25)))
    
    signals = pd.Series([1, -1], index=["A", "B"])
    
    # Coverage drops because A will have vol = 0.0, which gets clamped to NaN
    # A is dropped. 1 / 2 valid = 50% coverage. 
    # Our min_coverage_ratio = 0.8, so this should raise
    with pytest.raises(CoverageViolationError, match="Coverage ratio 0.50 < 0.80"):
        risk_engine.compute_volatility(prices, signals)

def test_coverage_violation_zero_signals(risk_engine):
    dates = pd.date_range("2026-01-01", periods=25)
    prices = pd.DataFrame(index=dates, columns=["A"])
    prices["A"] = np.exp(np.linspace(0, 1, 25))
    
    signals = pd.Series(dtype=float)
    
    with pytest.raises(CoverageViolationError, match="0 signal candidates"):
        risk_engine.compute_volatility(prices, signals)

def test_type_validation(risk_engine):
    with pytest.raises(ValueError, match="must be a DataFrame"):
        risk_engine.compute_volatility(pd.Series([1,2,3]), pd.Series([1]))
        
    with pytest.raises(ValueError, match="must be a Series"):
        dates = pd.date_range("2026-01-01", periods=25)
        prices = pd.DataFrame(index=dates, columns=["A"])
        risk_engine.compute_volatility(prices, prices)

def test_deterministic_execution(risk_engine):
    dates = pd.date_range("2026-01-01", periods=25)
    prices = pd.DataFrame(index=dates, columns=["A", "B"])
    prices["A"] = np.exp(np.linspace(0, 1, 25) + np.random.normal(0, 0.1, 25))
    prices["B"] = np.exp(np.sin(np.linspace(0, 5, 25)))
    
    signals = pd.Series([1, -1], index=["A", "B"])
    
    vol1 = risk_engine.compute_volatility(prices, signals)
    vol2 = risk_engine.compute_volatility(prices, signals)
    
    pd.testing.assert_series_equal(vol1, vol2, check_exact=True)
