import pytest
import pandas as pd
import numpy as np
import yaml
import pathlib
from datetime import datetime, timezone

from idx_alpha.data.validation_engine import ValidationEngine

# --- Config Fixtures ---

@pytest.fixture(scope="module")
def valid_config() -> dict:
    return {
        "validation": {
            "ohlcv": {
                "max_zero_volume_days_error": 3,
                "max_flat_price_days_warning": 3
            },
            "fundamental": {
                "fundamental_max_staleness_days": 90
            },
            "macro": {
                "macro_max_staleness_days": 5
            }
        }
    }

@pytest.fixture
def invalid_config() -> dict:
    return {
        "validation": {
            "ohlcv": {
                "max_zero_volume_days_error": 50,  # Out of range, e.g. < 30
                "max_flat_price_days_warning": 3
            },
            "fundamental": {"fundamental_max_staleness_days": 90},
            "macro": {"macro_max_staleness_days": 5}
        }
    }

@pytest.fixture
def missing_key_config() -> dict:
    return {
        "validation": {
            "ohlcv": {
                "max_flat_price_days_warning": 3
            },
            "fundamental": {"fundamental_max_staleness_days": 90},
            "macro": {"macro_max_staleness_days": 5}
        }
    }

@pytest.fixture
def wrong_type_config() -> dict:
    return {
        "validation": {
            "ohlcv": {
                "max_zero_volume_days_error": "abc",
                "max_flat_price_days_warning": 3
            },
            "fundamental": {"fundamental_max_staleness_days": 90},
            "macro": {"macro_max_staleness_days": 5}
        }
    }

# --- DataFrame Fixtures ---

@pytest.fixture
def valid_ohlcv_df():
    dates = pd.date_range("2026-01-01", periods=20, freq="B")
    symbols = ["BBCA", "GOTO"]
    
    idx = pd.MultiIndex.from_product([symbols, dates], names=["symbol", "date"])
    
    df = pd.DataFrame(index=idx)
    df["open"] = 100.0
    df["high"] = 110.0
    df["low"] = 90.0
    df["close"] = 105.0
    df["volume"] = 1000.0
    
    # Must be sorted by (symbol, date)
    df = df.sort_index(level=["symbol", "date"])
    return df

@pytest.fixture
def empty_ohlcv_df():
    idx = pd.MultiIndex.from_arrays([[], []], names=["symbol", "date"])
    df = pd.DataFrame(index=idx, columns=["open", "high", "low", "close", "volume"])
    return df

@pytest.fixture
def unsorted_ohlcv_df(valid_ohlcv_df):
    return valid_ohlcv_df.sort_index(level="date", ascending=False)

@pytest.fixture
def duplicate_index_ohlcv_df(valid_ohlcv_df):
    df = pd.concat([valid_ohlcv_df, valid_ohlcv_df.iloc[[0]]])
    return df.sort_index(level=["symbol", "date"])

@pytest.fixture
def valid_fundamental_df():
    dates = pd.date_range("2026-01-01", periods=100, freq="D")
    symbols = ["BBCA", "GOTO"]
    idx = pd.MultiIndex.from_product([symbols, dates], names=["symbol", "date"])
    
    df = pd.DataFrame(index=idx)
    df["pbv"] = 1.5
    df["roe"] = 0.15
    df["eps"] = 200.0
    df = df.sort_index(level=["symbol", "date"])
    return df

@pytest.fixture
def valid_macro_df():
    dates = pd.date_range("2026-01-01", periods=10, freq="D")
    df = pd.DataFrame(index=dates)
    df.index.name = "date"
    df["coal_price"] = 100.0
    df["nickel_price"] = 15000.0
    df["usd_idr"] = 15000.0
    return df

# --- Engine Fixture ---

@pytest.fixture
def validation_engine(valid_config, tmp_path):
    config_path = tmp_path / "base.yaml"
    with open(config_path, "w") as f:
        yaml.dump(valid_config, f)
        
    return ValidationEngine(str(config_path))

# --- Mutation Helpers ---

def inject_forward_fill_sequence(df: pd.DataFrame, symbol: str, duration_days: int):
    # Mutate the last N days of the symbol
    mask = df.index.get_level_values("symbol") == symbol
    subset = df[mask].iloc[-duration_days:]
    
    for dt in subset.index.get_level_values("date"):
        df.loc[(symbol, dt), "close"] = df.loc[(symbol, dt), "close"]  # Ensure diff = 0
        df.loc[(symbol, dt), "volume"] = 0.0

def inject_flat_price_sequence(df: pd.DataFrame, symbol: str, duration_days: int):
    mask = df.index.get_level_values("symbol") == symbol
    subset = df[mask].iloc[-duration_days:]
    
    for dt in subset.index.get_level_values("date"):
        val = df.loc[(symbol, dt), "close"]
        df.loc[(symbol, dt), "open"] = val
        df.loc[(symbol, dt), "high"] = val
        df.loc[(symbol, dt), "low"] = val
        df.loc[(symbol, dt), "volume"] = 1000.0  # Not a zero volume day

def inject_staleness(df: pd.DataFrame, feature: str, days_stale: int):
    # Replace the last N calendar dates with NaN
    # For multi-index (Fundamental), we do it for all symbols or one.
    if "symbol" in df.index.names:
        # Get all dates and symbols
        dates = df.index.get_level_values("date").unique().sort_values()
        stale_dates = dates[-days_stale:]
        for dt in stale_dates:
            for sym in df.index.get_level_values("symbol").unique():
                df.loc[(sym, dt), feature] = np.nan
    else:
        # Macro
        dates = df.index.sort_values()
        stale_dates = dates[-days_stale:]
        df.loc[stale_dates, feature] = np.nan

def inject_schema_type_violation(df: pd.DataFrame, column: str):
    df[column] = df[column].astype(str)

def inject_duplicate_index(df: pd.DataFrame):
    return pd.concat([df, df.iloc[[0]]]).sort_index(level=["symbol", "date"] if "symbol" in df.index.names else "date")

def inject_unsorted_dates(df: pd.DataFrame):
    if "symbol" in df.index.names:
        return df.sort_index(level="date", ascending=False)
    return df.sort_index(ascending=False)
