import os
import json
from typing import Dict, Any
import pandas as pd
from idx_alpha.ingestion.models import StorageConfig
from idx_alpha.ingestion.exceptions import StorageWriterError

class StorageWriter:
    """Handles atomic writes to the filesystem for JSON and Parquet data."""
    
    def __init__(self, config: StorageConfig):
        self.config = config
        
    def _atomic_write_parquet(self, df: pd.DataFrame, target_path: str):
        tmp_path = f"{target_path}.tmp"
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        try:
            # We assume pyarrow is installed for to_parquet
            df.to_parquet(tmp_path, engine="pyarrow")
            os.replace(tmp_path, target_path)
        except Exception as e:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise StorageWriterError(f"Failed to atomically write Parquet to {target_path}: {e}")

    def _atomic_write_json(self, payload: Dict[str, Any], target_path: str):
        tmp_path = f"{target_path}.tmp"
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        try:
            with open(tmp_path, "w") as f:
                json.dump(payload, f)
            os.replace(tmp_path, target_path)
        except Exception as e:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise StorageWriterError(f"Failed to atomically write JSON to {target_path}: {e}")

    def write_raw(self, dataset_type: str, date_str: str, payload: Dict[str, Any]):
        """Write raw JSON payload."""
        path = os.path.join(self.config.raw_path, dataset_type, f"{dataset_type}_{date_str}.json")
        self._atomic_write_json(payload, path)

    def write_validated(self, dataset_type: str, date_str: str, df: pd.DataFrame):
        """Write normalized and validated DataFrame to parquet."""
        path = os.path.join(self.config.validated_path, dataset_type, f"{dataset_type}_{date_str}.parquet")
        self._atomic_write_parquet(df, path)

    def write_failed(self, dataset_type: str, execution_id: str, df: pd.DataFrame):
        """Write normalized but failed DataFrame to failed parquet path.
        Note: failed parquet uses execution_id for trace-ability."""
        path = os.path.join(self.config.failed_path, dataset_type, f"{execution_id}_failed.parquet")
        self._atomic_write_parquet(df, path)
