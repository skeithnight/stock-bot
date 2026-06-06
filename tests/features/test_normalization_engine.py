"""Tests for NormalizationEngine — Sprint 2 Batch 1."""

import numpy as np
import pandas as pd
import pytest

from idx_alpha.features.normalization_engine import (
    NormalizationEngine,
    compute_log_returns,
    compute_minmax_scaling,
    compute_rolling_zscore,
    compute_simple_returns,
)
from idx_alpha.features.exceptions import NormalizationError


@pytest.fixture
def price_series():
    return pd.Series([100.0, 102.0, 101.0, 105.0, 103.0], name="close")


@pytest.fixture
def ohlcv_df():
    return pd.DataFrame({
        "open": [100.0, 101.0, 102.0, 103.0, 104.0],
        "high": [105.0, 106.0, 107.0, 108.0, 109.0],
        "low": [98.0, 99.0, 100.0, 101.0, 102.0],
        "close": [100.0, 102.0, 101.0, 105.0, 103.0],
        "volume": [1000.0, 1100.0, 900.0, 1200.0, 1050.0],
    })


class TestSimpleReturns:

    def test_first_value_is_nan(self, price_series):
        result = compute_simple_returns(price_series)
        assert pd.isna(result.iloc[0])

    def test_second_value_correct(self, price_series):
        result = compute_simple_returns(price_series)
        expected = (102.0 - 100.0) / 100.0
        assert abs(result.iloc[1] - expected) < 1e-9

    def test_strictly_backward_looking(self, price_series):
        """Truncating future rows must not alter past values."""
        full = compute_simple_returns(price_series)
        truncated = compute_simple_returns(price_series.iloc[:3])
        pd.testing.assert_series_equal(full.iloc[:3], truncated)


class TestLogReturns:

    def test_first_value_is_nan(self, price_series):
        result = compute_log_returns(price_series)
        assert pd.isna(result.iloc[0])

    def test_second_value_correct(self, price_series):
        result = compute_log_returns(price_series)
        expected = np.log(102.0 / 100.0)
        assert abs(result.iloc[1] - expected) < 1e-9

    def test_strictly_backward_looking(self, price_series):
        full = compute_log_returns(price_series)
        truncated = compute_log_returns(price_series.iloc[:3])
        pd.testing.assert_series_equal(full.iloc[:3], truncated)


class TestRollingZScore:

    def test_window_too_small_raises(self, price_series):
        with pytest.raises(NormalizationError):
            compute_rolling_zscore(price_series, window=1)

    def test_leading_nans_for_warmup(self, price_series):
        result = compute_rolling_zscore(price_series, window=3)
        assert pd.isna(result.iloc[0])
        assert pd.isna(result.iloc[1])
        assert not pd.isna(result.iloc[2])

    def test_strictly_backward_looking(self, price_series):
        full = compute_rolling_zscore(price_series, window=3)
        truncated = compute_rolling_zscore(price_series.iloc[:3], window=3)
        pd.testing.assert_series_equal(full.iloc[:3], truncated)


class TestMinMaxScaling:

    def test_window_too_small_raises(self, price_series):
        with pytest.raises(NormalizationError):
            compute_minmax_scaling(price_series, window=1)

    def test_values_in_zero_one_range(self, price_series):
        result = compute_minmax_scaling(price_series, window=3).dropna()
        assert (result >= 0.0).all() and (result <= 1.0).all()

    def test_flat_series_returns_nan(self):
        flat = pd.Series([100.0, 100.0, 100.0, 100.0])
        result = compute_minmax_scaling(flat, window=3).dropna()
        assert result.isna().all()


class TestNormalizationEngine:

    def test_apply_returns(self, ohlcv_df):
        engine = NormalizationEngine({"returns": {"column": "close"}})
        result = engine.apply(ohlcv_df)
        assert "norm_returns" in result.columns

    def test_apply_log_returns(self, ohlcv_df):
        engine = NormalizationEngine({"log_returns": {"column": "close"}})
        result = engine.apply(ohlcv_df)
        assert "norm_log_returns" in result.columns

    def test_apply_zscore(self, ohlcv_df):
        engine = NormalizationEngine({"zscore": {"column": "close", "window": 3}})
        result = engine.apply(ohlcv_df)
        assert "norm_zscore_3" in result.columns

    def test_apply_minmax(self, ohlcv_df):
        engine = NormalizationEngine({"minmax": {"column": "close", "window": 3}})
        result = engine.apply(ohlcv_df)
        assert "norm_minmax_3" in result.columns

    def test_unsupported_transform_raises(self, ohlcv_df):
        engine = NormalizationEngine({"future_magic": {"column": "close"}})
        with pytest.raises(NormalizationError, match="Unsupported"):
            engine.apply(ohlcv_df)

    def test_missing_column_raises(self, ohlcv_df):
        engine = NormalizationEngine({"returns": {"column": "adj_close"}})
        with pytest.raises(NormalizationError, match="not present"):
            engine.apply(ohlcv_df)

    def test_original_columns_preserved(self, ohlcv_df):
        engine = NormalizationEngine({"returns": {"column": "close"}})
        result = engine.apply(ohlcv_df)
        for col in ohlcv_df.columns:
            assert col in result.columns
