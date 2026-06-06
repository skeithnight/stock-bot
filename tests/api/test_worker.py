import pytest
import os
import zipfile
import json
from unittest.mock import patch, MagicMock
from datetime import datetime

from idx_alpha.api.worker import (
    run_experiment_task,
    retention_sweep_task,
    celery_task_prerun,
    celery_task_postrun,
    _generate_results_zip
)
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.models import ResearchManifest, ResearchResult
from idx_alpha.observability.context import get_trace_context

@pytest.fixture(autouse=True)
def setup_env(monkeypatch):
    test_path = "/tmp/idx_test_worker_sandbox"
    monkeypatch.setenv("DATA_BASE_PATH", test_path)
    os.makedirs(test_path, exist_ok=True)
    yield
    import shutil
    shutil.rmtree(test_path, ignore_errors=True)

def test_celery_task_prerun():
    celery_task_prerun(
        task_id="test_task_123",
        task=None,
        kwargs={"trace_id": "trace_abc", "experiment_id": "exp_abc"}
    )
    ctx = get_trace_context()
    assert ctx["trace_id"] == "trace_abc"
    assert ctx["experiment_id"] == "exp_abc"
    assert ctx["domain"] == "Worker"

def test_celery_task_postrun():
    celery_task_postrun(task_id="test_task_123", task=None)
    ctx = get_trace_context()
    assert ctx == {}

def test_generate_results_zip():
    sandbox_path = os.path.join(os.environ["DATA_BASE_PATH"], "sandbox", "exp_zip_test")
    os.makedirs(sandbox_path, exist_ok=True)
    with open(os.path.join(sandbox_path, "test.csv"), "w") as f:
        f.write("test")
    
    _generate_results_zip(sandbox_path)
    
    zip_path = os.path.join(sandbox_path, "results.zip")
    assert os.path.exists(zip_path)
    with zipfile.ZipFile(zip_path, "r") as zf:
        assert "test.csv" in zf.namelist()

@patch("idx_alpha.research.research_orchestrator.ResearchOrchestrator.run_experiment")
def test_run_experiment_task(mock_run):
    sandbox_path = os.path.join(os.environ["DATA_BASE_PATH"], "sandbox", "exp_123")
    os.makedirs(sandbox_path, exist_ok=True)
    
    # Run task
    config_dict = {"strategy_name": "test", "parameter_set": {}, "universe": ["AAPL"], "benchmark_symbol": "SPY", "risk_free_rate": 0.02}
    run_experiment_task(
        experiment_id="exp_123",
        config_dict=config_dict,
        start_date="2020-01-01",
        end_date="2020-12-31",
        trace_id="trace_123"
    )
    
    mock_run.assert_called_once()
    assert os.path.exists(os.path.join(sandbox_path, "results.zip"))

def test_retention_sweep_task():
    store = ResearchStore(os.environ["DATA_BASE_PATH"])
    
    # Create one expired and one recent experiment
    manifest_expired = ResearchManifest(
        experiment_id="exp_expired",
        experiment_hash="hash_1",
        start_date="2020-01-01",
        end_date="2020-12-31",
        status="SUCCESS",
        execution_timestamp="2020-01-01T00:00:00Z" # Way in the past
    )
    store.save_experiment(ResearchResult(manifest_expired))
    
    manifest_recent = ResearchManifest(
        experiment_id="exp_recent",
        experiment_hash="hash_2",
        start_date="2020-01-01",
        end_date="2020-12-31",
        status="SUCCESS",
        execution_timestamp=datetime.utcnow().isoformat() + "Z"
    )
    store.save_experiment(ResearchResult(manifest_recent))
    
    retention_sweep_task()
    
    report_path = os.path.join(os.environ["DATA_BASE_PATH"], "retention_report.json")
    assert os.path.exists(report_path)
    with open(report_path, "r") as f:
        data = json.load(f)
        
    assert "exp_expired" in data["expired_experiments"]
    assert "exp_recent" not in data["expired_experiments"]
