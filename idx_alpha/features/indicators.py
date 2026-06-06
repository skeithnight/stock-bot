"""
Production Indicator Library — Sprint 2 Batch 3

Responsibilities:
- Pure, deterministic, vectorized indicator implementations.
- Strictly causal: no shift(-n), no center=True, no bfill.
- All functions accept a pd.DataFrame with OHLCV columns and return pd.Series or pd.DataFrame.

Indicators:
  Trend:      compute_sma, compute_ema
  Momentum:   compute_rsi, compute_roc
  Volatility: compute_atr, compute_bollinger_bands
  Volume:     compute_obv, compute_vma
"""

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# TREND
# ---------------------------------------------------------------------------

def compute_sma(df: pd.DataFrame, window: int = 20, column: str = "close") -> pd.Series:
    """
    Simple Moving Average.

    SMA_t = mean(close_{t-window+1} : close_t)

    Causal: uses default rolling (center=False, min_periods=window).
    Leading NaNs for the first (window-1) rows are expected and correct.
    """
    return df[column].rolling(window=window, min_periods=window).mean()


def compute_ema(df: pd.DataFrame, span: int = 20, column: str = "close") -> pd.Series:
    """
    Exponential Moving Average.

    EMA_t = alpha * close_t + (1 - alpha) * EMA_{t-1}
    where alpha = 2 / (span + 1)

    Causal: ewm with adjust=False mirrors Wilder's exponential smoothing.
    """
    return df[column].ewm(span=span, adjust=False).mean()


# ---------------------------------------------------------------------------
# MOMENTUM
# ---------------------------------------------------------------------------

def compute_rsi(df: pd.DataFrame, window: int = 14, column: str = "close") -> pd.Series:
    """
    Relative Strength Index (Wilder's smoothing).

    RSI_t = 100 - (100 / (1 + RS_t))
    RS_t  = avg_gain / avg_loss over the last `window` periods.

    Causal: uses shift(1) and ewm (adjust=False), strictly backward-looking.
    Guaranteed range: [0, 100].
    Produces NaN for the first (window) rows during warmup.
    """
    delta = df[column].diff(1)          # diff(1) = close_t - close_{t-1}

    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    # Wilder's exponential smoothing: equivalent to EMA with alpha = 1/window
    avg_gain = gain.ewm(alpha=1 / window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False).mean()

    # Avoid division by zero: when avg_loss == 0, RS is infinite → RSI = 100
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # Where avg_loss == 0 and avg_gain > 0, RSI should be 100
    rsi = rsi.where(avg_loss != 0, 100.0)

    return rsi


def compute_roc(df: pd.DataFrame, window: int = 10, column: str = "close") -> pd.Series:
    """
    Rate of Change.

    ROC_t = ((close_t - close_{t-window}) / close_{t-window}) * 100

    Causal: uses shift(window) — strictly backward-looking.
    Returns NaN for the first `window` rows.
    """
    shifted = df[column].shift(window)
    return ((df[column] - shifted) / shifted) * 100.0


# ---------------------------------------------------------------------------
# VOLATILITY
# ---------------------------------------------------------------------------

def compute_atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Average True Range.

    True Range_t = max(high_t - low_t,
                       |high_t - close_{t-1}|,
                       |low_t  - close_{t-1}|)

    ATR_t = EMA(True Range, span=window) using Wilder's smoothing.

    Causal: uses shift(1) for previous close — strictly backward-looking.
    ATR is always non-negative.
    """
    prev_close = df["close"].shift(1)
    hl = df["high"] - df["low"]
    hc = (df["high"] - prev_close).abs()
    lc = (df["low"] - prev_close).abs()
    true_range = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / window, adjust=False).mean()


def compute_bollinger_bands(
    df: pd.DataFrame, window: int = 20, num_std: float = 2.0, column: str = "close"
) -> pd.DataFrame:
    """
    Bollinger Bands.

    middle = SMA(close, window)
    upper  = middle + num_std * rolling_std(close, window)
    lower  = middle - num_std * rolling_std(close, window)
    width  = upper - lower

    Causal: uses default rolling (center=False).
    Returns a DataFrame with columns: ['bb_upper', 'bb_lower', 'bb_width', 'bb_middle'].
    """
    rolling = df[column].rolling(window=window, min_periods=window)
    middle = rolling.mean()
    std = rolling.std()

    upper = middle + num_std * std
    lower = middle - num_std * std
    width = upper - lower

    return pd.DataFrame(
        {
            "bb_upper": upper,
            "bb_lower": lower,
            "bb_width": width,
            "bb_middle": middle,
        },
        index=df.index,
    )


# ---------------------------------------------------------------------------
# VOLUME
# ---------------------------------------------------------------------------

def compute_obv(df: pd.DataFrame) -> pd.Series:
    """
    On-Balance Volume.

    OBV_t = OBV_{t-1} + volume_t   if close_t > close_{t-1}
            OBV_{t-1}               if close_t == close_{t-1}
            OBV_{t-1} - volume_t   if close_t < close_{t-1}

    Causal: uses diff(1) — strictly backward-looking.
    OBV is a cumulative measure; values are unbounded.
    """
    delta = df["close"].diff(1)
    direction = np.sign(delta).fillna(0)
    # First row direction is 0 (no prior close known)
    signed_volume = direction * df["volume"]
    return signed_volume.cumsum()


def compute_vma(df: pd.DataFrame, window: int = 20) -> pd.Series:
    """
    Volume Moving Average.

    VMA_t = mean(volume_{t-window+1} : volume_t)

    Causal: uses default rolling (center=False).
    """
    return df["volume"].rolling(window=window, min_periods=window).mean()
