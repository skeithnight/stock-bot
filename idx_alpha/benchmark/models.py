import math
from typing import Optional
from dataclasses import dataclass

@dataclass(frozen=True)
class RelativePerformance:
    date: str
    benchmark_daily_return: float
    active_daily_return: float
    cumulative_benchmark_return: float
    relative_wealth_ratio: float
    cumulative_active_return: float

    def __post_init__(self):
        values = [
            self.benchmark_daily_return,
            self.active_daily_return,
            self.cumulative_benchmark_return,
            self.relative_wealth_ratio,
            self.cumulative_active_return
        ]
        
        for val in values:
            if not math.isfinite(val):
                raise ValueError("All numeric values must be finite")
                
        if self.cumulative_benchmark_return < 0.0:
            raise ValueError("cumulative_benchmark_return cannot be negative")
            
        if self.relative_wealth_ratio < 0.0:
            raise ValueError("relative_wealth_ratio cannot be negative")

@dataclass(frozen=True)
class BenchmarkManifest:
    status: str
    benchmark_version: str
    benchmark_config_hash: str
    upstream_analytics_timestamp: str
    execution_timestamp: str
    error_type: Optional[str] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        if self.status not in ["SUCCESS", "FAILED"]:
            raise ValueError("status must be SUCCESS or FAILED")
            
        if self.status == "SUCCESS":
            if self.error_type is not None or self.error_message is not None:
                raise ValueError("SUCCESS status must not have error fields")
        elif self.status == "FAILED":
            if self.error_type is None or self.error_message is None:
                raise ValueError("FAILED status must have error fields")

@dataclass(frozen=True)
class BenchmarkResult:
    manifest: BenchmarkManifest
    performance: Optional[RelativePerformance] = None

    def __post_init__(self):
        if self.manifest.status == "SUCCESS":
            if self.performance is None:
                raise ValueError("SUCCESS status requires performance")
        elif self.manifest.status == "FAILED":
            if self.performance is not None:
                raise ValueError("FAILED status requires performance=None")
