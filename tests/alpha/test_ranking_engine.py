import pytest
import pandas as pd
import numpy as np
from idx_alpha.alpha.ranking_engine import RankingEngine, _hash_tiebreaker

@pytest.fixture
def tied_df():
    symbols = [f"SYM_{i}" for i in range(100)]
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    # 100% of symbols have identical alpha score
    df['alpha'] = 1.0
    return df

def test_ranking_reproducibility(tied_df):
    engine = RankingEngine(method='long_only', tie_handling='hash')
    
    # Execute twice
    res1 = engine.rank(tied_df, 'alpha')
    res2 = engine.rank(tied_df, 'alpha')
    
    # Must pass check_exact=True
    pd.testing.assert_frame_equal(res1, res2, check_exact=True)

def test_ranking_methods():
    symbols = ['A', 'B', 'C', 'D']
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    # A=4, B=3, C=2, D=1
    df['alpha'] = [4.0, 3.0, 2.0, 1.0]

    # long_only: 1, 2, 3, 4
    eng_lo = RankingEngine(method='long_only')
    res = eng_lo.rank(df, 'alpha')
    assert res.loc[('A', '2026-01-01'), 'rank'] == 1
    assert res.loc[('D', '2026-01-01'), 'rank'] == 4

    # percentile: 1.0, 0.66, 0.33, 0.0
    eng_p = RankingEngine(method='percentile')
    res = eng_p.rank(df, 'alpha')
    assert res.loc[('A', '2026-01-01'), 'rank'] == 1.0
    assert res.loc[('D', '2026-01-01'), 'rank'] == 0.0

    # long_short: 1.0, 0.33, -0.33, -1.0
    eng_ls = RankingEngine(method='long_short')
    res = eng_ls.rank(df, 'alpha')
    assert res.loc[('A', '2026-01-01'), 'rank'] == 1.0
    assert res.loc[('D', '2026-01-01'), 'rank'] == -1.0

    # z_score
    eng_z = RankingEngine(method='z_score')
    res = eng_z.rank(df, 'alpha')
    # mean=2.5, std=1.29. (4-2.5)/1.29 > 0
    assert res.loc[('A', '2026-01-01'), 'rank'] > 0
    assert res.loc[('D', '2026-01-01'), 'rank'] < 0

def test_nan_exclusion():
    symbols = ['A', 'B']
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['alpha'] = [1.0, np.nan]
    
    eng = RankingEngine(method='long_only')
    res = eng.rank(df, 'alpha')
    
    assert len(res) == 1
    assert 'A' in res.index.get_level_values('symbol')

def test_single_element():
    idx = pd.MultiIndex.from_product([['A'], ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['alpha'] = [1.0]
    
    res = RankingEngine(method='percentile').rank(df, 'alpha')
    assert res.iloc[0]['rank'] == 0.5
    
    res = RankingEngine(method='long_short').rank(df, 'alpha')
    assert res.iloc[0]['rank'] == 0.0

    res = RankingEngine(method='z_score').rank(df, 'alpha')
    assert res.iloc[0]['rank'] == 0.0

def test_unsupported_tie_handling():
    idx = pd.MultiIndex.from_product([['A'], ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame({'alpha': [1.0]}, index=idx)
    with pytest.raises(ValueError, match="Unsupported tie handling"):
        RankingEngine(tie_handling='average').rank(df, 'alpha')

def test_unsupported_method():
    symbols = ['A', 'B']
    idx = pd.MultiIndex.from_product([symbols, ['2026-01-01']], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['alpha'] = [1.0, 2.0]
    with pytest.raises(ValueError, match="Unknown method"):
        RankingEngine(method='fake').rank(df, 'alpha')
