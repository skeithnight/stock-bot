import pytest
import datetime
import pandas as pd
import json
import shutil
from pathlib import Path
from idx_alpha.portfolio.portfolio_store import PortfolioStore

@pytest.fixture
def store(tmp_path):
    store = PortfolioStore(str(tmp_path))
    yield store

def test_is_empty_store(store, tmp_path):
    assert store.is_empty_store() is True
    
    # Create empty dir
    store.executions_path.mkdir(parents=True)
    assert store.is_empty_store() is True
    
    # Add a file
    (store.executions_path / "foo.txt").touch()
    assert store.is_empty_store() is False

def test_save_and_load_execution(store):
    date = datetime.date(2026, 6, 1)
    weights = pd.Series([0.1, 0.2], index=["A", "B"])
    manifest = {"test": 123, "status": "SUCCESS"}
    
    store.save_execution(date, weights, manifest)
    
    assert store.validate_execution_partition(date) is True
    
    loaded_weights, loaded_manifest = store.load_execution(date)
    pd.testing.assert_series_equal(weights, loaded_weights, check_names=False)
    assert loaded_manifest == manifest

def test_save_atomic_overwrite(store):
    date = datetime.date(2026, 6, 1)
    w1 = pd.Series([0.1], index=["A"])
    m1 = {"v": 1, "status": "SUCCESS"}
    store.save_execution(date, w1, m1)
    
    w2 = pd.Series([0.2], index=["B"])
    m2 = {"v": 2, "status": "SUCCESS"}
    store.save_execution(date, w2, m2)
    
    loaded_w, loaded_m = store.load_execution(date)
    pd.testing.assert_series_equal(w2, loaded_w, check_names=False)
    assert loaded_m == m2

def test_get_predecessor_date(store):
    assert store.get_predecessor_date(datetime.date(2026, 6, 5)) is None
    
    store.save_execution(datetime.date(2026, 6, 1), pd.Series([0.1]), {"1": 1, "status": "SUCCESS"})
    store.save_execution(datetime.date(2026, 6, 2), pd.Series([0.2]), {"2": 2, "status": "SUCCESS"})
    store.save_execution(datetime.date(2026, 6, 4), pd.Series([0.4]), {"4": 4, "status": "SUCCESS"})
    
    assert store.get_predecessor_date(datetime.date(2026, 6, 4)) == datetime.date(2026, 6, 2)
    assert store.get_predecessor_date(datetime.date(2026, 6, 5)) == datetime.date(2026, 6, 4)
    assert store.get_predecessor_date(datetime.date(2026, 6, 1)) is None

def test_delete_partitions_on_or_after(store):
    store.save_execution(datetime.date(2026, 6, 1), pd.Series([0.1]), {"1": 1, "status": "SUCCESS"})
    store.save_execution(datetime.date(2026, 6, 2), pd.Series([0.2]), {"2": 2, "status": "SUCCESS"})
    store.save_execution(datetime.date(2026, 6, 3), pd.Series([0.3]), {"3": 3, "status": "SUCCESS"})
    
    store.delete_partitions_on_or_after(datetime.date(2026, 6, 2))
    
    assert store.validate_execution_partition(datetime.date(2026, 6, 1)) is True
    assert store.validate_execution_partition(datetime.date(2026, 6, 2)) is False
    assert store.validate_execution_partition(datetime.date(2026, 6, 3)) is False

def test_load_execution_missing(store):
    with pytest.raises(FileNotFoundError):
        store.load_execution(datetime.date(2026, 6, 1))

def test_validate_execution_partition_failed(store):
    date = datetime.date(2026, 6, 1)
    store.save_execution(date, None, {"status": "FAILED"})
    assert store.validate_execution_partition(date) is True
    
    weights, loaded_manifest = store.load_execution(date)
    assert weights is None
    assert loaded_manifest["status"] == "FAILED"

def test_validate_execution_partition_corrupted_json(store):
    date = datetime.date(2026, 6, 1)
    store.save_execution(date, None, {"status": "FAILED"})
    
    # Corrupt json
    manifest_path = store.executions_path / f"date={date.isoformat()}" / "manifest.json"
    with open(manifest_path, "w") as f:
        f.write("{invalid_json}")
        
    assert store.validate_execution_partition(date) is False

def test_load_success_missing_weights(store):
    date = datetime.date(2026, 6, 1)
    store.save_execution(date, pd.Series([0.1]), {"status": "SUCCESS"})
    
    # Delete weights
    (store.executions_path / f"date={date.isoformat()}" / "weights.parquet").unlink()
    
    assert store.validate_execution_partition(date) is False
    with pytest.raises(FileNotFoundError, match="SUCCESS partition missing weights"):
        store.load_execution(date)
