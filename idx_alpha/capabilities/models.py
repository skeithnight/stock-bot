from enum import Enum
from typing import List, Dict, Any
from pydantic import BaseModel, Field

class LifecycleState(str, Enum):
    DRAFT = "draft"
    EXPERIMENTAL = "experimental"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    REMOVED = "removed"

class CapabilityCategory(str, Enum):
    MARKET_DATA = "market_data"
    RESEARCH = "research"
    EXECUTION = "execution"
    NEWS = "news"
    AI = "ai"

class OwnershipMetadata(BaseModel):
    team: str
    maintainer: str
    
    class Config:
        extra = "forbid"
        frozen = True

class AiDiscoveryExample(BaseModel):
    input: Dict[str, Any]
    
    class Config:
        extra = "forbid"
        frozen = True

class AiDiscoveryMetadata(BaseModel):
    description: str
    context: str
    examples: List[AiDiscoveryExample]

    class Config:
        extra = "forbid"
        frozen = True

class ExecutionMetadata(BaseModel):
    timeout_seconds: int = Field(gt=0)
    retry_policy: str
    max_retries: int = Field(ge=0)
    idempotent: bool

    class Config:
        extra = "forbid"
        frozen = True

class ProviderRouting(BaseModel):
    id: str
    tier: str

    class Config:
        extra = "forbid"
        frozen = True

class RoutingMetadata(BaseModel):
    strategy: str
    providers: List[ProviderRouting]

    class Config:
        extra = "forbid"
        frozen = True

class CapabilityDefinition(BaseModel):
    capability_id: str
    version: str
    category: CapabilityCategory
    lifecycle: LifecycleState

    ownership: OwnershipMetadata
    ai_discovery: AiDiscoveryMetadata
    execution: ExecutionMetadata
    routing: RoutingMetadata

    inputs_schema: Dict[str, Any]
    outputs_schema: Dict[str, Any]

    class Config:
        extra = "forbid"
        frozen = True

    @property
    def is_executable(self) -> bool:
        return self.lifecycle != LifecycleState.REMOVED
