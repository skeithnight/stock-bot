from fastapi import APIRouter, Depends
from typing import List, Optional
from pydantic import BaseModel
from idx_alpha.operations.workers import WorkerRegistry
from idx_alpha.operations.models import WorkerStatus, WorkerState
from idx_alpha.api.dependencies import get_worker_registry

router = APIRouter(prefix="/operations/workers", tags=["workers"])

class HeartbeatRequest(BaseModel):
    worker_id: str
    state: WorkerState
    current_artifact_id: Optional[str] = None

@router.get("", response_model=List[WorkerStatus])
def list_workers(registry: WorkerRegistry = Depends(get_worker_registry)):
    # The registry handles filtering or returning all active workers inside list_workers via Redis TTL
    return registry.list_workers()

@router.post("/heartbeat")
def register_heartbeat(request: HeartbeatRequest, registry: WorkerRegistry = Depends(get_worker_registry)):
    registry.register_heartbeat(
        worker_id=request.worker_id,
        state=request.state,
        current_artifact_id=request.current_artifact_id
    )
    return {"status": "ok"}
