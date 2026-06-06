import os
import json
import pytest
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.models import RiskResult, RiskManifest, RollingRiskMetrics

@pytest.fixture
def store(tmp_path):
    return RiskStore(str(tmp_path))

def test_save_and_load_success(store):
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=0.1, volatility_90d=0.12, volatility_252d=0.15,
        tracking_error_30d=0.04, tracking_error_90d=0.05, tracking_error_252d=0.06,
        sharpe_ratio_30d=1.0, sharpe_ratio_90d=1.1, sharpe_ratio_252d=1.2,
        information_ratio_30d=0.5, information_ratio_90d=0.6, information_ratio_252d=0.7
    )
    result = RiskResult(manifest, metrics)
    
    store.save_risk("2026-06-01", result)
    loaded = store.load_risk("2026-06-01")
    
    assert loaded is not None
    assert loaded.manifest.status == "SUCCESS"
    assert loaded.metrics is not None
    assert loaded.metrics.date == "2026-06-01"

def test_save_and_load_failed(store):
    manifest = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err", "Msg")
    result = RiskResult(manifest, None)
    
    store.save_risk("2026-06-01", result)
    loaded = store.load_risk("2026-06-01")
    
    assert loaded is not None
    assert loaded.manifest.status == "FAILED"
    assert loaded.manifest.error_type == "Err"
    assert loaded.metrics is None

def test_load_risk_missing(store):
    assert store.load_risk("2026-06-01") is None

def test_validate_partition_missing_files(store):
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_corrupted_json(store, tmp_path):
    d = tmp_path / "risk" / "date=2026-06-01"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text("{corrupted")
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_invalid_status(store, tmp_path):
    d = tmp_path / "risk" / "date=2026-06-01"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text('{"status": "PENDING"}')
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_success_missing_metrics(store, tmp_path):
    d = tmp_path / "risk" / "date=2026-06-01"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text('{"status": "SUCCESS"}')
    assert not store.validate_partition("2026-06-01")

def test_validate_partition_failed_with_metrics(store, tmp_path):
    d = tmp_path / "risk" / "date=2026-06-01"
    d.mkdir(parents=True)
    (d / "manifest.json").write_text('{"status": "FAILED"}') # missing error_type
    assert not store.validate_partition("2026-06-01")

def test_get_predecessor_date(store):
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=None, volatility_90d=None, volatility_252d=None,
        tracking_error_30d=None, tracking_error_90d=None, tracking_error_252d=None,
        sharpe_ratio_30d=None, sharpe_ratio_90d=None, sharpe_ratio_252d=None,
        information_ratio_30d=None, information_ratio_90d=None, information_ratio_252d=None
    )
    result = RiskResult(manifest, metrics)
    
    store.save_risk("2026-05-31", result)
    store.save_risk("2026-06-01", result)
    
    assert store.get_predecessor_date("2026-06-01") == "2026-05-31"

def test_get_predecessor_date_none_found(store):
    assert store.get_predecessor_date("2026-06-01") is None

def test_delete_partitions_on_or_after(store):
    manifest = RiskManifest("SUCCESS", "v1", "hash", "up_ts", "ts")
    metrics = RollingRiskMetrics(
        date="2026-06-01",
        volatility_30d=None, volatility_90d=None, volatility_252d=None,
        tracking_error_30d=None, tracking_error_90d=None, tracking_error_252d=None,
        sharpe_ratio_30d=None, sharpe_ratio_90d=None, sharpe_ratio_252d=None,
        information_ratio_30d=None, information_ratio_90d=None, information_ratio_252d=None
    )
    result = RiskResult(manifest, metrics)
    
    store.save_risk("2026-05-31", result)
    store.save_risk("2026-06-01", result)
    store.save_risk("2026-06-02", result)
    
    # Simulate a .tmp folder
    tmp_dir = os.path.join(store.base_path, "risk", "date=2026-06-01.tmp_1234")
    os.makedirs(tmp_dir)
    
    store.delete_partitions_on_or_after("2026-06-01")
    
    assert store.load_risk("2026-05-31") is not None
    assert store.load_risk("2026-06-01") is None
    assert store.load_risk("2026-06-02") is None
    assert not os.path.exists(tmp_dir)

def test_atomic_overwrite(store):
    manifest1 = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err1", "Msg")
    result1 = RiskResult(manifest1, None)
    store.save_risk("2026-06-01", result1)
    
    manifest2 = RiskManifest("FAILED", "v1", "hash", "up_ts", "ts", "Err2", "Msg")
    result2 = RiskResult(manifest2, None)
    store.save_risk("2026-06-01", result2) # Should hit os.path.exists(final_path) branch
    
    loaded = store.load_risk("2026-06-01")
    assert loaded.manifest.error_type == "Err2"

def test_validate_partition_ioerror(store, tmp_path):
    d = tmp_path / "risk" / "date=2026-06-01" / "manifest.json"
    d.parent.mkdir(parents=True)
    d.mkdir() # Make it a directory to trigger IOError when opening
    
    assert not store.validate_partition("2026-06-01")

def test_store_missing_base_path(tmp_path):
    store = RiskStore(str(tmp_path / "does_not_exist"))
    assert store.get_predecessor_date("2026-06-01") is None
    
    # Should safely return without error
    store.delete_partitions_on_or_after("2026-06-01")
