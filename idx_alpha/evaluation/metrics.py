import numpy as np
import pandas as pd

def calculate_coverage(signal: pd.DataFrame) -> pd.Series:
    """coverage_t = signal.notna().sum(axis=1) / universe_size"""
    return signal.notna().sum(axis=1) / len(signal.columns)

def calculate_rank_autocorr(signal: pd.DataFrame) -> pd.Series:
    """Autocorrelation of the ranked signal with its t-1 lag."""
    ranked = signal.rank(axis=1, pct=True)
    lagged = ranked.shift(1)
    return ranked.corrwith(lagged, axis=1, method="pearson")

def calculate_turnover(signal: pd.DataFrame) -> pd.Series:
    """Percentile Rank Absolute Deviation: universe-size independent turnover."""
    ranked = signal.rank(axis=1, pct=True)
    lagged = ranked.shift(1)
    return (ranked - lagged).abs().mean(axis=1)

def calculate_top_05_quantile_stability(signal: pd.DataFrame) -> pd.Series:
    """Top 0.05 quantile stability."""
    k = max(1, int(np.ceil(len(signal.columns) * 0.05)))
    
    ranks = signal.rank(axis=1, method='first', ascending=False)
    is_top = (ranks <= k)
    is_top = is_top & signal.notna()
    
    is_top_lag = is_top.shift(1).fillna(False)
    intersection = (is_top & is_top_lag).sum(axis=1)
    
    return intersection / k

def calculate_rank_ic(signal: pd.DataFrame, returns: pd.DataFrame) -> pd.Series:
    """
    Rank IC using Pearson correlation on ranked matrices.
    Pre-ranks signal and returns cross-sectionally.
    """
    ranked_signal = signal.rank(axis=1, pct=True)
    ranked_returns = returns.rank(axis=1, pct=True)
    return ranked_signal.corrwith(ranked_returns, axis=1, method="pearson")
