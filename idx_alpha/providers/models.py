from enum import Enum
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel

class ProviderCapability(str, Enum):
    PRICE_HISTORY = "PRICE_HISTORY"
    CORPORATE_ACTIONS = "CORPORATE_ACTIONS"
    FUNDAMENTALS = "FUNDAMENTALS"

class ProviderMetadata(BaseModel):
    id: str
    name: str
    api_version: str
    adapter_version: str
    supported_capabilities: List[ProviderCapability]

class ProviderProvenance(BaseModel):
    provider_id: str
    api_version: str
    provider_adapter_version: str
    retrieved_at_utc: datetime
    fetch_parameters: Dict[str, Any]
    selection_policy_rule: str

class PriceHistoryRequest(BaseModel):
    symbols: List[str]
    start_date: str
    end_date: str
    resolution: str = "1d"
    adjusted: bool = True

class AvailabilityState(str, Enum):
    UNKNOWN = "UNKNOWN"
    UP = "UP"
    DOWN = "DOWN"

class HealthMetadata(BaseModel):
    provider_id: str
    availability: AvailabilityState
    success_count: int
    error_count: int
    last_latency_ms: float
    last_call_time_utc: Optional[datetime]
