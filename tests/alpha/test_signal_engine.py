import pytest
import pandas as pd
from idx_alpha.alpha.signal_engine import SignalEngine
from idx_alpha.alpha.exceptions import AlphaValidationError

@pytest.fixture
def ranked_df():
    # 50 symbols to meet min_universe_size default
    symbols = [f"SYM_{i}" for i in range(50)]
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    
    # rank 1 to 50
    df['rank'] = range(1, 51)
    
    # rank is already sorted by RankingEngine. 
    # For top_bottom_n, head() gets the first rows.
    # For threshold, we assume it's z-score like.
    df['z_score'] = pd.Series(range(50, 0, -1), index=idx) / 10.0 # 5.0 down to 0.1
    return df

def test_top_bottom_n(ranked_df):
    eng = SignalEngine(method='top_bottom_n', max_long_count=10, max_short_count=10, min_universe_size=50)
    res = eng.signalize(ranked_df, 'rank')
    
    # Output domain restricted to -1, 0, 1
    assert set(res['signal'].unique()).issubset({-1, 0, 1})
    
    # Exact cardinalities
    assert (res['signal'] == 1).sum() == 10
    assert (res['signal'] == -1).sum() == 10

def test_threshold(ranked_df):
    eng = SignalEngine(method='threshold', max_long_count=10, max_short_count=10, min_universe_size=50, thresholds=(4.0, 1.1))
    # z_score has 11 items >= 4.0 (5.0 down to 4.0). Head(10) will pick 10.
    # z_score has 11 items <= 1.1 (1.1 down to 0.1). Tail(10) will pick 10.
    res = eng.signalize(ranked_df, 'z_score')
    
    assert (res['signal'] == 1).sum() == 10
    assert (res['signal'] == -1).sum() == 10

def test_threshold_insufficient_matches(ranked_df):
    eng = SignalEngine(method='threshold', max_long_count=10, max_short_count=10, min_universe_size=50, thresholds=(4.5, 0.5))
    # Only 6 items >= 4.5.
    with pytest.raises(AlphaValidationError, match="exact long count"):
        eng.signalize(ranked_df, 'z_score')

def test_quantile(ranked_df):
    eng = SignalEngine(method='quantile', max_long_count=10, max_short_count=10, min_universe_size=50, quantiles=(0.8, 0.2))
    # Top 20% of 50 = 10. Bottom 20% = 10.
    res = eng.signalize(ranked_df, 'z_score')
    
    assert (res['signal'] == 1).sum() == 10
    assert (res['signal'] == -1).sum() == 10

def test_insufficient_universe():
    symbols = [f"SYM_{i}" for i in range(40)]
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['rank'] = 1.0
    
    eng = SignalEngine(min_universe_size=50)
    with pytest.raises(AlphaValidationError, match="min_universe_size"):
        eng.signalize(df, 'rank')

def test_insufficient_candidates():
    symbols = [f"SYM_{i}" for i in range(50)]
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['rank'] = 1.0
    
    # Need 30 long + 30 short = 60 > 50
    eng = SignalEngine(max_long_count=30, max_short_count=30, min_universe_size=50)
    with pytest.raises(AlphaValidationError, match="available candidates"):
        eng.signalize(df, 'rank')

def test_unknown_method(ranked_df):
    eng = SignalEngine(method='unknown')
    with pytest.raises(ValueError, match="Unknown method"):
        eng.signalize(ranked_df, 'rank')

def test_empty_df():
    eng = SignalEngine()
    idx = pd.MultiIndex.from_product([[], []], names=['symbol', 'date'])
    res = eng.signalize(pd.DataFrame(index=idx))
    assert res.empty
