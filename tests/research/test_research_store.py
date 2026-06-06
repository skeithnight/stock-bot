import pytest
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.models import ResearchResult, ResearchManifest
from idx_alpha.research.exceptions import ResearchStateError

@pytest.fixture
def store(tmp_path):
    return ResearchStore(str(tmp_path))

def test_save_and_load_success(store):
    manifest = ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", "ts2")
    result = ResearchResult(manifest)
    
    store.save_experiment(result)
    loaded = store.load_experiment("id1")
    
    assert loaded is not None
    assert loaded.manifest.status == "SUCCESS"
    assert loaded.manifest.completion_timestamp == "ts2"

def test_save_and_load_failed(store):
    manifest = ResearchManifest("id1", "hash1", "FAILED", "2026-06-01", "2026-06-30", "ts", "ts2", "Err", "Msg")
    result = ResearchResult(manifest)
    
    store.save_experiment(result)
    loaded = store.load_experiment("id1")
    
    assert loaded is not None
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "Err"

def test_load_missing(store):
    assert store.load_experiment("id1") is None

def test_validate_experiment_missing(store):
    assert not store.validate_experiment("id1")

def test_validate_experiment_corrupted(store, tmp_path):
    d = tmp_path / "sandbox" / "id1"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text("{corrupted")
    assert not store.validate_experiment("id1")

def test_validate_experiment_invalid_status(store, tmp_path):
    d = tmp_path / "sandbox" / "id1"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text('{"experiment_id": "id1", "experiment_hash": "hash1", "status": "UNKNOWN"}')
    assert not store.validate_experiment("id1")

def test_validate_experiment_success(store):
    manifest = ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", "ts2")
    store.save_experiment(ResearchResult(manifest))
    assert store.validate_experiment("id1")

def test_delete_experiment_success(store):
    manifest = ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", "ts2")
    store.save_experiment(ResearchResult(manifest))
    
    assert store.load_experiment("id1") is not None
    store.delete_experiment("id1")
    assert store.load_experiment("id1") is None

def test_delete_experiment_running_raises(store):
    manifest = ResearchManifest("id1", "hash1", "RUNNING", "2026-06-01", "2026-06-30", "ts")
    store.save_experiment(ResearchResult(manifest))
    
    with pytest.raises(ResearchStateError, match="Cannot delete active RUNNING experiment"):
        store.delete_experiment("id1")

def test_delete_experiment_missing(store):
    # Should not raise
    store.delete_experiment("missing_id")

def test_delete_experiment_corrupted_allows_delete(store, tmp_path):
    d = tmp_path / "sandbox" / "id1"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text("{corrupted")
    
    store.delete_experiment("id1")
    assert not d.exists()

def test_list_experiments(store, tmp_path):
    assert store.list_experiments() == []
    
    manifest1 = ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", "ts2")
    store.save_experiment(ResearchResult(manifest1))
    
    manifest2 = ResearchManifest("id2", "hash2", "FAILED", "2026-06-01", "2026-06-30", "ts", "ts2", "Err", "Msg")
    store.save_experiment(ResearchResult(manifest2))
    
    # invalid experiment
    d = tmp_path / "sandbox" / "id3"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text("{corrupted")
    
    # tmp dir
    (tmp_path / "sandbox" / ".tmp_id4").mkdir()
    
    experiments = store.list_experiments()
    assert experiments == ["id1", "id2"]

def test_atomic_overwrite(store):
    manifest1 = ResearchManifest("id1", "hash1", "FAILED", "2026-06-01", "2026-06-30", "ts", "ts2", "Err1", "Msg")
    store.save_experiment(ResearchResult(manifest1))
    
    manifest2 = ResearchManifest("id1", "hash1", "FAILED", "2026-06-01", "2026-06-30", "ts", "ts2", "Err2", "Msg")
    store.save_experiment(ResearchResult(manifest2)) # Should hit os.path.exists(final_path) branch
    
    loaded = store.load_experiment("id1")
    assert loaded.manifest.error_type == "Err2"

def test_validate_experiment_ioerror(store, tmp_path):
    d = tmp_path / "sandbox" / "id1" / "manifest.json"
    d.parent.mkdir(parents=True)
    d.mkdir() # Make it a directory to trigger IOError when opening
    
    assert not store.validate_experiment("id1")
