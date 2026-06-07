from fastapi import Depends, Request, HTTPException, Security
from fastapi.security import SecurityScopes
from idx_alpha.api.auth import auth_provider, UserContext
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.cli.config import get_data_base_path

def get_current_user(security_scopes: SecurityScopes, request: Request) -> UserContext:
    user = auth_provider.authenticate(request)
    
    if security_scopes.scopes:
        if not auth_provider.authorize(user, security_scopes.scopes):
            raise HTTPException(
                status_code=403,
                detail=f"Not enough permissions. Required: {security_scopes.scopes}"
            )
            
    return user

def get_store() -> ResearchStore:
    base_path = get_data_base_path()
    return ResearchStore(base_path)

# Mocked singletons for now
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.operations.workers import WorkerRegistry
import os

_capability_registry = CapabilityRegistry()
_provider_registry = ProviderRegistry()
# Need a DB path for artifact registry
db_path = os.environ.get("IDX_ALPHA_DB_PATH", "idx_alpha.db")
_artifact_registry = ArtifactRegistry(db_path)
# Worker registry using a local redis mock for now, or fallback to real
_worker_registry = WorkerRegistry()

def get_capability_registry() -> CapabilityRegistry:
    return _capability_registry

def get_provider_registry() -> ProviderRegistry:
    return _provider_registry

def get_artifact_registry() -> ArtifactRegistry:
    return _artifact_registry

def get_worker_registry() -> WorkerRegistry:
    return _worker_registry
