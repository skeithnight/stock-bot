import pytest
from idx_alpha.analytics.config import AnalyticsConfig

def test_valid_config():
    config = AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=2.5, benchmark_symbol="SPY")
    assert config.transaction_cost_bps == 5.0
    assert config.slippage_bps == 2.5
    assert config.benchmark_symbol == "SPY"

def test_config_validation():
    with pytest.raises(TypeError, match="transaction_cost_bps must be a float"):
        AnalyticsConfig("5.0", 2.5) # type: ignore
        
    with pytest.raises(ValueError, match="slippage_bps cannot be negative"):
        AnalyticsConfig(5.0, -1.0)
        
    with pytest.raises(TypeError, match="benchmark_symbol must be a string or None"):
        AnalyticsConfig(5.0, 2.5, 123) # type: ignore

def test_deterministic_hash():
    c1 = AnalyticsConfig(5.0, 2.5, "SPY")
    c2 = AnalyticsConfig(5.0, 2.5, "SPY")
    c3 = AnalyticsConfig(5.0, 3.0, "SPY")
    
    assert c1.generate_config_hash() == c2.generate_config_hash()
    assert c1.generate_config_hash() != c3.generate_config_hash()
    
    # Check that serialization is stable over different instantiations
    assert len(c1.generate_config_hash()) == 64

def test_config_hash_normalization():
    c1 = AnalyticsConfig(5, 2)
    c2 = AnalyticsConfig(5.0, 2.0)
    assert c1.generate_config_hash() == c2.generate_config_hash()

def test_config_equality():
    c1 = AnalyticsConfig(5.0, 2.5, "SPY")
    c2 = AnalyticsConfig(5.0, 2.5, "SPY")
    c3 = AnalyticsConfig(5.0, 2.5, "QQQ")
    
    assert c1 == c2
    assert hash(c1) == hash(c2)
    assert c1 != c3
