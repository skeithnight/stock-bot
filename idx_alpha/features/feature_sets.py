"""
Production Feature Sets — Sprint 2 Batch 3

Responsibilities:
- Define production FeatureRegistry instances for each thematic feature set.
- Register all production indicators with name, version, and dependency declarations.
- Expose named feature sets consumable by FeaturePipeline.

Feature Sets:
  core_trend      — SMA, EMA
  core_momentum   — RSI, ROC
  core_volatility — ATR, Bollinger Bands (upper, lower, width, middle)
  core_volume     — OBV, VMA
  core_features   — All of the above (union of all sets, DAG-compatible)

Registry contracts:
  - Every indicator is versioned at "1.0".
  - No cross-set dependencies exist (each set is self-contained).
  - core_features aggregates all sets; indicator names are globally unique.
"""

import functools
import pandas as pd

from idx_alpha.features.feature_registry import FeatureRegistry
from idx_alpha.features.indicators import (
    compute_sma,
    compute_ema,
    compute_rsi,
    compute_roc,
    compute_atr,
    compute_bollinger_bands,
    compute_obv,
    compute_vma,
)


# ---------------------------------------------------------------------------
# Indicator Adapter Functions
#
# FeatureRegistry compute_fn signature: fn(df: pd.DataFrame) -> pd.Series | pd.DataFrame
# Adapters bind default parameters and produce the canonical output column name(s).
# ---------------------------------------------------------------------------

def _sma_20(df: pd.DataFrame) -> pd.Series:
    """SMA with window=20. Output column: 'SMA_20'."""
    result = compute_sma(df, window=20, column="close")
    result.name = "SMA_20"
    return result


def _ema_20(df: pd.DataFrame) -> pd.Series:
    """EMA with span=20. Output column: 'EMA_20'."""
    result = compute_ema(df, span=20, column="close")
    result.name = "EMA_20"
    return result


def _rsi_14(df: pd.DataFrame) -> pd.Series:
    """RSI with window=14. Output column: 'RSI_14'."""
    result = compute_rsi(df, window=14, column="close")
    result.name = "RSI_14"
    return result


def _roc_10(df: pd.DataFrame) -> pd.Series:
    """ROC with window=10. Output column: 'ROC_10'."""
    result = compute_roc(df, window=10, column="close")
    result.name = "ROC_10"
    return result


def _atr_14(df: pd.DataFrame) -> pd.Series:
    """ATR with window=14. Output column: 'ATR_14'."""
    result = compute_atr(df, window=14)
    result.name = "ATR_14"
    return result


def _bollinger_20(df: pd.DataFrame) -> pd.DataFrame:
    """Bollinger Bands with window=20, 2 std. Output columns: bb_upper, bb_lower, bb_width, bb_middle."""
    return compute_bollinger_bands(df, window=20, num_std=2.0, column="close")


def _obv(df: pd.DataFrame) -> pd.Series:
    """On-Balance Volume. Output column: 'OBV'."""
    result = compute_obv(df)
    result.name = "OBV"
    return result


def _vma_20(df: pd.DataFrame) -> pd.Series:
    """Volume Moving Average with window=20. Output column: 'VMA_20'."""
    result = compute_vma(df, window=20)
    result.name = "VMA_20"
    return result


# ---------------------------------------------------------------------------
# Feature Set Builder
# ---------------------------------------------------------------------------

def _build_registry(*registration_fns) -> FeatureRegistry:
    """Build a fresh FeatureRegistry by calling each registration function."""
    registry = FeatureRegistry()
    for fn in registration_fns:
        fn(registry)
    return registry


def _register_trend(registry: FeatureRegistry) -> None:
    registry.register("SMA_20", "1.0", _sma_20)
    registry.register("EMA_20", "1.0", _ema_20)


def _register_momentum(registry: FeatureRegistry) -> None:
    registry.register("RSI_14", "1.0", _rsi_14)
    registry.register("ROC_10", "1.0", _roc_10)


def _register_volatility(registry: FeatureRegistry) -> None:
    registry.register("ATR_14", "1.0", _atr_14)
    registry.register("BB_20", "1.0", _bollinger_20)


def _register_volume(registry: FeatureRegistry) -> None:
    registry.register("OBV", "1.0", _obv)
    registry.register("VMA_20", "1.0", _vma_20)


# ---------------------------------------------------------------------------
# Public API: Named Feature Sets
# ---------------------------------------------------------------------------

def build_core_trend_registry() -> FeatureRegistry:
    """Registry for the core_trend feature set: SMA_20, EMA_20."""
    return _build_registry(_register_trend)


def build_core_momentum_registry() -> FeatureRegistry:
    """Registry for the core_momentum feature set: RSI_14, ROC_10."""
    return _build_registry(_register_momentum)


def build_core_volatility_registry() -> FeatureRegistry:
    """Registry for the core_volatility feature set: ATR_14, BB_20."""
    return _build_registry(_register_volatility)


def build_core_volume_registry() -> FeatureRegistry:
    """Registry for the core_volume feature set: OBV, VMA_20."""
    return _build_registry(_register_volume)


def build_core_features_registry() -> FeatureRegistry:
    """
    Registry for core_features: all production indicators combined.

    Includes: SMA_20, EMA_20, RSI_14, ROC_10, ATR_14, BB_20, OBV, VMA_20.
    No cross-indicator dependencies — DAG executes all in any order.
    """
    return _build_registry(
        _register_trend,
        _register_momentum,
        _register_volatility,
        _register_volume,
    )


# ---------------------------------------------------------------------------
# Feature Version Maps (for use with FeaturePipeline)
# ---------------------------------------------------------------------------

CORE_TREND_VERSION_MAP: dict[str, str] = {
    "SMA_20": "1.0",
    "EMA_20": "1.0",
}

CORE_MOMENTUM_VERSION_MAP: dict[str, str] = {
    "RSI_14": "1.0",
    "ROC_10": "1.0",
}

CORE_VOLATILITY_VERSION_MAP: dict[str, str] = {
    "ATR_14": "1.0",
    "BB_20": "1.0",
}

CORE_VOLUME_VERSION_MAP: dict[str, str] = {
    "OBV": "1.0",
    "VMA_20": "1.0",
}

CORE_FEATURES_VERSION_MAP: dict[str, str] = {
    **CORE_TREND_VERSION_MAP,
    **CORE_MOMENTUM_VERSION_MAP,
    **CORE_VOLATILITY_VERSION_MAP,
    **CORE_VOLUME_VERSION_MAP,
}
