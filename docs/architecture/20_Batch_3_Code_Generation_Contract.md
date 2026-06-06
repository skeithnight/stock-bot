# Batch 3 Code Generation Contract

**Role**: Principal Data Engineer
**Objective**: Freeze all implementation requirements, schemas, and interfaces before the final source code generation of Batch 3.

---

## 1. File Inventory

| Filename | Purpose | Dependencies |
|----------|---------|--------------|
| `schemas.py` | Contains Pandera DataFrameModels to enforce static column types and presence. | `pandera`, `pandas` |
| `validators.py` | Contains custom classes enforcing temporal business logic on DataFrames. | `pandas`, `exceptions.py`, `warnings.py` |
| `exceptions.py` | Defines the fatal `DataValidationError` hierarchy. | None |
| `warnings.py` | Defines the non-fatal `ValidationWarning` hierarchy. | None |
| `validation_engine.py` | Orchestrates the end-to-end execution flow. | `yaml`, `pandas`, `schemas.py`, `validators.py`, `validation_result.py` |
| `validation_result.py` | Defines the standard output schema payload for all validations. | None |

---

## 2. Class Inventory

| Class Name | File Location | Responsibility | Constructor Arguments | Public Methods | Return Types |
|------------|---------------|----------------|-----------------------|----------------|--------------|
| `OHLCVSchema` | `schemas.py` | Static OHLCV typing. | None | `validate(df: pd.DataFrame)` | `pd.DataFrame` |
| `FundamentalSchema` | `schemas.py` | Static Fundamental typing. | None | `validate(df: pd.DataFrame)` | `pd.DataFrame` |
| `MacroSchema` | `schemas.py` | Static Macro typing. | None | `validate(df: pd.DataFrame)` | `pd.DataFrame` |
| `OHLCVValidator` | `validators.py` | FFill/Flat streak logic. | `config: dict` | `validate(df: pd.DataFrame)` | `Tuple[list, list]` |
| `FundamentalValidator` | `validators.py` | Staleness checks. | `config: dict` | `validate(df: pd.DataFrame)` | `Tuple[list, list]` |
| `MacroValidator` | `validators.py` | Staleness checks. | `config: dict` | `validate(df: pd.DataFrame)` | `Tuple[list, list]` |
| `ValidationEngine` | `validation_engine.py` | Pipeline execution. | `config_path: str` | `run(df: pd.DataFrame, dataset_type: str, fail_fast: bool)` | `ValidationResult` |
| `ValidationResult` | `validation_result.py` | Output formatting. | *See Section 5* | `to_dict()`, `has_errors()` | `dict`, `bool` |

---

## 3. Exception Inventory

| Exception Class | Trigger Condition | Error Payload | Example Message |
|-----------------|-------------------|---------------|-----------------|
| `MissingColumnError` | Pandera validation fails due to missing field. | `missing_columns: list` | "Missing required columns: ['volume']" |
| `DataTypeMismatchError` | Pandera validation fails on type. | `invalid_columns: dict` | "Column 'close' expected float64, got object" |
| `DuplicateIndexError` | `index.duplicated().any()` is True. | `duplicate_rows: list` | "Found 3 duplicate entries for symbol BBCA" |
| `DateOrderingError` | `index.is_monotonic_increasing` is False. | `symbol: str` | "Data for BBCA is not sorted chronologically" |
| `ForwardFillViolationError` | `diff==0` & `vol==0` streak > `max_zero_volume_days_error`. | `affected_symbols: list` | "Forward-fill violation detected on BMRI (14 days)" |
| `VolumeConsistencyError` | `high < low` or `high < close`. | `invalid_rows: list` | "High price cannot be lower than Low price" |
| `StalenessLimitExceededError`| Last fundamental/macro report exceeds configured limit. | `stale_symbols: list` | "PBV data for ASII is 125 days old (limit: 120)" |

---

## 4. Warning Inventory

| Warning Class | Trigger Condition | Warning Payload | Example Message |
|---------------|-------------------|-----------------|-----------------|
| `FlatPriceWarning` | `open==high==low==close` streak > `max_flat_price_days_warning`. | `affected_symbols: list` | "Suspicious flat price streak on penny stock GOTO (6 days)" |
| `StaleDataWarning` | Staleness exceeds 80% of configured max limit. | `stale_symbols: list` | "Macro indicator Coal is approaching staleness limit (4 days old)" |

---

## 5. ValidationResult Contract

| Field Name | Type | Required | Description |
|------------|------|----------|-------------|
| `status` | `str` | Yes | Enum: "SUCCESS" or "FAILED". |
| `errors` | `list[dict]` | Yes | Serialized JSON payloads of caught Exceptions. |
| `warnings` | `list[dict]` | Yes | Serialized JSON payloads of generated Warnings. |
| `statistics` | `dict` | Yes | Metrics: `total_rows`, `processed_symbols`, `error_count`. |
| `validation_time_ms`| `float` | Yes | Time taken to execute `ValidationEngine.run()`. |
| `dataset_type` | `str` | Yes | The target schema run against (e.g., "ohlcv"). |
| `validation_version`| `str` | Yes | The version string extracted from `configs/base.yaml`. |
| `validation_timestamp`| `str` | Yes | ISO-8601 UTC string. |

---

## 6. ValidationEngine Contract

- **Execution Sequence**:
  1. Load YAML Config.
  2. Validate Date Ordering (`is_monotonic_increasing`).
  3. Validate Duplicates (`duplicated()`).
  4. Run `schemas.py` Pandera validation.
  5. Route to `validators.py` and run specific logic.
  6. Return `ValidationResult`.
- **Input Contract**: `df` MUST be a multi-indexed `(symbol, date)` pandas DataFrame. `dataset_type` MUST be one of: `"ohlcv"`, `"fundamental"`, `"macro"`.
- **Output Contract**: Returns a strongly typed `ValidationResult` object.
- **Fail-Fast Behavior**:
  - `fail_fast=True`: The engine immediately raises the underlying python `Exception` the moment any step fails.
  - `fail_fast=False`: The engine intercepts the `Exception`, serializes it, appends it to `ValidationResult.errors`, sets `status="FAILED"`, and returns the object gracefully.

---

## 7. Config Contract (`configs/base.yaml`)

```yaml
validation:
  version: "1.0"
  ohlcv:
    max_zero_volume_days_error: 3
    max_flat_price_days_warning: 5
  fundamental:
    fundamental_max_staleness_days: 120
  macro:
    macro_max_staleness_days: 5
```
**Validation Rules**: Config parser must assert that all `max_*` variables are integers > 0.

---

## 8. Acceptance Criteria

- **Per File**: Every file must pass `flake8` without warnings and format correctly with `black`.
- **Per Class**: Every class must have Google-style docstrings specifying Arguments and Returns.
- **Per Validator**: Vectorized pandas operations MUST be used instead of `df.apply()` for all time-series logic.

---

## 9. Testing Requirements

Batch 3 implementation must be accompanied by these explicit tests:
1. `test_schema_missing_column`: Asserts Pandera rejects OHLCV missing `volume`.
2. `test_unsorted_dataframe`: Asserts `DateOrderingError` is raised before schema validation.
3. `test_duplicate_index`: Asserts `DuplicateIndexError` is raised before schema validation.
4. `test_fail_fast_true`: Asserts process crashes on first error.
5. `test_fail_fast_false`: Asserts all errors are collected in `ValidationResult`.
6. `test_forward_fill_violation`: Asserts algorithm triggers on 4 days of 0-volume flat prices.
7. `test_penny_stock_flat_price`: Asserts algorithm correctly triggers `FlatPriceWarning` (not Error) if a stock trades massive volume but doesn't move a tick.
8. `test_staleness_limits`: Asserts fundamental validator correctly flags 121-day old data based on config parsing.

---

## 10. Batch 3 Code Generation Readiness

- **Status**: ALL IMPLEMENTATION REQUIREMENTS ARE FROZEN.
- **Approval Recommendation**: **APPROVED**. The contracts are incredibly tight, the vectorized algorithmic requirements are explicitly set, and the test definitions cover all edge cases. The developer can safely begin writing Python files matching these exact contracts.
