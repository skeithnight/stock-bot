from dataclasses import dataclass, field
from typing import Callable, List, Optional
import pandas as pd

@dataclass(frozen=True)
class AlphaDefinition:
    """
    Immutable definition of an alpha factor.
    """
    name: str
    version: str
    compute_fn: Callable[[pd.DataFrame], pd.Series]
    dependencies: List[str] = field(default_factory=list)
    implementation_hash: Optional[str] = None


@dataclass(frozen=True)
class UniverseDefinition:
    """
    Immutable definition of a universe selection criteria.
    """
    universe_id: str
    version: str
    selection_method: str
    parameters: dict
    implementation_hash: str
    config_hash: str

@dataclass(frozen=True)
class FactorSet:
    """
    Holds the computed alpha scores for a specific date.
    """
    factors: pd.DataFrame
