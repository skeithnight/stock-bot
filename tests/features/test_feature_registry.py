"""Tests for FeatureRegistry — Sprint 2 Batch 1."""

import pytest
from idx_alpha.features.feature_registry import FeatureRegistry, generate_dependency_hash
from idx_alpha.features.exceptions import (
    CyclicDependencyError,
    HashMismatchError,
    MissingHistoricalImplementationError,
)


# ---------------------------------------------------------------------------
# Helpers: Fake indicator functions for testing
# ---------------------------------------------------------------------------

def _fake_rsi(df):
    """A trivial fake RSI implementation for testing."""
    return df["close"].rolling(window=14).mean()


def _fake_ema(df):
    """A trivial fake EMA implementation for testing."""
    return df["close"].ewm(span=20).mean()


def _fake_rsi_zscore(df):
    """Depends on rsi — for DAG ordering tests."""
    return df["rsi"].rolling(window=5).mean()


# ---------------------------------------------------------------------------
# FeatureRegistry Tests
# ---------------------------------------------------------------------------

class TestFeatureRegistry:

    def setup_method(self):
        self.registry = FeatureRegistry()

    def test_register_and_get(self):
        self.registry.register("RSI", "1.0", _fake_rsi)
        defn = self.registry.get("RSI", "1.0")
        assert defn.name == "RSI"
        assert defn.version == "1.0"
        assert defn.implementation_hash is not None
        assert defn.implementation_hash.startswith("sha256:")

    def test_missing_version_raises(self):
        with pytest.raises(MissingHistoricalImplementationError):
            self.registry.get("RSI", "99.0")

    def test_hash_mismatch_raises(self):
        self.registry.register("RSI", "1.0", _fake_rsi)
        with pytest.raises(HashMismatchError):
            self.registry.verify_hash("RSI", "1.0", "sha256:bad_hash")

    def test_hash_match_passes(self):
        self.registry.register("RSI", "1.0", _fake_rsi)
        defn = self.registry.get("RSI", "1.0")
        # Should not raise
        self.registry.verify_hash("RSI", "1.0", defn.implementation_hash)

    def test_topological_sort_simple(self):
        """RSI_ZSCORE depends on RSI — RSI must execute first."""
        self.registry.register("RSI", "1.0", _fake_rsi)
        self.registry.register("EMA", "1.0", _fake_ema)
        self.registry.register("RSI_ZSCORE", "1.0", _fake_rsi_zscore, dependencies=["RSI"])

        plan = self.registry.build_execution_plan(
            {"RSI": "1.0", "EMA": "1.0", "RSI_ZSCORE": "1.0"}
        )
        names = [d.name for d in plan]
        assert names.index("RSI") < names.index("RSI_ZSCORE")

    def test_cycle_detection_raises(self):
        """A <-> B cycle must raise CyclicDependencyError."""
        self.registry.register("A", "1.0", _fake_rsi, dependencies=["B"])
        self.registry.register("B", "1.0", _fake_ema, dependencies=["A"])

        with pytest.raises(CyclicDependencyError):
            self.registry.build_execution_plan({"A": "1.0", "B": "1.0"})

    def test_independent_features_execute_in_any_order(self):
        """RSI and EMA have no cross-dependency — both must appear in plan."""
        self.registry.register("RSI", "1.0", _fake_rsi)
        self.registry.register("EMA", "1.0", _fake_ema)

        plan = self.registry.build_execution_plan({"RSI": "1.0", "EMA": "1.0"})
        names = [d.name for d in plan]
        assert "RSI" in names
        assert "EMA" in names
        assert len(names) == 2


# ---------------------------------------------------------------------------
# Dependency Hash Tests
# ---------------------------------------------------------------------------

class TestDependencyHash:

    def test_hash_is_stable(self):
        """The same function always produces the same hash."""
        h1 = generate_dependency_hash(_fake_rsi)
        h2 = generate_dependency_hash(_fake_rsi)
        assert h1 == h2

    def test_different_functions_produce_different_hashes(self):
        h1 = generate_dependency_hash(_fake_rsi)
        h2 = generate_dependency_hash(_fake_ema)
        assert h1 != h2

    def test_hash_starts_with_sha256(self):
        h = generate_dependency_hash(_fake_rsi)
        assert h.startswith("sha256:")
