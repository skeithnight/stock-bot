"""
Tests for Production Feature Sets — Sprint 2 Batch 3

Covers:
- All feature set registries build without errors.
- Feature version maps are complete and consistent with registries.
- core_features contains all indicators.
- DAG execution plan resolves correctly for all sets.
- All indicator hashes are generated and stored.
- Replay metadata generation for all production sets.
- End-to-end pipeline execution with production feature sets.
"""

import tempfile

import pandas as pd
import pytest

from idx_alpha.features.feature_sets import (
    CORE_FEATURES_VERSION_MAP,
    CORE_MOMENTUM_VERSION_MAP,
    CORE_TREND_VERSION_MAP,
    CORE_VOLATILITY_VERSION_MAP,
    CORE_VOLUME_VERSION_MAP,
    build_core_features_registry,
    build_core_momentum_registry,
    build_core_trend_registry,
    build_core_volatility_registry,
    build_core_volume_registry,
)
from idx_alpha.features.feature_pipeline import FeaturePipeline, build_manifest_metadata
from idx_alpha.features.feature_store import FeatureStore
from idx_alpha.features.feature_validator import FeatureValidator
from idx_alpha.features.normalization_engine import NormalizationEngine


# ---------------------------------------------------------------------------
# Shared OHLCV fixture — 30 rows, rising trend
# ---------------------------------------------------------------------------

@pytest.fixture
def ohlcv_df():
    # 60 rows ensures SMA(20)/BB(20) warmup NaNs are ~32%, safely below nan_threshold.
    n = 60
    index = pd.MultiIndex.from_tuples(
        [("BBCA", f"2026-{(i // 30) + 6:02d}-{(i % 30) + 1:02d}") for i in range(n)],
        names=["symbol", "date"],
    )
    close = pd.Series([100.0 + i * 0.5 for i in range(n)], index=index)
    high = close + 2.0
    low = close - 2.0
    open_ = close - 0.2
    volume = pd.Series([10000.0 + i * 100 for i in range(n)], index=index)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )


# ---------------------------------------------------------------------------
# Registry Construction Tests
# ---------------------------------------------------------------------------

class TestRegistryConstruction:

    def test_core_trend_builds(self):
        r = build_core_trend_registry()
        assert r.get("SMA_20", "1.0") is not None
        assert r.get("EMA_20", "1.0") is not None

    def test_core_momentum_builds(self):
        r = build_core_momentum_registry()
        assert r.get("RSI_14", "1.0") is not None
        assert r.get("ROC_10", "1.0") is not None

    def test_core_volatility_builds(self):
        r = build_core_volatility_registry()
        assert r.get("ATR_14", "1.0") is not None
        assert r.get("BB_20", "1.0") is not None

    def test_core_volume_builds(self):
        r = build_core_volume_registry()
        assert r.get("OBV", "1.0") is not None
        assert r.get("VMA_20", "1.0") is not None

    def test_core_features_builds(self):
        r = build_core_features_registry()
        for name in CORE_FEATURES_VERSION_MAP:
            assert r.get(name, "1.0") is not None

    def test_all_indicators_have_hashes(self):
        r = build_core_features_registry()
        for name in CORE_FEATURES_VERSION_MAP:
            defn = r.get(name, "1.0")
            assert defn.implementation_hash is not None
            assert defn.implementation_hash.startswith("sha256:")


# ---------------------------------------------------------------------------
# Version Map Consistency Tests
# ---------------------------------------------------------------------------

class TestVersionMaps:

    def test_core_features_map_is_union_of_all(self):
        all_individual = {
            **CORE_TREND_VERSION_MAP,
            **CORE_MOMENTUM_VERSION_MAP,
            **CORE_VOLATILITY_VERSION_MAP,
            **CORE_VOLUME_VERSION_MAP,
        }
        assert set(CORE_FEATURES_VERSION_MAP.keys()) == set(all_individual.keys())

    def test_all_versions_are_1_0(self):
        for name, version in CORE_FEATURES_VERSION_MAP.items():
            assert version == "1.0", f"{name} should be version 1.0"

    def test_version_map_matches_registry(self):
        r = build_core_features_registry()
        for name, version in CORE_FEATURES_VERSION_MAP.items():
            defn = r.get(name, version)
            assert defn.version == version


# ---------------------------------------------------------------------------
# DAG Execution Plan Tests
# ---------------------------------------------------------------------------

class TestExecutionPlan:

    def test_core_trend_dag_resolves(self):
        r = build_core_trend_registry()
        plan = r.build_execution_plan(CORE_TREND_VERSION_MAP)
        names = [d.name for d in plan]
        assert "SMA_20" in names
        assert "EMA_20" in names

    def test_core_features_dag_resolves_all(self):
        r = build_core_features_registry()
        plan = r.build_execution_plan(CORE_FEATURES_VERSION_MAP)
        names = [d.name for d in plan]
        for expected in CORE_FEATURES_VERSION_MAP:
            assert expected in names

    def test_no_cycles_in_core_features(self):
        """core_features has no cross-dependencies — plan must resolve cleanly."""
        r = build_core_features_registry()
        plan = r.build_execution_plan(CORE_FEATURES_VERSION_MAP)
        assert len(plan) == len(CORE_FEATURES_VERSION_MAP)


# ---------------------------------------------------------------------------
# End-to-End Pipeline Execution
# ---------------------------------------------------------------------------

class TestEndToEndPipeline:

    def _make_pipeline(self, registry, version_map, tmpdir, nan_threshold=0.60):
        return FeaturePipeline(
            registry=registry,
            normalization_engine=NormalizationEngine({"returns": {"column": "close"}}),
            validator=FeatureValidator(nan_threshold=nan_threshold),
            feature_store=FeatureStore(base_path=tmpdir),
            pipeline_version="v1.0",
            feature_set_name="test_set",
            feature_version_map=version_map,
        )

    def test_core_trend_pipeline_succeeds(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_trend_registry(), CORE_TREND_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success, result.error_message

    def test_core_momentum_pipeline_succeeds(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_momentum_registry(), CORE_MOMENTUM_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success, result.error_message

    def test_core_volatility_pipeline_succeeds(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_volatility_registry(), CORE_VOLATILITY_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success, result.error_message

    def test_core_volume_pipeline_succeeds(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_volume_registry(), CORE_VOLUME_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success, result.error_message

    def test_core_features_pipeline_succeeds(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_features_registry(), CORE_FEATURES_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success, result.error_message

    def test_core_features_metadata_contains_all_indicators(self, ohlcv_df):
        with tempfile.TemporaryDirectory() as tmpdir:
            pipeline = self._make_pipeline(
                build_core_features_registry(), CORE_FEATURES_VERSION_MAP, tmpdir
            )
            result = pipeline.execute(ohlcv_df, "2026-06-30")
            assert result.success
            for name in CORE_FEATURES_VERSION_MAP:
                assert name in result.manifest_metadata["features"]
                assert result.manifest_metadata["features"][name]["implementation_hash"].startswith("sha256:")


# ---------------------------------------------------------------------------
# Replay Readiness — All Production Indicators
# ---------------------------------------------------------------------------

class TestReplayReadiness:

    def test_all_indicators_in_replay_metadata(self, ohlcv_df):
        """Prove all production indicators participate in replay metadata generation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = build_core_features_registry()
            norm = NormalizationEngine({"returns": {"column": "close"}})
            validator = FeatureValidator(nan_threshold=0.60)

            meta = build_manifest_metadata(
                pipeline_version="v1.0",
                feature_set_name="core_features",
                registry=registry,
                feature_version_map=CORE_FEATURES_VERSION_MAP,
                normalization_engine=norm,
                validator=validator,
            )
            for name in CORE_FEATURES_VERSION_MAP:
                assert name in meta["features"]
                assert meta["features"][name]["implementation_hash"] is not None

    def test_hashes_are_stable_across_calls(self):
        """Hashes must be deterministic — two calls produce identical results."""
        r1 = build_core_features_registry()
        r2 = build_core_features_registry()
        for name, version in CORE_FEATURES_VERSION_MAP.items():
            h1 = r1.get(name, version).implementation_hash
            h2 = r2.get(name, version).implementation_hash
            assert h1 == h2, f"Hash unstable for {name}"
