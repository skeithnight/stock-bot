"""
Feature Validator — Sprint 2 Batch 1

Responsibilities:
- Structural validation (identifiers, dtypes, duplicates).
- Statistical validation (NaN thresholds, Inf, domain bounds).
- Static Leakage Scanner (AST-based forbidden pattern detection).

Validation follows approved rule matrix:
- RSI: [0, 100]
- ATR: > 0
- Returns: > -1.0
- Z-Scores: abs(Z) > 10 => WARNING
- np.inf anywhere => FATAL
"""

import ast
import inspect
import logging
import textwrap
from typing import Callable

import numpy as np
import pandas as pd

from idx_alpha.features.exceptions import FeatureValidationError, LeakageDetectedError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Static Leakage Scanner
# ---------------------------------------------------------------------------

class _LeakageVisitor(ast.NodeVisitor):
    """AST visitor that detects forbidden lookahead patterns."""

    FORBIDDEN_ATTRS = {"bfill"}

    def __init__(self):
        self.violations: list[str] = []

    def visit_Call(self, node: ast.Call):
        # Check for .bfill() or .bfill(...)
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in self.FORBIDDEN_ATTRS:
                self.violations.append(
                    f"Forbidden method call: '.{node.func.attr}()' — backward fill is lookahead."
                )

            # Check for .shift(-n) where n > 0
            if node.func.attr == "shift" and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub):
                    self.violations.append(
                        "Forbidden negative shift: '.shift(-n)' accesses future data."
                    )
                elif isinstance(arg, ast.Constant) and isinstance(arg.value, (int, float)):
                    if arg.value < 0:
                        self.violations.append(
                            f"Forbidden negative shift: '.shift({arg.value})' accesses future data."
                        )

            # Check for .rolling(..., center=True)
            if node.func.attr == "rolling":
                for kw in node.keywords:
                    if kw.arg == "center":
                        if isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            self.violations.append(
                                "Forbidden rolling window: 'center=True' incorporates future data."
                            )

            # Check for .fillna(method='bfill')
            if node.func.attr == "fillna":
                for kw in node.keywords:
                    if kw.arg == "method":
                        if isinstance(kw.value, ast.Constant) and kw.value.value == "bfill":
                            self.violations.append(
                                "Forbidden fillna: 'method=\"bfill\"' backfills from future values."
                            )

        self.generic_visit(node)


def scan_for_leakage(func: Callable) -> list[str]:
    """
    Statically scan a function's source code for forbidden lookahead patterns.

    Returns a list of violation strings. Empty list means the function is clean.
    """
    try:
        source = textwrap.dedent(inspect.getsource(func))
        tree = ast.parse(source)
    except (TypeError, OSError, SyntaxError) as e:
        logger.warning(f"LeakageScanner could not parse source for {func}: {e}")
        return []

    visitor = _LeakageVisitor()
    visitor.visit(tree)
    return visitor.violations


def assert_no_leakage(func: Callable) -> None:
    """
    Assert that a function contains no forbidden lookahead patterns.

    Raises LeakageDetectedError with a detailed list of violations.
    """
    violations = scan_for_leakage(func)
    if violations:
        raise LeakageDetectedError(
            f"Lookahead bias detected in '{func.__name__}':\n"
            + "\n".join(f"  - {v}" for v in violations)
        )


# ---------------------------------------------------------------------------
# Domain Validation Rules
# ---------------------------------------------------------------------------

_DOMAIN_RULES: dict[str, tuple[float, float]] = {
    "rsi": (0.0, 100.0),
    "atr": (0.0, float("inf")),
}

_RETURN_COLS_KEYWORDS = ("returns", "return")
_ZSCORE_COL_KEYWORDS = ("zscore", "z_score")


class FeatureValidator:
    """
    Validates a feature DataFrame against structural, statistical, and domain rules.

    Validation tiers:
    1. Structural — identifiers, dtypes, duplicates.
    2. Statistical — Inf, NaN thresholds, domain bounds.
    3. Distribution — Z-score outlier warnings.
    """

    def __init__(self, nan_threshold: float = 0.30, zscore_outlier_limit: float = 10.0):
        """
        nan_threshold: max fraction of NaN per column before validation fails.
        zscore_outlier_limit: abs(Z) threshold above which a warning is issued.
        """
        self.nan_threshold = nan_threshold
        self.zscore_outlier_limit = zscore_outlier_limit

    def validate(self, df: pd.DataFrame, dataset_name: str = "features") -> None:
        """
        Run all validation tiers. Raises FeatureValidationError on any fatal rule breach.

        Logs warnings for non-fatal quality issues.
        """
        self._validate_structural(df, dataset_name)
        self._validate_statistical(df, dataset_name)
        self._validate_domain(df, dataset_name)

    def _validate_structural(self, df: pd.DataFrame, dataset_name: str) -> None:
        """Structural checks: duplicate index, required columns, dtype correctness."""
        if df.empty:
            raise FeatureValidationError(f"[{dataset_name}] DataFrame is empty.")

        if df.index.duplicated().any():
            raise FeatureValidationError(
                f"[{dataset_name}] Duplicate index entries found. "
                "Each (symbol, date) pair must be unique."
            )

        for col in df.select_dtypes(include="object").columns:
            raise FeatureValidationError(
                f"[{dataset_name}] Column '{col}' has object dtype. "
                "All feature columns must be float64 or numeric."
            )

    def _validate_statistical(self, df: pd.DataFrame, dataset_name: str) -> None:
        """Statistical checks: Inf values, NaN thresholds."""
        numeric_df = df.select_dtypes(include=[np.number])

        # Fatal: Any Inf values
        if np.isinf(numeric_df.values).any():
            inf_cols = [c for c in numeric_df.columns if np.isinf(numeric_df[c]).any()]
            raise FeatureValidationError(
                f"[{dataset_name}] Infinite values detected in columns: {inf_cols}. "
                "Check for zero-division in normalization or indicator calculation."
            )

        # Fatal: excessive NaN fraction
        for col in numeric_df.columns:
            nan_frac = numeric_df[col].isna().mean()
            if nan_frac > self.nan_threshold:
                raise FeatureValidationError(
                    f"[{dataset_name}] Column '{col}' has {nan_frac:.1%} NaN values, "
                    f"exceeding threshold of {self.nan_threshold:.1%}."
                )

    def _validate_domain(self, df: pd.DataFrame, dataset_name: str) -> None:
        """Domain boundary checks per known feature type."""
        for col in df.columns:
            col_lower = col.lower()

            # RSI: [0, 100]
            if "rsi" in col_lower:
                if (df[col] < 0).any() or (df[col] > 100).any():
                    raise FeatureValidationError(
                        f"[{dataset_name}] RSI column '{col}' contains values outside [0, 100]. "
                        "RSI must be bounded by construction."
                    )

            # ATR: >= 0
            if "atr" in col_lower:
                if (df[col] < 0).any():
                    raise FeatureValidationError(
                        f"[{dataset_name}] ATR column '{col}' contains negative values. "
                        "ATR must be non-negative."
                    )

            # Returns: > -1.0
            if any(kw in col_lower for kw in _RETURN_COLS_KEYWORDS):
                if (df[col].dropna() < -1.0).any():
                    raise FeatureValidationError(
                        f"[{dataset_name}] Return column '{col}' contains values < -1.0. "
                        "An asset cannot lose more than 100% in a single period."
                    )

            # Z-Score outlier warning
            if any(kw in col_lower for kw in _ZSCORE_COL_KEYWORDS):
                outlier_frac = (df[col].dropna().abs() > self.zscore_outlier_limit).mean()
                if outlier_frac > 0.01:
                    logger.warning(
                        f"[{dataset_name}] Z-Score column '{col}' has {outlier_frac:.1%} values "
                        f"exceeding |{self.zscore_outlier_limit}| — possible data quality anomaly."
                    )
