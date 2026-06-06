from dataclasses import dataclass, field
from typing import Dict, Any
import pandas as pd

@dataclass(frozen=True)
class RiskEngineConfig:
    method: str
    span: int
    warmup_days: int
    min_coverage_ratio: float

@dataclass(frozen=True)
class OptimizerConfig:
    method: str
    convergence_tolerance: float
    max_iterations: int

@dataclass(frozen=True)
class ConstraintConfig:
    max_position: float
    max_turnover: float
    gross_leverage: float

@dataclass(frozen=True)
class PortfolioWeights:
    date: str
    weights: pd.DataFrame

@dataclass(frozen=True)
class ExposureReport:
    date: str
    gross_exposure: float
    net_exposure: float
    long_exposure: float
    short_exposure: float

@dataclass(frozen=True)
class OptimizationResult:
    success: bool
    weights: PortfolioWeights
    exposures: ExposureReport
    metrics: Dict[str, Any] = field(default_factory=dict)
