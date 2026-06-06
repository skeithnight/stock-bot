import pytest
import sqlite3
import os
import tempfile
from unittest.mock import patch
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.exceptions import (
    StateStoreError,
    StateStoreLockError,
    StateStoreMonotonicityError
)

@pytest.fixture
def state_store():
    with tempfile.TemporaryDirectory() as tmpdirname:
        db_path = os.path.join(tmpdirname, "test.db")
        store = StateStore(db_path)
        yield store

def test_initial_watermark_none(state_store):
    assert state_store.get_watermark("ohlcv") is None

def test_update_and_get_watermark(state_store):
    state_store.update_watermark("ohlcv", "2026-06-01")
    assert state_store.get_watermark("ohlcv") == "2026-06-01"

def test_watermark_monotonicity_enforced(state_store):
    state_store.update_watermark("ohlcv", "2026-06-02")
    with pytest.raises(StateStoreMonotonicityError):
        state_store.update_watermark("ohlcv", "2026-06-01")

def test_watermark_monotonicity_equal(state_store):
    state_store.update_watermark("ohlcv", "2026-06-02")
    with pytest.raises(StateStoreMonotonicityError):
        state_store.update_watermark("ohlcv", "2026-06-02")

def test_lock_error_handling(state_store):
    # Simulate another connection holding the lock
    conn = sqlite3.connect(state_store.db_path)
    conn.execute("BEGIN IMMEDIATE")
    
    # StateStore should timeout and raise LockError
    with patch("sqlite3.connect") as mock_connect:
        import sqlite3 as sql
        mock_connect.side_effect = sql.OperationalError("database is locked")
        with pytest.raises(StateStoreLockError):
            state_store.update_watermark("ohlcv", "2026-06-03")
            
    conn.rollback()
    conn.close()

def test_general_operational_error(state_store):
    with patch("sqlite3.connect") as mock_connect:
        import sqlite3 as sql
        mock_connect.side_effect = sql.OperationalError("no such table")
        with pytest.raises(StateStoreError, match="no such table"):
            state_store.get_watermark("ohlcv")

def test_transaction_rollback_on_exception(state_store):
    state_store.update_watermark("ohlcv", "2026-06-01")
    
    with pytest.raises(StateStoreError):
        with state_store._transaction() as conn:
            conn.execute("UPDATE watermarks SET last_success_date = '2026-06-05'")
            raise Exception("Arbitrary error")
            
    assert state_store.get_watermark("ohlcv") == "2026-06-01"
