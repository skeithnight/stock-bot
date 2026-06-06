import hashlib
import json
from typing import Dict, Any
import pandas as pd
from idx_alpha.alpha.models import UniverseDefinition

def generate_config_hash(config: Dict[str, Any]) -> str:
    config_str = json.dumps(config, sort_keys=True)
    return "sha256:" + hashlib.sha256(config_str.encode("utf-8")).hexdigest()

class UniverseBuilder:
    """
    Constructs the target universe deterministically.
    """
    def __init__(self):
        self._methods = {
            "top_n_liquidity": self._top_n_liquidity,
            "min_volume": self._min_volume,
            "min_price": self._min_price,
        }
        
    def filter(self, df: pd.DataFrame, universe_def: UniverseDefinition) -> pd.DataFrame:
        if universe_def.selection_method not in self._methods:
            raise ValueError(f"Unknown selection method: {universe_def.selection_method}")
            
        expected_config_hash = generate_config_hash(universe_def.parameters)
        if universe_def.config_hash != expected_config_hash:
            raise ValueError("Config hash mismatch")
            
        return self._methods[universe_def.selection_method](df, universe_def.parameters)

    def _top_n_liquidity(self, df: pd.DataFrame, params: dict) -> pd.DataFrame:
        n = params.get("n", 50)
        if 'volume' not in df.columns:
            raise ValueError("DataFrame must contain 'volume' column")
            
        # We assume df has a MultiIndex (symbol, date) or we can access them
        # deterministic output ordering
        df_sorted = df.reset_index().sort_values(by=['date', 'volume', 'symbol'], ascending=[True, False, True])
        top_n = df_sorted.groupby('date').head(n)
        return top_n.set_index(['symbol', 'date']).sort_index(level=['date', 'symbol'])

    def _min_volume(self, df: pd.DataFrame, params: dict) -> pd.DataFrame:
        min_vol = params.get("min_volume", 0)
        res = df[df['volume'] >= min_vol].copy()
        res = res.reset_index().sort_values(by=['date', 'symbol'], ascending=[True, True])
        return res.set_index(['symbol', 'date'])

    def _min_price(self, df: pd.DataFrame, params: dict) -> pd.DataFrame:
        min_p = params.get("min_price", 0.0)
        res = df[df['close'] >= min_p].copy()
        res = res.reset_index().sort_values(by=['date', 'symbol'], ascending=[True, True])
        return res.set_index(['symbol', 'date'])
