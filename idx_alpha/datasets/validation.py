import pandas as pd
import warnings
from typing import Dict, Any, Tuple
from idx_alpha.datasets.exceptions import DatasetValidationError, SparseDatasetWarning

class DatasetValidator:
    """Enforces strict structural and quality constraints on wide-format dataset matrices."""
    
    def __init__(self, missing_threshold_pct: float = 0.8):
        self.missing_threshold_pct = missing_threshold_pct

    from typing import Dict, Any, Tuple, List

    def validate_canonical(self, df: pd.DataFrame, namespace_field: str) -> Tuple[pd.DataFrame, float, List[str]]:
        """
        Validates fatal constraints and cleans warnings.
        Returns the cleaned DataFrame, the coverage percentage, and the list of dropped symbols.
        """
        if df.empty:
            raise DatasetValidationError(f"[{namespace_field}] Dataset is entirely empty.")

        # 1. Fatal Checks
        if not df.index.is_monotonic_increasing:
            raise DatasetValidationError(f"[{namespace_field}] Dataset index is not strictly monotonic increasing.")
            
        if df.index.has_duplicates:
            raise DatasetValidationError(f"[{namespace_field}] Dataset index contains duplicate dates.")

        # 2. Warning Checks & Cleaning
        # Check sparsity per symbol
        total_rows = len(df)
        cols_to_drop = []
        
        for col in df.columns:
            missing_count = df[col].isna().sum()
            missing_pct = missing_count / total_rows
            if missing_pct >= self.missing_threshold_pct:
                cols_to_drop.append(col)
                warnings.warn(
                    f"[{namespace_field}] Symbol '{col}' missing {missing_pct*100:.1f}% data. Dropping.",
                    SparseDatasetWarning
                )

        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)

        if df.empty or len(df.columns) == 0:
            raise DatasetValidationError(f"[{namespace_field}] Dataset empty after dropping sparse symbols.")

        # 3. Compute overall coverage
        total_cells = df.shape[0] * df.shape[1]
        valid_cells = df.notna().sum().sum()
        coverage_pct = valid_cells / total_cells if total_cells > 0 else 0.0

        return df, coverage_pct, cols_to_drop

    def validate_derived(self, derived_df: pd.DataFrame, canonical_df: pd.DataFrame, namespace_field: str) -> None:
        """
        Validates a derived matrix structurally against the canonical price matrix.
        Bypasses sparsity dropping and coverage modifications.
        Raises DatasetValidationError on any mismatch.
        """
        if derived_df.empty:
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset is entirely empty.")

        if not derived_df.index.is_monotonic_increasing:
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset index is not strictly monotonic increasing.")
            
        if derived_df.index.has_duplicates:
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset index contains duplicate dates.")

        if not derived_df.index.equals(canonical_df.index):
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset index does not exactly match canonical index.")

        if list(derived_df.columns) != list(canonical_df.columns):
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset columns do not exactly match canonical columns.")
        
        if derived_df.shape != canonical_df.shape:
            raise DatasetValidationError(f"[{namespace_field}] Derived dataset shape {derived_df.shape} does not match canonical shape {canonical_df.shape}.")

