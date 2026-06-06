"""Tests for FeaturePipeline — Sprint 2 Batch 2.

Also covers:
- Backlog Remediation: missing dependency test (FeatureRegistryError)
- Validator hash integration
- Replay STRICT mode hash verification
"""

import tempfile

import numpy as np
import pandas as pd
import pytest

from idx_alpha.features.feature_pipeline import (
    FeaturePipeline,
    STRICT,
    BEST_EFFORT,
    build_manifest_metadata,
    verify_manifest_metadata,
    _normalization_engine_hash,
    _validator_hash,
)
from idx_alpha.features.feature_registry import FeatureRegistry
from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.features.feature_validator import FeatureValidator
from idx_alpha.features.normalization_engine import NormalizationEngine
from idx_alpha.features.exceptions import (
    FeatureRegistryError,
    HashMismatchError,
    CyclicDependencyError,
)


# ---------------------------------------------------------------------------
# Fake Indicators for Testing
# ---------------------------------------------------------------------------

def _fake_rsi(df: pd.DataFrame) -> pd.Series:
    """Simple RSI stub that returns a bounded series."""
    return pd.Series(
        [55.0] * len(df), index=df.index, name="RSI"
    )


def _fake_ema(df: pd.DataFrame) -> pd.Series:
    return df["close"].ewm(span=20, adjust=False).mean()


def _fake_rsi_zscore(df: pd.DataFrame) -> pd.Series:
    """Depends on RSI column."""
    return df["RSI"].rolling(window=2).mean()


# ---------------------------------------------------------------------------
# Shared Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def ohlcv_df():
    """Minimal valid OHLCV DataFrame."""
    index = pd.MultiIndex.from_tuples(
        [
            ("BBCA", "2026-06-01"),
            ("BBCA", "2026-06-02"),
            ("BBCA", "2026-06-03"),
            ("TLKM", "2026-06-01"),
            ("TLKM", "2026-06-02"),
            ("TLKM", "2026-06-03"),
        ],
        names=["symbol", "date"],
    )
    return pd.DataFrame(
        {
            "open": [100.0, 101.0, 102.0, 50.0, 51.0, 52.0],
            "high": [105.0, 106.0, 107.0, 55.0, 56.0, 57.0],
            "low": [98.0, 99.0, 100.0, 48.0, 49.0, 50.0],
            "close": [102.0, 103.0, 104.0, 52.0, 53.0, 54.0],
            "volume": [1000.0, 1100.0, 900.0, 500.0, 600.0, 450.0],
        },
        index=index,
    )


@pytest.fixture
def pipeline_components():
    """Build a complete set of pipeline components backed by a temp directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = FeatureRegistry()
        registry.register("RSI", "1.0", _fake_rsi)
        registry.register("EMA", "1.0", _fake_ema)

        norm_engine = NormalizationEngine({"returns": {"column": "close"}})
        validator = FeatureValidator(nan_threshold=0.50)
        store = FeatureStore(base_path=tmpdir)

        pipeline = FeaturePipeline(
            registry=registry,
            normalization_engine=norm_engine,
            validator=validator,
            feature_store=store,
            pipeline_version="v1.0",
            feature_set_name="core_features",
            feature_version_map={"RSI": "1.0", "EMA": "1.0"},
        )
        yield pipeline, store, registry, norm_engine, validator, tmpdir


# ---------------------------------------------------------------------------
# Success Path
# ---------------------------------------------------------------------------

class TestFeaturePipelineSuccess:

    def test_successful_execution_returns_true(self, pipeline_components, ohlcv_df):
        pipeline, store, *_ = pipeline_components
        result = pipeline.execute(ohlcv_df, "2026-06-01")
        assert result.success is True
        assert result.records_processed == len(ohlcv_df)

    def test_successful_execution_writes_parquet(self, pipeline_components, ohlcv_df):
        pipeline, store, *_ = pipeline_components
        pipeline.execute(ohlcv_df, "2026-06-01")
        assert store.partition_exists("core_features", "v1.0", "2026-06-01")

    def test_successful_execution_metadata_contains_features(self, pipeline_components, ohlcv_df):
        pipeline, *_ = pipeline_components
        result = pipeline.execute(ohlcv_df, "2026-06-01")
        assert result.success
        meta = result.manifest_metadata
        assert "features" in meta
        assert "RSI" in meta["features"]
        assert "EMA" in meta["features"]
        assert "implementation_hash" in meta["features"]["RSI"]

    def test_metadata_contains_normalization_and_validator(self, pipeline_components, ohlcv_df):
        pipeline, *_ = pipeline_components
        result = pipeline.execute(ohlcv_df, "2026-06-01")
        meta = result.manifest_metadata
        assert "normalization" in meta
        assert "validator" in meta
        assert meta["normalization"]["implementation_hash"].startswith("sha256:")
        assert meta["validator"]["implementation_hash"].startswith("sha256:")


# ---------------------------------------------------------------------------
# Validation Failure
# ---------------------------------------------------------------------------

class TestFeaturePipelineValidationFailure:

    def test_rsi_out_of_bounds_returns_failure(self, ohlcv_df):
        """A feature that produces RSI > 100 must result in a FAILED execution."""
        def bad_rsi(df):
            return pd.Series([999.0] * len(df), index=df.index, name="RSI")

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = FeatureRegistry()
            registry.register("RSI", "1.0", bad_rsi)
            pipeline = FeaturePipeline(
                registry=registry,
                normalization_engine=NormalizationEngine({}),
                validator=FeatureValidator(),
                feature_store=FeatureStore(tmpdir),
                pipeline_version="v1.0",
                feature_set_name="core",
                feature_version_map={"RSI": "1.0"},
            )
            result = pipeline.execute(ohlcv_df, "2026-06-01")
            assert result.success is False
            assert "RSI" in result.error_message

    def test_inf_in_feature_returns_failure(self, ohlcv_df):
        """A feature that produces Inf must trigger validation failure."""
        def inf_feature(df):
            return pd.Series([np.inf] * len(df), index=df.index)

        with tempfile.TemporaryDirectory() as tmpdir:
            registry = FeatureRegistry()
            registry.register("INF_FEAT", "1.0", inf_feature)
            pipeline = FeaturePipeline(
                registry=registry,
                normalization_engine=NormalizationEngine({}),
                validator=FeatureValidator(),
                feature_store=FeatureStore(tmpdir),
                pipeline_version="v1.0",
                feature_set_name="core",
                feature_version_map={"INF_FEAT": "1.0"},
            )
            result = pipeline.execute(ohlcv_df, "2026-06-01")
            assert result.success is False
            assert result.error_message is not None


# ---------------------------------------------------------------------------
# DAG Cycle
# ---------------------------------------------------------------------------

class TestFeaturePipelineCycle:

    def test_cyclic_dependency_returns_failure(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = FeatureRegistry()
            registry.register("A", "1.0", _fake_rsi, dependencies=["B"])
            registry.register("B", "1.0", _fake_ema, dependencies=["A"])

            pipeline = FeaturePipeline(
                registry=registry,
                normalization_engine=NormalizationEngine({}),
                validator=FeatureValidator(),
                feature_store=FeatureStore(tmpdir),
                pipeline_version="v1.0",
                feature_set_name="core",
                feature_version_map={"A": "1.0", "B": "1.0"},
            )
            result = pipeline.execute(ohlcv_df, "2026-06-01")
            assert result.success is False
            assert "Cycle" in result.error_message


# ---------------------------------------------------------------------------
# Replay STRICT Mode
# ---------------------------------------------------------------------------

class TestReplayStrictMode:

    def test_replay_strict_passes_with_correct_hashes(self, pipeline_components, ohlcv_df):
        pipeline, *_ = pipeline_components
        # Run once to get canonical metadata
        first = pipeline.execute(ohlcv_df, "2026-06-01")
        assert first.success

        # Replay using that metadata in STRICT mode
        second = pipeline.execute(
            ohlcv_df,
            "2026-06-02",
            replay_metadata=first.manifest_metadata,
            replay_mode=STRICT,
        )
        assert second.success

    def test_replay_strict_fails_on_feature_hash_mismatch(self, pipeline_components, ohlcv_df):
        pipeline, store, registry, norm, validator, tmpdir = pipeline_components
        first = pipeline.execute(ohlcv_df, "2026-06-01")
        assert first.success

        # Tamper with the hash in the metadata
        tampered = dict(first.manifest_metadata)
        tampered["features"] = {"RSI": {"version": "1.0", "implementation_hash": "sha256:bad"}, "EMA": tampered["features"]["EMA"]}

        second = pipeline.execute(
            ohlcv_df,
            "2026-06-02",
            replay_metadata=tampered,
            replay_mode=STRICT,
        )
        assert second.success is False
        assert second.error_message is not None

    def test_replay_strict_fails_on_normalization_hash_mismatch(self, pipeline_components, ohlcv_df):
        pipeline, *_ = pipeline_components
        first = pipeline.execute(ohlcv_df, "2026-06-01")
        assert first.success

        tampered = dict(first.manifest_metadata)
        tampered["normalization"] = {"version": "1.0", "implementation_hash": "sha256:wrong"}

        second = pipeline.execute(
            ohlcv_df,
            "2026-06-02",
            replay_metadata=tampered,
            replay_mode=STRICT,
        )
        assert second.success is False

    def test_replay_strict_fails_on_validator_hash_mismatch(self, pipeline_components, ohlcv_df):
        pipeline, *_ = pipeline_components
        first = pipeline.execute(ohlcv_df, "2026-06-01")

        tampered = dict(first.manifest_metadata)
        tampered["validator"] = {"version": "1.0", "implementation_hash": "sha256:wrong"}

        second = pipeline.execute(
            ohlcv_df,
            "2026-06-02",
            replay_metadata=tampered,
            replay_mode=STRICT,
        )
        assert second.success is False


# ---------------------------------------------------------------------------
# Backlog: Missing Dependency Test (FeatureRegistryError)
# ---------------------------------------------------------------------------

class TestMissingDependencyInPlan:

    def test_dependency_not_in_version_map_raises_registry_error(self):
        """
        Backlog Remediation: verify that requesting a feature whose declared
        dependency is absent from the feature_version_map raises FeatureRegistryError.
        """
        registry = FeatureRegistry()
        # RSI_ZSCORE declares dependency on 'RSI', but we only pass RSI_ZSCORE in the plan
        registry.register("RSI_ZSCORE", "1.0", _fake_rsi_zscore, dependencies=["RSI"])

        with pytest.raises(FeatureRegistryError):
            registry.build_execution_plan({"RSI_ZSCORE": "1.0"})


# ---------------------------------------------------------------------------
# Metadata Generation
# ---------------------------------------------------------------------------

class TestMetadataGeneration:

    def test_build_manifest_metadata_schema(self, pipeline_components, ohlcv_df):
        pipeline, store, registry, norm, validator, _ = pipeline_components
        meta = build_manifest_metadata(
            pipeline_version="v1.0",
            feature_set_name="core_features",
            registry=registry,
            feature_version_map={"RSI": "1.0", "EMA": "1.0"},
            normalization_engine=norm,
            validator=validator,
        )
        assert meta["pipeline_version"] == "v1.0"
        assert "features" in meta
        assert "normalization" in meta
        assert "validator" in meta
        for name in ["RSI", "EMA"]:
            assert name in meta["features"]
            assert "version" in meta["features"][name]
            assert "implementation_hash" in meta["features"][name]

    def test_normalization_hash_is_stable(self):
        engine = NormalizationEngine({"returns": {"column": "close"}})
        h1 = _normalization_engine_hash(engine)
        h2 = _normalization_engine_hash(engine)
        assert h1 == h2

    def test_validator_hash_is_stable(self):
        v = FeatureValidator(nan_threshold=0.3)
        h1 = _validator_hash(v)
        h2 = _validator_hash(v)
        assert h1 == h2

    def test_validator_hash_differs_on_threshold_change(self):
        v1 = FeatureValidator(nan_threshold=0.3)
        v2 = FeatureValidator(nan_threshold=0.5)
        assert _validator_hash(v1) != _validator_hash(v2)
