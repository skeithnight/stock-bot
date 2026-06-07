import os
from typing import Optional
import pandas as pd

from idx_alpha.market_data.exceptions import CacheError

class MarketDataStore:
    def __init__(self, base_path: str):
        self.base_path = base_path
        os.makedirs(self.base_path, exist_ok=True)

    def _get_file_path(self, cache_key: str) -> str:
        return os.path.join(self.base_path, f"{cache_key}.parquet")

    def save_prices(self, cache_key: str, df: pd.DataFrame) -> None:
        """Saves a dataframe to the cache using the hash-based key."""
        try:
            path = self._get_file_path(cache_key)
            df.to_parquet(path, engine="pyarrow")
        except Exception as e:
            raise CacheError(f"Failed to save cache for key {cache_key}: {e}")

    def load_prices(self, cache_key: str) -> Optional[pd.DataFrame]:
        """Loads a dataframe from the cache if it exists."""
        path = self._get_file_path(cache_key)
        if not os.path.exists(path):
            return None
            
        try:
            return pd.read_parquet(path, engine="pyarrow")
        except Exception as e:
            raise CacheError(f"Failed to load cache for key {cache_key}: {e}")
