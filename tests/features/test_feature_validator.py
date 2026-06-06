"""Tests for FeatureValidator and LeakageScanner — Sprint 2 Batch 1."""

import numpy as np
import pandas as pd
import pytest

from idx_alpha.features.feature_validator import (
    FeatureValidator,
    assert_no_leakage,
    scan_for_leakage,
)
from idx_alpha.features.exceptions import FeatureValidationError, LeakageDetectedError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def valid_df():
    """A minimal valid feature DataFrame with a proper MultiIndex."""
    index = pd.MultiIndex.from_tuples(
        [("BBCA", "2026-06-01"), ("BBCA", "2026-06-02"), ("TLKM", "2026-06-01")],
        names=["symbol", "date"],
    )
    return pd.DataFrame(
        {"close": [100.0, 102.0, 50.0], "rsi": [50.0, 55.0, 48.0]},
        index=index,
    )


@pytest.fixture
def validator():
    return FeatureValidator(nan_threshold=0.30, zscore_outlier_limit=10.0)


# ---------------------------------------------------------------------------
# Structural Validation Tests
# ---------------------------------------------------------------------------

class TestStructuralValidation:

    def test_empty_df_raises(self, validator):
        with pytest.raises(FeatureValidationError, match="empty"):
            validator.validate(pd.DataFrame(), "test")

    def test_duplicate_index_raises(self, validator):
        index = pd.MultiIndex.from_tuples(
            [("BBCA", "2026-06-01"), ("BBCA", "2026-06-01")],
            names=["symbol", "date"],
        )
        df = pd.DataFrame({"close": [100.0, 101.0]}, index=index)
        with pytest.raises(FeatureValidationError, match="Duplicate"):
            validator.validate(df, "test")

    def test_object_column_raises(self, validator, valid_df):
        df = valid_df.copy()
        df["label"] = ["A", "B", "C"]  # object dtype
        with pytest.raises(FeatureValidationError, match="object dtype"):
            validator.validate(df, "test")

    def test_valid_df_passes(self, validator, valid_df):
        # Should not raise
        validator.validate(valid_df, "test")


# ---------------------------------------------------------------------------
# Statistical Validation Tests
# ---------------------------------------------------------------------------

class TestStatisticalValidation:

    def test_inf_value_raises(self, validator, valid_df):
        df = valid_df.copy()
        df.loc[df.index[0], "close"] = np.inf
        with pytest.raises(FeatureValidationError, match="Infinite"):
            validator.validate(df, "test")

    def test_neg_inf_value_raises(self, validator, valid_df):
        df = valid_df.copy()
        df.loc[df.index[0], "close"] = -np.inf
        with pytest.raises(FeatureValidationError, match="Infinite"):
            validator.validate(df, "test")

    def test_excessive_nan_raises(self, validator):
        index = pd.MultiIndex.from_tuples(
            [("A", "2026-06-01"), ("A", "2026-06-02"), ("A", "2026-06-03"), ("A", "2026-06-04")],
            names=["symbol", "date"],
        )
        # 3 of 4 values are NaN → 75% NaN → exceeds 30% threshold
        df = pd.DataFrame(
            {"close": [np.nan, np.nan, np.nan, 100.0]},
            index=index,
        )
        with pytest.raises(FeatureValidationError, match="NaN"):
            validator.validate(df, "test")


# ---------------------------------------------------------------------------
# Domain Validation Tests
# ---------------------------------------------------------------------------

class TestDomainValidation:

    def test_rsi_above_100_raises(self, validator, valid_df):
        df = valid_df.copy()
        df.loc[df.index[0], "rsi"] = 105.0
        with pytest.raises(FeatureValidationError, match="RSI"):
            validator.validate(df, "test")

    def test_rsi_below_0_raises(self, validator, valid_df):
        df = valid_df.copy()
        df.loc[df.index[0], "rsi"] = -5.0
        with pytest.raises(FeatureValidationError, match="RSI"):
            validator.validate(df, "test")

    def test_atr_negative_raises(self, validator, valid_df):
        df = valid_df.copy()
        df["atr"] = [-1.0, 2.0, 1.5]
        with pytest.raises(FeatureValidationError, match="ATR"):
            validator.validate(df, "test")

    def test_return_below_minus_one_raises(self, validator, valid_df):
        df = valid_df.copy()
        df["returns"] = [-2.0, 0.01, -0.005]
        with pytest.raises(FeatureValidationError, match="Return"):
            validator.validate(df, "test")


# ---------------------------------------------------------------------------
# LeakageScanner Tests
# ---------------------------------------------------------------------------

class TestLeakageScanner:

    def test_clean_function_passes(self):
        def clean_fn(series):
            return series.shift(1).rolling(window=14).mean()
        violations = scan_for_leakage(clean_fn)
        assert violations == []

    def test_negative_shift_detected(self):
        def leaky_fn(series):
            return series.shift(-1)
        violations = scan_for_leakage(leaky_fn)
        assert any("shift" in v for v in violations)

    def test_bfill_detected(self):
        def leaky_fn(series):
            return series.bfill()
        violations = scan_for_leakage(leaky_fn)
        assert any("bfill" in v for v in violations)

    def test_center_true_detected(self):
        def leaky_fn(series):
            return series.rolling(window=5, center=True).mean()
        violations = scan_for_leakage(leaky_fn)
        assert any("center=True" in v for v in violations)

    def test_fillna_bfill_detected(self):
        def leaky_fn(series):
            return series.fillna(method="bfill")
        violations = scan_for_leakage(leaky_fn)
        assert any("bfill" in v for v in violations)

    def test_assert_no_leakage_raises_on_violation(self):
        def leaky_fn(series):
            return series.shift(-1)
        with pytest.raises(LeakageDetectedError):
            assert_no_leakage(leaky_fn)

    def test_assert_no_leakage_clean_passes(self):
        def clean_fn(series):
            return series.shift(1)
        # Should not raise
        assert_no_leakage(clean_fn)
