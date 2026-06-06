import pandas as pd
import numpy as np
import hashlib
import json

from idx_alpha.portfolio.models import OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.constraints import ConstraintEngine
from idx_alpha.portfolio.exceptions import OptimizationError

class Optimizer:
    def __init__(self, config: OptimizerConfig, constraint_config: ConstraintConfig):
        self.config = config
        self.constraint_config = constraint_config
        self.constraint_engine = ConstraintEngine(constraint_config)

    def generate_config_hash(self) -> str:
        config_dict = {
            "optimizer_method": self.config.method,
            "max_turnover": self.constraint_config.max_turnover,
            "max_position": self.constraint_config.max_position,
            "gross_leverage": self.constraint_config.gross_leverage,
            "convergence_tolerance": self.config.convergence_tolerance,
            "max_iterations": self.config.max_iterations
        }
        config_str = json.dumps(config_dict, sort_keys=True)
        return hashlib.sha256(config_str.encode("utf-8")).hexdigest()

    def optimize(self, signals: pd.Series, volatility: pd.Series, prev_weights: pd.Series) -> tuple[pd.Series, dict]:
        if not isinstance(signals, pd.Series) or not isinstance(volatility, pd.Series) or not isinstance(prev_weights, pd.Series):
            raise ValueError("All inputs must be Pandas Series.")

        # 1. Base Volatility Scaling
        safe_vol = np.maximum(volatility, 1e-8)
        raw_target_weights = signals / safe_vol

        # Combine all known assets across current targets and previous weights
        # If an asset was in prev_weights but has no signal, its raw_target_weight is effectively 0.0
        all_assets = signals.index.union(prev_weights.index).drop_duplicates().sort_values()
        
        current_weights = raw_target_weights.reindex(all_assets, fill_value=0.0)
        aligned_prev = prev_weights.reindex(all_assets, fill_value=0.0)

        # 2. Iterative Clipping Loop
        # Ordering strictly: Turnover Clamp -> Max Position Clip -> Gross Exposure Normalization
        for iteration in range(self.config.max_iterations):
            prev_iteration_weights = current_weights.copy()

            # Step 1: Turnover Clamp
            current_weights = self.constraint_engine.apply_turnover_clamp(current_weights, aligned_prev)

            # Step 2: Max Position Clip
            current_weights = self.constraint_engine.apply_max_position_clip(current_weights)

            # Step 3: Gross Exposure Normalization
            current_weights = self.constraint_engine.apply_gross_exposure_normalization(current_weights)

            # Check convergence
            max_diff = (current_weights - prev_iteration_weights).abs().max()
            if pd.isna(max_diff) or max_diff < self.config.convergence_tolerance:
                # Identify assets violating Max Position
                violators_mask = current_weights.abs() > self.constraint_config.max_position + 1e-5
                
                if violators_mask.any():
                    turnover = (current_weights - aligned_prev).abs()
                    is_decaying = turnover >= self.constraint_config.max_turnover - 1e-5
                    
                    if not is_decaying[violators_mask].all():
                        raise OptimizationError("Optimizer failed to converge: Max Position violated.")
                
                turnover = (current_weights - aligned_prev).abs()
                if (turnover > self.constraint_config.max_turnover + 1e-5).any():
                    raise OptimizationError("Optimizer failed to converge: Turnover violated.")
                    
                metrics = {
                    "graceful_decay_active": False,
                    "decay_violators_count": 0,
                    "max_decay_violation": 0.0
                }
                
                if violators_mask.any():
                    metrics["graceful_decay_active"] = True
                    metrics["decay_violators_count"] = int(violators_mask.sum())
                    violating_weights = current_weights[violators_mask].abs()
                    metrics["max_decay_violation"] = float((violating_weights - self.constraint_config.max_position).max())
                    
                return current_weights, metrics

        # If it reaches here, the optimizer failed to converge (e.g. contradictory constraints)
        raise OptimizationError(
            f"Optimizer failed to converge after {self.config.max_iterations} iterations. Max diff: {max_diff}"
        )
