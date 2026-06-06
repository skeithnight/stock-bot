import pandas as pd
from typing import Dict

from idx_alpha.analytics.analytics_pipeline import AnalyticsPipeline
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import AnalyticsResult

class AnalyticsOrchestrator:
    def __init__(self, pipeline: AnalyticsPipeline, store: AnalyticsStore):
        self.pipeline = pipeline
        self.store = store

    def run_daily(self, target_date: str, asset_returns: pd.Series, current_config: AnalyticsConfig) -> AnalyticsResult:
        """
        Executes a single day's analytics computation and persists the outcome.
        Any exceptions raised by the pipeline (e.g. AnalyticsReplayError) will bubble up cleanly.
        """
        result = self.pipeline.run(target_date, asset_returns, current_config)
        self.store.save_analytics(target_date, result)
        return result

    def rebuild(self, start_date: str, end_date: str, returns_map: Dict[str, pd.Series], current_config: AnalyticsConfig) -> None:
        """
        Executes a historical rebuild over a bounded date range.
        Mandatorily eradicates all legacy forward states prior to compounding logic.
        """
        self.store.delete_partitions_on_or_after(start_date)
        
        dates = sorted([d for d in returns_map.keys() if start_date <= d <= end_date])
        
        for d in dates:
            self.run_daily(d, returns_map[d], current_config)
