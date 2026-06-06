# 1. Updated Validation Pipeline

**Execution Flow (`ValidationEngine.run`)**:

1. **Step 1: Configuration Loading**
   - The engine reads `configs/base.yaml` to dynamically load all validation parameters, staleness limits, and the `validation_version`.
2. **Step 2: Pre-Schema Sorting & Duplication Check**
   - The engine asserts the DataFrame is strictly sorted by `(symbol, date)`. Raises `DateOrderingError` if out of order.
   - The engine checks the index for duplicated `(symbol, date)` pairs. Raises `DuplicateIndexError` if found.
3. **Step 3: Schema Validation**
   - Uses Pandera to verify columns, dtypes, and non-null constraints (e.g., OHLCV numeric checks).
   - *If `fail_fast=True` and this fails, immediately raise Exception and halt.*
   - *If `fail_fast=False`, log the error and continue.*
4. **Step 4: Business Rules Execution**
   - Routes to the appropriate Validator based on `dataset_type` (OHLCV, Fundamental, Macro).
   - Executes temporal/algorithmic checks (e.g., Flat OHLC Streak Detection, Forward Fill Limits).
   - Appends any generated Exceptions to `errors` and Warnings to `warnings`.
5. **Step 5: Result Assembly**
   - Construct and return the `ValidationResult`. If `fail_fast=False` and errors exist, the engine returns the result object with `status = "FAILED"`, allowing the caller to decide how to handle the batch.

---

# 2. Updated Architecture Diagram

```mermaid
graph TD
    A[Raw Parquet Loader] --> B[ValidationEngine]
    Z[configs/base.yaml] --> B
    
    subgraph "idx_alpha.data"
        B --> Pre[Pre-Schema Checks]
        Pre -- "Duplicates/Sorting" --> I[exceptions.py]
        
        Pre --> C{schemas.py}
        C --> D{validators.py}
        
        C --> E[OHLCVSchema]
        C --> F[FundamentalSchema]
        C --> F2[MacroSchema]
        
        D --> G[OHLCVValidator]
        D --> H[FundamentalValidator]
        D --> H2[MacroValidator]
    end
    
    subgraph "Error Handling"
        C -- "Pandera Type Checks" --> I
        D -- "Violations" --> I
        D -- "Suspicious Data" --> W[warnings.py]
    end
    
    B --> K[validation_result.py]
```

---

# 3. Updated ValidationResult Design

Full class design for the standardized output:

```python
class ValidationResult:
    status: str                 
    # Source: Engine evaluation ("SUCCESS" if errors is empty, else "FAILED")
    
    errors: list[dict]          
    # Source: Caught Exceptions from schemas.py and validators.py
    
    warnings: list[dict]        
    # Source: Generated Warnings from validators.py
    
    statistics: dict            
    # Source: ValidationEngine (e.g., {"total_rows": 100000, "error_count": 5})
    
    validation_time_ms: float   
    # Source: ValidationEngine (Time delta of execution)
    
    dataset_type: str           
    # Source: Passed as argument to ValidationEngine.run() (e.g., "ohlcv")
    
    validation_version: str     
    # Source: Extracted directly from configs/base.yaml -> validation.version
    
    validation_timestamp: str   
    # Source: ValidationEngine (ISO-8601 timestamp at execution start)
```

---

# 4. Updated Config Design

The complete `validation` section of `configs/base.yaml`:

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

---

# 5. Impact Analysis

- **What Changed**: 
  - Duplicate detection and Date Ordering constraints were elevated to a distinct pre-schema validation step (Step 2).
  - The `ValidationResult.validation_version` attribute was decoupled from the Python package version and strictly mapped to `configs/base.yaml`.
- **Why It Changed**: 
  - Applying complex Pandera schemas or vectorized `.diff()` operations on unsorted or duplicated data produces catastrophic, silent mathematical errors (e.g., computing momentum across shuffled dates).
  - Moving `validation_version` to config allows researchers to track schema evolution independently of the core Python package releases.
- **Which Classes Are Affected**: 
  - `ValidationEngine` now has explicit pre-processing responsibilities.
  - `ValidationResult` initialization is modified to accept the config-driven version string.
- **Which Future Code Files Are Affected**: 
  - `validation_engine.py` will require a new explicit code block for `DataFrame.is_monotonic_increasing` and `DataFrame.index.duplicated()`.
  - `configs/base.yaml` requires the new `version` string payload.

---

# 6. Final Batch 3 Approval Checklist

- `[ ]` Does `ValidationEngine` execute Duplicate Index checks BEFORE Pandera schema validation?
- `[ ]` Does `ValidationEngine` assert the DataFrame is sorted chronologically BEFORE applying `.diff()` logic?
- `[ ]` Is `validation_version` completely decoupled from `setup.py` and strictly sourced from `configs/base.yaml`?
- `[ ]` Does `ValidationEngine` explicitly support `fail_fast` branching logic?
- `[ ]` Are all Survivorship Bias checks removed from the static pipeline?
- `[ ]` Are `FlatPriceWarning` (Warning) and `ForwardFillViolationError` (Exception) strictly separated in execution logic?
- `[ ]` Does `ValidationResult` contain all required metadata fields (`status`, `errors`, `warnings`, `statistics`, `validation_time_ms`, `dataset_type`, `validation_version`, `validation_timestamp`)?

---

# 7. Code Generation Readiness Assessment

- **Remaining Design Gaps**: None. All edge cases (penny stock flat prices, holiday macro staleness, unsorted data crashes) have been rigorously mapped to specific execution steps.
- **Risks**: Pandera might struggle with memory limits on extremely large, unpartitioned Parquet reads if `fail_fast=False` forces it to evaluate millions of rows for error collection.
- **Approval Recommendation**: **APPROVED**. The design is comprehensive, modular, and failure-tolerant. Code generation for Batch 3 should commence immediately upon final sign-off.
