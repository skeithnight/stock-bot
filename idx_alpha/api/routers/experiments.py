import uuid
import os
import io
import zipfile
from fastapi import APIRouter, Depends, Security, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from idx_alpha.api.models import ExperimentCreateRequest, ExperimentResponse, ExperimentListResponse
from idx_alpha.api.dependencies import get_current_user, get_store
from idx_alpha.api.auth import UserContext
from idx_alpha.api.services.idempotency import idempotency_service
from idx_alpha.api.worker import celery_app
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.config import ResearchConfig
from idx_alpha.observability.config import get_logger
from idx_alpha.observability.context import get_trace_context

from fastapi.responses import JSONResponse, FileResponse
from fastapi.background import BackgroundTasks
import tempfile

router = APIRouter(prefix="/api/v1/experiments")
_logger = get_logger("api.experiments")

@router.post("", response_model=ExperimentResponse, status_code=202)
def create_experiment(
    payload: ExperimentCreateRequest,
    request: Request,
    idempotency_key: str = Header(None, alias="Idempotency-Key"),
    user: UserContext = Security(get_current_user, scopes=["researcher"]),
    store: ResearchStore = Depends(get_store)
):
    _logger.info("Received experiment creation request", user_id=user.user_id)
    
    # Check Idempotency
    cached_exp_id = idempotency_service.check_idempotency(user.user_id, idempotency_key)
    if cached_exp_id:
        res = store.load_experiment(cached_exp_id)
        if res:
            _logger.info("Idempotency cache hit", experiment_id=cached_exp_id)
            return JSONResponse(
                status_code=200,
                content={
                    "experiment_id": cached_exp_id,
                    "status": res.manifest.status,
                    "experiment_hash": res.manifest.experiment_hash,
                    "start_date": res.manifest.start_date,
                    "end_date": res.manifest.end_date,
                    "error_type": res.manifest.error_type,
                    "error_message": res.manifest.error_message
                }
            )
            
    # Generate UUID and hash
    exp_id = f"exp_{uuid.uuid4().hex[:8]}"
    payload_dict = payload.model_dump()
    start_date = payload_dict.pop("start_date")
    end_date = payload_dict.pop("end_date")
    config = ResearchConfig(schema_version="1.0.0", **payload_dict)
    exp_hash = config.generate_hash()
    
    idempotency_service.set_idempotency(user.user_id, idempotency_key, exp_id)
    
    # Extract trace context
    ctx = get_trace_context()
    trace_id = ctx.get("trace_id", str(uuid.uuid4()))
    
    # Send Celery Task
    celery_app.send_task(
        "run_experiment",
        kwargs={
            "experiment_id": exp_id,
            "config_dict": payload_dict,
            "start_date": start_date,
            "end_date": end_date,
            "trace_id": trace_id
        },
        queue="research"
    )
    
    _logger.info("Enqueued experiment", experiment_id=exp_id, experiment_hash=exp_hash)
    
    return ExperimentResponse(
        experiment_id=exp_id,
        status="PENDING",
        experiment_hash=exp_hash,
        start_date=start_date,
        end_date=end_date
    )

@router.get("", response_model=ExperimentListResponse)
def list_experiments(
    limit: int = 50,
    cursor: str = None,
    user: UserContext = Security(get_current_user, scopes=["operator", "researcher"]),
    store: ResearchStore = Depends(get_store)
):
    # Cursor pagination
    all_exps = store.list_experiments()
    all_exps.sort() # Lexicographical sort
    
    start_idx = 0
    if cursor:
        try:
            start_idx = all_exps.index(cursor) + 1
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid cursor")
            
    paginated = all_exps[start_idx : start_idx + limit]
    
    items = []
    for exp_id in paginated:
        res = store.load_experiment(exp_id)
        if res:
            items.append(
                ExperimentResponse(
                    experiment_id=res.manifest.experiment_id,
                    status=res.manifest.status,
                    experiment_hash=res.manifest.experiment_hash,
                    start_date=res.manifest.start_date,
                    end_date=res.manifest.end_date,
                    error_type=res.manifest.error_type,
                    error_message=res.manifest.error_message
                )
            )
            
    next_cursor = paginated[-1] if len(paginated) == limit else None
    
    return ExperimentListResponse(
        items=items,
        total=len(all_exps),
        next_cursor=next_cursor
    )

@router.get("/{experiment_id}", response_model=ExperimentResponse)
def get_experiment(
    experiment_id: str,
    user: UserContext = Security(get_current_user, scopes=["researcher"]),
    store: ResearchStore = Depends(get_store)
):
    res = store.load_experiment(experiment_id)
    if not res:
        raise HTTPException(status_code=404, detail="Experiment not found")
        
    return ExperimentResponse(
        experiment_id=res.manifest.experiment_id,
        status=res.manifest.status,
        experiment_hash=res.manifest.experiment_hash,
        start_date=res.manifest.start_date,
        end_date=res.manifest.end_date,
        error_type=res.manifest.error_type,
        error_message=res.manifest.error_message
    )

@router.get("/{experiment_id}/results")
def get_experiment_results(
    experiment_id: str,
    background_tasks: BackgroundTasks,
    user: UserContext = Security(get_current_user, scopes=["researcher"]),
    store: ResearchStore = Depends(get_store)
):
    res = store.load_experiment(experiment_id)
    if not res:
        raise HTTPException(status_code=404, detail="Experiment not found")
        
    if res.manifest.status != "SUCCESS":
        raise HTTPException(status_code=400, detail="Experiment is not in SUCCESS state")
        
    sandbox_path = os.path.join(store.base_path, "sandbox", experiment_id)
    if not os.path.exists(sandbox_path):
        raise HTTPException(status_code=500, detail="Missing result files")
        
    zip_path = os.path.join(sandbox_path, "results.zip")
    if not os.path.exists(zip_path):
        raise HTTPException(status_code=500, detail="Results artifact missing")
        
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{experiment_id}_results.zip"
    )
