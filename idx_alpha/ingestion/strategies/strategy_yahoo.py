from typing import Tuple, Dict, Any
import pandas as pd
import numpy as np
from idx_alpha.ingestion.interfaces import ProviderStrategy
from idx_alpha.ingestion.exceptions import SchemaDriftError

class YahooFinanceStrategy(ProviderStrategy):
    """Parses Yahoo Finance JSON payloads into Sprint 0 normalized OHLCV MultiIndex DataFrames."""
    
    @property
    def version(self) -> str:
        return "1.0.0"

    def format_request(self, start_date: str, end_date: str) -> Tuple[str, Dict[str, Any]]:
        # Convert YYYY-MM-DD to unix timestamps
        start_ts = int(pd.Timestamp(start_date).timestamp())
        end_ts = int(pd.Timestamp(end_date).timestamp())
        
        # Hypothetical YF endpoint mapping for a single ticker fetch
        endpoint = "/v8/finance/chart/"
        params = {
            "period1": start_ts,
            "period2": end_ts,
            "interval": "1d"
        }
        return endpoint, params

    def parse_response(self, raw_payload: Dict[str, Any]) -> pd.DataFrame:
        try:
            result = raw_payload["chart"]["result"][0]
        except (KeyError, IndexError, TypeError):
            raise SchemaDriftError("Missing 'chart.result' in Yahoo Finance payload")

        try:
            meta = result["meta"]
            symbol = str(meta["symbol"])
            
            timestamps = result.get("timestamp", [])
            if not timestamps:
                # Return empty frame
                index = pd.MultiIndex.from_arrays([[], []], names=["symbol", "date"])
                return pd.DataFrame(columns=["open", "high", "low", "close", "volume"], index=index).astype(float)
                
            quote = result["indicators"]["quote"][0]
            
            opens = quote.get("open", [np.nan] * len(timestamps))
            highs = quote.get("high", [np.nan] * len(timestamps))
            lows = quote.get("low", [np.nan] * len(timestamps))
            closes = quote.get("close", [np.nan] * len(timestamps))
            volumes = quote.get("volume", [np.nan] * len(timestamps))
            
        except (KeyError, IndexError, TypeError) as e:
            raise SchemaDriftError(f"Malformed quote object in Yahoo Finance payload: {e}")

        # Ensure lengths match
        if not (len(timestamps) == len(opens) == len(highs) == len(lows) == len(closes) == len(volumes)):
            raise SchemaDriftError("Mismatched array lengths in Yahoo Finance quote objects")

        df = pd.DataFrame({
            "symbol": symbol,
            "date": timestamps,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes
        })
        
        # Convert nulls to NaN properly (YF sometimes returns None in the arrays)
        df.fillna(np.nan, inplace=True)
        
        # Datetime conversion (Unix timestamp)
        df["date"] = pd.to_datetime(df["date"], unit="s", errors="coerce")
        if df["date"].isnull().any():
            raise SchemaDriftError("Malformed timestamp integers encountered in YF payload")
            
        # UTC Localization
        df["date"] = df["date"].dt.tz_localize("UTC")
            
        # MultiIndex creation
        df.set_index(["symbol", "date"], inplace=True)
        
        # Explicit type casting
        df = df.astype("float64")
        
        # Ordering
        df.sort_index(inplace=True)
        
        # Column order enforcement
        df = df[["open", "high", "low", "close", "volume"]]
        
        return df
