import pandas as pd

from idx_alpha.providers.interfaces import ProviderClient
from idx_alpha.market_data.store import MarketDataStore
from idx_alpha.market_data.models import MarketDataRequest
from idx_alpha.market_data.exceptions import VendorFetchError, DataValidationError

class MarketDataService:
    def __init__(self, store: MarketDataStore, client: ProviderClient):
        self.store = store
        self.client = client

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Converts vendor-specific columns to canonical names."""
        # Convert columns to lowercase and map
        col_map = {
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "adj close": "adjusted_close",
            "volume": "volume"
        }
        
        # Reset index if date is the index
        if df.index.name and df.index.name.lower() == "date":
            df = df.reset_index()
            
        # Lowercase columns for matching
        df.columns = [str(c).lower() for c in df.columns]
        
        # Rename based on map
        df = df.rename(columns=col_map)
        
        # Ensure 'date' column exists
        if "date" not in df.columns:
            raise DataValidationError("Missing 'date' column after standardization.")
            
        required_cols = ["date", "open", "high", "low", "close", "adjusted_close", "volume"]
        
        # Fill missing required columns
        if "adjusted_close" not in df.columns and "close" in df.columns:
            df["adjusted_close"] = df["close"]
            
        for col in required_cols:
            if col not in df.columns:
                df[col] = 0.0
                
        # Return only required columns
        return df[required_cols]

    def fetch_historical_prices(self, symbol: str, start_date: str, end_date: str, resolution: str = "1d") -> pd.DataFrame:
        """Fetches standardized historical prices, utilizing the deterministic cache."""
        request = MarketDataRequest(
            provider_id=self.client.provider_id(),
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            resolution=resolution
        )
        
        cache_key = request.generate_cache_key()
        cached_df = self.store.load_prices(cache_key)
        
        if cached_df is not None:
            return cached_df
            
        # Fetch from provider
        try:
            # Type ignore since interface doesn't officially define this yet
            raw_df = self.client.fetch_raw_historical_prices(symbol, start_date, end_date)  # type: ignore
        except Exception as e:
            raise VendorFetchError(f"Failed to fetch data for {symbol}: {e}")
            
        if raw_df is None or raw_df.empty:
            raise VendorFetchError(f"Provider returned empty data for {symbol}.")
            
        standard_df = self._standardize_columns(raw_df)
        
        # Save to cache
        self.store.save_prices(cache_key, standard_df)
        
        return standard_df
