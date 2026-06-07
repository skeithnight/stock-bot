from abc import ABC, abstractmethod
from typing import Dict, Any

from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.capabilities.models import CapabilityMetadata

class ExecutionContext:
    def __init__(self, registry: ArtifactRegistry):
        self.registry = registry

class CapabilityProxy(ABC):
    
    @property
    @abstractmethod
    def metadata(self) -> CapabilityMetadata:
        pass
        
    @abstractmethod
    def execute(self, context: ExecutionContext, payload: Dict[str, Any]) -> Any:
        pass
