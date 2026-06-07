from fastapi import APIRouter, Depends
from typing import List
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactStatus
from idx_alpha.operations.models import ExecutionSummary
from idx_alpha.api.dependencies import get_artifact_registry

router = APIRouter(prefix="/operations/executions", tags=["executions"])

def _to_execution_summary(art) -> ExecutionSummary:
    # A capability run puts its coordinate into metadata_payload
    coord = art.metadata_payload.get("capability_coordinate", {})
    cap_id = coord.get("id", "unknown")
    
    # Calculate duration if it's READY or FAILED
    duration_ms = None
    if art.status in (ArtifactStatus.READY, ArtifactStatus.FAILED):
        delta = art.updated_at - art.created_at
        duration_ms = delta.total_seconds() * 1000

    return ExecutionSummary(
        artifact_id=art.artifact_id,
        capability_id=cap_id,
        status=art.status.name,
        started_at=art.created_at,
        assigned_worker_id=art.assigned_worker_id
    )

@router.get("/active", response_model=List[ExecutionSummary])
def get_active_executions(registry: ArtifactRegistry = Depends(get_artifact_registry)):
    arts = registry.list_artifacts_by_status([ArtifactStatus.BUILDING])
    return [_to_execution_summary(art) for art in arts]

@router.get("/pending", response_model=List[ExecutionSummary])
def get_pending_executions(registry: ArtifactRegistry = Depends(get_artifact_registry)):
    arts = registry.list_artifacts_by_status([ArtifactStatus.PENDING, ArtifactStatus.QUEUED, ArtifactStatus.BLOCKED])
    return [_to_execution_summary(art) for art in arts]

@router.get("/failed", response_model=List[ExecutionSummary])
def get_failed_executions(registry: ArtifactRegistry = Depends(get_artifact_registry)):
    arts = registry.list_artifacts_by_status([ArtifactStatus.FAILED])
    return [_to_execution_summary(art) for art in arts]
