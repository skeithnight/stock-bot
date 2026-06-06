import pytest
import os
import json
import pandas as pd
import tempfile
from unittest.mock import patch
from idx_alpha.ingestion.persistence.storage_writer import StorageWriter
from idx_alpha.ingestion.models import StorageConfig
from idx_alpha.ingestion.exceptions import StorageWriterError

@pytest.fixture
def storage_writer():
    with tempfile.TemporaryDirectory() as tmpdirname:
        config = StorageConfig(
            raw_path=os.path.join(tmpdirname, "raw"),
            validated_path=os.path.join(tmpdirname, "validated"),
            failed_path=os.path.join(tmpdirname, "failed"),
            manifests_path=os.path.join(tmpdirname, "manifests")
        )
        yield StorageWriter(config)

def test_write_raw(storage_writer):
    payload = {"data": [1, 2, 3]}
    storage_writer.write_raw("ohlcv", "2026-06-01", payload)
    
    expected_path = os.path.join(storage_writer.config.raw_path, "ohlcv", "ohlcv_2026-06-01.json")
    assert os.path.exists(expected_path)
    
    with open(expected_path, "r") as f:
        data = json.load(f)
        assert data == payload

def test_write_validated(storage_writer):
    df = pd.DataFrame({"a": [1, 2]})
    storage_writer.write_validated("ohlcv", "2026-06-01", df)
    
    expected_path = os.path.join(storage_writer.config.validated_path, "ohlcv", "ohlcv_2026-06-01.parquet")
    assert os.path.exists(expected_path)
    
    loaded_df = pd.read_parquet(expected_path)
    assert len(loaded_df) == 2

def test_write_failed(storage_writer):
    df = pd.DataFrame({"a": [1, 2]})
    storage_writer.write_failed("ohlcv", "exec_123", df)
    
    expected_path = os.path.join(storage_writer.config.failed_path, "ohlcv", "exec_123_failed.parquet")
    assert os.path.exists(expected_path)
    
    loaded_df = pd.read_parquet(expected_path)
    assert len(loaded_df) == 2

def test_atomic_write_json_failure_cleans_tmp(storage_writer):
    payload = {"data": [1, 2, 3]}
    with patch("os.replace") as mock_replace:
        mock_replace.side_effect = Exception("Simulated crash")
        with pytest.raises(StorageWriterError):
            storage_writer.write_raw("ohlcv", "2026-06-01", payload)
            
    # The tmp file should have been cleaned up
    tmp_path = os.path.join(storage_writer.config.raw_path, "ohlcv", "ohlcv_2026-06-01.json.tmp")
    assert not os.path.exists(tmp_path)

def test_atomic_write_parquet_failure_cleans_tmp(storage_writer):
    df = pd.DataFrame({"a": [1, 2]})
    with patch("os.replace") as mock_replace:
        mock_replace.side_effect = Exception("Simulated crash")
        with pytest.raises(StorageWriterError):
            storage_writer.write_validated("ohlcv", "2026-06-01", df)
            
    # The tmp file should have been cleaned up
    tmp_path = os.path.join(storage_writer.config.validated_path, "ohlcv", "ohlcv_2026-06-01.parquet.tmp")
    assert not os.path.exists(tmp_path)
