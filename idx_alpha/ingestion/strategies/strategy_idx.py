from typing import Tuple, Dict, Any
import pandas as pd
import numpy as np
from idx_alpha.ingestion.interfaces import ProviderStrategy
from idx_alpha.ingestion.exceptions import SchemaDriftError

class IdxV1Strategy(ProviderStrategy):
    """Parses official IDX JSON payloads into Sprint 0 normalized OHLCV MultiIndex DataFrames."""
    
    @property
    def version(self) -> str:
        return "1.0.0"

    def format_request(self, start_date: str, end_date: str) -> Tuple[str, Dict[str, Any]]:
        # Map to hypothetical IDX v1 endpoint and params
        # Real implementation would match exact IDX API spec
        endpoint = "/api/v1/market/ohlcv"
        params = {
            "fromDate": start_date,
            "toDate": end_date
        }
        return endpoint, params

    def parse_response(self, raw_payload: Dict[str, Any]) -> pd.DataFrame:
        try:
            results = raw_payload["results"]
        except KeyError:
            raise SchemaDriftError("Missing 'results' key in IDX payload root")

        if not results:
            # Return empty dataframe with exact contract schema
            index = pd.MultiIndex.from_arrays([[], []], names=["symbol", "date"])
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"], index=index).astype(float)

        rows = []
        for row in results:
            try:
                symbol = str(row["Ticker"])
                date_str = str(row["Date"])
                
                # Prices
                open_p = float(row["OpenPrice"]) if row.get("OpenPrice") is not None else np.nan
                high_p = float(row["HighPrice"]) if row.get("HighPrice") is not None else np.nan
                low_p = float(row["LowPrice"]) if row.get("LowPrice") is not None else np.nan
                close_p = float(row["ClosePrice"]) if row.get("ClosePrice") is not None else np.nan
                
                # Volume mapped to NaN if null, not 0
                volume = float(row["Volume"]) if row.get("Volume") is not None else np.nan
                
                rows.append({
                    "symbol": symbol,
                    "date": date_str,
                    "open": open_p,
                    "high": high_p,
                    "low": low_p,
                    "close": close_p,
                    "volume": volume
                })
            except (KeyError, ValueError) as e:
                raise SchemaDriftError(f"Missing or malformed expected key in IDX row: {e}")
                
        df = pd.DataFrame(rows)
        
        # Datetime conversion and UTC localization
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        if df["date"].isnull().any():
            raise SchemaDriftError("Malformed date strings encountered in IDX payload")
            
        if df["date"].dt.tz is None:
            df["date"] = df["date"].dt.tz_localize("UTC")
        else:
            df["date"] = df["date"].dt.tz_convert("UTC")
            
        # MultiIndex creation
        df.set_index(["symbol", "date"], inplace=True)
        
        # Explicit type casting
        df = df.astype("float64")
        
        # Ordering
        df.sort_index(inplace=True)
        
        # Column order enforcement
        df = df[["open", "high", "low", "close", "volume"]]
        
        return df
