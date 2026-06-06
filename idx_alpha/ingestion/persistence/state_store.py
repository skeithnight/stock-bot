import sqlite3
import os
from typing import Optional
from contextlib import contextmanager
from idx_alpha.ingestion.exceptions import (
    StateStoreError,
    StateStoreLockError,
    StateStoreMonotonicityError
)

class StateStore:
    """Manages ingestion watermarks using SQLite with per-transaction isolated connections."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
        
    def _init_db(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=5.0) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute('''
                CREATE TABLE IF NOT EXISTS watermarks (
                    dataset_type TEXT PRIMARY KEY,
                    last_success_date TEXT NOT NULL
                )
            ''')
            
    @contextmanager
    def _transaction(self):
        """Yields an isolated connection with BEGIN IMMEDIATE locked transaction."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except sqlite3.OperationalError as e:
            if conn:
                conn.rollback()
            if "database is locked" in str(e).lower():
                raise StateStoreLockError(f"Could not acquire lock after timeout: {e}")
            raise StateStoreError(f"Database operational error: {e}")
        except StateStoreError as e:
            if conn:
                conn.rollback()
            raise e
        except Exception as e:
            if conn:
                conn.rollback()
            raise StateStoreError(f"Transaction failed: {e}")
        finally:
            if conn:
                conn.close()

    def get_watermark(self, dataset_type: str) -> Optional[str]:
        """Fetch the current watermark date for a dataset."""
        with self._transaction() as conn:
            cursor = conn.execute("SELECT last_success_date FROM watermarks WHERE dataset_type = ?", (dataset_type,))
            row = cursor.fetchone()
            return row[0] if row else None

    def update_watermark(self, dataset_type: str, new_date: str):
        """Update the watermark, enforcing monotonicity."""
        with self._transaction() as conn:
            cursor = conn.execute("SELECT last_success_date FROM watermarks WHERE dataset_type = ?", (dataset_type,))
            row = cursor.fetchone()
            
            if row:
                current_date = row[0]
                if new_date <= current_date:
                    raise StateStoreMonotonicityError(
                        f"New date {new_date} is not strictly greater than current {current_date}"
                    )
            
            conn.execute(
                "INSERT INTO watermarks (dataset_type, last_success_date) VALUES (?, ?) "
                "ON CONFLICT(dataset_type) DO UPDATE SET last_success_date = ?",
                (dataset_type, new_date, new_date)
            )
