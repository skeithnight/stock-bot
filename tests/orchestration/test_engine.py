import pytest
import os
import tempfile
import atexit
from datetime import datetime

from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus, ExecutionStatus
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.staging import atomic_execution_staging
from idx_alpha.operations.sweeper import OrphanSweeper
from idx_alpha.operations.models import WorkerMetadata, WorkerState
from idx_alpha.operations.workers import WorkerRegistry

# Setup a temporary DB
db_fd, db_path = tempfile.mkstemp(suffix=".db")
os.close(db_fd)
atexit.register(lambda: os.remove(db_path) if os.path.exists(db_path) else None)

@pytest.fixture
def registry():
    reg = ArtifactRegistry(db_path)
    # Clear DB for each test is hard with same engine, we can just use new namespaces
    yield reg

@pytest.fixture
def mock_worker_registry():
    class MockWorkerReg:
        def __init__(self):
            self.workers = {}
        def register_heartbeat(self, worker_id, state, metadata):
            self.workers[worker_id] = WorkerMetadata(worker_id=worker_id, state=state, last_heartbeat=datetime.utcnow(), capabilities=metadata)
        def list_workers(self):
            return list(self.workers.values())
    return MockWorkerReg()

def test_registration_blocked(registry):
    art = registry.register_artifact(ArtifactType.DATASET, "hash1", {}, "/tmp/1")
    assert art.status == ArtifactStatus.BLOCKED

def test_inline_promotion(registry):
    # DAG: A -> B -> C
    a = registry.register_artifact(ArtifactType.DATASET, "hashA", {}, "/tmp/a")
    b = registry.register_artifact(ArtifactType.SIGNAL, "hashB", {}, "/tmp/b")
    c = registry.register_artifact(ArtifactType.EVALUATION, "hashC", {}, "/tmp/c")
    
    registry.add_edge(a.artifact_id, b.artifact_id, "produces")
    registry.add_edge(b.artifact_id, c.artifact_id, "evaluates")

    # A is BLOCKED initially
    registry.transition_status(a.artifact_id, ArtifactStatus.QUEUED)
    registry.transition_status(a.artifact_id, ArtifactStatus.BUILDING)
    
    # Complete A
    registry.transition_status(a.artifact_id, ArtifactStatus.READY)
    
    # B should now be QUEUED
    b_meta = registry.get_artifact(b.artifact_id)
    assert b_meta.status == ArtifactStatus.QUEUED

    # C should still be BLOCKED
    c_meta = registry.get_artifact(c.artifact_id)
    assert c_meta.status == ArtifactStatus.BLOCKED

def test_cascading_abort(registry):
    x = registry.register_artifact(ArtifactType.DATASET, "hashX", {}, "/tmp/x")
    y = registry.register_artifact(ArtifactType.SIGNAL, "hashY", {}, "/tmp/y")
    registry.add_edge(x.artifact_id, y.artifact_id, "produces")

    registry.transition_status(x.artifact_id, ArtifactStatus.QUEUED)
    registry.transition_status(x.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(x.artifact_id, ArtifactStatus.FAILED)

    y_meta = registry.get_artifact(y.artifact_id)
    assert y_meta.status == ArtifactStatus.ABORTED

def test_worker_claim(registry):
    q1 = registry.register_artifact(ArtifactType.DATASET, "hashQ1", {}, "/tmp/q1")
    registry.transition_status(q1.artifact_id, ArtifactStatus.QUEUED)

    claimed = registry.claim_artifact("worker-1")
    assert claimed is not None
    assert claimed.artifact_id == q1.artifact_id
    assert claimed.assigned_worker_id == "worker-1"
    assert claimed.status == ArtifactStatus.BUILDING

    # Claim again should be None
    claimed2 = registry.claim_artifact("worker-2")
    assert claimed2 is None

def test_orphan_sweeper(registry, mock_worker_registry):
    o1 = registry.register_artifact(ArtifactType.DATASET, "hashO1", {}, "/tmp/o1")
    registry.transition_status(o1.artifact_id, ArtifactStatus.QUEUED)
    
    # Claim it
    registry.claim_artifact("dead-worker")
    
    # Create execution record
    exec_rec = registry.register_execution(o1.artifact_id, "dead-worker")
    
    # Sweeper runs (worker not in mock_worker_registry)
    sweeper = OrphanSweeper(registry, mock_worker_registry)
    recovered = sweeper.sweep()
    
    assert recovered == 1
    o1_meta = registry.get_artifact(o1.artifact_id)
    assert o1_meta.status == ArtifactStatus.QUEUED
    assert o1_meta.assigned_worker_id is None

def test_atomic_staging():
    dest = "/tmp/final_test_staging.txt"
    if os.path.exists(dest):
        os.remove(dest)
        
    with atomic_execution_staging("exec-123", dest) as tmp_dir:
        with open(os.path.join(tmp_dir, "data.txt"), "w") as f:
            f.write("hello")
            
    assert os.path.exists(dest)
    assert os.path.isdir(dest) # Since rename moves the tmp dir to dest
    assert os.path.exists(os.path.join(dest, "data.txt"))
    shutil.rmtree(dest)

import shutil
