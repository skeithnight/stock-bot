import functools
import pandas as pd
from typing import Protocol, Any, Dict
from idx_alpha.providers.models import ProviderMetadata, ProviderProvenance, PriceHistoryRequest
from idx_alpha.providers.exceptions import ProviderContractError

CANONICAL_COLUMNS = [
    "open", "high", "low", "close", "volume", 
    "adjusted_close", "dividend_amount", "split_ratio"
]

def enforce_canonical_contract(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> Dict[str, pd.DataFrame]:
        result = func(*args, **kwargs)
        if not isinstance(result, dict):
            raise ProviderContractError("Return type must be a dictionary of DataFrames.")
        
        for symbol, df in result.items():
            if not isinstance(df, pd.DataFrame):
                raise ProviderContractError(f"Value for {symbol} must be pandas DataFrame.")
            
            # 1. Required columns & ordering
            for col in CANONICAL_COLUMNS:
                if col not in df.columns:
                    raise ProviderContractError(f"Missing required column {col} in {symbol}.")
                    
            df = df[CANONICAL_COLUMNS]
            
            # 2. float64 dtypes
            for col in CANONICAL_COLUMNS:
                if df[col].dtype != 'float64':
                    try:
                        df[col] = df[col].astype('float64')
                    except Exception as e:
                        raise ProviderContractError(f"Column {col} in {symbol} could not be cast to float64: {e}")
                        
            # 3. DatetimeIndex, UTC, tz-aware
            if not isinstance(df.index, pd.DatetimeIndex):
                raise ProviderContractError(f"Index for {symbol} must be DatetimeIndex.")
            
            if getattr(df.index, 'tz', None) is None:
                raise ProviderContractError(f"DatetimeIndex for {symbol} must be tz-aware.")
                
            if str(df.index.tz) != 'UTC':
                raise ProviderContractError(f"DatetimeIndex timezone for {symbol} must be strictly UTC.")
                
            if df.index.name != 'timestamp':
                raise ProviderContractError(f"DatetimeIndex for {symbol} must be named 'timestamp'.")
                
            # 4. No NaN in close or adjusted_close
            if df["close"].isna().any():
                raise ProviderContractError(f"NaN values found in 'close' column for {symbol}.")
                
            if df["adjusted_close"].isna().any():
                raise ProviderContractError(f"NaN values found in 'adjusted_close' column for {symbol}.")
                
            result[symbol] = df
            
        return result
    return wrapper

class MarketDataProvider(Protocol):
    @property
    def metadata(self) -> ProviderMetadata: ...
    
    def get_provenance(self, fetch_parameters: Dict[str, Any], selection_policy_rule: str) -> ProviderProvenance: ...
    
    def fetch_price_history(self, request: PriceHistoryRequest) -> Dict[str, pd.DataFrame]: ...
