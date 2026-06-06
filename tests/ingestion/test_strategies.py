import pytest
import numpy as np
import pandas as pd
from idx_alpha.ingestion.strategies.strategy_idx import IdxV1Strategy
from idx_alpha.ingestion.strategies.strategy_yahoo import YahooFinanceStrategy
from idx_alpha.ingestion.exceptions import SchemaDriftError

def test_idx_strategy_valid():
    strat = IdxV1Strategy()
    payload = {
        "results": [
            {
                "Ticker": "BBCA",
                "Date": "2026-06-04",
                "OpenPrice": 10000,
                "HighPrice": 10100,
                "LowPrice": 9900,
                "ClosePrice": 10050,
                "Volume": 1000000
            },
            {
                "Ticker": "BBCA",
                "Date": "2026-06-05",
                "OpenPrice": 10050,
                "HighPrice": 10200,
                "LowPrice": 10000,
                "ClosePrice": 10150,
                "Volume": None # Missing volume maps to NaN
            }
        ]
    }
    df = strat.parse_response(payload)
    assert isinstance(df.index, pd.MultiIndex)
    assert df.index.names == ["symbol", "date"]
    assert len(df) == 2
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.dtypes["volume"] == "float64"
    assert np.isnan(df.loc[("BBCA", pd.Timestamp("2026-06-05", tz="UTC")), "volume"])

def test_idx_strategy_schema_drift():
    strat = IdxV1Strategy()
    payload = {"wrong_key": []}
    with pytest.raises(SchemaDriftError):
        strat.parse_response(payload)

def test_yahoo_strategy_valid():
    strat = YahooFinanceStrategy()
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "BBCA.JK"},
                    "timestamp": [1717459200, 1717545600],
                    "indicators": {
                        "quote": [
                            {
                                "open": [10000.0, 10050.0],
                                "high": [10100.0, 10200.0],
                                "low": [9900.0, 10000.0],
                                "close": [10050.0, 10150.0],
                                "volume": [1000000, None]
                            }
                        ]
                    }
                }
            ]
        }
    }
    df = strat.parse_response(payload)
    assert isinstance(df.index, pd.MultiIndex)
    assert df.index.names == ["symbol", "date"]
    assert len(df) == 2
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.dtypes["volume"] == "float64"
    # 1717545600 is 2024-06-05 00:00:00 UTC (example)
    assert np.isnan(df.iloc[1]["volume"])

def test_yahoo_strategy_schema_drift():
    strat = YahooFinanceStrategy()
    payload = {"chart": {"result": [{"meta": {"symbol": "BBCA.JK"}, "timestamp": [1]}]}} # Missing indicators
    with pytest.raises(SchemaDriftError):
        strat.parse_response(payload)

def test_idx_format_request():
    strat = IdxV1Strategy()
    assert strat.version == "1.0.0"
    endpoint, params = strat.format_request("2026-06-01", "2026-06-02")
    assert endpoint == "/api/v1/market/ohlcv"
    assert params["fromDate"] == "2026-06-01"
    assert params["toDate"] == "2026-06-02"

def test_yahoo_format_request():
    strat = YahooFinanceStrategy()
    assert strat.version == "1.0.0"
    endpoint, params = strat.format_request("2026-06-01", "2026-06-02")
    assert endpoint == "/v8/finance/chart/"
    assert "period1" in params
    assert "period2" in params

def test_idx_empty_results():
    strat = IdxV1Strategy()
    payload = {"results": []}
    df = strat.parse_response(payload)
    assert len(df) == 0
    assert isinstance(df.index, pd.MultiIndex)
    assert df.index.names == ["symbol", "date"]

def test_yahoo_mismatched_arrays():
    strat = YahooFinanceStrategy()
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "BBCA.JK"},
                    "timestamp": [1717459200, 1717545600],
                    "indicators": {
                        "quote": [
                            {
                                "open": [10000.0], # Mismatched length (1 instead of 2)
                                "high": [10100.0, 10200.0],
                                "low": [9900.0, 10000.0],
                                "close": [10050.0, 10150.0],
                                "volume": [1000000, 2000000]
                            }
                        ]
                    }
                }
            ]
        }
    }
    with pytest.raises(SchemaDriftError, match="Mismatched array lengths"):
        strat.parse_response(payload)

def test_yahoo_empty_timestamps():
    strat = YahooFinanceStrategy()
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "BBCA.JK"},
                    "timestamp": [] # Empty array
                }
            ]
        }
    }
    df = strat.parse_response(payload)
    assert len(df) == 0
    assert isinstance(df.index, pd.MultiIndex)
