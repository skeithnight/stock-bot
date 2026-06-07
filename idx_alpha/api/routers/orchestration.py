from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from pydantic import BaseModel

from idx_alpha.api.dependencies import get_artifact_registry
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactMetadata, ExecutionRecord, ExecutionStatus, ArtifactStatus
from idx_alpha.artifacts.exceptions import ArtifactNotFoundError, InvalidStateTransitionError

router = APIRouter(prefix="/orchestration", tags=["orchestration"])

class ClaimRequest(BaseModel):
    worker_id: str

class StartRequest(BaseModel):
    artifact_id: str
    worker_id: str

class CompleteRequest(BaseModel):
    artifact_id: str
    execution_id: str

class FailRequest(BaseModel):
    artifact_id: str
    execution_id: str
    error_log: str

class CancelRequest(BaseModel):
    artifact_id: str

@router.post("/claim", response_model=Optional[ArtifactMetadata])
def claim_artifact(req: ClaimRequest, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Atomically claims a queued artifact for the worker."""
    return registry.claim_artifact(req.worker_id)

@router.post("/start", response_model=ExecutionRecord)
def start_execution(req: StartRequest, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Registers an execution record indicating building has started."""
    try:
        # Validate artifact is BUILDING and owned by this worker
        art = registry.validate_artifact_exists(req.artifact_id)
        if art.status != ArtifactStatus.BUILDING or art.assigned_worker_id != req.worker_id:
            raise HTTPException(status_code=400, detail="Artifact is not claimed by this worker or not BUILDING.")
        
        return registry.register_execution(req.artifact_id, req.worker_id)
    except ArtifactNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/complete")
def complete_execution(req: CompleteRequest, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Marks execution as READY and updates artifact status."""
    try:
        registry.update_execution(req.execution_id, ExecutionStatus.READY)
        registry.transition_status(req.artifact_id, ArtifactStatus.READY)
        return {"status": "ok"}
    except (ValueError, ArtifactNotFoundError, InvalidStateTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/fail")
def fail_execution(req: FailRequest, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Marks execution as FAILED and updates artifact status."""
    try:
        registry.update_execution(req.execution_id, ExecutionStatus.FAILED, req.error_log)
        registry.transition_status(req.artifact_id, ArtifactStatus.FAILED)
        return {"status": "ok"}
    except (ValueError, ArtifactNotFoundError, InvalidStateTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/cancel")
def cancel_artifact(req: CancelRequest, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Marks artifact as CANCELED. Also cancels running executions if any."""
    try:
        registry.transition_status(req.artifact_id, ArtifactStatus.CANCELED)
        # Optionally, mark all BUILDING executions for this artifact as CANCELED
        execs = registry.list_executions(req.artifact_id)
        for ex in execs:
            if ex.status == ExecutionStatus.BUILDING:
                registry.update_execution(ex.execution_id, ExecutionStatus.CANCELED, "Canceled by operator.")
        return {"status": "ok"}
    except (ArtifactNotFoundError, InvalidStateTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/artifacts/{artifact_id}/executions", response_model=List[ExecutionRecord])
def get_executions(artifact_id: str, registry: ArtifactRegistry = Depends(get_artifact_registry)):
    """Gets execution history for an artifact."""
    return registry.list_executions(artifact_id)
