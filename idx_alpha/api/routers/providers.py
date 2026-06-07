from fastapi import APIRouter, Depends, HTTPException
from typing import List
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.models import ProviderMetadata, HealthMetadata

# We need a way to get the provider registry instance in FastAPI.
from idx_alpha.api.dependencies import get_provider_registry

router = APIRouter(prefix="/providers", tags=["providers"])

@router.get("", response_model=List[ProviderMetadata])
def list_providers(registry: ProviderRegistry = Depends(get_provider_registry)):
    return registry.list_providers()

@router.get("/health", response_model=List[HealthMetadata])
def get_providers_health(registry: ProviderRegistry = Depends(get_provider_registry)):
    return registry.get_provider_health()

@router.get("/{provider_id}", response_model=ProviderMetadata)
def get_provider(provider_id: str, registry: ProviderRegistry = Depends(get_provider_registry)):
    try:
        provider = registry._resolve(provider_id)
        return provider.metadata
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
