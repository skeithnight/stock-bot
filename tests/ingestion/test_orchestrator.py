import pytest
import os
import json
import tempfile
import pandas as pd
from unittest.mock import patch, MagicMock

from idx_alpha.ingestion.orchestrator import IngestionOrchestrator, DatasetExecutionRegistry
from idx_alpha.ingestion.config.config import IngestionConfig, StorageConfig, ProvidersConfig, ProviderConfig, ResilienceConfig, SchedulerConfig
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.persistence.storage_writer import StorageWriter
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher
from idx_alpha.ingestion.providers.provider_selector import ProviderSelector
from idx_alpha.ingestion.exceptions import (
    StateStoreLockError, AuthError, SchemaDriftError, TransientNetworkError, FatalProviderError, StorageWriterError
)

@pytest.fixture
def orchestrator_deps():
    with tempfile.TemporaryDirectory() as tmpdirname:
        # Build mocked configs
        res_cfg = ResilienceConfig(max_attempts=1, backoff_multiplier=1.0, max_wait_seconds=1)
        p_cfg = ProviderConfig(name="idx", base_url="http://idx", rate_limit_tps=5, timeout_seconds=1)
        providers_cfg = {"ohlcv": ProvidersConfig(primary=p_cfg, secondary=p_cfg)}
        store_cfg = StorageConfig(
            raw_path=os.path.join(tmpdirname, "raw"),
            validated_path=os.path.join(tmpdirname, "validated"),
            failed_path=os.path.join(tmpdirname, "failed"),
            manifests_path=os.path.join(tmpdirname, "manifests")
        )
        config = IngestionConfig(
            scheduler=SchedulerConfig(type="background", timezone="UTC"),
            providers=providers_cfg,
            resilience=res_cfg,
            storage=store_cfg
        )
        
        state_store = StateStore(os.path.join(tmpdirname, "db.sqlite"))
        storage_writer = StorageWriter(store_cfg)
        artifact_publisher = ArtifactPublisher(store_cfg)
        provider_selector = ProviderSelector(providers_cfg)
        
        with patch("idx_alpha.ingestion.orchestrator.ValidationEngine") as mock_ve:
            # mock validation config
            mock_ve.return_value.config = {"validation": {"version": "1.0"}}
            orch = IngestionOrchestrator(config, state_store, storage_writer, artifact_publisher, provider_selector)
            yield orch, tmpdirname

def test_registry_lock():
    reg = DatasetExecutionRegistry()
    assert reg.acquire_lock("a") is True
    assert reg.is_locked("a") is True
    assert reg.acquire_lock("a") is False
    reg.release_lock("a")
    assert reg.is_locked("a") is False
    assert reg.acquire_lock("a") is True

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_successful_run(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    
    df = pd.DataFrame({"symbol": ["BBCA"], "date": ["2026-06-01"], "open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0], "volume": [1.0]})
    df.set_index(["symbol", "date"], inplace=True)
    
    mock_fetch.return_value = ({"raw": True}, df, "idx", "1.0.0")
    
    with patch.object(orch.validation_engine, "validate") as mock_val:
        mock_val_result = MagicMock()
        mock_val_result.status = "PASSED"
        mock_val.return_value = mock_val_result
        
        orch.run_dataset("ohlcv")
        
        # Verify watermark
        assert orch.state_store.get_watermark("ohlcv") is not None
        
        # Verify raw
        raw_files = os.listdir(os.path.join(tmpdir, "raw", "ohlcv"))
        assert len(raw_files) == 1
        
        # Verify validated
        val_files = os.listdir(os.path.join(tmpdir, "validated", "ohlcv"))
        assert len(val_files) == 1
        
        # Verify manifests
        man_files = os.listdir(os.path.join(tmpdir, "manifests"))
        assert len(man_files) == 1

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_auth_error_routing(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    mock_fetch.side_effect = AuthError("Invalid token")
    
    orch.run_dataset("ohlcv")
    
    # Verify watermark is NOT updated
    assert orch.state_store.get_watermark("ohlcv") is None
    
    # Verify FailureArtifact published
    fail_files = os.listdir(os.path.join(tmpdir, "failed"))
    assert any("failure.json" in f for f in fail_files)

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_schema_drift_routing(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    mock_fetch.side_effect = SchemaDriftError("Bad schema")
    
    orch.run_dataset("ohlcv")
    assert orch.state_store.get_watermark("ohlcv") is None
    
    fail_files = os.listdir(os.path.join(tmpdir, "failed"))
    assert any("failure.json" in f for f in fail_files)
    # No parquets
    assert not any(".parquet" in f for f in fail_files)

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_system_error_reraises(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    mock_fetch.side_effect = TypeError("Bad code")
    
    with pytest.raises(TypeError):
        orch.run_dataset("ohlcv")

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_validation_failure_routing(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    df = pd.DataFrame({"a": [1]}) # Bad schema
    mock_fetch.return_value = ({"raw": True}, df, "idx", "1.0.0")
    
    with patch.object(orch.validation_engine, "validate") as mock_val:
        mock_val_result = MagicMock()
        mock_val_result.status = "FAILED"
        mock_val.return_value = mock_val_result
        
        orch.run_dataset("ohlcv")
        
        # Verify watermark is NOT updated
        assert orch.state_store.get_watermark("ohlcv") is None
        
        # Verify Failed Parquet and FailureArtifact
        fail_files = os.listdir(os.path.join(tmpdir, "failed", "ohlcv"))
        assert any(".parquet" in f for f in fail_files)

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_replay_execution_does_not_update_watermark(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    
    # We must mock manifest and raw json on disk
    manifest_path = os.path.join(tmpdir, "manifests", "job_ohlcv_old123.json")
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    with open(manifest_path, "w") as f:
        json.dump({"strategy_version": "1.0.0", "validation_version": "1.0.0"}, f)
        
    raw_path = os.path.join(tmpdir, "raw", "ohlcv", "ohlcv_2026-06-01.json")
    os.makedirs(os.path.dirname(raw_path), exist_ok=True)
    with open(raw_path, "w") as f:
        json.dump({"results": []}, f)
        
    # Set a dummy watermark
    orch.state_store.update_watermark("ohlcv", "2026-06-01")
    
    with patch.object(orch.validation_engine, "validate") as mock_val:
        mock_val_result = MagicMock()
        mock_val_result.status = "PASSED"
        mock_val.return_value = mock_val_result
        
        orch.replay_execution("old123", "ohlcv", "2026-06-01")
        
        # Watermark MUST remain unchanged
        assert orch.state_store.get_watermark("ohlcv") == "2026-06-01"
        
        # New manifest should be generated
        man_files = os.listdir(os.path.join(tmpdir, "manifests"))
        assert len(man_files) == 2 # old123 + the new replay manifest

@patch("idx_alpha.ingestion.orchestrator.IngestionOrchestrator._fetch_from_provider")
def test_replay_ignores_metadata(mock_fetch, orchestrator_deps):
    orch, tmpdir = orchestrator_deps
    
    # We mock a newer manifest format with arbitrary metadata
    manifest_path = os.path.join(tmpdir, "manifests", "job_ohlcv_new456.json")
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    with open(manifest_path, "w") as f:
        json.dump({
            "strategy_version": "1.0.0",
            "validation_version": "1.0.0",
            "metadata": {
                "future_field": "value",
                "feature_version": "99.99"
            }
        }, f)
        
    raw_path = os.path.join(tmpdir, "raw", "ohlcv", "ohlcv_2026-06-02.json")
    os.makedirs(os.path.dirname(raw_path), exist_ok=True)
    with open(raw_path, "w") as f:
        json.dump({"results": []}, f)
        
    with patch.object(orch.validation_engine, "validate") as mock_val:
        mock_val_result = MagicMock()
        mock_val_result.status = "PASSED"
        mock_val.return_value = mock_val_result
        
        orch.replay_execution("new456", "ohlcv", "2026-06-02")
        
        # New manifest should be generated successfully, ignoring the extraneous metadata
        man_files = os.listdir(os.path.join(tmpdir, "manifests"))
        assert len(man_files) == 2 # new456 + the new replay manifest
