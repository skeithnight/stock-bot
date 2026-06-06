import pytest
import pandas as pd
import numpy as np
import json
import hashlib

from idx_alpha.portfolio.models import OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.optimizer import Optimizer
from idx_alpha.portfolio.exceptions import OptimizationError

@pytest.fixture
def opt_config():
    return OptimizerConfig(
        method="volatility_scaling",
        convergence_tolerance=1e-5,
        max_iterations=50
    )

@pytest.fixture
def constraint_config():
    return ConstraintConfig(
        max_position=0.50,
        max_turnover=0.50,
        gross_leverage=1.0
    )

@pytest.fixture
def optimizer(opt_config, constraint_config):
    return Optimizer(opt_config, constraint_config)

def test_optimizer_hash(optimizer):
    expected_dict = {
        "optimizer_method": "volatility_scaling",
        "max_turnover": 0.50,
        "max_position": 0.50,
        "gross_leverage": 1.0,
        "convergence_tolerance": 1e-5,
        "max_iterations": 50
    }
    expected_hash = hashlib.sha256(json.dumps(expected_dict, sort_keys=True).encode("utf-8")).hexdigest()
    assert optimizer.generate_config_hash() == expected_hash

def test_optimization_success(optimizer):
    # Signals
    signals = pd.Series([1.0, -1.0, 1.0], index=["A", "B", "C"])
    # Volatility
    volatility = pd.Series([0.1, 0.2, 0.1], index=["A", "B", "C"])
    # Previous weights
    prev_weights = pd.Series([0.05, -0.05, 0.0], index=["A", "B", "C"])
    
    # Run optimizer
    target_weights, metrics = optimizer.optimize(signals, volatility, prev_weights)
    
    # Verifications
    assert target_weights.abs().sum() == pytest.approx(1.0)
    assert target_weights.max() <= 0.50
    assert target_weights.min() >= -0.50
    
    assert metrics["graceful_decay_active"] is False
    assert metrics["decay_violators_count"] == 0
    assert metrics["max_decay_violation"] == 0.0
    
    # Check deterministic exact execution
    target_weights2, _ = optimizer.optimize(signals, volatility, prev_weights)
    pd.testing.assert_series_equal(target_weights, target_weights2, check_exact=True)

def test_optimization_type_validation(optimizer):
    signals = pd.Series([1.0])
    vol = pd.Series([0.1])
    with pytest.raises(ValueError, match="All inputs must be Pandas Series"):
        optimizer.optimize(list(signals), vol, vol)

def test_optimization_error_max_position_violation(opt_config):
    impossible_constraints = ConstraintConfig(
        max_position=0.01,
        max_turnover=1.0,
        gross_leverage=1.0
    )
    opt = Optimizer(opt_config, impossible_constraints)
    
    signals = pd.Series([1.0, -1.0], index=["A", "B"])
    volatility = pd.Series([0.1, 0.1], index=["A", "B"])
    prev_weights = pd.Series([0.0, 0.0], index=["A", "B"])
    
    with pytest.raises(OptimizationError, match="Max Position violated"):
        opt.optimize(signals, volatility, prev_weights)

def test_optimization_error_turnover_violation(opt_config):
    impossible_constraints = ConstraintConfig(
        max_position=1.0,
        max_turnover=0.01,
        gross_leverage=1.0
    )
    opt = Optimizer(opt_config, impossible_constraints)
    
    signals = pd.Series([1.0, -1.0], index=["A", "B"])
    volatility = pd.Series([0.1, 0.1], index=["A", "B"])
    prev_weights = pd.Series([0.0, 0.0], index=["A", "B"])
    
    with pytest.raises(OptimizationError, match="Turnover violated"):
        opt.optimize(signals, volatility, prev_weights)

def test_optimization_iteration_limit():
    opt_config_limited = OptimizerConfig(
        method="volatility_scaling",
        convergence_tolerance=1e-5,
        max_iterations=1 # Only 1 iteration
    )
    # Give it a configuration where it oscillates but doesn't reach a fixed point in 1 step
    # Wait, the previous examples reached a fixed point in 1 step because max_diff = 0.
    # To prevent it from reaching a fixed point immediately, we need the turnover clamp to bind
    # but NOT be immediately overridden by gross scaling in a way that matches exactly.
    # Let's use 3 assets.
    constraints = ConstraintConfig(
        max_position=0.5,
        max_turnover=0.1,
        gross_leverage=1.0
    )
    opt = Optimizer(opt_config_limited, constraints)
    
    signals = pd.Series([1.0, 1.0, 1.0], index=["A", "B", "C"])
    volatility = pd.Series([0.1, 0.2, 0.3], index=["A", "B", "C"])
    prev_weights = pd.Series([0.0, 0.0, 0.0], index=["A", "B", "C"])
    
    with pytest.raises(OptimizationError, match="Optimizer failed to converge after 1 iterations"):
        opt.optimize(signals, volatility, prev_weights)

def test_optimization_sell_asset_not_in_signal(optimizer):
    signals = pd.Series([1.0, -1.0], index=["A", "B"])
    volatility = pd.Series([0.1, 0.1], index=["A", "B"])
    prev_weights = pd.Series([0.05, -0.05, 0.05], index=["A", "B", "C"])
    
    target_weights, metrics = optimizer.optimize(signals, volatility, prev_weights)
    
    assert "C" in target_weights
    
def test_graceful_decay_single_asset(opt_config):
    # Max position = 0.10, Turnover = 0.05
    constraints = ConstraintConfig(
        max_position=0.10,
        max_turnover=0.05,
        gross_leverage=0.45
    )
    opt = Optimizer(opt_config, constraints)
    
    signals = pd.Series([1.0], index=["A"])
    volatility = pd.Series([0.1], index=["A"])
    prev_weights = pd.Series([0.50], index=["A"])
    
    weights, metrics = opt.optimize(signals, volatility, prev_weights)
    
    assert metrics["graceful_decay_active"] is True
    assert metrics["decay_violators_count"] == 1
    assert metrics["max_decay_violation"] == pytest.approx(0.45 - 0.10)
    assert weights["A"] == pytest.approx(0.45)

def test_graceful_decay_multiple_assets(opt_config):
    constraints = ConstraintConfig(
        max_position=0.10,
        max_turnover=0.05,
        gross_leverage=0.90
    )
    opt = Optimizer(opt_config, constraints)
    
    signals = pd.Series([1.0, 1.0], index=["S0", "S1"])
    volatility = pd.Series([0.1, 0.1], index=["S0", "S1"])
    prev_weights = pd.Series([0.50, 0.50], index=["S0", "S1"])
    
    weights, metrics = opt.optimize(signals, volatility, prev_weights)
    
    assert metrics["graceful_decay_active"] is True
    assert metrics["decay_violators_count"] == 2
    
    v0 = abs(weights["S0"]) - 0.10
    v1 = abs(weights["S1"]) - 0.10
    expected_max = max(v0, v1)
    
    assert metrics["max_decay_violation"] == pytest.approx(expected_max)
    assert weights["S0"] == pytest.approx(0.45)
    assert weights["S1"] == pytest.approx(0.45)
    # C should be 0.0 or heavily scaled down
