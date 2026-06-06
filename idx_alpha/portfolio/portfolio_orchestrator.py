import datetime
from typing import Iterator, Tuple
import pandas as pd

from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.portfolio.portfolio_pipeline import PortfolioPipeline, PipelineResult
from idx_alpha.portfolio.watermark import WatermarkStore
from idx_alpha.portfolio.exceptions import (
    CoverageViolationError, 
    OptimizationError, 
    PortfolioReplayError, 
    PortfolioStateError
)

class PortfolioOrchestrator:
    def __init__(self, store: PortfolioStore, pipeline: PortfolioPipeline, watermark_store: WatermarkStore):
        self.store = store
        self.pipeline = pipeline
        self.watermark_store = watermark_store
        
    def _get_config_hashes(self) -> dict:
        return {
            "risk_engine": self.pipeline.risk_engine.generate_config_hash(),
            "optimizer": self.pipeline.optimizer.generate_config_hash()
        }

    def _generate_success_manifest(self, result: PipelineResult) -> dict:
        return {
            "status": "SUCCESS",
            "pipeline_version": self.pipeline.pipeline_version,
            "config_hashes": self._get_config_hashes(),
            "metrics": {
                **result.coverage_metrics,
                **result.optimization_result.metrics
            },
            "error_type": None,
            "error_message": None,
            "execution_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
        }

    def _generate_failed_manifest(self, e: Exception) -> dict:
        return {
            "status": "FAILED",
            "pipeline_version": self.pipeline.pipeline_version,
            "config_hashes": self._get_config_hashes(),
            "metrics": None,
            "error_type": type(e).__name__,
            "error_message": str(e),
            "execution_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
        }

    def run_daily(self, target_date: datetime.date, signals: pd.Series, prices: pd.DataFrame) -> bool:
        """Executes the daily portfolio generation pipeline and handles domain failures."""
        
        # 1. Determine & Check Predecessor Status
        actual_predecessor = self.store.get_predecessor_date(target_date)
        
        if actual_predecessor is not None:
            # Check if predecessor is FAILED. If so, halt explicitly without writing new manifests.
            _, prev_manifest = self.store.load_execution(actual_predecessor)
            if prev_manifest.get("status") == "FAILED":
                # Upstream failure -> halt propagation
                return False
                
        # 2. Invoke Pipeline
        try:
            result = self.pipeline.run(target_date, actual_predecessor, signals, prices)
        except (CoverageViolationError, OptimizationError, PortfolioReplayError, PortfolioStateError) as e:
            # 3. Domain Failure -> Write FAILED manifest and return False
            manifest = self._generate_failed_manifest(e)
            self.store.save_execution(target_date, weights=None, manifest=manifest)
            return False
            
        # 4. Success -> Persist execution
        manifest = self._generate_success_manifest(result)
        weights_series = result.optimization_result.weights.weights["weight"]
        self.store.save_execution(target_date, weights=weights_series, manifest=manifest)
        
        # 5. Advance Watermark
        self.watermark_store.advance_watermark(target_date)
        return True

    def rebuild(self, start_date: datetime.date, end_date: datetime.date, daily_inputs_generator: Iterator[Tuple[datetime.date, pd.Series, pd.DataFrame]]) -> bool:
        """Executes a full historical rebuild, halting securely upon Domain Failures."""
        
        # 1. Annulment
        self.store.delete_partitions_on_or_after(start_date)
        
        # 2. Sequential Execution Loop
        for target_date, signals, prices in daily_inputs_generator:
            if target_date > end_date:
                break
                
            if target_date < start_date:
                continue
                
            success = self.run_daily(target_date, signals, prices)
            if not success:
                # FAILED partition handling -> break loop immediately.
                return False
                
        return True
