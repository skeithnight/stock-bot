import math
from typing import Optional
from dataclasses import dataclass
import pandas as pd
import numpy as np

@dataclass(frozen=True)
class AnalyticsMetrics:
    asset_returns: pd.Series
    pnl_contribution: pd.Series
    drifted_weights: pd.Series

@dataclass(frozen=True)
class DailyPerformance:
    date: str
    gross_return: float
    net_return: float
    turnover: float
    transaction_cost: float
    slippage_cost: float
    cumulative_return: float
    high_water_mark: float
    drawdown: float
    
    def __post_init__(self):
        for field in ("gross_return", "net_return", "turnover", "transaction_cost", "slippage_cost", 
                      "cumulative_return", "high_water_mark", "drawdown"):
            val = getattr(self, field)
            if not math.isfinite(val):
                raise ValueError(f"{field} must be finite")
                
        if self.turnover < 0:
            raise ValueError("turnover cannot be negative")
        if self.drawdown > 0:
            raise ValueError("drawdown must be <= 0")
        if self.high_water_mark < 0:
            raise ValueError("high_water_mark must be >= 0")
        if self.cumulative_return < 0:
            raise ValueError("cumulative_return must be >= 0")

@dataclass(frozen=True)
class AnalyticsManifest:
    status: str
    analytics_version: str
    analytics_config_hash: str
    upstream_execution_timestamp: str
    execution_timestamp: str
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        if self.status not in ("SUCCESS", "FAILED"):
            raise ValueError("status must be SUCCESS or FAILED")
            
        if self.status == "SUCCESS":
            if self.error_type is not None or self.error_message is not None:
                raise ValueError("SUCCESS status cannot contain error fields")
        elif self.status == "FAILED":
            if self.error_type is None or self.error_message is None:
                raise ValueError("FAILED status must contain error_type and error_message")

@dataclass(frozen=True)
class AnalyticsResult:
    manifest: AnalyticsManifest
    performance: Optional[DailyPerformance] = None
    metrics: Optional[AnalyticsMetrics] = None
    
    def __post_init__(self):
        if self.manifest.status == "SUCCESS":
            if self.performance is None or self.metrics is None:
                raise ValueError("SUCCESS status requires populated performance and metrics")
        elif self.manifest.status == "FAILED":
            if self.performance is not None or self.metrics is not None:
                raise ValueError("FAILED status must have None performance and metrics")
