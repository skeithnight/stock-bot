import pytest
import pandas as pd
import numpy as np
from idx_alpha.datasets.validation import DatasetValidator
from idx_alpha.datasets.exceptions import DatasetValidationError, SparseDatasetWarning

def test_validator_fatal_empty():
    validator = DatasetValidator()
    df = pd.DataFrame()
    with pytest.raises(DatasetValidationError, match="Dataset is entirely empty"):
        validator.validate_canonical(df, "price.close")

def test_validator_fatal_monotonic():
    validator = DatasetValidator()
    df = pd.DataFrame({"aapl": [1, 2]}, index=pd.to_datetime(["2020-01-02", "2020-01-01"]))
    with pytest.raises(DatasetValidationError, match="not strictly monotonic"):
        validator.validate_canonical(df, "price.close")

def test_validator_fatal_duplicates():
    validator = DatasetValidator()
    df = pd.DataFrame({"aapl": [1, 2]}, index=pd.to_datetime(["2020-01-01", "2020-01-01"]))
    with pytest.raises(DatasetValidationError, match="duplicate dates"):
        validator.validate_canonical(df, "price.close")

def test_validator_sparse_warning_and_drop():
    validator = DatasetValidator(missing_threshold_pct=0.5)
    df = pd.DataFrame({
        "aapl": [1, 2, 3, 4],
        "msft": [1, np.nan, np.nan, np.nan] # 75% missing
    }, index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]))

    with pytest.warns(SparseDatasetWarning, match="missing 75.0% data. Dropping"):
        cleaned_df, coverage, dropped = validator.validate_canonical(df, "price.close")
    
    assert "msft" not in cleaned_df.columns
    assert "aapl" in cleaned_df.columns
    assert coverage == 1.0 # only aapl remains, 100% coverage
    assert "msft" in dropped

def test_validator_fatal_after_drop():
    validator = DatasetValidator(missing_threshold_pct=0.5)
    df = pd.DataFrame({
        "aapl": [1, np.nan, np.nan, np.nan] # 75% missing
    }, index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]))

    with pytest.raises(DatasetValidationError, match="Dataset empty after dropping sparse symbols"):
        validator.validate_canonical(df, "price.close")

def test_validator_derived_success():
    validator = DatasetValidator()
    canonical_df = pd.DataFrame({"aapl": [1, 2]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    derived_df = canonical_df.copy()
    validator.validate_derived(derived_df, canonical_df, "returns.1d") # Should not raise

def test_validator_derived_fails_on_shape():
    validator = DatasetValidator()
    canonical_df = pd.DataFrame({"aapl": [1, 2]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    derived_df = pd.DataFrame({"aapl": [1, 2, 3]}, index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]))
    with pytest.raises(DatasetValidationError, match="does not exactly match canonical index"):
        validator.validate_derived(derived_df, canonical_df, "returns.1d")

def test_validator_derived_fails_on_columns():
    validator = DatasetValidator()
    canonical_df = pd.DataFrame({"aapl": [1, 2]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    derived_df = pd.DataFrame({"msft": [1, 2]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    with pytest.raises(DatasetValidationError, match="columns do not exactly match canonical columns"):
        validator.validate_derived(derived_df, canonical_df, "returns.1d")
