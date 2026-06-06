from enum import Enum
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional

class ProviderStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"

class RoutingStrategy(str, Enum):
    PRIMARY_ONLY = "primary_only"
    FALLBACK = "fallback"
    CHEAPEST = "cheapest"
    FASTEST = "fastest"

class ProviderHealth(BaseModel):
    status: ProviderStatus
    latency_ms: Optional[float] = None
    message: Optional[str] = None

    class Config:
        extra = "forbid"
        frozen = True

class ProviderExecutionMetadata(BaseModel):
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    rate_limit_remaining: Optional[int] = None

    class Config:
        extra = "forbid"
        frozen = True

class ProviderDefinition(BaseModel):
    provider_id: str
    description: str
    
    class Config:
        extra = "forbid"
        frozen = True
