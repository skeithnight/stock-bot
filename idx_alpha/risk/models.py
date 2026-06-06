import math
from dataclasses import dataclass
from typing import Optional

@dataclass
class RollingRiskMetrics:
    date: str
    
    volatility_30d: Optional[float]
    volatility_90d: Optional[float]
    volatility_252d: Optional[float]
    
    tracking_error_30d: Optional[float]
    tracking_error_90d: Optional[float]
    tracking_error_252d: Optional[float]
    
    sharpe_ratio_30d: Optional[float]
    sharpe_ratio_90d: Optional[float]
    sharpe_ratio_252d: Optional[float]
    
    information_ratio_30d: Optional[float]
    information_ratio_90d: Optional[float]
    information_ratio_252d: Optional[float]

    def __post_init__(self):
        fields = [
            self.volatility_30d, self.volatility_90d, self.volatility_252d,
            self.tracking_error_30d, self.tracking_error_90d, self.tracking_error_252d,
            self.sharpe_ratio_30d, self.sharpe_ratio_90d, self.sharpe_ratio_252d,
            self.information_ratio_30d, self.information_ratio_90d, self.information_ratio_252d
        ]
        
        for val in fields:
            if val is not None and not math.isfinite(val):
                raise ValueError("All populated risk metrics must be finite")

@dataclass
class RiskManifest:
    status: str
    risk_version: str
    risk_config_hash: str
    upstream_benchmark_timestamp: str
    execution_timestamp: str
    error_type: Optional[str] = None
    error_message: Optional[str] = None

    def __post_init__(self):
        if self.status not in ["SUCCESS", "FAILED"]:
            raise ValueError(f"Invalid status: {self.status}")
        if self.status == "FAILED" and self.error_type is None:
            raise ValueError("FAILED status requires error_type")

@dataclass
class RiskResult:
    manifest: RiskManifest
    metrics: Optional[RollingRiskMetrics] = None

    def __post_init__(self):
        if self.manifest.status == "SUCCESS":
            if self.metrics is None:
                raise ValueError("SUCCESS status requires metrics")
        elif self.manifest.status == "FAILED":
            if self.metrics is not None:
                raise ValueError("FAILED status must not contain metrics")
