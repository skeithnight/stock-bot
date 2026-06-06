import datetime
import pandas as pd
from typing import Optional

from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import AnalyticsManifest, AnalyticsResult
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.pnl_calculator import PnLCalculator
from idx_alpha.analytics.exceptions import AnalyticsReplayError, AnalyticsStateError, AnalyticsCalculationError
from idx_alpha.portfolio.portfolio_store import PortfolioStore

class AnalyticsPipeline:
    def __init__(self, portfolio_store: PortfolioStore, analytics_store: AnalyticsStore, calculator: PnLCalculator):
        self.portfolio_store = portfolio_store
        self.analytics_store = analytics_store
        self.calculator = calculator
        
    def run(self, target_date: str, asset_returns: pd.Series, current_config: AnalyticsConfig) -> AnalyticsResult:
        exec_t = self.portfolio_store.load_execution(target_date)
            
        exec_ts_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            
        if exec_t[1].get("status") == "FAILED":
            manifest = AnalyticsManifest(
                status="FAILED",
                analytics_version="v1",
                analytics_config_hash=current_config.generate_config_hash(),
                upstream_execution_timestamp=exec_t[1].get("execution_timestamp"),
                execution_timestamp=exec_ts_now,
                error_type=exec_t[1].get("error_type"),
                error_message=exec_t[1].get("error_message")
            )
            return AnalyticsResult(manifest, None, None)
            
        exec_pred_date = self.portfolio_store.get_predecessor_date(target_date)
        analytics_pred_date = self.analytics_store.get_predecessor_date(target_date)
        
        prev_perf = None
        target_weights_t_minus_1 = None
        
        if exec_pred_date is not None:
            exec_pred_date_str = exec_pred_date.isoformat() if hasattr(exec_pred_date, 'isoformat') else str(exec_pred_date)
            if analytics_pred_date is None or analytics_pred_date != exec_pred_date_str:
                raise AnalyticsReplayError("Analytics gap detected")
                
            exec_t_minus_1 = self.portfolio_store.load_execution(exec_pred_date)
            analytics_t_minus_1 = self.analytics_store.load_analytics(analytics_pred_date)
            
            if analytics_t_minus_1.manifest.upstream_execution_timestamp != exec_t_minus_1[1].get("execution_timestamp"):
                raise AnalyticsReplayError("Timestamp linkage validation failed")
                
            if analytics_t_minus_1.manifest.analytics_config_hash != current_config.generate_config_hash():
                raise AnalyticsReplayError("Config hash continuity failed")
                
            if analytics_t_minus_1.manifest.status == "FAILED":
                raise AnalyticsStateError("Analytics predecessor is FAILED")
                
            prev_perf = analytics_t_minus_1.performance
            target_weights_t_minus_1 = exec_t_minus_1[0]
        else:
            target_weights_t_minus_1 = pd.Series(0.0, index=exec_t[0].index, dtype=float)
            prev_perf = None
            
        metrics, perf = self.calculator.calculate(
            target_date=target_date,
            asset_returns=asset_returns,
            target_weights_t=exec_t[0],
            target_weights_t_minus_1=target_weights_t_minus_1,
            config=current_config,
            prev_performance=prev_perf
        )
        
        manifest = AnalyticsManifest(
            status="SUCCESS",
            analytics_version="v1",
            analytics_config_hash=current_config.generate_config_hash(),
            upstream_execution_timestamp=exec_t[1].get("execution_timestamp"),
            execution_timestamp=exec_ts_now
        )
        
        return AnalyticsResult(manifest, perf, metrics)
