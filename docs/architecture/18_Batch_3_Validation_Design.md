# Batch 3: Data Validation Architecture Design (Revised)

**Role**: Principal Data Engineer
**Status**: Design Review Mode

---

## 1. Updated Architecture Diagram
The architecture distinctly separates static definitions, dynamic business rules, strict exceptions, and non-fatal warnings, all driven by a centralized configuration.

```mermaid
graph TD
    A[Raw Parquet Loader] --> B[ValidationEngine]
    Z[configs/base.yaml] --> B
    
    subgraph "idx_alpha.data"
        B --> C{schemas.py}
        B --> D{validators.py}
        
        C --> E[OHLCVSchema]
        C --> F[FundamentalSchema]
        C --> F2[MacroSchema]
        
        D --> G[OHLCVValidator]
        D --> H[FundamentalValidator]
        D --> H2[MacroValidator]
    end
    
    subgraph "Error Handling"
        C -- "Pandera Type Checks" --> I[exceptions.py]
        D -- "Violations" --> I
        D -- "Suspicious Data" --> W[warnings.py]
    end
    
    B --> K[validation_result.py]
```

---

## 2. Updated Class Design

### A. Schemas (`schemas.py`)
**`OHLCVSchema`**
- **Purpose**: Enforce types and structural presence for OHLCV data.
- **Responsibilities**: Static validation of columns and indexes.
- **Public Methods**: `validate(df: DataFrame)`
- **Inputs**: Raw pandas DataFrame.
- **Outputs**: Validated DataFrame.
- **Dependencies**: `pandera`, `pandas`.

**`FundamentalSchema`**
- **Purpose**: Enforce types and structural presence for fundamental reports.
- **Responsibilities**: Static validation of fundamental ratios (pbv, roe, eps).
- **Public Methods**: `validate(df: DataFrame)`
- **Inputs**: Raw pandas DataFrame.
- **Outputs**: Validated DataFrame.
- **Dependencies**: `pandera`.

**`MacroSchema`**
- **Purpose**: Enforce types and structural presence for macro indicators.
- **Responsibilities**: Static validation of external macro series.
- **Public Methods**: `validate(df: DataFrame)`
- **Inputs**: Raw pandas DataFrame.
- **Outputs**: Validated DataFrame.
- **Dependencies**: `pandera`.

### B. Validators (`validators.py`)
**`OHLCVValidator`**
- **Purpose**: Execute complex, temporal business logic specific to OHLCV.
- **Responsibilities**: Detect forward-filled streaks and flat OHLC anomalies.
- **Public Methods**: `validate(df: DataFrame, config: dict) -> Tuple[list, list]`
- **Inputs**: DataFrame, configuration dictionary.
- **Outputs**: Tuple containing lists of Exception objects and Warning objects.
- **Dependencies**: `pandas`, `exceptions.py`, `warnings.py`.

**`FundamentalValidator`**
- **Purpose**: Execute business rules for fundamentals.
- **Responsibilities**: Enforce configurable staleness limits.
- **Public Methods**: `validate(df: DataFrame, config: dict) -> Tuple[list, list]`
- **Inputs**: DataFrame, configuration dictionary.
- **Outputs**: Tuple of Exception and Warning lists.
- **Dependencies**: `pandas`, `exceptions.py`, `warnings.py`.

**`MacroValidator`**
- **Purpose**: Execute business rules for macro data.
- **Responsibilities**: Enforce configurable macro staleness limits.
- **Public Methods**: `validate(df: DataFrame, config: dict) -> Tuple[list, list]`
- **Inputs**: DataFrame, configuration dictionary.
- **Outputs**: Tuple of Exception and Warning lists.
- **Dependencies**: `pandas`, `exceptions.py`, `warnings.py`.

### C. Engine (`validation_engine.py`)
**`ValidationEngine`**
- **Purpose**: Orchestrate the validation pipeline.
- **Responsibilities**: Load configs, route DataFrames to appropriate schemas and validators, manage `fail_fast` behavior, and assemble the final `ValidationResult`.
- **Public Methods**: `run(df: DataFrame, dataset_type: str, fail_fast: bool) -> ValidationResult`
- **Inputs**: DataFrame, dataset identifier (e.g., 'ohlcv'), boolean `fail_fast` flag.
- **Outputs**: `ValidationResult` object.
- **Dependencies**: `configs/base.yaml`, `schemas.py`, `validators.py`, `validation_result.py`.

### D. Result (`validation_result.py`)
**`ValidationResult`**
- **Purpose**: Standardize the output of all validation runs.
- **Responsibilities**: Store execution metrics, errors, and warnings in an immutable, serializable format.
- **Public Methods**: `to_dict()`, `to_json()`, `has_errors()`
- **Inputs**: Status string, error list, warning list, stats dict, metadata.
- **Outputs**: JSON/Dict representations.
- **Dependencies**: None.

---

## 3. Updated Validation Pipeline

**Execution Flow (`ValidationEngine.run`)**:
1. **Load Configuration**: Read `configs/base.yaml` for dynamic thresholds.
2. **Step 1: Schema Validation**: Uses Pandera to verify columns, dtypes, and non-null constraints.
   - *If `fail_fast=True` and this fails, immediately raise Exception and halt.*
   - *If `fail_fast=False`, log the error and continue.*
3. **Step 2: Business Rules Execution**: 
   - Routes to the appropriate Validator based on `dataset_type`.
   - Executes algorithmic checks (e.g., Flat OHLC Streak Detection, Forward Fill Limits).
   - Appends any generated Exceptions to `errors` and Warnings to `warnings`.
4. **Step 3: Result Assembly**: 
   - Construct and return the `ValidationResult`. If `fail_fast=False` and errors exist, the engine returns the result object with `status = "FAILED"`, allowing the caller to decide how to handle the batch.
   - *Note: Survivorship Bias checks have been completely removed from this pipeline and relegated to `01_data_quality.ipynb`.*

**`fail_fast` Behavior**:
- `fail_fast=True`: Best for CI pipelines or strict nightly cron jobs. The moment the first validation error is encountered, an Exception is raised and the process dies.
- `fail_fast=False`: Best for exploratory research in Jupyter. The engine processes the entire dataset, collects all hundreds of potential errors across thousands of tickers, and returns them in a single `ValidationResult` for the researcher to inspect.

---

## 4. Updated Exception Design (`exceptions.py`)

Exceptions represent fatal violations of data contracts.

```text
Exception
└── DataValidationError
    ├── SchemaValidationError
    │   ├── MissingColumnError
    │   └── DataTypeMismatchError
    ├── BusinessRuleValidationError
    │   ├── ForwardFillViolationError  (diff == 0 AND volume == 0 over threshold)
    │   ├── VolumeConsistencyError
    │   └── StalenessLimitExceededError (fundamental/macro staleness exceeded)
    └── DataQualityError
        └── DuplicateIndexError
```

---

## 5. Updated Warning Design (`warnings.py`)

Warnings represent suspicious data anomalies that are statistically improbable but not technically fatal. They do not halt execution.

```text
Warning
└── ValidationWarning
    ├── FlatPriceWarning (open == high == low == close over threshold)
    ├── StaleDataWarning (approaching staleness limits)
    └── SurvivorshipBiasWarning (Used strictly in notebook 01, not in Engine)
```
- **Usage Rules**: Emitted by Validators and appended to the `ValidationResult.warnings` array.
- **Reporting Behavior**: Python's native `warnings.warn()` is NOT used. Instead, warnings are strictly encapsulated as objects within the `ValidationResult` to allow programmatic parsing by MLflow or notebooks.

---

## 6. Updated ValidationResult Design

Full class design for the standardized output:

```python
class ValidationResult:
    status: str                 # "SUCCESS" or "FAILED"
    errors: list[dict]          # Detailed list of Exception representations
    warnings: list[dict]        # Detailed list of Warning representations
    statistics: dict            # e.g., {"total_rows": 100000, "error_count": 5}
    validation_time_ms: float   # Execution time of the validation pipeline
    dataset_type: str           # e.g., "ohlcv", "fundamental"
    validation_version: str     # Version of idx_alpha package (e.g., "0.1.0")
    validation_timestamp: str   # ISO-8601 timestamp of execution
```

---

## 7. Updated Config Design (`configs/base.yaml`)

Dynamic parameters controlling the validation engine.

```yaml
validation:
  ohlcv:
    max_zero_volume_days_error: 3      # Raises ForwardFillViolationError
    max_flat_price_days_warning: 5     # Emits FlatPriceWarning (open=high=low=close)
  fundamental:
    fundamental_max_staleness_days: 120 # Raises StalenessLimitExceededError
  macro:
    macro_max_staleness_days: 5         # Raises StalenessLimitExceededError
```

---

## 8. Updated Algorithms

### OHLCV Suspicious Fill Detection
The validator runs two distinct algorithms.

**Algorithm A (Fatal): Pure Forward Fill**
- **Logic**: `close.diff() == 0` AND `volume == 0`.
- **Threshold**: `max_zero_volume_days_error` (e.g., 3 days).
- **Result**: Raises `ForwardFillViolationError`.
- **Edge Cases**: Stock suspensions by IDX.

**Algorithm B (Warning): Flat OHLC Streak Detection**
- **Logic**: `open == high` AND `high == low` AND `low == close`.
- **Threshold**: `max_flat_price_days_warning` (e.g., 5 days).
- **Result**: Emits `FlatPriceWarning`.
- **False Positive Prevention**: Does not require volume to be 0. Accounts for penny stocks (Rp 50) that might trade massive volume but never move a single tick.
- **Computational Complexity**: O(N) where N is number of rows. Utilizes vectorized `(open == high) & (high == low) & (low == close)` combined with `groupby().rolling().sum()` to count consecutive True values efficiently.

### Fundamental Staleness Policy
- **Logic**: For a given `(symbol, date)`, calculate the days since the last reported fundamental metric.
- **Threshold**: Loaded from `configs/base.yaml` -> `fundamental_max_staleness_days`.
- **Fallback Behavior**: If the limit is exceeded, the system raises `StalenessLimitExceededError` (if `fail_fast=True`). If `fail_fast=False`, the error is logged and the downstream dataloader is expected to map the stale values to `NaN`.

### Macro Staleness Policy
- **Logic**: Same as fundamental, but applied to macro indices.
- **Threshold**: `macro_max_staleness_days`.
- **Holiday Handling**: If a macro index (e.g., US Coal Futures) hasn't updated in 4 days due to a long US Thanksgiving weekend, it is valid. If it exceeds 5 days, it implies a broken data feed.
- **Stale Feed Detection**: If `StalenessLimitExceededError` triggers for macro data, it implies a total pipeline failure rather than a single stock issue.

---

## 9. Updated Risk Analysis

- **Performance Risks**: Heavy `groupby` and rolling window aggregations across millions of rows can cause memory bottlenecks. *Mitigation: Use `pyarrow` engine in pandas and ensure validation is executed per-parquet partition rather than loading the entire historical database into RAM.*
- **False Positives**: Heavily-traded penny stocks trapped at the IDX lower limit (ARB) might trigger `FlatPriceWarning` frequently. *Mitigation: Researchers must actively filter or ignore `FlatPriceWarning` for stocks priced near Rp 50 during analysis.*
- **Survivorship Bias Risks**: Removed from the Engine to prevent false negatives. Mitigation shifted to explicit visual checks in `01_data_quality.ipynb`.
- **Schema Evolution Risks**: Easily managed as all definitions are centralized in `schemas.py` using Pandera.

---

## 10. Final Review Checklist

To determine if Code Generation for Batch 3 can begin, the following must be verified:

- `[ ]` Does `ValidationEngine` explicitly support `fail_fast` behavior?
- `[ ]` Are Survivorship Bias checks completely removed from `validators.py`?
- `[ ]` Are `FlatPriceWarning` (Warning) and `ForwardFillViolationError` (Exception) strictly separated in logic?
- `[ ]` Is the Flat OHLC detection algorithm fully vectorized with O(N) complexity?
- `[ ]` Does `ValidationResult` contain all required metadata (time, version, stats, warnings)?
- `[ ]` Are fundamental and macro staleness limits entirely configuration-driven via `configs/base.yaml`?
- `[ ]` Are all class inputs, outputs, and responsibilities explicitly understood?
