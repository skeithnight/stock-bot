"""
Normalization Engine — Sprint 2 Batch 1

Responsibilities:
- Causal-only mathematical transformations.
- All operations use strictly backward-looking windows.
- No bfill, no shift(-n), no center=True.

Supported Transformations:
- Simple Returns
- Log Returns
- Rolling Z-Score
- Min-Max Scaling (trailing window)
"""

import logging

import numpy as np
import pandas as pd

from idx_alpha.features.exceptions import NormalizationError

logger = logging.getLogger(__name__)


def compute_simple_returns(prices: pd.Series) -> pd.Series:
    """
    Simple percentage returns: (P_t - P_{t-1}) / P_{t-1}

    Uses shift(1) — strictly backward-looking.
    """
    shifted = prices.shift(1)
    result = (prices - shifted) / shifted
    return result


def compute_log_returns(prices: pd.Series) -> pd.Series:
    """
    Log returns: ln(P_t / P_{t-1})

    Uses shift(1) — strictly backward-looking.
    Produces -inf if P_{t-1} == 0; caller is responsible for validation.
    """
    shifted = prices.shift(1)
    result = np.log(prices / shifted)
    return result


def compute_rolling_zscore(series: pd.Series, window: int) -> pd.Series:
    """
    Rolling Z-Score: (x_t - mean_{t-window:t}) / std_{t-window:t}

    Uses default rolling (center=False) — strictly backward-looking.
    Window must be >= 2.
    """
    if window < 2:
        raise NormalizationError(f"Rolling Z-Score window must be >= 2, got {window}.")
    rolling = series.rolling(window=window, min_periods=window)
    mu = rolling.mean()
    sigma = rolling.std()
    result = (series - mu) / sigma
    return result


def compute_minmax_scaling(series: pd.Series, window: int) -> pd.Series:
    """
    Trailing Min-Max scaling: (x_t - min_{t-window:t}) / (max_{t-window:t} - min_{t-window:t})

    Produces NaN where max == min (flat series segment).
    Uses default rolling (center=False) — strictly backward-looking.
    """
    if window < 2:
        raise NormalizationError(f"Min-Max window must be >= 2, got {window}.")
    rolling = series.rolling(window=window, min_periods=window)
    rolling_min = rolling.min()
    rolling_max = rolling.max()
    denom = rolling_max - rolling_min
    # Avoid zero-division by returning NaN when flat
    result = (series - rolling_min) / denom.replace(0, np.nan)
    return result


class NormalizationEngine:
    """
    Applies a configurable set of normalization transforms to an OHLCV DataFrame.

    All transforms are strictly causal (no lookahead).
    """

    SUPPORTED = ("returns", "log_returns", "zscore", "minmax")

    def __init__(self, config: dict):
        """
        config example:
        {
            "returns": {"column": "close"},
            "log_returns": {"column": "close"},
            "zscore": {"column": "close", "window": 20},
            "minmax": {"column": "close", "window": 20}
        }
        """
        self.config = config

    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply all configured normalizations. Returns a new DataFrame with added columns.
        Original columns are preserved.
        """
        result = df.copy()

        for transform, params in self.config.items():
            if transform not in self.SUPPORTED:
                raise NormalizationError(f"Unsupported normalization transform: '{transform}'.")

            col = params.get("column", "close")
            if col not in result.columns:
                raise NormalizationError(
                    f"Normalization transform '{transform}' requires column '{col}', "
                    "which is not present in the DataFrame."
                )

            series = result[col]

            try:
                if transform == "returns":
                    result["norm_returns"] = compute_simple_returns(series)

                elif transform == "log_returns":
                    result["norm_log_returns"] = compute_log_returns(series)

                elif transform == "zscore":
                    window = params.get("window", 20)
                    result[f"norm_zscore_{window}"] = compute_rolling_zscore(series, window)

                elif transform == "minmax":
                    window = params.get("window", 20)
                    result[f"norm_minmax_{window}"] = compute_minmax_scaling(series, window)

            except NormalizationError:
                raise
            except Exception as e:
                raise NormalizationError(
                    f"Unexpected error during normalization transform '{transform}': {e}"
                ) from e

        logger.debug(f"NormalizationEngine applied transforms: {list(self.config.keys())}")
        return result
