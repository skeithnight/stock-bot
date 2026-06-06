"""
Tests for FeatureOrchestrator — Sprint 2 Batch 4

Covers:
- Success path (all three commits)
- Domain failure (validation error)
- Hash mismatch failure
- Replay success (STRICT)
- Replay hash failure
- Watermark isolation (feature_ namespace)
- Manifest publication
- FailureArtifact publication
- Watermark NOT updated on replay
- System failure re-raise
- Target date derivation from watermark
"""

import os
import json
import tempfile
from unittest.mock import MagicMock, patch, call
from typing import Optional

import numpy as np
import pandas as pd
import pytest

from idx_alpha.features.feature_orchestrator import (
    FeatureOrchestrator,
    _feature_watermark_key,
    _next_date,
    _ohlcv_path,
)
from idx_alpha.features.feature_pipeline import FeaturePipeline, STRICT, BEST_EFFORT
from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.features.feature_registry import FeatureRegistry
from idx_alpha.features.feature_validator import FeatureValidator
from idx_alpha.features.normalization_engine import NormalizationEngine
from idx_alpha.features.models import PipelineExecutionResult
from idx_alpha.features.exceptions import HashMismatchError
from idx_alpha.ingestion.models import StorageConfig, JobManifest, FailureArtifact
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher
from idx_alpha.ingestion.exceptions import StateStoreError


# ---------------------------------------------------------------------------
# OHLCV fixture helpers
# ---------------------------------------------------------------------------

def _make_ohlcv(n: int = 60) -> pd.DataFrame:
    index = pd.MultiIndex.from_tuples(
        [("BBCA", f"2026-{(i // 30) + 6:02d}-{(i % 30) + 1:02d}") for i in range(n)],
        names=["symbol", "date"],
    )
    close = pd.Series([100.0 + i * 0.5 for i in range(n)], index=index)
    high = close + 2.0
    low = close - 2.0
    return pd.DataFrame(
        {
            "open": close - 0.2,
            "high": high,
            "low": low,
            "close": close,
            "volume": pd.Series([10000.0 + i * 100 for i in range(n)], index=index),
        },
        index=index,
    )


# ---------------------------------------------------------------------------
# Fixture: full environment with temp dirs
# ---------------------------------------------------------------------------

@pytest.fixture
def env():
    """Build a complete test environment backed by temp directories."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Directory structure
        validated_path = os.path.join(tmpdir, "validated")
        failed_path = os.path.join(tmpdir, "failed")
        manifests_path = os.path.join(tmpdir, "manifests")
        feature_base = os.path.join(tmpdir, "features")
        db_path = os.path.join(tmpdir, "state.db")
        os.makedirs(validated_path, exist_ok=True)
        os.makedirs(failed_path, exist_ok=True)
        os.makedirs(manifests_path, exist_ok=True)

        # Sprint 1 contracts
        storage_config = StorageConfig(
            raw_path=os.path.join(tmpdir, "raw"),
            validated_path=validated_path,
            failed_path=failed_path,
            manifests_path=manifests_path,
        )
        state_store = StateStore(db_path=db_path)
        artifact_publisher = ArtifactPublisher(config=storage_config)

        # Sprint 2 pipeline
        def _fake_rsi(df):
            return pd.Series(
                [55.0] * len(df), index=df.index, name="RSI"
            )

        registry = FeatureRegistry()
        registry.register("RSI", "1.0", _fake_rsi)
        norm_engine = NormalizationEngine({"returns": {"column": "close"}})
        validator = FeatureValidator(nan_threshold=0.60)
        feature_store = FeatureStore(base_path=feature_base)

        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=norm_engine,
            validator=validator,
            feature_store=feature_store,
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0"},
        )

        orchestrator = FeatureOrchestrator(
            pipeline=pipeline,
            feature_store=feature_store,
            state_store=state_store,
            artifact_publisher=artifact_publisher,
            storage_config=storage_config,
            ohlcv_dataset_type="ohlcv",
        )

        # Write a valid OHLCV parquet at the expected Sprint 1 path
        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(validated_path, "ohlcv", "ohlcv_2026-06-04.parquet")
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        yield {
            "orchestrator": orchestrator,
            "state_store": state_store,
            "artifact_publisher": artifact_publisher,
            "feature_store": feature_store,
            "storage_config": storage_config,
            "pipeline": pipeline,
            "manifests_path": manifests_path,
            "failed_path": failed_path,
            "validated_path": validated_path,
            "feature_base": feature_base,
            "tmpdir": tmpdir,
        }


def _list_manifests(manifests_path: str) -> list[dict]:
    files = [f for f in os.listdir(manifests_path) if f.endswith(".json")]
    manifests = []
    for f in files:
        with open(os.path.join(manifests_path, f)) as fh:
            manifests.append(json.load(fh))
    return manifests


def _list_failures(failed_path: str) -> list[dict]:
    files = [f for f in os.listdir(failed_path) if f.endswith("_failure.json")]
    failures = []
    for f in files:
        with open(os.path.join(failed_path, f)) as fh:
            failures.append(json.load(fh))
    return failures


# ---------------------------------------------------------------------------
# Section 1: Watermark Key Tests
# ---------------------------------------------------------------------------

class TestWatermarkKey:

    def test_prefix_is_feature(self):
        key = _feature_watermark_key("core_features")
        assert key == "feature_core_features"

    def test_all_named_sets_have_unique_keys(self):
        names = ["core_features", "core_trend", "core_momentum", "core_volatility", "core_volume"]
        keys = [_feature_watermark_key(n) for n in names]
        assert len(keys) == len(set(keys))

    def test_does_not_collide_with_ingestion_names(self):
        ingestion_keys = {"ohlcv", "prices", "corporate_actions"}
        feature_keys = {_feature_watermark_key(n) for n in ingestion_keys}
        assert ingestion_keys.isdisjoint(feature_keys)

    def test_next_date(self):
        assert _next_date("2026-06-04") == "2026-06-05"
        assert _next_date("2026-12-31") == "2027-01-01"


# ---------------------------------------------------------------------------
# Section 2: Success Path
# ---------------------------------------------------------------------------

class TestSuccessPath:

    def test_execute_returns_true(self, env):
        orch = env["orchestrator"]
        result = orch.execute(target_date="2026-06-04")
        assert result is True

    def test_watermark_updated_after_success(self, env):
        orch = env["orchestrator"]
        state_store = env["state_store"]
        orch.execute(target_date="2026-06-04")
        wm = state_store.get_watermark("feature_core_features")
        assert wm == "2026-06-04"

    def test_manifest_published_on_success(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        assert len(manifests) == 1
        assert manifests[0]["status"] == "SUCCESS"

    def test_manifest_contains_feature_metadata(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = manifests[0]["metadata"]
        assert "features" in meta
        assert "RSI" in meta["features"]

    def test_manifest_contains_execution_stats(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = manifests[0]["metadata"]
        assert "execution_stats" in meta
        assert meta["execution_stats"]["feature_count"] == 1
        assert meta["execution_stats"]["records_processed"] > 0

    def test_no_failure_artifact_on_success(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 0

    def test_feature_parquet_written_on_success(self, env):
        orch = env["orchestrator"]
        feature_store = env["feature_store"]
        orch.execute(target_date="2026-06-04")
        assert feature_store.partition_exists("core_features", "v1.0", "2026-06-04")


# ---------------------------------------------------------------------------
# Section 3: Watermark Derivation
# ---------------------------------------------------------------------------

class TestWatermarkDerivation:

    def test_execute_with_no_target_date_uses_watermark_plus_one(self, env):
        orch = env["orchestrator"]
        state_store = env["state_store"]
        # Seed watermark at 2026-06-03 so orchestrator should target 2026-06-04
        state_store.update_watermark("feature_core_features", "2026-06-03")

        # OHLCV for 2026-06-04 already written in fixture
        result = orch.execute(target_date=None)
        assert result is True
        assert state_store.get_watermark("feature_core_features") == "2026-06-04"

    def test_execute_no_watermark_no_target_raises(self, env):
        orch = env["orchestrator"]
        with pytest.raises(ValueError, match="No watermark"):
            orch.execute(target_date=None)


# ---------------------------------------------------------------------------
# Section 4: Domain Failure
# ---------------------------------------------------------------------------

class TestDomainFailure:

    def test_validation_failure_returns_false(self, env):
        """A pipeline that produces invalid features returns False without raising."""
        def bad_rsi(df):
            return pd.Series([999.0] * len(df), index=df.index, name="RSI")

        registry = FeatureRegistry()
        registry.register("RSI", "1.0", bad_rsi)
        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=NormalizationEngine({}),
            validator=FeatureValidator(),
            feature_store=env["feature_store"],
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0"},
        )
        orch = FeatureOrchestrator(
            pipeline=pipeline,
            feature_store=env["feature_store"],
            state_store=env["state_store"],
            artifact_publisher=env["artifact_publisher"],
            storage_config=env["storage_config"],
        )
        result = orch.execute(target_date="2026-06-04")
        assert result is False

    def test_failure_artifact_published_on_domain_failure(self, env):
        def bad_rsi(df):
            return pd.Series([999.0] * len(df), index=df.index, name="RSI")

        registry = FeatureRegistry()
        registry.register("RSI", "1.0", bad_rsi)
        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=NormalizationEngine({}),
            validator=FeatureValidator(),
            feature_store=env["feature_store"],
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0"},
        )
        orch = FeatureOrchestrator(
            pipeline=pipeline,
            feature_store=env["feature_store"],
            state_store=env["state_store"],
            artifact_publisher=env["artifact_publisher"],
            storage_config=env["storage_config"],
        )
        orch.execute(target_date="2026-06-04")
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1

    def test_watermark_not_updated_on_domain_failure(self, env):
        def bad_rsi(df):
            return pd.Series([999.0] * len(df), index=df.index, name="RSI")

        registry = FeatureRegistry()
        registry.register("RSI", "1.0", bad_rsi)
        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=NormalizationEngine({}),
            validator=FeatureValidator(),
            feature_store=env["feature_store"],
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0"},
        )
        orch = FeatureOrchestrator(
            pipeline=pipeline,
            feature_store=env["feature_store"],
            state_store=env["state_store"],
            artifact_publisher=env["artifact_publisher"],
            storage_config=env["storage_config"],
        )
        orch.execute(target_date="2026-06-04")
        assert env["state_store"].get_watermark("feature_core_features") is None

    def test_failed_manifest_published_on_domain_failure(self, env):
        def bad_rsi(df):
            return pd.Series([999.0] * len(df), index=df.index, name="RSI")

        registry = FeatureRegistry()
        registry.register("RSI", "1.0", bad_rsi)
        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=NormalizationEngine({}),
            validator=FeatureValidator(),
            feature_store=env["feature_store"],
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0"},
        )
        orch = FeatureOrchestrator(
            pipeline=pipeline,
            feature_store=env["feature_store"],
            state_store=env["state_store"],
            artifact_publisher=env["artifact_publisher"],
            storage_config=env["storage_config"],
        )
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        assert any(m["status"] == "FAILED" for m in manifests)


# ---------------------------------------------------------------------------
# Section 5: System Failure (Missing OHLCV)
# ---------------------------------------------------------------------------

class TestSystemFailure:

    def test_missing_ohlcv_raises(self, env):
        orch = env["orchestrator"]
        with pytest.raises(FileNotFoundError):
            orch.execute(target_date="1900-01-01")

    def test_missing_ohlcv_publishes_failure_artifact(self, env):
        orch = env["orchestrator"]
        try:
            orch.execute(target_date="1900-01-01")
        except FileNotFoundError:
            pass
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1

    def test_missing_ohlcv_publishes_failed_manifest(self, env):
        orch = env["orchestrator"]
        try:
            orch.execute(target_date="1900-01-01")
        except FileNotFoundError:
            pass
        manifests = _list_manifests(env["manifests_path"])
        assert any(m["status"] == "FAILED" for m in manifests)

    def test_unexpected_pipeline_exception_re_raises(self, env):
        orch = env["orchestrator"]
        orch.pipeline.execute = MagicMock(side_effect=RuntimeError("Unexpected!"))
        with pytest.raises(RuntimeError, match="Unexpected!"):
            orch.execute(target_date="2026-06-04")
        
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1
        assert failures[0]["is_fatal"] is True

    def test_manifest_publish_failure_re_raises(self, env):
        orch = env["orchestrator"]
        orch.artifact_publisher.publish_manifest = MagicMock(side_effect=RuntimeError("Disk full"))
        with pytest.raises(RuntimeError, match="Disk full"):
            orch.execute(target_date="2026-06-04")
        
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1
        assert failures[0]["is_fatal"] is True

    def test_watermark_update_failure_re_raises(self, env):
        orch = env["orchestrator"]
        orch.state_store.update_watermark = MagicMock(side_effect=StateStoreError("DB locked"))
        with pytest.raises(StateStoreError, match="DB locked"):
            orch.execute(target_date="2026-06-04")
        
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1
        assert failures[0]["is_fatal"] is True


# ---------------------------------------------------------------------------
# Section 6: Replay Success
# ---------------------------------------------------------------------------

class TestReplaySuccess:

    def test_replay_returns_true(self, env):
        orch = env["orchestrator"]
        # First run to get baseline metadata
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = manifests[0]["metadata"]
        original_id = manifests[0]["execution_id"]

        # Write OHLCV for replay date
        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        result = orch.replay_execution(
            target_date="2026-06-05",
            replay_manifest_metadata=meta,
            original_execution_id=original_id,
        )
        assert result is True

    def test_replay_does_not_update_watermark(self, env):
        orch = env["orchestrator"]
        state_store = env["state_store"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = manifests[0]["metadata"]
        original_id = manifests[0]["execution_id"]

        # Seed watermark before replay
        wm_before = state_store.get_watermark("feature_core_features")

        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        orch.replay_execution(
            target_date="2026-06-05",
            replay_manifest_metadata=meta,
            original_execution_id=original_id,
        )
        # Watermark must not have advanced to 2026-06-05
        wm_after = state_store.get_watermark("feature_core_features")
        assert wm_after == wm_before

    def test_replay_manifest_has_replay_flag(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = manifests[0]["metadata"]
        original_id = manifests[0]["execution_id"]

        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        orch.replay_execution(
            target_date="2026-06-05",
            replay_manifest_metadata=meta,
            original_execution_id=original_id,
        )
        all_manifests = _list_manifests(env["manifests_path"])
        replay_manifests = [m for m in all_manifests if m.get("original_execution_id")]
        assert len(replay_manifests) == 1
        assert replay_manifests[0]["metadata"].get("replay") is True


# ---------------------------------------------------------------------------
# Section 7: Replay Hash Failure
# ---------------------------------------------------------------------------

class TestReplayHashFailure:

    def test_replay_fails_on_tampered_hash(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = dict(manifests[0]["metadata"])
        original_id = manifests[0]["execution_id"]

        # Tamper with feature hash
        meta["features"] = {"RSI": {"version": "1.0", "implementation_hash": "sha256:tampered"}}

        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        result = orch.replay_execution(
            target_date="2026-06-05",
            replay_manifest_metadata=meta,
            original_execution_id=original_id,
        )
        assert result is False

    def test_replay_hash_failure_publishes_failure_artifact(self, env):
        orch = env["orchestrator"]
        orch.execute(target_date="2026-06-04")
        manifests = _list_manifests(env["manifests_path"])
        meta = dict(manifests[0]["metadata"])
        meta["features"] = {"RSI": {"version": "1.0", "implementation_hash": "sha256:tampered"}}
        original_id = manifests[0]["execution_id"]

        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        orch.replay_execution(
            target_date="2026-06-05",
            replay_manifest_metadata=meta,
            original_execution_id=original_id,
        )
        failures = _list_failures(env["failed_path"])
        # One from replay failure
        assert any(f["is_fatal"] is False for f in failures)


# ---------------------------------------------------------------------------
# Section 8: Replay System Failure
# ---------------------------------------------------------------------------

class TestReplaySystemFailure:

    def test_replay_missing_ohlcv_re_raises(self, env):
        orch = env["orchestrator"]
        with pytest.raises(FileNotFoundError):
            orch.replay_execution(
                target_date="1900-01-01",
                replay_manifest_metadata={},
                original_execution_id="123",
            )
        
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1
        assert failures[0]["is_fatal"] is True

    def test_replay_unexpected_pipeline_exception_re_raises(self, env):
        orch = env["orchestrator"]
        orch.pipeline.execute = MagicMock(side_effect=RuntimeError("Replay crash!"))
        
        # Write valid OHLCV so it passes the load phase
        ohlcv_df = _make_ohlcv()
        ohlcv_path = os.path.join(
            env["validated_path"], "ohlcv", "ohlcv_2026-06-05.parquet"
        )
        os.makedirs(os.path.dirname(ohlcv_path), exist_ok=True)
        ohlcv_df.to_parquet(ohlcv_path, engine="pyarrow")

        with pytest.raises(RuntimeError, match="Replay crash!"):
            orch.replay_execution(
                target_date="2026-06-05",
                replay_manifest_metadata={},
                original_execution_id="123",
            )
            
        failures = _list_failures(env["failed_path"])
        assert len(failures) == 1
        assert failures[0]["is_fatal"] is True
