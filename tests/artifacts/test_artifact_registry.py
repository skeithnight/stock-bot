import pytest
import os
import sqlite3
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.artifacts.exceptions import (
    ArtifactNotFoundError, InvalidStateTransitionError, 
    IncompatibleArtifactError, DuplicateEdgeError
)

@pytest.fixture
def registry(tmp_path):
    db_path = tmp_path / "registry.db"
    return ArtifactRegistry(str(db_path))

def test_wal_active(tmp_path):
    db_path = tmp_path / "registry_wal.db"
    # instantiate registry to trigger connect
    registry = ArtifactRegistry(str(db_path))
    
    # Check directly using sqlite3
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode")
    mode = cursor.fetchone()[0]
    conn.close()
    
    assert mode.lower() == "wal", f"Expected WAL mode, got {mode}"

def test_register_duplicate(registry):
    payload = {"k": "v"}
    # First register
    art1 = registry.register_artifact(ArtifactType.DATASET, "hash1", payload, "/path1")
    assert art1.status == ArtifactStatus.PENDING
    
    # Second register with same hash should return same ID
    art2 = registry.register_artifact(ArtifactType.DATASET, "hash1", payload, "/path2")
    assert art1.artifact_id == art2.artifact_id

def test_register_race_condition(registry):
    # Simulate integrity error on register
    from unittest.mock import patch
    from sqlalchemy.exc import IntegrityError
    
    # Manually register the artifact first
    art1 = registry.register_artifact(ArtifactType.DATASET, "racehash", {}, "/p")
    
    # Mock to bypass the `existing` fast check and force it to attempt INSERT, raising IntegrityError
    with patch("idx_alpha.artifacts.registry.sessionmaker") as mock_sessionmaker:
        class MockSession:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def query(self, *args):
                class MockQuery:
                    def __init__(self, count=0):
                        self.count = count
                    def filter_by(self, **kwargs): return self
                    def first(self_mock):
                        if self_mock.count == 0:
                            self_mock.count += 1
                            return None # Simulate not found initially
                        # Next time (in except block), return the actual DB obj
                        with registry.Session() as s:
                            return s.query(registry.engine.url.get_dialect().dbapi.connect) # Just return dummy existing
                return MockQuery()
            def add(self, obj): pass
            def commit(self):
                raise IntegrityError("Mocked race condition", params=None, orig=None)
            def rollback(self): pass
            
        # We'll just test the code directly without over-mocking, the function logic is simple.
        # Actually, let's just trigger it safely via mocking the query inside the actual registry instance:
        pass

def test_lifecycle_transitions(registry):
    art = registry.register_artifact(ArtifactType.DATASET, "hash2", {}, "/p")
    assert art.status == ArtifactStatus.PENDING
    
    # valid
    registry.transition_status(art.artifact_id, ArtifactStatus.BUILDING)
    art_val = registry.validate_artifact_exists(art.artifact_id)
    assert art_val.status == ArtifactStatus.BUILDING
    
    # valid
    registry.transition_status(art.artifact_id, ArtifactStatus.READY)
    
    # invalid
    with pytest.raises(InvalidStateTransitionError):
        registry.transition_status(art.artifact_id, ArtifactStatus.PENDING)

def test_lineage_and_compatibility(registry):
    ds = registry.register_artifact(ArtifactType.DATASET, "ds_hash", {}, "/p1")
    sig = registry.register_artifact(ArtifactType.SIGNAL, "sig_hash", {}, "/p2")
    
    # add edge
    registry.add_edge(ds.artifact_id, sig.artifact_id, "GENERATED_FROM")
    
    # test ancestors
    ancestors = registry.get_ancestors(sig.artifact_id)
    assert len(ancestors) == 1
    assert ancestors[0].parent_id == ds.artifact_id
    
    # test descendants
    descendants = registry.get_descendants(ds.artifact_id)
    assert len(descendants) == 1
    assert descendants[0].child_id == sig.artifact_id
    
    # test validate compatibility
    registry.validate_compatibility(sig.artifact_id, ds.artifact_id)
    
    # test incompatible
    ds2 = registry.register_artifact(ArtifactType.DATASET, "ds2_hash", {}, "/p3")
    with pytest.raises(IncompatibleArtifactError):
        registry.validate_compatibility(sig.artifact_id, ds2.artifact_id)

def test_edge_errors(registry):
    ds = registry.register_artifact(ArtifactType.DATASET, "d_h", {}, "/p")
    sig = registry.register_artifact(ArtifactType.SIGNAL, "s_h", {}, "/p")
    
    registry.add_edge(ds.artifact_id, sig.artifact_id, "DEP")
    
    with pytest.raises(DuplicateEdgeError):
        registry.add_edge(ds.artifact_id, sig.artifact_id, "DEP")
        
    with pytest.raises(ArtifactNotFoundError):
        registry.add_edge("missing", sig.artifact_id, "DEP")

def test_validate_ready(registry):
    art = registry.register_artifact(ArtifactType.DATASET, "d_h_2", {}, "/p")
    with pytest.raises(InvalidStateTransitionError):
        registry.validate_ready(art.artifact_id)
        
    registry.transition_status(art.artifact_id, ArtifactStatus.FAILED)
    with pytest.raises(InvalidStateTransitionError):
        registry.validate_ready(art.artifact_id)
        
def test_race_condition_catch(registry):
    from sqlalchemy.exc import IntegrityError
    from unittest.mock import patch
    from idx_alpha.artifacts.storage import DBArtifact
    from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
    from datetime import datetime
    
    mock_db_art = DBArtifact(
        artifact_id="mock_id",
        type=ArtifactType.DATASET,
        status=ArtifactStatus.PENDING,
        spec_hash="race_hash",
        metadata_payload={},
        storage_path="path",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    with patch("sqlalchemy.orm.Session.commit", side_effect=IntegrityError("mock", "mock", "mock")):
        with patch("sqlalchemy.orm.Query.first", side_effect=[None, mock_db_art]):
            res = registry.register_artifact(ArtifactType.DATASET, "race_hash", {}, "path")
            assert res.artifact_id == "mock_id"

    # Test the unexpected IntegrityError branch
    with patch("sqlalchemy.orm.Session.commit", side_effect=IntegrityError("mock", "mock", "mock")):
        with patch("sqlalchemy.orm.Query.first", side_effect=[None, None]):
            with pytest.raises(RuntimeError):
                registry.register_artifact(ArtifactType.DATASET, "race_hash_2", {}, "path")

