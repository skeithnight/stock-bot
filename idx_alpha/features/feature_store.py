"""
Feature Store — Sprint 2 Batch 2

Responsibilities:
- Persist feature DataFrames using Hive-style partitioning.
- Delegate atomic writes to Sprint 1 StorageWriter pattern.
- Provide deterministic path generation for read and write.
- Support replay overwrite (idempotent writes).

Storage layout:
  {base_path}/features/{feature_set_name}/{pipeline_version}/date={YYYY-MM-DD}/data.parquet
"""

import logging
import os

import pandas as pd

from idx_alpha.features.exceptions import FeatureStoreError

logger = logging.getLogger(__name__)


def _atomic_write_parquet(df: pd.DataFrame, target_path: str) -> None:
    """
    Atomic parquet write: write to .tmp then os.replace.
    Mirrors Sprint 1 StorageWriter._atomic_write_parquet contract exactly.
    """
    tmp_path = f"{target_path}.tmp"
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    try:
        df.to_parquet(tmp_path, engine="pyarrow")
        os.replace(tmp_path, target_path)
    except Exception as e:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise FeatureStoreError(
            f"Failed to atomically write feature parquet to {target_path}: {e}"
        ) from e


class FeatureStore:
    """
    Persists and reads versioned feature DataFrames.

    Storage layout (Hive-partitioned, DuckDB/Polars/Spark compatible):
      {base_path}/features/{feature_set_name}/{pipeline_version}/date={date}/data.parquet

    Key contracts:
    - All writes are atomic (tmp → replace).
    - Replay overwrites are idempotent — same path, same atomic replace.
    - Reads return a DataFrame as written; caller is responsible for schema checks.
    """

    def __init__(self, base_path: str):
        """
        base_path: root storage directory (e.g., '/data/stock-bot').
        Feature partitions are created beneath {base_path}/features/...
        """
        self.base_path = base_path

    # ------------------------------------------------------------------
    # Path Helpers
    # ------------------------------------------------------------------

    def _partition_path(
        self,
        feature_set_name: str,
        pipeline_version: str,
        date_str: str,
    ) -> str:
        """
        Generate the canonical Hive partition path for a feature set.

        Example:
          /data/features/core_features/v1.0/date=2026-06-04/data.parquet
        """
        return os.path.join(
            self.base_path,
            "features",
            feature_set_name,
            pipeline_version,
            f"date={date_str}",
            "data.parquet",
        )

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def write_feature_set(
        self,
        df: pd.DataFrame,
        feature_set_name: str,
        pipeline_version: str,
        date_str: str,
    ) -> str:
        """
        Atomically write a feature DataFrame to its Hive partition path.

        Returns the resolved path for logging/manifest purposes.
        Supports replay: writing to an existing path overwrites it atomically.
        """
        path = self._partition_path(feature_set_name, pipeline_version, date_str)
        logger.info(
            f"FeatureStore writing '{feature_set_name}' v{pipeline_version} "
            f"date={date_str} → {path}"
        )
        _atomic_write_parquet(df, path)
        return path

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def read_feature_set(
        self,
        feature_set_name: str,
        pipeline_version: str,
        date_str: str,
    ) -> pd.DataFrame:
        """
        Read a feature parquet for the given set, version, and date.

        Raises FeatureStoreError if the partition does not exist.
        """
        path = self._partition_path(feature_set_name, pipeline_version, date_str)
        if not os.path.exists(path):
            raise FeatureStoreError(
                f"Feature partition not found: {path}. "
                f"Ensure '{feature_set_name}' v{pipeline_version} date={date_str} "
                "has been written before reading."
            )
        try:
            return pd.read_parquet(path, engine="pyarrow")
        except Exception as e:
            raise FeatureStoreError(
                f"Failed to read feature parquet from {path}: {e}"
            ) from e

    def partition_exists(
        self,
        feature_set_name: str,
        pipeline_version: str,
        date_str: str,
    ) -> bool:
        """Return True if the partition file exists on disk."""
        path = self._partition_path(feature_set_name, pipeline_version, date_str)
        return os.path.exists(path)
