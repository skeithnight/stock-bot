from fastapi import APIRouter, Depends, HTTPException
from typing import List
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.capabilities.models import CapabilityMetadata

# We need a way to get the capability registry instance in FastAPI.
# Let's assume there is a dependency injection function or global.
from idx_alpha.api.dependencies import get_capability_registry

router = APIRouter(prefix="/capabilities", tags=["capabilities"])

@router.get("", response_model=List[CapabilityMetadata])
def list_capabilities(registry: CapabilityRegistry = Depends(get_capability_registry)):
    return registry.list_capabilities()

@router.get("/{capability_id}", response_model=List[CapabilityMetadata])
def get_capability_versions(capability_id: str, registry: CapabilityRegistry = Depends(get_capability_registry)):
    # CapabilityRegistry currently only has list_capabilities() and resolve(id, version)
    # Let's return all matching from list_capabilities
    all_caps = registry.list_capabilities()
    matches = [c for c in all_caps if c.coordinate.id == capability_id]
    if not matches:
        raise HTTPException(status_code=404, detail="Capability not found")
    return matches

@router.get("/{capability_id}/versions/{version}", response_model=CapabilityMetadata)
def get_capability_version(capability_id: str, version: str, registry: CapabilityRegistry = Depends(get_capability_registry)):
    try:
        proxy = registry.resolve(capability_id, version)
        return proxy.metadata
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
