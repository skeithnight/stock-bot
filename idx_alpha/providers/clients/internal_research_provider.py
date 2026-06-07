from typing import Any, Dict
from idx_alpha.providers.interfaces import ProviderClient
from idx_alpha.providers.models import ProviderHealth, ProviderStatus
from idx_alpha.research.research_orchestrator import ResearchOrchestrator
from idx_alpha.research.research_store import ResearchStore

class InternalResearchProvider:
    __slots__ = ()

    def provider_id(self) -> str:
        return "internal_research"

    def health(self) -> ProviderHealth:
        return ProviderHealth(status=ProviderStatus.HEALTHY, message="Internal Research Engine Online")

    def get_orchestrator(self, base_path: str) -> ResearchOrchestrator:
        store = ResearchStore(base_path)
        return ResearchOrchestrator(store)
