import hashlib
import pandas as pd
import numpy as np

def _hash_tiebreaker(symbol: str, date: str) -> str:
    """
    Deterministic cross-platform tie-breaker.
    Python builtin hash() is prohibited.
    """
    return hashlib.sha256(f"{date}|{symbol}".encode("utf-8")).hexdigest()

class RankingEngine:
    """
    Transforms raw alpha factors into deterministic cross-sectional rankings.
    """
    def __init__(self, method: str = 'z_score', tie_handling: str = 'hash'):
        self.method = method
        self.tie_handling = tie_handling

    def rank(self, df: pd.DataFrame, alpha_column: str) -> pd.DataFrame:
        # Drops NaN candidates before ranking
        valid_df = df.dropna(subset=[alpha_column]).copy()
        
        if valid_df.empty:
            return valid_df

        # Apply ranking cross-sectionally per date
        return valid_df.groupby(level='date', group_keys=False).apply(
            self._rank_cross_section, alpha_column=alpha_column
        )
        
    def _rank_cross_section(self, group: pd.DataFrame, alpha_column: str) -> pd.DataFrame:
        group = group.copy()
        
        group['_symbol'] = group.index.get_level_values('symbol')
        group['_date'] = group.index.get_level_values('date').astype(str)
        
        if self.tie_handling != 'hash':
            raise ValueError(f"Unsupported tie handling: {self.tie_handling}")
            
        # Detect tied subset and resolve using SHA256(date|symbol)
        group['_tie_hash'] = group.apply(lambda x: _hash_tiebreaker(x['_symbol'], x['_date']), axis=1)
        
        # Sort by alpha score descending, then by tie hash ascending for absolute determinism
        sorted_group = group.sort_values(by=[alpha_column, '_tie_hash'], ascending=[False, True])
        
        n = len(sorted_group)
        if self.method == 'percentile':
            if n == 1:
                sorted_group['rank'] = 0.5
            else:
                # 1.0 is top rank, 0.0 is bottom rank
                sorted_group['rank'] = np.linspace(1.0, 0.0, n)
        elif self.method == 'z_score':
            raw_vals = sorted_group[alpha_column]
            std = raw_vals.std()
            if pd.isna(std) or std == 0:
                sorted_group['rank'] = 0.0
            else:
                sorted_group['rank'] = (raw_vals - raw_vals.mean()) / std
        elif self.method == 'long_only':
            sorted_group['rank'] = np.arange(1, n + 1)
        elif self.method == 'long_short':
            if n == 1:
                sorted_group['rank'] = 0.0
            else:
                sorted_group['rank'] = np.linspace(1.0, -1.0, n)
        else:
            raise ValueError(f"Unknown method {self.method}")
        
        return sorted_group.drop(columns=['_symbol', '_date', '_tie_hash'])
