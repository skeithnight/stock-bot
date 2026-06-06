# Batch 3 Implementation Plan

**Role**: Principal Data Engineer
**Objective**: Break down the implementation of Batch 3 (Data Validation Architecture) into atomic, strictly ordered sub-batches for source code generation.

---

## 1. Dependency Graph

The generation order is dictated by a strict Directed Acyclic Graph (DAG) to prevent `ImportError` exceptions during execution.

```mermaid
graph TD
    A[exceptions.py] --> C[validators.py]
    B[warnings.py] --> C[validators.py]
    
    A --> D[validation_engine.py]
    B --> D[validation_engine.py]
    
    E[validation_result.py] --> D[validation_engine.py]
    
    F[schemas.py] --> D[validation_engine.py]
    C --> D[validation_engine.py]
```
**Explanation**:
- `exceptions.py` and `warnings.py` are absolute leaf nodes. They depend on nothing and are required by almost everything.
- `validation_result.py` is a simple data class with no external dependencies.
- `schemas.py` only depends on `pandera`.
- `validators.py` depends on the exceptions and warnings it raises/emits.
- `validation_engine.py` is the apex orchestrator and depends on *everything* below it.

---

## 2. Implementation Batches

### Batch 3.1: Error Boundaries
- **Files**: `idx_alpha/data/exceptions.py`, `idx_alpha/data/warnings.py`
- **Classes**: `DataValidationError`, `MissingColumnError`, `DataTypeMismatchError`, `DuplicateIndexError`, `DateOrderingError`, `ForwardFillViolationError`, `VolumeConsistencyError`, `StalenessLimitExceededError`, `ValidationWarning`, `FlatPriceWarning`, `StaleDataWarning`.
- **Methods**: `__init__` overriding to accept standardized dictionary payloads.
- **Dependencies**: None.
- **Validation Steps**: Open python shell, instantiate `ForwardFillViolationError(affected_symbols=["BBCA"])`.
- **Definition of Done**: Files exist, `flake8` passes.
- **Acceptance Criteria**: Exception strings print correctly formatted messages.
- **Review Artifacts Required**: None.

### Batch 3.2: Output Contracts
- **Files**: `idx_alpha/data/validation_result.py`
- **Classes**: `ValidationResult`
- **Methods**: `__init__`, `to_dict()`, `to_json()`, `has_errors()`
- **Dependencies**: Python `json`, `dataclasses`.
- **Validation Steps**: Instantiate the class with dummy errors and call `to_json()`.
- **Definition of Done**: Class cleanly serializes complex nested error dicts to JSON.
- **Acceptance Criteria**: Type hinting is 100% complete and compliant with standard `dict/list` payloads.
- **Review Artifacts Required**: None.

### Batch 3.3: Static Schemas
- **Files**: `idx_alpha/data/schemas.py`
- **Classes**: `OHLCVSchema`, `FundamentalSchema`, `MacroSchema`
- **Methods**: Pandera declarative models (no explicit functions required).
- **Dependencies**: `pandera`, `pandas`.
- **Validation Steps**: Run `test_schema_missing_column`.
- **Definition of Done**: Pandera schema accurately rejects DataFrames missing required columns.
- **Acceptance Criteria**: Strict index enforcement `(symbol, date)`.
- **Review Artifacts Required**: Pandera syntax review.

### Batch 3.4: Dynamic Validators
- **Files**: `idx_alpha/data/validators.py`
- **Classes**: `OHLCVValidator`, `FundamentalValidator`, `MacroValidator`
- **Methods**: `validate()`, `_detect_forward_fills()`, `_detect_flat_prices()`
- **Dependencies**: Batches 3.1, `pandas`.
- **Validation Steps**: Run `test_forward_fill_violation` and `test_penny_stock_flat_price`.
- **Definition of Done**: Vectorized algorithms correctly parse a dummy dataframe without crashing.
- **Acceptance Criteria**: No `DataFrame.apply()` loops used. All operations are strictly vectorized.
- **Review Artifacts Required**: Pandas algorithm performance review.

### Batch 3.5: The Orchestrator
- **Files**: `idx_alpha/data/validation_engine.py`
- **Classes**: `ValidationEngine`
- **Methods**: `run()`, `_check_ordering()`, `_check_duplicates()`
- **Dependencies**: Batches 3.1, 3.2, 3.3, 3.4, `yaml`.
- **Validation Steps**: Run `test_fail_fast_true` and `test_fail_fast_false`.
- **Definition of Done**: Engine successfully orchestrates the entire flow from config load to `ValidationResult` return.
- **Acceptance Criteria**: Duplicate/Ordering checks happen *before* schema validation.
- **Review Artifacts Required**: Final Integration Review.

---

## 4. Testing Strategy Mapping

| Test Case | Required By Batch | Purpose |
|-----------|-------------------|---------|
| `test_schema_missing_column` | **Batch 3.3** | Proves Pandera setup is correct. |
| `test_forward_fill_violation` | **Batch 3.4** | Proves the `.diff()==0 & vol==0` algorithm works. |
| `test_penny_stock_flat_price` | **Batch 3.4** | Proves the algorithm only warns, doesn't crash on penny stocks. |
| `test_staleness_limits` | **Batch 3.4** | Proves Fundamental/Macro validators trigger correctly. |
| `test_unsorted_dataframe` | **Batch 3.5** | Proves pre-schema checks work in the Engine. |
| `test_duplicate_index` | **Batch 3.5** | Proves pre-schema checks work in the Engine. |
| `test_fail_fast_true` | **Batch 3.5** | Proves execution halts on first error. |
| `test_fail_fast_false` | **Batch 3.5** | Proves `ValidationResult` aggregates all errors. |

---

## 5. Risk Analysis

- **Circular Imports**: 
  - *Risk*: `validation_engine.py` imports `validators.py`, which might try to import `validation_result.py` back. 
  - *Mitigation*: Ensure `validators.py` only returns Raw tuples/dicts. `ValidationEngine` alone is responsible for assembling the `ValidationResult`.
- **Pandera Risks**: 
  - *Risk*: Pandera multi-index validation syntax is notoriously finicky across pandas versions.
  - *Mitigation*: Keep schemas as simple flat models first if multi-index syntax causes crashes during Batch 3.3.
- **Performance Risks**: 
  - *Risk*: `validators.py` consuming massive memory on `.diff()`.
  - *Mitigation*: Ensure `groupby(level='symbol')` is used efficiently without resetting the index.
- **Config Loading Risks**: 
  - *Risk*: `yaml.safe_load` failing if the path is relative and the execution directory changes.
  - *Mitigation*: Use `pathlib` to resolve absolute paths relative to `__file__`.

---

## 6. Recommended Generation Order

1. Batch 3.1 (`exceptions.py`, `warnings.py`)
2. Batch 3.2 (`validation_result.py`)
3. Batch 3.3 (`schemas.py`)
4. Batch 3.4 (`validators.py`)
5. Batch 3.5 (`validation_engine.py`)
6. Finally, execute the `pytest` suite for the above logic.

---

## 7. Code Review Checkpoints

Architecture review should occur at two explicit checkpoints:
- **Checkpoint 1 (After Batch 3.4)**: To manually verify that the Pandas vectorized algorithms in `validators.py` are highly performant and avoid any unapproved `apply` loops.
- **Checkpoint 2 (After Batch 3.5)**: To verify the `fail_fast` branching logic in `validation_engine.py` matches the exact specifications.

---

## 8. Final Recommendation

**Recommendation**: Proceed **Batch-by-Batch**.

**Justification**: 
The validation pipeline is highly interdependent. If we generate all files at once and a single Pandera syntax error occurs in `schemas.py`, the `ValidationEngine` tests will catastrophically fail, making it incredibly difficult to isolate the bug (was it a schema issue, an engine issue, or a config parsing issue?).

By generating batch-by-batch:
1. We can assert the schemas compile independently.
2. We can assert the validators run mathematical functions perfectly without worrying about config parsing.
3. We finally wrap them in the engine, knowing the underlying components are 100% bug-free. 

This approach minimizes LLM context-window confusion and guarantees a pristine final codebase.
