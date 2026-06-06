from typing import Tuple, Optional
import pandas as pd
import numpy as np

from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import AnalyticsMetrics, DailyPerformance
from idx_alpha.analytics.exceptions import AnalyticsCalculationError

class PnLCalculator:
    def calculate(
        self,
        target_date: str,
        asset_returns: pd.Series,
        target_weights_t: pd.Series,
        target_weights_t_minus_1: pd.Series,
        config: AnalyticsConfig,
        prev_performance: Optional[DailyPerformance]
    ) -> Tuple[AnalyticsMetrics, DailyPerformance]:
        asset_returns = asset_returns.sort_index()
        target_weights_t = target_weights_t.sort_index()
        target_weights_t_minus_1 = target_weights_t_minus_1.sort_index()
        
        if not asset_returns.index.equals(target_weights_t.index):
            print(f"Mismatch: asset_returns={asset_returns.index}, target_weights_t={target_weights_t.index}")
            raise AnalyticsCalculationError("asset_returns and target_weights_t index mismatch")
        if not target_weights_t.index.equals(target_weights_t_minus_1.index):
            print(f"Mismatch: target_weights_t={target_weights_t.index}, target_weights_t_minus={target_weights_t_minus_1.index}")
            raise AnalyticsCalculationError("target_weights_t and target_weights_t_minus_1 index mismatch")
            
        held_assets = target_weights_t_minus_1[target_weights_t_minus_1 != 0].index
        if asset_returns[held_assets].isna().any():
            raise AnalyticsCalculationError("asset_returns contains NaN for asset with non-zero previous weight")
            
        returns_safe = asset_returns.fillna(0.0)

        if prev_performance is None:
            gross_return = 0.0
            drifted_weights = pd.Series(0.0, index=target_weights_t.index)
            pnl_contribution = pd.Series(0.0, index=target_weights_t.index)
        else:
            pnl_contribution = target_weights_t_minus_1 * returns_safe
            gross_return = float(pnl_contribution.sum())
            denominator = 1.0 + gross_return
            if denominator <= 0:
                raise AnalyticsCalculationError("denominator (1 + Rp_t) <= 0")
            drifted_weights = (target_weights_t_minus_1 * (1.0 + returns_safe)) / denominator

        turnover = float((target_weights_t - drifted_weights).abs().sum())

        trans_cost = turnover * (config.transaction_cost_bps / 10000.0)
        slip_cost = turnover * (config.slippage_bps / 10000.0)
        cost_t = trans_cost + slip_cost
        
        if prev_performance is None:
            net_return = -cost_t
            cumulative_return = 1.0 * (1.0 + net_return)
            high_water_mark = max(1.0, cumulative_return)
            drawdown = min(0.0, (cumulative_return / high_water_mark) - 1.0)
        else:
            net_return = gross_return - cost_t
            cumulative_return = prev_performance.cumulative_return * (1.0 + net_return)
            high_water_mark = max(prev_performance.high_water_mark, cumulative_return)
            drawdown = min(0.0, (cumulative_return / high_water_mark) - 1.0)
            
        metrics = AnalyticsMetrics(
            asset_returns=asset_returns,
            pnl_contribution=pnl_contribution,
            drifted_weights=drifted_weights
        )
        
        perf = DailyPerformance(
            date=target_date,
            gross_return=gross_return,
            net_return=net_return,
            turnover=turnover,
            transaction_cost=trans_cost,
            slippage_cost=slip_cost,
            cumulative_return=cumulative_return,
            high_water_mark=high_water_mark,
            drawdown=drawdown
        )
        
        return metrics, perf
