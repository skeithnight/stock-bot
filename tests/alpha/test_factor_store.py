import os
import shutil
import pytest
import pandas as pd
from unittest.mock import patch

from idx_alpha.alpha.factor_store import FactorStore, FactorStoreError

@pytest.fixture
def store(tmp_path):
    base_dir = tmp_path / "data"
    return FactorStore(str(base_dir))

def test_factor_write_success(store):
    df = pd.DataFrame({'val': [1.0]})
    path = store.write_factors(df, 'test_pipe', '1.0', '2026-01-01')
    
    assert os.path.exists(path)
    assert 'alpha_factors' in path
    
    loaded = pd.read_parquet(path)
    pd.testing.assert_frame_equal(df, loaded)

def test_ranking_write_success(store):
    df = pd.DataFrame({'val': [1.0]})
    path = store.write_rankings(df, 'test_pipe', '1.0', '2026-01-01')
    
    assert os.path.exists(path)
    assert 'rankings' in path

def test_signal_write_success(store):
    df = pd.DataFrame({'val': [1.0]})
    path = store.write_signals(df, 'test_pipe', '1.0', '2026-01-01')
    
    assert os.path.exists(path)
    assert 'signals' in path

def test_partition_layout_verification(store):
    df = pd.DataFrame({'val': [1.0]})
    path = store.write_factors(df, 'my_pipe', 'v2', '2026-01-02')
    
    expected_suffix = os.path.join("alpha_factors", "my_pipe", "v2", "date=2026-01-02", "data.parquet")
    assert path.endswith(expected_suffix)

def test_replay_overwrite_idempotency(store):
    df1 = pd.DataFrame({'val': [1.0]})
    df2 = pd.DataFrame({'val': [2.0]})
    
    path1 = store.write_factors(df1, 'my_pipe', 'v1', '2026-01-01')
    path2 = store.write_factors(df2, 'my_pipe', 'v1', '2026-01-01')
    
    assert path1 == path2
    loaded = pd.read_parquet(path2)
    pd.testing.assert_frame_equal(df2, loaded)

@patch('os.replace')
def test_atomic_overwrite_failure(mock_replace, store):
    # Simulate an error during os.replace
    mock_replace.side_effect = PermissionError("Cannot replace")
    
    df = pd.DataFrame({'val': [1.0]})
    with pytest.raises(FactorStoreError, match="Failed to atomically write"):
        store.write_factors(df, 'my_pipe', 'v1', '2026-01-01')
