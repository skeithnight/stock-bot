import pytest
import pandas as pd
import numpy as np

from idx_alpha.portfolio.models import ConstraintConfig
from idx_alpha.portfolio.constraints import ConstraintEngine

@pytest.fixture
def config():
    return ConstraintConfig(
        max_position=0.10,
        max_turnover=0.05,
        gross_leverage=1.0
    )

@pytest.fixture
def engine(config):
    return ConstraintEngine(config)

def test_apply_turnover_clamp(engine):
    prev_weights = pd.Series([0.10, -0.05], index=["A", "B"])
    # A wants to jump to 0.20 (delta 0.10) -> clamped to 0.15
    # B wants to jump to -0.15 (delta -0.10) -> clamped to -0.10
    # C is new, wants to jump to 0.10 -> clamped to 0.05
    target_weights = pd.Series([0.20, -0.15, 0.10], index=["A", "B", "C"])
    
    clamped = engine.apply_turnover_clamp(target_weights, prev_weights)
    
    assert clamped["A"] == pytest.approx(0.15)
    assert clamped["B"] == pytest.approx(-0.10)
    assert clamped["C"] == pytest.approx(0.05)

def test_apply_max_position_clip(engine):
    weights = pd.Series([0.15, -0.20, 0.05], index=["A", "B", "C"])
    
    clipped = engine.apply_max_position_clip(weights)
    
    assert clipped["A"] == pytest.approx(0.10)
    assert clipped["B"] == pytest.approx(-0.10)
    assert clipped["C"] == pytest.approx(0.05)

def test_apply_gross_exposure_normalization(engine):
    weights = pd.Series([0.5, 0.5, -0.5, -0.5], index=["A", "B", "C", "D"])
    # Gross exposure = 2.0. Target leverage = 1.0. Scale = 0.5.
    
    scaled = engine.apply_gross_exposure_normalization(weights)
    
    assert scaled["A"] == pytest.approx(0.25)
    assert scaled["B"] == pytest.approx(0.25)
    assert scaled["C"] == pytest.approx(-0.25)
    assert scaled["D"] == pytest.approx(-0.25)
    assert scaled.abs().sum() == pytest.approx(1.0)

def test_apply_gross_exposure_normalization_zero_weights(engine):
    weights = pd.Series([0.0, 0.0], index=["A", "B"])
    
    scaled = engine.apply_gross_exposure_normalization(weights)
    
    assert scaled["A"] == pytest.approx(0.0)
    assert scaled["B"] == pytest.approx(0.0)
