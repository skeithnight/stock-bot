import pytest
import os
import json
import shutil
from pathlib import Path
import pandas as pd
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.models import AnalyticsManifest, DailyPerformance, AnalyticsMetrics, AnalyticsResult

@pytest.fixture
def store(tmp_path):
    return AnalyticsStore(str(tmp_path / "analytics"))

@pytest.fixture
def sample_result_success():
    manifest = AnalyticsManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    perf = DailyPerformance("2026-06-01", 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0)
    
    idx = ["AAPL"]
    metrics = AnalyticsMetrics(
        asset_returns=pd.Series([0.1], index=idx),
        pnl_contribution=pd.Series([0.1], index=idx),
        drifted_weights=pd.Series([1.0], index=idx)
    )
    return AnalyticsResult(manifest, perf, metrics)

@pytest.fixture
def sample_result_failed():
    manifest = AnalyticsManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    return AnalyticsResult(manifest)

def test_is_empty_store(store, sample_result_success):
    assert store.is_empty_store()
    store.save_analytics("2026-06-01", sample_result_success)
    assert not store.is_empty_store()

def test_save_and_load_success(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    res = store.load_analytics("2026-06-01")
    
    assert res.manifest.status == "SUCCESS"
    assert res.performance.cumulative_return == 1.0
    assert res.metrics.asset_returns["AAPL"] == 0.1

def test_save_and_load_failed(store, sample_result_failed):
    store.save_analytics("2026-06-01", sample_result_failed)
    res = store.load_analytics("2026-06-01")
    
    assert res.manifest.status == "FAILED"
    assert res.performance is None
    assert res.metrics is None
    
    # Verify no parquet file exists
    assert not (store._get_partition_path("2026-06-01") / "metrics.parquet").exists()

def test_atomic_overwrite(store, sample_result_success, sample_result_failed):
    # Save SUCCESS
    store.save_analytics("2026-06-01", sample_result_success)
    assert store.load_analytics("2026-06-01").manifest.status == "SUCCESS"
    
    # Safely replace with FAILED
    store.save_analytics("2026-06-01", sample_result_failed)
    res = store.load_analytics("2026-06-01")
    assert res.manifest.status == "FAILED"
    assert res.performance is None

def test_validate_partition_failed_with_parquet(store, sample_result_failed):
    store.save_analytics("2026-06-01", sample_result_failed)
    # Force inject a parquet file
    part_path = store._get_partition_path("2026-06-01")
    pd.DataFrame().to_parquet(part_path / "metrics.parquet")
    
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_success_missing_parquet(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    part_path = store._get_partition_path("2026-06-01")
    os.remove(part_path / "metrics.parquet")
    
    assert not store.validate_partition("2026-06-01")
    with pytest.raises(FileNotFoundError):
        store.load_analytics("2026-06-01")

def test_corrupted_manifest(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    part_path = store._get_partition_path("2026-06-01")
    
    with open(part_path / "manifest.json", "w") as f:
        f.write("{ invalid json")
        
    assert not store.validate_partition("2026-06-01")
    with pytest.raises(json.JSONDecodeError):
        store.load_analytics("2026-06-01")

def test_corrupted_parquet(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    part_path = store._get_partition_path("2026-06-01")
    
    with open(part_path / "metrics.parquet", "wb") as f:
        f.write(b"corrupted bytes")
        
    # Validation returns True because it only checks existence of parquet, not contents
    # But load_analytics must raise
    import pyarrow.lib
    with pytest.raises(pyarrow.lib.ArrowInvalid):
        store.load_analytics("2026-06-01")

def test_get_predecessor_date(store, sample_result_success, sample_result_failed):
    store.save_analytics("2026-06-01", sample_result_success)
    store.save_analytics("2026-06-03", sample_result_failed)
    
    # 2026-06-02 should see 2026-06-01
    assert store.get_predecessor_date("2026-06-02") == "2026-06-01"
    
    # 2026-06-04 should see 2026-06-03
    assert store.get_predecessor_date("2026-06-04") == "2026-06-03"

def test_delete_partitions_on_or_after(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    store.save_analytics("2026-06-02", sample_result_success)
    store.save_analytics("2026-06-03", sample_result_success)
    
    # Create an orphaned tmp directory
    tmp_path = store._get_tmp_partition_path("2026-06-02")
    tmp_path.mkdir(parents=True)
    
    store.delete_partitions_on_or_after("2026-06-02")
    
    assert store.get_predecessor_date("2026-06-05") == "2026-06-01"
    assert not store._get_partition_path("2026-06-02").exists()
    assert not store._get_partition_path("2026-06-03").exists()
    assert not store._get_tmp_partition_path("2026-06-02").exists()

def test_store_missing_base_path(tmp_path):
    store = AnalyticsStore(str(tmp_path / "missing"))
    shutil.rmtree(store.base_path) # Delete it after init
    
    assert store.is_empty_store()
    assert store.get_predecessor_date("2026-06-01") is None
    store.delete_partitions_on_or_after("2026-06-01") # Should not crash
    
def test_validate_partition_missing_files(store):
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_invalid_status(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    part_path = store._get_partition_path("2026-06-01")
    with open(part_path / "manifest.json", "w") as f:
        json.dump({"status": "WEIRD_STATUS"}, f)
    
    assert not store.validate_partition("2026-06-01")

def test_get_predecessor_date_none_found(store, sample_result_success):
    store.save_analytics("2026-06-01", sample_result_success)
    assert store.get_predecessor_date("2026-05-01") is None

def test_load_analytics_missing_partition(store):
    with pytest.raises(FileNotFoundError):
        store.load_analytics("2026-06-01")
