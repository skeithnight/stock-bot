import pytest
import pandas as pd
import numpy as np

from idx_alpha.alpha.alpha_validator import AlphaValidator
from idx_alpha.alpha.exceptions import AlphaValidationError, StaticLeakageError

def test_factor_validation_all_nan():
    df = pd.DataFrame({'alpha': [np.nan, np.nan]})
    with pytest.raises(AlphaValidationError, match="100% NaN"):
        AlphaValidator.validate_factor(df, 'alpha')

def test_factor_validation_excessive_nan():
    df = pd.DataFrame({'alpha': [1.0] + [np.nan] * 9})
    # 90% NaN
    with pytest.raises(AlphaValidationError, match="NaN percentage"):
        AlphaValidator.validate_factor(df, 'alpha', nan_threshold=0.1)

def test_factor_validation_inf():
    df = pd.DataFrame({'alpha': [1.0, np.inf]})
    with pytest.raises(AlphaValidationError, match="contains inf values"):
        AlphaValidator.validate_factor(df, 'alpha')

def test_factor_validation_neg_inf():
    df = pd.DataFrame({'alpha': [1.0, -np.inf]})
    with pytest.raises(AlphaValidationError, match="contains inf values"):
        AlphaValidator.validate_factor(df, 'alpha')

def test_factor_validation_constant():
    df = pd.DataFrame({'alpha': [1.0, 1.0, 1.0]})
    with pytest.raises(AlphaValidationError, match="constant"):
        AlphaValidator.validate_factor(df, 'alpha')

def test_factor_validation_extreme_outlier():
    vals = [1.0] * 1000 + [1000000.0]
    df = pd.DataFrame({'alpha': vals})
    with pytest.raises(AlphaValidationError, match="extreme outlier"):
        AlphaValidator.validate_factor(df, 'alpha')

def test_factor_validation_empty():
    df = pd.DataFrame()
    # Should not raise
    AlphaValidator.validate_factor(df, 'alpha')

def test_ranking_empty():
    df = pd.DataFrame()
    with pytest.raises(AlphaValidationError, match="Empty ranking universe"):
        AlphaValidator.validate_ranking(df, 'rank', 'z_score')

def test_ranking_zero_sum_success():
    df = pd.DataFrame({'rank': [1.0, -1.0]})
    AlphaValidator.validate_ranking(df, 'rank', 'z_score')

def test_ranking_zero_sum_failure():
    df = pd.DataFrame({'rank': [1.0, 1.0]})
    with pytest.raises(AlphaValidationError, match="zero-sum validation failed"):
        AlphaValidator.validate_ranking(df, 'rank', 'z_score')

def test_ranking_inf():
    df = pd.DataFrame({'rank': [1.0, np.inf]})
    with pytest.raises(AlphaValidationError, match="contains inf values"):
        AlphaValidator.validate_ranking(df, 'rank', 'z_score')

def test_ranking_fully_null():
    df = pd.DataFrame({'rank': [np.nan, np.nan]})
    with pytest.raises(AlphaValidationError, match="fully null"):
        AlphaValidator.validate_ranking(df, 'rank', 'z_score')

def test_signal_success():
    df = pd.DataFrame({'signal': [1, -1, 0, 0]})
    AlphaValidator.validate_signal(df, 'signal', 1, 1)

def test_signal_invalid_value():
    df = pd.DataFrame({'signal': [1, -1, 2]})
    with pytest.raises(AlphaValidationError, match="invalid values"):
        AlphaValidator.validate_signal(df, 'signal', 1, 1)

def test_signal_incorrect_long():
    df = pd.DataFrame({'signal': [1, 1, -1]})
    with pytest.raises(AlphaValidationError, match="Exact long count failure"):
        AlphaValidator.validate_signal(df, 'signal', 1, 1)

def test_signal_incorrect_short():
    df = pd.DataFrame({'signal': [1, -1, -1]})
    with pytest.raises(AlphaValidationError, match="Exact short count failure"):
        AlphaValidator.validate_signal(df, 'signal', 1, 1)

def test_signal_empty():
    df = pd.DataFrame()
    with pytest.raises(AlphaValidationError, match="empty but requested allocations"):
        AlphaValidator.validate_signal(df, 'signal', 1, 1)

def test_leakage_shift_n():
    def bad_func(df):
        return df.shift(-1)
    with pytest.raises(StaticLeakageError, match="shift"):
        AlphaValidator.validate_leakage(bad_func)

def test_leakage_rolling_center():
    def bad_func(df):
        return df.rolling(20, center=True).mean()
    with pytest.raises(StaticLeakageError, match="center=True"):
        AlphaValidator.validate_leakage(bad_func)

def test_leakage_bfill():
    def bad_func(df):
        return df.bfill()
    with pytest.raises(StaticLeakageError, match="bfill()"):
        AlphaValidator.validate_leakage(bad_func)

def test_leakage_fillna_bfill():
    def bad_func(df):
        return df.fillna(method='bfill')
    with pytest.raises(StaticLeakageError, match="method='bfill'"):
        AlphaValidator.validate_leakage(bad_func)

def test_leakage_valid():
    def good_func(df):
        return df.shift(1).fillna(method='ffill')
    # Should not raise
    AlphaValidator.validate_leakage(good_func)
