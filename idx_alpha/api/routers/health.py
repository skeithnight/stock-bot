from fastapi import APIRouter, Depends, Security
import time
from idx_alpha.api.dependencies import get_current_user, get_capability_registry, get_provider_registry
from idx_alpha.operations.models import SystemHealthSummary
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.providers.registry import ProviderRegistry

router = APIRouter(prefix="/operations/health", tags=["health"])

# A global to mock uptime tracking
APP_START_TIME = time.time()

@router.get("/system", response_model=SystemHealthSummary)
def system_health_check(
    user=Security(get_current_user, scopes=["operator"]),
    cap_registry: CapabilityRegistry = Depends(get_capability_registry),
    prov_registry: ProviderRegistry = Depends(get_provider_registry)
):
    uptime = time.time() - APP_START_TIME
    
    # In a real system, we'd ping the DB here
    db_connected = True 
    
    caps_loaded = len(cap_registry.list_capabilities())
    provs_loaded = len(prov_registry.list_providers())
    
    status = "UP" if caps_loaded > 0 and provs_loaded > 0 else "DOWN"

    return SystemHealthSummary(
        status=status,
        uptime_seconds=uptime,
        database_connected=db_connected,
        capabilities_loaded=caps_loaded,
        providers_loaded=provs_loaded
    )
