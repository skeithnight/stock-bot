import pytest
from idx_alpha.risk.config import RiskConfig

def test_risk_config_hash():
    c1 = RiskConfig(0.0)
    c2 = RiskConfig(0.0)
    assert c1.generate_config_hash() == c2.generate_config_hash()
    
    c3 = RiskConfig(0.02)
    assert c1.generate_config_hash() != c3.generate_config_hash()
