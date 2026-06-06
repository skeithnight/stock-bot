# Batch 3.3: Schemas Design Artifact (Final Revision)

**Role**: Principal Data Engineer
**Target File**: `idx_alpha/data/schemas.py`

---

## 1. Change Summary

This design artifact details the static schema definitions for Batch 3.3. It strictly limits the scope of Pandera schemas to the absolute minimum structural contract (required columns and static types) while completely disabling automated type coercion. It explicitly defines the philosophy separating Schema absolute nullability from Validator temporal nullability.

---

## 2. File Inventory

- **`idx_alpha/data/schemas.py`**
  - **Purpose**: Defines strict Pandera `DataFrameModel` classes ensuring incoming Parquet data conforms perfectly to expected types, column names, and index structures before any complex algorithms are applied.
  - **Dependencies**: `pandera`, `pandas`, `typing.Optional`

---

## 3. Column Nullability Philosophy

To prevent execution overlap and performance bottlenecks, nullability and data integrity checks are split strictly across boundaries.

### OHLCV
**`nullable=False`**
- **Reasoning**: Market data fields are mandatory. Missing OHLCV values indicate corrupted source data. The schema layer must reject them immediately.
- **Risks & Impact**: An upstream vendor dropping a close price will instantly crash the validation. This is preferred over passing `NaN` into downstream mathematical momentum models.

### Fundamental
**`nullable=True`**
- **Reasoning**: The schema layer does not know IPO dates, reporting schedules, or listing histories. It only validates structural correctness.
- **Risks & Impact**: A company that IPOs in 2020 will legitimately have `NaN` for 2015-2019. The schema allows this. Temporal validity belongs entirely to `validators.py`.

### Macro
**`nullable=True`**
- **Reasoning**: The schema layer does not know foreign holidays (e.g., US markets closed for Thanksgiving affecting USDIDR), publication schedules, or vendor feed delays. 
- **Risks & Impact**: Allows missing daily indices. Temporal validity belongs entirely to `validators.py`.

---

## 4. Class Inventory

### `OHLCVSchema`
- **Required Columns**: `open`, `high`, `low`, `close`, `volume`
- **Optional Columns**: None.
- **Index Requirements**: MultiIndex named strictly `["symbol", "date"]`
- **Dtype Requirements**: 
  - `open`, `high`, `low`, `close`: `float64`
  - `volume`: `int64`
  - `symbol` (Index): `str`
  - `date` (Index): `datetime64[ns]`
- **Nullability Rules**: `nullable=False`
- **Validation Checks**: `coerce=False`

### `FundamentalSchema`
- **Required Columns**: `pbv`, `roe`, `eps`
- **Optional Columns**: None.
- **Index Requirements**: MultiIndex named strictly `["symbol", "date"]`
- **Dtype Requirements**: 
  - `pbv`, `roe`, `eps`: `float64`
  - `symbol` (Index): `str`
  - `date` (Index): `datetime64[ns]`
- **Nullability Rules**: `nullable=True`
- **Validation Checks**: `coerce=False`

### `MacroSchema`
- **Required Columns**: `coal_price`, `nickel_price`, `usd_idr`
- **Optional Columns**: None.
- **Index Requirements**: Single Index named strictly `["date"]`
- **Dtype Requirements**:
  - `coal_price`, `nickel_price`, `usd_idr`: `float64`
  - `date` (Index): `datetime64[ns]`
- **Nullability Rules**: `nullable=True`
- **Validation Checks**: `coerce=False`

---

## 5. Pandera Design

**`DataFrameModel` vs `DataFrameSchema`**:
- We use **`DataFrameModel`** (Class-based syntax).
- **Why Chosen**: Integrates with Python 3.11+ type hints, allows cleaner subclassing, and provides excellent IDE auto-completion.
- **Compatibility Risks**: The implementation must dynamically follow the syntax version pinned in `requirements.txt`.

**Coercion Rationale (`coerce=False`)**:
- All schemas explicitly enforce `coerce=False`.
- **Rationale**: If `coerce=True` is enabled, Pandera attempts to cast invalid dtypes by copying the entire DataFrame in memory. For a 20GB historical Parquet file, this triggers an immediate Out-Of-Memory (OOM) crash. Downstream impact is faster, safer pipeline failure.

---

## 6. MultiIndex Design

**Handling of `(symbol, date)`**:
- **Ordering & Uniqueness**: The schema *cannot* and *will not* enforce that the date index is monotonically increasing or unique. 
- **Where Validation Occurs**: `schemas.py` only confirms that the multi-index exists and has the correct dtypes. The `validation_engine.py` is exclusively responsible for running `is_monotonic_increasing` and `duplicated()`.

---

## 7. Acceptance Criteria

- `idx_alpha/data/schemas.py` implements exactly `OHLCVSchema`, `FundamentalSchema`, and `MacroSchema`.
- All schemas inherit from `pandera.DataFrameModel`.
- `coerce=False` is strictly enforced across all models.
- Schemas do NOT contain optional or "invented" columns.
- Nullability rules (`nullable=False` for OHLCV, `nullable=True` for Fundamentals/Macro) are explicitly coded.
- Schemas do NOT contain sorting, duplication, or `.diff()` logic.

---

## 8. Risk Analysis & Boundary Cleanup

- **Upstream Type Mismatch**: With `coerce=False`, if an upstream vendor suddenly delivers `volume` as a `float64`, the pipeline will hard-crash.
- **Schema Layer Responsibility**: 
  - Pandera validates contract compliance.
  - Pandera raises validation exceptions (e.g., `SchemaValidationError`).
  - *The schema layer must not know ValidationResult exists.*
- **Validation Engine Responsibility**: 
  - Decides `fail_fast` behavior.
  - Decides exception aggregation.
  - Decides `ValidationResult` construction.

---

## 9. Review Checklist

Before approving this design for code generation, confirm:
- `[ ]` Is `coerce=False` confirmed as the final policy?
- `[ ]` Does `MacroSchema` correctly require `coal_price`, `nickel_price`, and `usd_idr`?
- `[ ]` Is the boundary between Schema (Absolute Nullability) and Validator (Temporal Nullability) fully approved?
- `[ ]` Is it explicitly understood that the Schema layer has absolutely zero knowledge of the `ValidationResult` object?
