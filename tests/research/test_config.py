import pytest
from idx_alpha.research.config import ResearchConfig

def test_research_config_immutable():
    config = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    with pytest.raises(Exception): # FrozenInstanceError
        config.strategy_name = "Strat2"

def test_research_config_hash_determinism():
    config1 = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1, "b": 2},
        universe=["AAPL", "MSFT"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    config2 = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"b": 2, "a": 1}, # Reordered keys
        universe=["MSFT", "AAPL"],      # Reordered universe
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    
    # Hashes must be identical
    assert config1.generate_hash() == config2.generate_hash()

def test_research_config_hash_whitespace_normalization():
    config1 = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    config2 = ResearchConfig(
        strategy_name="  Strat1  ",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="  SPY  ",
        risk_free_rate=0.0,
        schema_version="  v1  "
    )
    assert config1.generate_hash() == config2.generate_hash()

def test_research_config_hash_changes_on_drift():
    config_base = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    
    config_param = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 2}, # Drift
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v1"
    )
    assert config_base.generate_hash() != config_param.generate_hash()

    config_schema = ResearchConfig(
        strategy_name="Strat1",
        parameter_set={"a": 1},
        universe=["AAPL"],
        benchmark_symbol="SPY",
        risk_free_rate=0.0,
        schema_version="v2" # Schema Drift
    )
    assert config_base.generate_hash() != config_schema.generate_hash()
