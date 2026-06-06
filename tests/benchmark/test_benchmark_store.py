import pytest
import shutil
import os
from pathlib import Path
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.models import BenchmarkManifest, RelativePerformance, BenchmarkResult

@pytest.fixture
def store_path(tmp_path):
    path = tmp_path / "benchmark_data"
    yield str(path)
    if path.exists():
        shutil.rmtree(path)

@pytest.fixture
def store(store_path):
    return BenchmarkStore(store_path)

def test_is_empty_store(store):
    assert store.is_empty_store()
    
    # Create valid partition
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    store.save_benchmark("2026-06-01", res)
    
    assert not store.is_empty_store()

def test_save_and_load_success(store):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    
    store.save_benchmark("2026-06-01", res)
    
    loaded = store.load_benchmark("2026-06-01")
    assert loaded.manifest.status == "SUCCESS"
    assert loaded.performance.date == "2026-06-01"
    assert loaded.performance.benchmark_daily_return == 0.01

def test_save_and_load_failed(store):
    manifest = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    res = BenchmarkResult(manifest, None)
    
    store.save_benchmark("2026-06-01", res)
    
    loaded = store.load_benchmark("2026-06-01")
    assert loaded.manifest.status == "FAILED"
    assert loaded.performance is None
    assert loaded.manifest.error_type == "Err"

def test_atomic_overwrite(store):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    store.save_benchmark("2026-06-01", res)
    
    manifest2 = BenchmarkManifest("FAILED", "v1", "hash", "up_ts", "ts", "E", "M")
    res2 = BenchmarkResult(manifest2, None)
    store.save_benchmark("2026-06-01", res2)
    
    loaded = store.load_benchmark("2026-06-01")
    assert loaded.manifest.status == "FAILED"

def test_validate_partition_missing_files(store):
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_corrupted_json(store, store_path):
    path = Path(store_path) / "date=2026-06-01"
    path.mkdir()
    with open(path / "manifest.json", "w") as f:
        f.write("{invalid json")
        
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_invalid_status(store, store_path):
    path = Path(store_path) / "date=2026-06-01"
    path.mkdir()
    with open(path / "manifest.json", "w") as f:
        f.write('{"status": "PENDING"}')
        
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_success_missing_performance(store, store_path):
    path = Path(store_path) / "date=2026-06-01"
    path.mkdir()
    with open(path / "manifest.json", "w") as f:
        f.write('{"status": "SUCCESS"}')
        
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_success_malformed_performance(store, store_path):
    path = Path(store_path) / "date=2026-06-01"
    path.mkdir()
    with open(path / "manifest.json", "w") as f:
        f.write('{"status": "SUCCESS", "performance": {"date": "2026-06-01"}}') # missing fields
        
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_failed_with_performance(store, store_path):
    path = Path(store_path) / "date=2026-06-01"
    path.mkdir()
    with open(path / "manifest.json", "w") as f:
        f.write('{"status": "FAILED", "performance": {}}')
        
    assert not store.validate_partition("2026-06-01")

def test_get_predecessor_date(store):
    assert store.get_predecessor_date("2026-06-03") is None
    
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    store.save_benchmark("2026-06-01", res)
    store.save_benchmark("2026-06-03", res)
    
    assert store.get_predecessor_date("2026-06-03") == "2026-06-01"
    assert store.get_predecessor_date("2026-06-05") == "2026-06-03"

def test_delete_partitions_on_or_after(store, store_path):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    
    store.save_benchmark("2026-06-01", res)
    store.save_benchmark("2026-06-02", res)
    store.save_benchmark("2026-06-03", res)
    
    # tmp dir
    (Path(store_path) / ".tmp_date=2026-06-03").mkdir()
    
    store.delete_partitions_on_or_after("2026-06-02")
    
    assert (Path(store_path) / "date=2026-06-01").exists()
    assert not (Path(store_path) / "date=2026-06-02").exists()
    assert not (Path(store_path) / "date=2026-06-03").exists()
    assert not (Path(store_path) / ".tmp_date=2026-06-03").exists()

def test_load_benchmark_missing(store):
    with pytest.raises(FileNotFoundError):
        store.load_benchmark("2026-06-01")

def test_store_missing_base_path(store, store_path):
    shutil.rmtree(store_path)
    assert store.is_empty_store()
    assert store.get_predecessor_date("2026-06-01") is None
    store.delete_partitions_on_or_after("2026-06-01") # should not crash

def test_get_predecessor_date_none_found(store):
    manifest = BenchmarkManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = RelativePerformance("2026-06-01", 0.01, 0.01, 1.01, 1.01, 0.01)
    res = BenchmarkResult(manifest, perf)
    store.save_benchmark("2026-06-01", res)
    assert store.get_predecessor_date("2026-05-01") is None

