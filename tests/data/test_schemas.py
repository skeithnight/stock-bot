import pytest
import pandas as pd
from idx_alpha.data.schemas import OHLCVSchema, FundamentalSchema, MacroSchema
import pandera as pa
from tests.data.conftest import inject_schema_type_violation

def test_ohlcv_schema_validation(valid_ohlcv_df):
    validated = OHLCVSchema.validate(valid_ohlcv_df)
    assert isinstance(validated, pd.DataFrame)
    assert not validated.empty

def test_ohlcv_schema_type_violation(valid_ohlcv_df):
    inject_schema_type_violation(valid_ohlcv_df, "open")
    with pytest.raises(pa.errors.SchemaError):
        OHLCVSchema.validate(valid_ohlcv_df)

def test_fundamental_schema_validation(valid_fundamental_df):
    validated = FundamentalSchema.validate(valid_fundamental_df)
    assert isinstance(validated, pd.DataFrame)
    assert not validated.empty

def test_macro_schema_validation(valid_macro_df):
    validated = MacroSchema.validate(valid_macro_df)
    assert isinstance(validated, pd.DataFrame)
    assert not validated.empty

def test_schema_coerce_false_contract(valid_ohlcv_df):
    # If coerce=False, providing incorrect int data where float is expected should fail
    # or pass depending on pandera exact loose type rules, but we test string injection to be sure
    valid_ohlcv_df["open"] = valid_ohlcv_df["open"].astype(str)
    with pytest.raises(pa.errors.SchemaError):
        OHLCVSchema.validate(valid_ohlcv_df)
