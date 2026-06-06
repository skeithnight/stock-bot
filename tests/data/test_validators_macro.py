import pytest
import pandas as pd
import numpy as np
from idx_alpha.data.validators import MacroValidator
from tests.data.conftest import inject_staleness

@pytest.fixture
def macro_validator(valid_config):
    return MacroValidator(valid_config)

def test_macro_never_observed(macro_validator, valid_macro_df):
    df = valid_macro_df.copy()
    df["coal_price"] = np.nan
    exceptions, warnings = macro_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 0

def test_macro_warning_boundary(macro_validator, valid_macro_df):
    df = valid_macro_df.copy()
    inject_staleness(df, "coal_price", 4)
    exceptions, warnings = macro_validator.validate(df)
    assert len(exceptions) == 0
    assert len(warnings) == 1
    assert "coal_price" in warnings[0].payload["feed_violations"]

def test_macro_error_boundary(macro_validator, valid_macro_df):
    df = valid_macro_df.copy()
    inject_staleness(df, "coal_price", 6)
    exceptions, warnings = macro_validator.validate(df)
    assert len(exceptions) == 1
    assert len(warnings) == 0

def test_macro_error_suppresses_warning(macro_validator, valid_macro_df):
    df = valid_macro_df.copy()
    inject_staleness(df, "coal_price", 6)
    exceptions, warnings = macro_validator.validate(df)
    assert len(exceptions) == 1
    assert len(warnings) == 0

def test_macro_feed_aggregation(macro_validator, valid_macro_df):
    df = valid_macro_df.copy()
    inject_staleness(df, "coal_price", 6)
    inject_staleness(df, "nickel_price", 7)
    exceptions, warnings = macro_validator.validate(df)
    
    assert len(exceptions) == 1
    violations = exceptions[0].payload["feed_violations"]
    assert "coal_price" in violations
    assert "nickel_price" in violations
    assert violations["coal_price"]["current_age"] == 6
    assert violations["nickel_price"]["current_age"] == 7
