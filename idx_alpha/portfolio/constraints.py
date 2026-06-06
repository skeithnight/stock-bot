import pandas as pd
from idx_alpha.portfolio.models import ConstraintConfig

class ConstraintEngine:
    def __init__(self, config: ConstraintConfig):
        self.config = config

    def apply_turnover_clamp(self, target_weights: pd.Series, prev_weights: pd.Series) -> pd.Series:
        """
        Clamps the target weights so they do not exceed max_turnover relative to prev_weights.
        """
        # Align previous weights to the target weights index, filling missing with 0.0
        prev_aligned = prev_weights.reindex(target_weights.index, fill_value=0.0)
        
        lower_bound = prev_aligned - self.config.max_turnover
        upper_bound = prev_aligned + self.config.max_turnover
        
        clamped = target_weights.clip(lower=lower_bound, upper=upper_bound)
        return clamped

    def apply_max_position_clip(self, weights: pd.Series) -> pd.Series:
        """
        Clips the weights so no individual position exceeds max_position natively.
        """
        return weights.clip(lower=-self.config.max_position, upper=self.config.max_position)

    def apply_gross_exposure_normalization(self, weights: pd.Series) -> pd.Series:
        """
        Scales the entire portfolio linearly to reach the target gross leverage.
        """
        gross_exposure = weights.abs().sum()
        if gross_exposure <= 1e-8:
            return weights
            
        scaler = self.config.gross_leverage / gross_exposure
        return weights * scaler
