import pytest
import yaml
import pandas as pd
from idx_alpha.data.validation_engine import ValidationEngine
from idx_alpha.data.exceptions import DataQualityError, DuplicateIndexError, DateOrderingError, SchemaValidationError, VolumeConsistencyError
from tests.data.conftest import inject_schema_type_violation

# --- Config Tests ---

def test_engine_valid_config(valid_config, tmp_path):
    config_path = tmp_path / "base.yaml"
    with open(config_path, "w") as f:
        yaml.dump(valid_config, f)
    engine = ValidationEngine(str(config_path))
    assert engine.config is not None

def test_engine_missing_config_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        ValidationEngine(str(tmp_path / "non_existent.yaml"))

def test_engine_invalid_config_ranges(invalid_config, tmp_path):
    config_path = tmp_path / "base.yaml"
    with open(config_path, "w") as f:
        yaml.dump(invalid_config, f)
    with pytest.raises(ValueError):
        ValidationEngine(str(config_path))

def test_engine_missing_config_keys(missing_key_config, tmp_path):
    config_path = tmp_path / "base.yaml"
    with open(config_path, "w") as f:
        yaml.dump(missing_key_config, f)
    with pytest.raises(ValueError):
        ValidationEngine(str(config_path))

def test_config_wrong_type(wrong_type_config, tmp_path):
    config_path = tmp_path / "base.yaml"
    with open(config_path, "w") as f:
        yaml.dump(wrong_type_config, f)
    with pytest.raises(ValueError):
        ValidationEngine(str(config_path))

# --- Routing Tests ---

@pytest.mark.parametrize("dataset_type", ["ohlcv", "fundamental", "macro"])
def test_engine_valid_dataset_routing(validation_engine, dataset_type, valid_ohlcv_df, valid_fundamental_df, valid_macro_df):
    # Mapping to correct df
    df_map = {"ohlcv": valid_ohlcv_df, "fundamental": valid_fundamental_df, "macro": valid_macro_df}
    df = df_map[dataset_type]
    
    result = validation_engine.run(df, dataset_type)
    assert result.status == "PASSED"

def test_engine_invalid_dataset_routing(validation_engine, valid_ohlcv_df):
    with pytest.raises(ValueError):
        validation_engine.run(valid_ohlcv_df, "invalid_type")

# --- Prechecks & Fail Fast ---

def test_duplicate_index_precheck(validation_engine, duplicate_index_ohlcv_df):
    # fail_fast=True -> Raises exception directly
    with pytest.raises(DuplicateIndexError):
        validation_engine.run(duplicate_index_ohlcv_df, "ohlcv", fail_fast=True)

def test_unsorted_index_precheck(validation_engine, unsorted_ohlcv_df):
    with pytest.raises(DateOrderingError):
        validation_engine.run(unsorted_ohlcv_df, "ohlcv", fail_fast=True)

def test_engine_fail_fast_true_propagates(validation_engine, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    # Inject business logic failure
    sym = 'BBCA'
    dt = df.index.get_level_values('date')[0]
    df.loc[(sym, dt), 'volume'] = -10.0
    
    with pytest.raises(VolumeConsistencyError):
        validation_engine.run(df, "ohlcv", fail_fast=True)

def test_engine_fail_fast_false_aggregates(validation_engine, valid_ohlcv_df):
    df = valid_ohlcv_df.copy()
    sym = 'BBCA'
    dt = df.index.get_level_values('date')[0]
    df.loc[(sym, dt), 'volume'] = -10.0
    
    result = validation_engine.run(df, "ohlcv", fail_fast=False)
    # Result object exists
    assert result is not None
    # Errors aggregated
    assert len(result.errors) == 1
    # Status derived
    assert result.status == "FAILED"
    # Statistics matches
    assert result.statistics["error_count"] == 1

# --- Runtime Proof ---

def test_empty_dataset_graceful_fail(validation_engine, empty_ohlcv_df):
    result = validation_engine.run(empty_ohlcv_df, "ohlcv", fail_fast=False)
    
    # 1. ValidationResult returned with FAILED status
    assert result.status == "FAILED"
    # 2. Contains exactly 1 error payload (DataQualityError)
    assert len(result.errors) == 1
    # 3. processed_symbols = 0
    assert result.statistics['processed_symbols'] == 0
    # 4. error_count = 1
    assert result.statistics['error_count'] == 1

def test_engine_statistics_and_status_derivation(validation_engine, valid_ohlcv_df):
    result = validation_engine.run(valid_ohlcv_df, "ohlcv")
    
    # Processed symbols should match
    assert result.statistics["processed_symbols"] == 2
    assert result.statistics["total_rows"] == 40
    assert result.statistics["error_count"] == 0
    assert result.statistics["warning_count"] == 0
    
    # Timestamps exist
    assert result.validation_timestamp is not None
    
    # Status purely observable from behavior
    assert result.status == "PASSED"
