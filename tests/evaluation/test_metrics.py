import pytest
import numpy as np
import pandas as pd
from idx_alpha.evaluation.metrics import (
    calculate_coverage,
    calculate_rank_autocorr,
    calculate_turnover,
    calculate_top_05_quantile_stability,
    calculate_rank_ic
)

def test_calculate_coverage():
    signal = pd.DataFrame({
        "A": [1.0, np.nan, 3.0],
        "B": [1.0, 2.0, np.nan],
        "C": [np.nan, np.nan, np.nan]
    })
    
    cov = calculate_coverage(signal)
    
    assert len(cov) == 3
    assert cov.iloc[0] == 2 / 3
    assert cov.iloc[1] == 1 / 3
    assert cov.iloc[2] == 1 / 3

def test_calculate_rank_autocorr():
    signal = pd.DataFrame({
        "A": [10.0, 20.0, 10.0],
        "B": [20.0, 10.0, 20.0],
        "C": [30.0, 30.0, 15.0]
    })
    
    autocorr = calculate_rank_autocorr(signal)
    
    # Day 0: ranks A=1, B=2, C=3 (pct: 0.33, 0.66, 1.0)
    # Day 1: ranks A=2, B=1, C=3
    # Day 2: ranks A=1, B=3, C=2
    
    assert pd.isna(autocorr.iloc[0]) # Lag 1 is NaN
    assert autocorr.iloc[1] == pytest.approx(0.5, abs=0.01) # corr([1,2,3], [2,1,3])
    assert autocorr.iloc[2] == pytest.approx(-0.5, abs=0.01) # corr([2,1,3], [1,3,2])

def test_calculate_turnover():
    signal = pd.DataFrame({
        "A": [10.0, 20.0, 10.0],
        "B": [20.0, 10.0, 20.0],
        "C": [30.0, 30.0, 15.0]
    })
    
    turnover = calculate_turnover(signal)
    
    # Ranks Pct Day 0: A=1/3, B=2/3, C=1
    # Ranks Pct Day 1: A=2/3, B=1/3, C=1
    # Diff Day 1: A: |1/3|, B: |-1/3|, C: 0. Mean = 2/9 = 0.222
    
    assert pd.isna(turnover.iloc[0])
    assert turnover.iloc[1] == pytest.approx(0.2222, abs=0.01)

def test_calculate_top_05_quantile_stability():
    # We need 20 items to have 1 item in top 5%
    cols = [f"S{i}" for i in range(20)]
    signal = pd.DataFrame(np.random.randn(3, 20), columns=cols)
    
    # Force day 0 top to be S0
    signal.loc[0, "S0"] = 100.0
    
    # Force day 1 top to be S0
    signal.loc[1, "S0"] = 100.0
    
    # Force day 2 top to be S1
    signal.loc[2, "S1"] = 100.0
    
    stability = calculate_top_05_quantile_stability(signal)
    
    # Day 0 has no lag, so intersection = 0
    assert stability.iloc[0] == 0.0
    
    # Day 1: S0 is top in day 0 and day 1 -> intersection 1 / k(1) = 1.0
    assert stability.iloc[1] == 1.0
    
    # Day 2: S0 top in day 1, S1 top in day 2 -> intersection 0
    assert stability.iloc[2] == 0.0

def test_calculate_rank_ic():
    signal = pd.DataFrame({
        "A": [1.0, 2.0, 3.0],
        "B": [2.0, 1.0, 2.0],
        "C": [3.0, 3.0, 1.0]
    })
    returns = pd.DataFrame({
        "A": [0.01, 0.05, 0.10],
        "B": [0.02, -0.01, 0.05],
        "C": [0.05, 0.10, -0.05]
    })
    
    ic = calculate_rank_ic(signal, returns)
    
    # Day 0: 
    # Sig rank: A=1, B=2, C=3
    # Ret rank: A=1, B=2, C=3
    # IC = 1.0
    assert ic.iloc[0] == pytest.approx(1.0, abs=0.01)
    
    # Day 1:
    # Sig rank: A=2, B=1, C=3
    # Ret rank: A=2, B=1, C=3
    # IC = 1.0
    assert ic.iloc[1] == pytest.approx(1.0, abs=0.01)
    
    # Day 2:
    # Sig rank: A=3, B=2, C=1
    # Ret rank: A=3, B=2, C=1
    # IC = 1.0
    assert ic.iloc[2] == pytest.approx(1.0, abs=0.01)
