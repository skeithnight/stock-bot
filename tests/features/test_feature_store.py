"""Tests for FeatureStore — Sprint 2 Batch 2."""

import os
import tempfile

import pandas as pd
import pytest

from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.features.exceptions import FeatureStoreError


@pytest.fixture
def store_and_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        store = FeatureStore(base_path=tmpdir)
        yield store, tmpdir


@pytest.fixture
def sample_df():
    index = pd.MultiIndex.from_tuples(
        [("BBCA", "2026-06-04"), ("TLKM", "2026-06-04")],
        names=["symbol", "date"],
    )
    return pd.DataFrame(
        {"close": [100.0, 200.0], "rsi": [55.0, 48.0]},
        index=index,
    )


class TestFeatureStorePaths:

    def test_partition_path_format(self, store_and_dir):
        store, tmpdir = store_and_dir
        path = store._partition_path("core_features", "v1.0", "2026-06-04")
        expected = os.path.join(
            tmpdir, "features", "core_features", "v1.0", "date=2026-06-04", "data.parquet"
        )
        assert path == expected

    def test_partition_exists_false_before_write(self, store_and_dir):
        store, _ = store_and_dir
        assert not store.partition_exists("core_features", "v1.0", "2026-06-04")


class TestFeatureStoreWrite:

    def test_write_creates_file(self, store_and_dir, sample_df):
        store, tmpdir = store_and_dir
        store.write_feature_set(sample_df, "core_features", "v1.0", "2026-06-04")
        assert store.partition_exists("core_features", "v1.0", "2026-06-04")

    def test_write_returns_path(self, store_and_dir, sample_df):
        store, tmpdir = store_and_dir
        path = store.write_feature_set(sample_df, "core_features", "v1.0", "2026-06-04")
        assert path.endswith("data.parquet")
        assert os.path.exists(path)

    def test_write_no_tmp_file_left(self, store_and_dir, sample_df):
        store, tmpdir = store_and_dir
        store.write_feature_set(sample_df, "core_features", "v1.0", "2026-06-04")
        partition_dir = os.path.join(
            tmpdir, "features", "core_features", "v1.0", "date=2026-06-04"
        )
        files = os.listdir(partition_dir)
        assert all(not f.endswith(".tmp") for f in files)

    def test_replay_overwrite_is_idempotent(self, store_and_dir, sample_df):
        store, _ = store_and_dir
        store.write_feature_set(sample_df, "core_features", "v1.0", "2026-06-04")

        # Modify df and overwrite — simulates replay
        modified = sample_df.copy()
        modified["close"] = 999.0
        store.write_feature_set(modified, "core_features", "v1.0", "2026-06-04")

        result = store.read_feature_set("core_features", "v1.0", "2026-06-04")
        assert (result["close"] == 999.0).all()


class TestFeatureStoreRead:

    def test_read_returns_correct_data(self, store_and_dir, sample_df):
        store, _ = store_and_dir
        store.write_feature_set(sample_df, "core_features", "v1.0", "2026-06-04")
        result = store.read_feature_set("core_features", "v1.0", "2026-06-04")
        assert "close" in result.columns
        assert "rsi" in result.columns
        assert len(result) == 2

    def test_read_missing_partition_raises(self, store_and_dir):
        store, _ = store_and_dir
        with pytest.raises(FeatureStoreError, match="not found"):
            store.read_feature_set("nonexistent", "v1.0", "2026-06-04")
