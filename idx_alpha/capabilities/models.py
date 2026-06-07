from typing import Dict, Any
from enum import Enum
from pydantic import BaseModel

class LifecycleState(str, Enum):
    EXPERIMENTAL = "EXPERIMENTAL"
    BETA = "BETA"
    STABLE = "STABLE"
    DEPRECATED = "DEPRECATED"

class CapabilityCategory(str, Enum):
    DATASETS = "DATASETS"
    SIGNALS = "SIGNALS"
    EVALUATIONS = "EVALUATIONS"

class CapabilityCoordinate(BaseModel):
    id: str
    version: str
    commit_hash: str

class CapabilityMetadata(BaseModel):
    coordinate: CapabilityCoordinate
    description: str
    input_schema: Dict[str, Any]
    lifecycle_state: LifecycleState = LifecycleState.EXPERIMENTAL
    category: CapabilityCategory = CapabilityCategory.DATASETS
