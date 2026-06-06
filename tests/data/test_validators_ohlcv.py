import pytest
import pandas as pd
from idx_alpha.data.validators import OHLCVValidator
from tests.data.conftest import inject_forward_fill_sequence, inject_flat_price_sequence

@pytest.fixture
def ohlcv_validator(valid_config):
    return OHLCVValidator(valid_config)

@pytest.mark.parametrize("rule_name,mutate_func", [
    ("high_gte_open", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'high'].__setitem__(df.index[0], df.loc[df.index[0], 'open'] - 10.0)),
    ("high_gte_close", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'high'].__setitem__(df.index[0], df.loc[df.index[0], 'close'] - 10.0)),
    ("high_gte_low", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'high'].__setitem__(df.index[0], df.loc[df.index[0], 'low'] - 10.0)),
    ("low_lte_open", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'low'].__setitem__(df.index[0], df.loc[df.index[0], 'open'] + 10.0)),
    ("low_lte_close", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'low'].__setitem__(df.index[0], df.loc[df.index[0], 'close'] + 10.0)),
    ("volume_gte_zero", lambda df: df.loc[(df.index.get_level_values('symbol') == 'BBCA')[0], 'volume'].__setitem__(df.index[0], -10.0)),
])
def test_consistency_rules_isolated(ohlcv_validator, valid_ohlcv_df, rule_name, mutate_func):
    # This parametrization tests each rule isolated. We mutate manually.
    df = valid_ohlcv_df.copy()
    
    # Simpler mutation logic to avoid indexing issues
    sym = 'BBCA'
    dt = df.index.get_level_values('date')[0]
    
    # Reset to perfectly flat to avoid cascading rule violations
    df.loc[(sym, dt), 'open'] = 100.0
    df.loc[(sym, dt), 'high'] = 100.0
    df.loc[(sym, dt), 'low'] = 100.0
    df.loc[(sym, dt), 'close'] = 100.0
    df.loc[(sym, dt), 'volume'] = 1000.0

    if rule_name == "high_gte_open":
        df.loc[(sym, dt), 'open'] = 110.0
    elif rule_name == "high_gte_close":
        df.loc[(sym, dt), 'close'] = 110.0
    elif rule_name == "high_gte_low":
        df.loc[(sym, dt), 'low'] = 110.0
    elif rule_name == "low_lte_open":
        df.loc[(sym, dt), 'open'] = 90.0
    elif rule_name == "low_lte_close":
        df.loc[(sym, dt), 'close'] = 90.0
    elif rule_name == "volume_gte_zero":
        df.loc[(sym, dt), 'volume'] = -10.0

    exceptions, warnings = ohlcv_validator.validate(df)
    assert len(exceptions) >= 1
    assert any(e.payload["rule"] == rule_name for e in exceptions)

def test_all_six_consistency_rules(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    sym = 'BBCA'
    dt = df.index.get_level_values('date')[0]
    
    df.loc[(sym, dt), 'high'] = df.loc[(sym, dt), 'open'] - 10.0
    df.loc[(sym, dt), 'high'] = min(df.loc[(sym, dt), 'high'], df.loc[(sym, dt), 'close'] - 10.0)
    df.loc[(sym, dt), 'high'] = min(df.loc[(sym, dt), 'high'], df.loc[(sym, dt), 'low'] - 10.0)
    
    df.loc[(sym, dt), 'low'] = df.loc[(sym, dt), 'open'] + 10.0
    df.loc[(sym, dt), 'low'] = max(df.loc[(sym, dt), 'low'], df.loc[(sym, dt), 'close'] + 10.0)
    
    df.loc[(sym, dt), 'volume'] = -10.0
    
    exceptions, warnings = ohlcv_validator.validate(df)
    # At least 3 rules must trigger (due to logic overrides above, all 6 may not be mathematically possible simultaneously exactly, but let's check exact count)
    # The actual implementation independently checks each column comparison.
    # Since open, close, low, high, vol are decoupled in the conditions, we can trigger all 6.
    assert len(exceptions) == 6

# --- Forward Fill Tests ---

def test_forward_fill_below_threshold(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_forward_fill_sequence(df, 'BBCA', 2)
    exceptions, warnings = ohlcv_validator.validate(df)
    assert len([e for e in exceptions if e.payload.get("rule") != "volume_gte_zero"]) == 0

def test_forward_fill_exact_threshold_pending(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_forward_fill_sequence(df, 'BBCA', 3)
    exceptions, warnings = ohlcv_validator.validate(df)
    
    ffill_ex = [e for e in exceptions if getattr(e, "payload", {}).get("total_violations") is not None]
    # Architecture neutral: wait for > vs >= freeze
    assert len(ffill_ex) in [0, 1]

def test_forward_fill_above_threshold(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_forward_fill_sequence(df, 'BBCA', 4)
    exceptions, warnings = ohlcv_validator.validate(df)
    ffill_ex = [e for e in exceptions if getattr(e, "payload", {}).get("total_violations") is not None]
    assert len(ffill_ex) == 1
    assert "BBCA" in ffill_ex[0].payload["affected_symbols"]

def test_forward_fill_multiple_symbols(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_forward_fill_sequence(df, 'BBCA', 4)
    inject_forward_fill_sequence(df, 'GOTO', 4)
    exceptions, warnings = ohlcv_validator.validate(df)
    ffill_ex = [e for e in exceptions if getattr(e, "payload", {}).get("total_violations") is not None]
    assert len(ffill_ex) == 1
    assert "BBCA" in ffill_ex[0].payload["affected_symbols"]
    assert "GOTO" in ffill_ex[0].payload["affected_symbols"]

def test_forward_fill_reset_after_trade(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    sym = 'BBCA'
    dates = df.index.get_level_values("date").unique()
    
    # fill, fill, valid, fill, fill
    for i in [-5, -4, -2, -1]:
        dt = dates[i]
        df.loc[(sym, dt), 'close'] = df.loc[(sym, dates[i-1]), 'close']
        df.loc[(sym, dt), 'volume'] = 0.0
        
    exceptions, warnings = ohlcv_validator.validate(df)
    ffill_ex = [e for e in exceptions if getattr(e, "payload", {}).get("total_violations") is not None]
    assert len(ffill_ex) == 0

# --- Flat Price Tests ---

def test_flat_price_below_threshold(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_flat_price_sequence(df, 'BBCA', 2)
    exceptions, warnings = ohlcv_validator.validate(df)
    assert len(warnings) == 0

def test_flat_price_exact_threshold_pending(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_flat_price_sequence(df, 'BBCA', 3)
    exceptions, warnings = ohlcv_validator.validate(df)
    assert len(warnings) in [0, 1]

def test_flat_price_above_threshold(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    inject_flat_price_sequence(df, 'BBCA', 4)
    exceptions, warnings = ohlcv_validator.validate(df)
    assert len(warnings) == 1

def test_flat_price_interrupted_sequence(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    sym = 'BBCA'
    dates = df.index.get_level_values("date").unique()
    
    for i in [-5, -4, -2, -1]:
        dt = dates[i]
        val = df.loc[(sym, dt), 'close']
        df.loc[(sym, dt), 'open'] = val
        df.loc[(sym, dt), 'high'] = val
        df.loc[(sym, dt), 'low'] = val
        
    exceptions, warnings = ohlcv_validator.validate(df)
    assert len(warnings) == 0

# --- Runtime Proof ---

def test_ffill_pandas_index_alignment(ohlcv_validator, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    # Inject ffill on Symbol A
    inject_forward_fill_sequence(df, 'BBCA', 4)
    
    # Run logic
    exceptions, warnings = ohlcv_validator.validate(df)
    
    # Prove no reindex failure occurred (didn't crash)
    # Prove correct symbol attribution
    ffill_ex = [e for e in exceptions if getattr(e, "payload", {}).get("total_violations") is not None]
    assert len(ffill_ex) == 1
    assert "BBCA" in ffill_ex[0].payload["affected_symbols"]
    assert "GOTO" not in ffill_ex[0].payload["affected_symbols"]
