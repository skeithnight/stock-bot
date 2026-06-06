import os
import logging
import pandas as pd

class FactorStoreError(Exception):
    pass

logger = logging.getLogger(__name__)

def _atomic_write_parquet(df: pd.DataFrame, target_path: str) -> None:
    tmp_path = f"{target_path}.tmp"
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    try:
        df.to_parquet(tmp_path, engine="pyarrow")
        os.replace(tmp_path, target_path)
    except Exception as e:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise FactorStoreError(
            f"Failed to atomically write parquet to {target_path}: {e}"
        ) from e

class FactorStore:
    """
    Persists pipeline state (factors, rankings, signals) across Hive partitions.
    """
    def __init__(self, base_path: str):
        self.base_path = base_path

    def _partition_path(
        self,
        domain: str,
        pipeline_name: str,
        pipeline_version: str,
        date_str: str,
    ) -> str:
        return os.path.join(
            self.base_path,
            domain,
            pipeline_name,
            pipeline_version,
            f"date={date_str}",
            "data.parquet",
        )

    def write_factors(self, df: pd.DataFrame, pipeline_name: str, pipeline_version: str, date_str: str) -> str:
        path = self._partition_path("alpha_factors", pipeline_name, pipeline_version, date_str)
        _atomic_write_parquet(df, path)
        return path

    def write_rankings(self, df: pd.DataFrame, pipeline_name: str, pipeline_version: str, date_str: str) -> str:
        path = self._partition_path("rankings", pipeline_name, pipeline_version, date_str)
        _atomic_write_parquet(df, path)
        return path

    def write_signals(self, df: pd.DataFrame, pipeline_name: str, pipeline_version: str, date_str: str) -> str:
        path = self._partition_path("signals", pipeline_name, pipeline_version, date_str)
        _atomic_write_parquet(df, path)
        return path
