import pytest
import pandas as pd
from idx_alpha.alpha.universe_builder import UniverseBuilder, generate_config_hash
from idx_alpha.alpha.models import UniverseDefinition

@pytest.fixture
def sample_df():
    # MultiIndex (symbol, date)
    symbols = ['A', 'B', 'C', 'D']
    dates = ['2026-01-01', '2026-01-02']
    idx = pd.MultiIndex.from_product([symbols, dates], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['volume'] = [100, 200, 50, 150, 300, 400, 10, 20]
    df['close'] = [10.0, 10.0, 10.0, 10.0, 20.0, 20.0, 20.0, 20.0]
    return df

def test_top_n_liquidity(sample_df):
    params = {"n": 2}
    config_hash = generate_config_hash(params)
    ud = UniverseDefinition("test", "1.0", "top_n_liquidity", params, "hash", config_hash)
    
    ub = UniverseBuilder()
    res = ub.filter(sample_df, ud)
    
    # On 2026-01-01, volumes: A:100, B:50, C:300, D:10. Top 2 are C (300) and A (100).
    # Wait, the volumes defined above are:
    # A, 01-01: 100
    # A, 01-02: 200
    # B, 01-01: 50
    # B, 01-02: 150
    # C, 01-01: 300
    # C, 01-02: 400
    # D, 01-01: 10
    # D, 01-02: 20
    # Top 2 on 01-01: C (300), A (100)
    # Top 2 on 01-02: C (400), A (200)
    assert len(res) == 4
    assert set(res.index.get_level_values('symbol')) == {'A', 'C'}

def test_min_volume(sample_df):
    params = {"min_volume": 150}
    config_hash = generate_config_hash(params)
    ud = UniverseDefinition("test", "1.0", "min_volume", params, "hash", config_hash)
    
    ub = UniverseBuilder()
    res = ub.filter(sample_df, ud)
    # A (200), B (150), C (300), C (400)
    assert len(res) == 4

def test_min_price(sample_df):
    params = {"min_price": 15.0}
    config_hash = generate_config_hash(params)
    ud = UniverseDefinition("test", "1.0", "min_price", params, "hash", config_hash)
    
    ub = UniverseBuilder()
    res = ub.filter(sample_df, ud)
    # C and D have close=20.0 on both 01-01 and 01-02
    assert len(res) == 4
    assert set(res.index.get_level_values('symbol')) == {'C', 'D'}

def test_unknown_method(sample_df):
    params = {}
    config_hash = generate_config_hash(params)
    ud = UniverseDefinition("test", "1.0", "unknown", params, "hash", config_hash)
    
    ub = UniverseBuilder()
    with pytest.raises(ValueError, match="Unknown selection method"):
        ub.filter(sample_df, ud)

def test_config_hash_mismatch(sample_df):
    params = {"n": 2}
    ud = UniverseDefinition("test", "1.0", "top_n_liquidity", params, "hash", "bad_hash")
    
    ub = UniverseBuilder()
    with pytest.raises(ValueError, match="Config hash mismatch"):
        ub.filter(sample_df, ud)

def test_top_n_liquidity_missing_volume():
    symbols = ['A', 'B']
    dates = ['2026-01-01']
    idx = pd.MultiIndex.from_product([symbols, dates], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx) # no volume
    
    params = {"n": 2}
    config_hash = generate_config_hash(params)
    ud = UniverseDefinition("test", "1.0", "top_n_liquidity", params, "hash", config_hash)
    
    ub = UniverseBuilder()
    with pytest.raises(ValueError, match="must contain 'volume'"):
        ub.filter(df, ud)
