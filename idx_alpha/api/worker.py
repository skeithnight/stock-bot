from celery import Celery
from celery.signals import task_prerun, task_postrun
import os
import json
import zipfile
from datetime import datetime, timedelta
from typing import Dict, Any

from idx_alpha.observability.context import bind_trace_context, clear_trace_context
from idx_alpha.observability.config import get_logger
from idx_alpha.research.research_orchestrator import ResearchOrchestrator
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.config import ResearchConfig
from idx_alpha.cli.config import get_data_base_path

_logger = get_logger("celery.worker")

redis_url = os.environ.get("IDX_BROKER_URL") or os.environ.get("IDX_REDIS_URL")
if not redis_url:
    redis_url = os.environ.get("REDIS_URL")
    if redis_url:
        _logger.warning("DEPRECATION WARNING: REDIS_URL is deprecated. Use IDX_BROKER_URL instead.")
    else:
        redis_url = "redis://localhost:6379/0"

celery_app = Celery(
    "quant_worker",
    broker=redis_url,
    backend=redis_url
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1
)

@task_prerun.connect
def celery_task_prerun(task_id, task, *args, kwargs=None, **other_kwargs):
    kwargs = kwargs or {}
    trace_id = kwargs.get("trace_id")
    experiment_id = kwargs.get("experiment_id")
    bind_trace_context(trace_id=trace_id, experiment_id=experiment_id, domain="Worker")

@task_postrun.connect
def celery_task_postrun(task_id, task, *args, **kwargs):
    clear_trace_context()

def _generate_results_zip(sandbox_path: str):
    zip_path = os.path.join(sandbox_path, "results.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for root, _, files in os.walk(sandbox_path):
            for file in files:
                if file == "results.zip":
                    continue
                file_path = os.path.join(root, file)
                zip_file.write(file_path, arcname=file)

@celery_app.task(name="run_experiment", bind=True)
def run_experiment_task(self, experiment_id: str, config_dict: Dict[str, Any], start_date: str, end_date: str, trace_id: str = None):
    try:
        _logger.info("Worker received task", experiment_id=experiment_id)
        
        base_path = get_data_base_path()
        store = ResearchStore(base_path)
        orch = ResearchOrchestrator(store)
        config_dict["schema_version"] = config_dict.get("schema_version", "1.0.0")
        config = ResearchConfig(**config_dict)
        
        # In a real environment, portfolio_weights, etc. would be populated properly.
        # Passing None to orchestrator for MVP.
        orch.run_experiment(
            experiment_id=experiment_id,
            config=config,
            start_date=start_date,
            end_date=end_date,
            portfolio_weights=None,
            portfolio_holdings=None,
            portfolio_turnover={},
            analytics_returns=None,
            analytics_cum_returns=None,
            analytics_metrics={},
            benchmark_returns=None,
            benchmark_active_returns=None,
            benchmark_metrics={},
            risk_exposures=None,
            risk_var=None,
            risk_metrics={}
        )
        
        # Post-process: pre-generate ZIP
        sandbox_path = os.path.join(base_path, "sandbox", experiment_id)
        _generate_results_zip(sandbox_path)
        
        _logger.info("Worker completed task and generated artifacts", experiment_id=experiment_id)
    except Exception as e:
        _logger.error("Worker failed task", error=str(e), exc_info=True)
        raise

@celery_app.task(name="retention_sweep_task")
def retention_sweep_task(trace_id: str = None):
    base_path = get_data_base_path()
    store = ResearchStore(base_path)
    
    cutoff_time = datetime.utcnow() - timedelta(days=7)
    expired = []
    
    for exp_id in store.list_experiments():
        res = store.load_experiment(exp_id)
        if res and res.manifest.execution_timestamp:
            try:
                exec_time = datetime.fromisoformat(res.manifest.execution_timestamp.replace("Z", "+00:00"))
                exec_time = exec_time.replace(tzinfo=None)
                if exec_time < cutoff_time:
                    expired.append(exp_id)
            except ValueError:
                continue

    report_path = os.path.join(base_path, "retention_report.json")
    with open(report_path, "w") as f:
        json.dump({"expired_experiments": expired, "cutoff": cutoff_time.isoformat()}, f, indent=4)
        
    _logger.info("Retention sweep completed", expired_count=len(expired))
