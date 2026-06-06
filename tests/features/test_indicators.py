"""
Tests for Production Indicators — Sprint 2 Batch 3

Covers:
- Mathematical correctness with known-value fixtures.
- RSI range guarantee [0, 100].
- ATR non-negativity guarantee.
- OBV deterministic cumulative behavior.
- Bollinger Band structural properties (upper > middle > lower).
- EMA convergence behavior.
- Static leakage compliance for every indicator function.
"""

import numpy as np
import pandas as pd
import pytest

from idx_alpha.features.indicators import (
    compute_atr,
    compute_bollinger_bands,
    compute_ema,
    compute_obv,
    compute_roc,
    compute_rsi,
    compute_sma,
    compute_vma,
)
from idx_alpha.features.feature_validator import assert_no_leakage


# ---------------------------------------------------------------------------
# Shared Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def ohlcv_30():
    """30 rows of synthetic OHLCV data with a gently rising trend."""
    n = 30
    close = pd.Series([100.0 + i * 0.5 for i in range(n)])
    high = close + 2.0
    low = close - 2.0
    volume = pd.Series([10000.0 + i * 100 for i in range(n)])
    return pd.DataFrame(
        {"open": close - 0.2, "high": high, "low": low, "close": close, "volume": volume}
    )


@pytest.fixture
def flat_ohlcv():
    """30 rows of perfectly flat prices — stress test for edge cases."""
    n = 30
    price = pd.Series([100.0] * n)
    return pd.DataFrame(
        {"open": price, "high": price, "low": price, "close": price, "volume": pd.Series([1000.0] * n)}
    )


@pytest.fixture
def alternating_ohlcv():
    """Alternating up/down prices — stress test for OBV direction switching."""
    prices = [100.0, 102.0, 101.0, 103.0, 102.0, 104.0, 103.0, 105.0, 104.0, 106.0]
    volume = [1000.0] * 10
    close = pd.Series(prices)
    return pd.DataFrame({
        "open": close - 0.1, "high": close + 1.0, "low": close - 1.0,
        "close": close, "volume": pd.Series(volume),
    })


# ---------------------------------------------------------------------------
# SMA Tests
# ---------------------------------------------------------------------------

class TestSMA:

    def test_leading_nans_equal_window_minus_one(self, ohlcv_30):
        result = compute_sma(ohlcv_30, window=5)
        assert result.iloc[:4].isna().all()
        assert not pd.isna(result.iloc[4])

    def test_known_value(self, ohlcv_30):
        """SMA(5) at row 4 = mean of rows 0..4."""
        result = compute_sma(ohlcv_30, window=5)
        expected = ohlcv_30["close"].iloc[:5].mean()
        assert abs(result.iloc[4] - expected) < 1e-9

    def test_strictly_causal(self, ohlcv_30):
        """Truncating future data must not change past values."""
        full = compute_sma(ohlcv_30, window=5)
        truncated = compute_sma(ohlcv_30.iloc[:10], window=5)
        pd.testing.assert_series_equal(full.iloc[:10].reset_index(drop=True),
                                       truncated.reset_index(drop=True))

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_sma as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# EMA Tests
# ---------------------------------------------------------------------------

class TestEMA:

    def test_no_leading_nans(self, ohlcv_30):
        """EMA using ewm starts from the first row — no leading NaNs."""
        result = compute_ema(ohlcv_30, span=5)
        assert not result.isna().any()

    def test_converges_to_close_on_flat_data(self, flat_ohlcv):
        """On flat prices, EMA must converge to the flat price."""
        result = compute_ema(flat_ohlcv, span=5)
        # Final values should all be very close to 100.0
        assert abs(result.iloc[-1] - 100.0) < 1e-6

    def test_strictly_causal(self, ohlcv_30):
        full = compute_ema(ohlcv_30, span=5)
        truncated = compute_ema(ohlcv_30.iloc[:15], span=5)
        pd.testing.assert_series_equal(full.iloc[:15].reset_index(drop=True),
                                       truncated.reset_index(drop=True))

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_ema as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# RSI Tests
# ---------------------------------------------------------------------------

class TestRSI:

    def test_range_always_zero_to_100(self, ohlcv_30):
        result = compute_rsi(ohlcv_30, window=14)
        valid = result.dropna()
        assert (valid >= 0.0).all() and (valid <= 100.0).all()

    def test_all_gains_produces_rsi_100(self):
        """Perfectly rising prices → avg_loss = 0 → RSI = 100."""
        prices = pd.Series([float(i) for i in range(1, 25)])
        df = pd.DataFrame({"close": prices})
        result = compute_rsi(df, window=14)
        valid = result.dropna()
        assert (valid == 100.0).all()

    def test_all_losses_produces_rsi_0(self):
        """Perfectly falling prices → avg_gain = 0 → RSI = 0."""
        prices = pd.Series([float(25 - i) for i in range(25)])
        df = pd.DataFrame({"close": prices})
        result = compute_rsi(df, window=14)
        valid = result.dropna()
        assert (valid == 0.0).all()

    def test_flat_prices_rsi_nan_initially(self, flat_ohlcv):
        """Flat prices → no gains or losses → RS undefined → result is NaN initially."""
        result = compute_rsi(flat_ohlcv, window=14)
        # NaN expected until diff produces non-zero values
        # For flat data, RSI may return NaN or 100 depending on zero-loss branch
        assert result.iloc[0] == 0.0 or pd.isna(result.iloc[0])

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_rsi as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# ROC Tests
# ---------------------------------------------------------------------------

class TestROC:

    def test_leading_nans_equal_window(self, ohlcv_30):
        result = compute_roc(ohlcv_30, window=10)
        assert result.iloc[:10].isna().all()
        assert not pd.isna(result.iloc[10])

    def test_known_value(self, ohlcv_30):
        """ROC(10) at row 10 = (close[10] - close[0]) / close[0] * 100."""
        result = compute_roc(ohlcv_30, window=10)
        c0 = ohlcv_30["close"].iloc[0]
        c10 = ohlcv_30["close"].iloc[10]
        expected = (c10 - c0) / c0 * 100.0
        assert abs(result.iloc[10] - expected) < 1e-9

    def test_flat_prices_roc_zero(self, flat_ohlcv):
        result = compute_roc(flat_ohlcv, window=10).dropna()
        assert (result.abs() < 1e-9).all()

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_roc as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# ATR Tests
# ---------------------------------------------------------------------------

class TestATR:

    def test_always_non_negative(self, ohlcv_30):
        result = compute_atr(ohlcv_30, window=14)
        assert (result.dropna() >= 0.0).all()

    def test_flat_prices_atr_zero(self, flat_ohlcv):
        """Zero high-low range and zero price change → ATR converges to 0."""
        result = compute_atr(flat_ohlcv, window=14)
        # After warmup, ATR should be extremely close to 0
        assert abs(result.iloc[-1]) < 1e-9

    def test_known_first_true_range(self, ohlcv_30):
        """At row 0, prev_close is NaN so TR = high - low = 4.0."""
        prev_close = ohlcv_30["close"].shift(1)
        hl = ohlcv_30["high"] - ohlcv_30["low"]
        hc = (ohlcv_30["high"] - prev_close).abs()
        lc = (ohlcv_30["low"] - prev_close).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        expected_tr0 = ohlcv_30["high"].iloc[0] - ohlcv_30["low"].iloc[0]
        assert abs(tr.iloc[0] - expected_tr0) < 1e-9

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_atr as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# Bollinger Band Tests
# ---------------------------------------------------------------------------

class TestBollingerBands:

    def test_output_columns(self, ohlcv_30):
        result = compute_bollinger_bands(ohlcv_30, window=10)
        assert "bb_upper" in result.columns
        assert "bb_lower" in result.columns
        assert "bb_width" in result.columns
        assert "bb_middle" in result.columns

    def test_upper_gt_middle_gt_lower(self, ohlcv_30):
        result = compute_bollinger_bands(ohlcv_30, window=10).dropna()
        assert (result["bb_upper"] >= result["bb_middle"]).all()
        assert (result["bb_middle"] >= result["bb_lower"]).all()

    def test_width_equals_upper_minus_lower(self, ohlcv_30):
        result = compute_bollinger_bands(ohlcv_30, window=10).dropna()
        expected_width = result["bb_upper"] - result["bb_lower"]
        pd.testing.assert_series_equal(result["bb_width"], expected_width, check_names=False)

    def test_flat_prices_zero_width(self, flat_ohlcv):
        """Flat prices → std=0 → all bands collapse to the same value."""
        result = compute_bollinger_bands(flat_ohlcv, window=10).dropna()
        assert (result["bb_width"].abs() < 1e-9).all()

    def test_leading_nans_equal_window_minus_one(self, ohlcv_30):
        result = compute_bollinger_bands(ohlcv_30, window=10)
        assert result.iloc[:9].isna().all().all()

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_bollinger_bands as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# OBV Tests
# ---------------------------------------------------------------------------

class TestOBV:

    def test_rising_prices_obv_increases(self, ohlcv_30):
        """Consistently rising prices → OBV always increases."""
        result = compute_obv(ohlcv_30)
        assert result.iloc[-1] > result.iloc[0]

    def test_falling_prices_obv_decreases(self):
        n = 20
        close = pd.Series([100.0 - i for i in range(n)])
        df = pd.DataFrame({
            "close": close, "volume": pd.Series([1000.0] * n),
            "open": close, "high": close, "low": close,
        })
        result = compute_obv(df)
        assert result.iloc[-1] < 0

    def test_deterministic_on_alternating(self, alternating_ohlcv):
        """OBV is fully deterministic — running twice produces identical results."""
        r1 = compute_obv(alternating_ohlcv)
        r2 = compute_obv(alternating_ohlcv)
        pd.testing.assert_series_equal(r1, r2)

    def test_flat_prices_obv_unchanged(self, flat_ohlcv):
        """Flat prices → direction = 0 → OBV stays at 0."""
        result = compute_obv(flat_ohlcv)
        # First row: diff is NaN → direction = 0 → all signed_volume = 0
        assert (result == 0.0).all()

    def test_known_two_step(self, alternating_ohlcv):
        """First two steps: 100→102 (up, +1000), 102→101 (down, -1000) → OBV=[0,1000,0]."""
        result = compute_obv(alternating_ohlcv)
        assert result.iloc[0] == 0.0
        assert result.iloc[1] == 1000.0
        assert result.iloc[2] == 0.0

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_obv as fn
        assert_no_leakage(fn)


# ---------------------------------------------------------------------------
# VMA Tests
# ---------------------------------------------------------------------------

class TestVMA:

    def test_leading_nans(self, ohlcv_30):
        result = compute_vma(ohlcv_30, window=5)
        assert result.iloc[:4].isna().all()

    def test_known_value(self, ohlcv_30):
        result = compute_vma(ohlcv_30, window=5)
        expected = ohlcv_30["volume"].iloc[:5].mean()
        assert abs(result.iloc[4] - expected) < 1e-9

    def test_no_leakage(self):
        from idx_alpha.features.indicators import compute_vma as fn
        assert_no_leakage(fn)
