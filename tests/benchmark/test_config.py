import pytest
from idx_alpha.benchmark.config import BenchmarkConfig

def test_benchmark_config_valid():
    config = BenchmarkConfig("SPY")
    assert config.benchmark_symbol == "SPY"

def test_benchmark_config_whitespace_strip():
    config = BenchmarkConfig("  QQQ  ")
    assert config.benchmark_symbol == "QQQ"

def test_benchmark_config_invalid_type():
    with pytest.raises(ValueError, match="must be a string"):
        BenchmarkConfig(123)

def test_benchmark_config_empty_symbol():
    with pytest.raises(ValueError, match="cannot be empty or whitespace"):
        BenchmarkConfig("")

def test_benchmark_config_whitespace_only():
    with pytest.raises(ValueError, match="cannot be empty or whitespace"):
        BenchmarkConfig("   ")

def test_benchmark_config_deterministic_hash():
    config1 = BenchmarkConfig("SPY")
    config2 = BenchmarkConfig("SPY")
    config3 = BenchmarkConfig("QQQ")

    assert config1.generate_config_hash() == config2.generate_config_hash()
    assert config1.generate_config_hash() != config3.generate_config_hash()
