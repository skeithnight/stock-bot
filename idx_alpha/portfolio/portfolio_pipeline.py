import datetime
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass
import pandas as pd

from idx_alpha.portfolio.models import OptimizationResult, PortfolioWeights, ExposureReport
from idx_alpha.portfolio.exceptions import PortfolioStateError, PortfolioReplayError
from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.portfolio.risk_engine import RiskEngine
from idx_alpha.portfolio.optimizer import Optimizer

@dataclass(frozen=True)
class PipelineResult:
    target_date: datetime.date
    optimization_result: OptimizationResult
    coverage_metrics: Dict[str, Any]
    config_hashes: Dict[str, str]
    pipeline_version: str
    execution_time_ms: int

class PortfolioPipeline:
    def __init__(self, store: PortfolioStore, risk_engine: RiskEngine, optimizer: Optimizer, pipeline_version: str):
        self.store = store
        self.risk_engine = risk_engine
        self.optimizer = optimizer
        self.pipeline_version = pipeline_version

    def run(self, target_date: datetime.date, expected_predecessor_date: Optional[datetime.date], signals: pd.Series, prices: pd.DataFrame) -> PipelineResult:
        start_time = time.time()
        
        # 1. Predecessor & Day-0 Validation
        actual_predecessor = self.store.get_predecessor_date(target_date)
        
        if actual_predecessor != expected_predecessor_date:
            raise PortfolioReplayError(f"Calendar Gap: Expected {expected_predecessor_date}, found {actual_predecessor}")
            
        is_day_0 = False
        if actual_predecessor is None:
            if self.store.is_empty_store():
                is_day_0 = True
            else:
                raise RuntimeError("Corrupted store preventing Day-0 bootstrap")
                
        # 2. Replay Validation & T-1 Load
        if is_day_0:
            prev_weights = pd.Series(dtype=float)
        else:
            try:
                prev_weights, prev_manifest = self.store.load_execution(actual_predecessor)
            except FileNotFoundError as e:
                raise PortfolioStateError("Missing execution files for T-1") from e
                
            if prev_manifest.get("pipeline_version") != self.pipeline_version:
                raise PortfolioReplayError("Pipeline version mismatch")
                
            prev_hashes = prev_manifest.get("config_hashes", {})
            if prev_hashes.get("risk_engine") != self.risk_engine.generate_config_hash():
                raise PortfolioReplayError("Risk engine config hash mismatch")
            if prev_hashes.get("optimizer") != self.optimizer.generate_config_hash():
                raise PortfolioReplayError("Optimizer config hash mismatch")
                
        # 3. Risk Engine Execution
        volatility = self.risk_engine.compute_volatility(prices, signals)
        valid_assets = int(volatility.notna().sum())
        signal_candidates = max(1, len(prices.columns))
        coverage_metrics = {
            "valid_assets": valid_assets,
            "signal_candidates": len(prices.columns),
            "coverage_ratio": float(valid_assets / signal_candidates)
        }
        
        # 4. Optimizer Execution
        target_weights, opt_metrics = self.optimizer.optimize(signals, volatility, prev_weights)
        
        # 5. Build OptimizationResult
        date_str = target_date.isoformat()
        
        portfolio_weights = PortfolioWeights(
            date=date_str,
            weights=target_weights.to_frame(name="weight")
        )
        
        exposures = ExposureReport(
            date=date_str,
            gross_exposure=float(target_weights.abs().sum()),
            net_exposure=float(target_weights.sum()),
            long_exposure=float(target_weights[target_weights > 0].sum()),
            short_exposure=float(target_weights[target_weights < 0].sum())
        )
        
        opt_result = OptimizationResult(
            success=True,
            weights=portfolio_weights,
            exposures=exposures,
            metrics=opt_metrics
        )
        
        # 6. Build PipelineResult
        execution_time = int((time.time() - start_time) * 1000)
        
        return PipelineResult(
            target_date=target_date,
            optimization_result=opt_result,
            coverage_metrics=coverage_metrics,
            config_hashes={
                "risk_engine": self.risk_engine.generate_config_hash(),
                "optimizer": self.optimizer.generate_config_hash()
            },
            pipeline_version=self.pipeline_version,
            execution_time_ms=execution_time
        )
