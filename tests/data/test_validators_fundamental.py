import pytest
import pandas as pd
import numpy as np
from idx_alpha.data.validators import FundamentalValidator
from tests.data.conftest import inject_staleness

@pytest.fixture
def fundamental_validator(valid_config):
    return FundamentalValidator(valid_config)

def test_fundamental_never_observed(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    df["pbv"] = np.nan
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 0

def test_fundamental_fresh_state(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 10) # Fresh
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 0

def test_fundamental_warning_boundary(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 72)
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 1
    assert "pbv" in warnings[0].payload["feature_violations"]

def test_fundamental_warning_upper_boundary(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 90)
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 1

def test_fundamental_error_boundary(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 91)
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 1
    # Verify error suppresses warning internally native to implementation logic:
    assert len(warnings) == 0 

def test_fundamental_error_suppresses_warning(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 91)
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 1
    assert len(warnings) == 0

def test_fundamental_multiple_stale_symbols(fundamental_validator, valid_fundamental_df):
    df = valid_fundamental_df.copy()
    inject_staleness(df, "pbv", 95) # Affects both BBCA and GOTO in our helper
    exceptions, warnings = fundamental_validator.validate(df)
    assert len(exceptions) == 1
    payload = exceptions[0].payload["feature_violations"]["pbv"]
    assert "BBCA" in payload["affected_symbols"]
    assert "GOTO" in payload["affected_symbols"]
