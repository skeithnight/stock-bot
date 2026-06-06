import pandas as pd
from idx_alpha.alpha.exceptions import AlphaValidationError

class SignalEngine:
    """
    Transforms cross-sectional rankings into actionable discrete signals.
    """
    def __init__(
        self, 
        method: str = 'top_bottom_n', 
        max_long_count: int = 10, 
        max_short_count: int = 10, 
        min_universe_size: int = 50, 
        thresholds: tuple = (2.0, -2.0), 
        quantiles: tuple = (0.8, 0.2)
    ):
        self.method = method
        self.max_long_count = max_long_count
        self.max_short_count = max_short_count
        self.min_universe_size = min_universe_size
        self.thresholds = thresholds
        self.quantiles = quantiles

    def signalize(self, df: pd.DataFrame, rank_column: str = 'rank') -> pd.DataFrame:
        if df.empty:
            return df
        return df.groupby(level='date', group_keys=False).apply(
            self._signalize_cross_section, rank_column=rank_column
        )

    def _signalize_cross_section(self, group: pd.DataFrame, rank_column: str) -> pd.DataFrame:
        n = len(group)
        if n < self.min_universe_size:
            raise AlphaValidationError(
                f"Available symbols ({n}) < min_universe_size ({self.min_universe_size})"
            )

        required_total = self.max_long_count + self.max_short_count
        if required_total > n:
            raise AlphaValidationError(
                f"Required longs+shorts ({required_total}) > available candidates ({n})"
            )

        group = group.copy()
        group['signal'] = 0

        if self.method == 'top_bottom_n':
            long_idx = group.head(self.max_long_count).index
            short_idx = group.tail(self.max_short_count).index
            
            group.loc[long_idx, 'signal'] = 1
            group.loc[short_idx, 'signal'] = -1
            
        elif self.method == 'threshold':
            upper, lower = self.thresholds
            long_mask = group[rank_column] >= upper
            short_mask = group[rank_column] <= lower
            
            long_idx = group[long_mask].head(self.max_long_count).index
            short_idx = group[short_mask].tail(self.max_short_count).index
            
            if len(long_idx) != self.max_long_count:
                raise AlphaValidationError(f"Could not generate exact long count. Got {len(long_idx)}")
            if len(short_idx) != self.max_short_count:
                raise AlphaValidationError(f"Could not generate exact short count. Got {len(short_idx)}")
                
            group.loc[long_idx, 'signal'] = 1
            group.loc[short_idx, 'signal'] = -1

        elif self.method == 'quantile':
            upper_q, lower_q = self.quantiles
            upper_val = group[rank_column].quantile(upper_q)
            lower_val = group[rank_column].quantile(lower_q)
            
            long_mask = group[rank_column] >= upper_val
            short_mask = group[rank_column] <= lower_val
            
            long_idx = group[long_mask].head(self.max_long_count).index
            short_idx = group[short_mask].tail(self.max_short_count).index
            
            if len(long_idx) != self.max_long_count:
                raise AlphaValidationError(f"Could not generate exact long count. Got {len(long_idx)}")
            if len(short_idx) != self.max_short_count:
                raise AlphaValidationError(f"Could not generate exact short count. Got {len(short_idx)}")
                
            group.loc[long_idx, 'signal'] = 1
            group.loc[short_idx, 'signal'] = -1
        else:
            raise ValueError(f"Unknown method {self.method}")
            
        return group
