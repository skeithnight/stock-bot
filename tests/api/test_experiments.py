import pytest
from fastapi.testclient import TestClient
import os
import shutil
import zipfile

from idx_alpha.api.main import app
from idx_alpha.api.worker import celery_app
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.config import ResearchConfig

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_env(monkeypatch):
    test_path = "/tmp/idx_test_fastapi_sandbox"
    monkeypatch.setenv("DATA_BASE_PATH", test_path)
    os.makedirs(test_path, exist_ok=True)
    yield
    shutil.rmtree(test_path, ignore_errors=True)

@pytest.fixture(autouse=True)
def mock_celery(monkeypatch):
    celery_app.conf.update(task_always_eager=True)
    
    def mock_send_task(*args, **kwargs):
        # Write dummy manifest so store.load_experiment works in tests
        exp_id = kwargs.get("kwargs", {}).get("experiment_id")
        if exp_id:
            store = ResearchStore(os.environ["DATA_BASE_PATH"])
            from idx_alpha.research.models import ResearchManifest
            manifest = ResearchManifest(
                experiment_id=exp_id,
                experiment_hash="dummy_hash",
                start_date="2020-01-01",
                end_date="2020-12-31",
                status="PENDING",
                execution_timestamp="2026-06-06T00:00:00Z"
            )
            from idx_alpha.research.models import ResearchResult
            result = ResearchResult(manifest)
            store.save_experiment(result)
            
    monkeypatch.setattr(celery_app, "send_task", mock_send_task)

def test_health_check_unauthorized():
    response = client.get("/health")
    assert response.status_code == 401

def test_health_check_authorized():
    response = client.get("/health", headers={"X-API-Key": "operator_key_789"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_create_experiment_unauthorized():
    payload = {
        "strategy_name": "test_strat",
        "parameter_set": {},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "start_date": "2020-01-01",
        "end_date": "2020-12-31"
    }
    # Operator cannot create
    response = client.post("/api/v1/experiments", json=payload, headers={"X-API-Key": "operator_key_789"})
    assert response.status_code == 403

def test_create_experiment_authorized():
    payload = {
        "strategy_name": "test_strat",
        "parameter_set": {},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "start_date": "2020-01-01",
        "end_date": "2020-12-31"
    }
    response = client.post("/api/v1/experiments", json=payload, headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "PENDING"
    assert "experiment_id" in data

def test_idempotency_creation():
    payload = {
        "strategy_name": "idempotent_strat",
        "parameter_set": {},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "start_date": "2020-01-01",
        "end_date": "2020-12-31"
    }
    headers = {
        "X-API-Key": "researcher_key_456",
        "Idempotency-Key": "uuid-1234"
    }
    response1 = client.post("/api/v1/experiments", json=payload, headers=headers)
    assert response1.status_code == 202
    exp_id1 = response1.json()["experiment_id"]
    
    # Second identical request
    response2 = client.post("/api/v1/experiments", json=payload, headers=headers)
    assert response2.status_code == 200 # Cache hit returns 200
    exp_id2 = response2.json()["experiment_id"]
    
    assert exp_id1 == exp_id2

def test_get_experiment_not_found():
    response = client.get("/api/v1/experiments/invalid_exp", headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 404

def test_list_experiments_empty():
    response = client.get("/api/v1/experiments", headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0

def test_get_experiment_results_not_found():
    response = client.get("/api/v1/experiments/invalid_exp/results", headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 404

def test_get_experiment_results_not_success():
    payload = {
        "strategy_name": "test_strat",
        "parameter_set": {},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "start_date": "2020-01-01",
        "end_date": "2020-12-31"
    }
    response = client.post("/api/v1/experiments", json=payload, headers={"X-API-Key": "researcher_key_456"})
    exp_id = response.json()["experiment_id"]
    
    res = client.get(f"/api/v1/experiments/{exp_id}/results", headers={"X-API-Key": "researcher_key_456"})
    assert res.status_code == 400
    assert res.json()["detail"] == "Experiment is not in SUCCESS state"

def test_get_experiment_results_success():
    payload = {
        "strategy_name": "test_strat",
        "parameter_set": {},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "start_date": "2020-01-01",
        "end_date": "2020-12-31"
    }
    response = client.post("/api/v1/experiments", json=payload, headers={"X-API-Key": "researcher_key_456"})
    exp_id = response.json()["experiment_id"]
    
    # Manually transition to SUCCESS and create dummy result file
    store = ResearchStore(os.environ["DATA_BASE_PATH"])
    from dataclasses import replace
    result = store.load_experiment(exp_id)
    new_manifest = replace(result.manifest, status="SUCCESS")
    from idx_alpha.research.models import ResearchResult
    store.save_experiment(ResearchResult(new_manifest))
    
    sandbox_path = os.path.join(store.base_path, "sandbox", exp_id)
    os.makedirs(sandbox_path, exist_ok=True)
    zip_path = os.path.join(sandbox_path, "results.zip")
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("test.csv", "a,b,c\n1,2,3")
        
    res = client.get(f"/api/v1/experiments/{exp_id}/results", headers={"X-API-Key": "researcher_key_456"})
    assert res.status_code == 200
    assert res.headers["Content-Type"] == "application/zip"
    assert res.headers["Content-Disposition"] == f'attachment; filename="{exp_id}_results.zip"'

def test_list_experiments_pagination():
    # Setup multiple experiments
    store = ResearchStore(os.environ["DATA_BASE_PATH"])
    from idx_alpha.research.models import ResearchManifest, ResearchResult
    
    for i in range(5):
        exp_id = f"exp_test_{i}"
        manifest = ResearchManifest(
            experiment_id=exp_id,
            experiment_hash=f"hash_{i}",
            start_date="2020-01-01",
            end_date="2020-12-31",
            status="SUCCESS",
            execution_timestamp="2026-06-06T00:00:00Z"
        )
        store.save_experiment(ResearchResult(manifest))
        
    response = client.get("/api/v1/experiments?limit=2", headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    assert data["total"] == 5
    assert data["next_cursor"] == "exp_test_1"
    
    response2 = client.get(f"/api/v1/experiments?limit=2&cursor={data['next_cursor']}", headers={"X-API-Key": "researcher_key_456"})
    assert response2.status_code == 200
    data2 = response2.json()
    assert len(data2["items"]) == 2
    assert data2["next_cursor"] == "exp_test_3"

def test_list_experiments_invalid_cursor():
    response = client.get("/api/v1/experiments?cursor=invalid", headers={"X-API-Key": "researcher_key_456"})
    assert response.status_code == 400
