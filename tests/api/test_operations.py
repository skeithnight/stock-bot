from fastapi.testclient import TestClient
from datetime import datetime, timezone
import pytest
import os

from idx_alpha.api.main import app
from idx_alpha.api.dependencies import get_capability_registry, get_provider_registry, get_worker_registry, get_artifact_registry
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.operations.workers import WorkerRegistry
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.operations.models import WorkerState

# --- Mocks ---
class MockCapabilityRegistry(CapabilityRegistry):
    def list_capabilities(self):
        return [1, 2] # just returning dummy list for count

class MockProviderRegistry(ProviderRegistry):
    def list_providers(self):
        return [1] # just returning dummy list for count

class MockWorkerRegistry(WorkerRegistry):
    def __init__(self):
        self.workers = {}
    def register_heartbeat(self, worker_id, state, current_artifact_id=None):
        from idx_alpha.operations.models import WorkerStatus
        self.workers[worker_id] = WorkerStatus(
            worker_id=worker_id,
            state=state,
            last_heartbeat_utc=datetime.now(timezone.utc),
            current_artifact_id=current_artifact_id
        )
    def get_worker(self, worker_id):
        return self.workers.get(worker_id)
    def list_workers(self):
        return list(self.workers.values())

cap_reg = MockCapabilityRegistry()
prov_reg = MockProviderRegistry()
worker_reg = MockWorkerRegistry()

import tempfile
import atexit

db_fd, db_path = tempfile.mkstemp(suffix=".db")
os.close(db_fd)
atexit.register(lambda: os.remove(db_path) if os.path.exists(db_path) else None)

art_reg = ArtifactRegistry(db_path)
# Insert dummy artifacts
art1 = art_reg.register_artifact(ArtifactType.DATASET, "hash1", {"capability_coordinate": {"id": "dataset.build"}}, "/tmp/1")
art2 = art_reg.register_artifact(ArtifactType.SIGNAL, "hash2", {"capability_coordinate": {"id": "signal.gen"}}, "/tmp/2")
art3 = art_reg.register_artifact(ArtifactType.EVALUATION, "hash3", {"capability_coordinate": {"id": "eval.run"}}, "/tmp/3")

# Transitions
art_reg.transition_status(art1.artifact_id, ArtifactStatus.QUEUED)
art_reg.transition_status(art1.artifact_id, ArtifactStatus.BUILDING, worker_id="w-1")
art_reg.transition_status(art2.artifact_id, ArtifactStatus.QUEUED)
art_reg.transition_status(art3.artifact_id, ArtifactStatus.FAILED)

app.dependency_overrides[get_capability_registry] = lambda: cap_reg
app.dependency_overrides[get_provider_registry] = lambda: prov_reg
app.dependency_overrides[get_worker_registry] = lambda: worker_reg
app.dependency_overrides[get_artifact_registry] = lambda: art_reg

client = TestClient(app)

def test_system_health():
    # Bypass auth for health test by overriding get_current_user?
    # Wait, /operations/health/system uses Security(get_current_user, scopes=["operator"])
    # Let's override it
    from idx_alpha.api.dependencies import get_current_user
    app.dependency_overrides[get_current_user] = lambda: "mock_user"
    
    response = client.get("/operations/health/system")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "UP"
    assert data["capabilities_loaded"] == 2
    assert data["providers_loaded"] == 1

def test_active_executions():
    response = client.get("/operations/executions/active")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["status"] == "BUILDING"
    assert data[0]["assigned_worker_id"] == "w-1"

def test_pending_executions():
    response = client.get("/operations/executions/pending")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["status"] == "QUEUED"

def test_failed_executions():
    response = client.get("/operations/executions/failed")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["status"] == "FAILED"

def test_worker_heartbeat():
    payload = {
        "worker_id": "w-test",
        "state": "BUSY",
        "current_artifact_id": "art-1"
    }
    response = client.post("/operations/workers/heartbeat", json=payload)
    assert response.status_code == 200

    # List workers
    response2 = client.get("/operations/workers")
    assert response2.status_code == 200
    data = response2.json()
    assert len(data) == 1
    assert data[0]["worker_id"] == "w-test"
    assert data[0]["state"] == "BUSY"
