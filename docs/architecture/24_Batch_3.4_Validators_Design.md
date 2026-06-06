# Batch 3.4: Validators Design Artifact (Final Freeze Revision)

**Role**: Principal Data Engineer
**Target File**: `idx_alpha/data/validators.py`

---

## 1. File Inventory

- **`idx_alpha/data/validators.py`**
  - **Purpose**: Houses the dynamic, temporal, cross-row business logic algorithms that static schemas cannot perform (e.g., forward-fill detection, staleness checks).
  - **Dependencies**: `pandas`, `idx_alpha.data.exceptions`, `idx_alpha.data.warnings`.

---

## 2. Updated Architecture Diagram

```mermaid
graph TD
    subgraph "idx_alpha.data"
        Z[configs/base.yaml] --> E[ValidationEngine]
        E --> V[validators.py]
        
        V --> O[OHLCVValidator]
        V --> F[FundamentalValidator]
        V --> M[MacroValidator]
        
        O -- "Returns" --> T[(Exceptions, Warnings)]
        F -- "Returns" --> T
        M -- "Returns" --> T
        
        T --> E
    end
```

---

## 3. Fundamental Staleness Measurement Lifecycle

Instead of treating `NaN` deltas as "infinitely fresh", staleness tracking explicitly moves through 4 state phases per symbol, per feature column:

1. **Never Observed**: A company has never reported a value for this feature (e.g., Pre-IPO, or simply never filed this metric). `NaN` values are mathematically ignored.
2. **Fresh**: A non-null value has been reported. The age (delta between current date and the last reported date) is strictly `< Warning Trigger Day`. The data passes silently.
3. **Warning**: The age hits `>= Warning Trigger Day` AND `<= Max Limit`. Emits a `StaleDataWarning`.
4. **Error**: The age hits `> Max Limit`. Emits a `StalenessLimitExceededError`. The warning is suppressed.

---

## 4. Exception Cardinality Policy

To guarantee memory safety when validating massive N-row data frames, the validation engine strictly enforces cardinality explicitly for each validator:

#### OHLCVValidator
- **One Exception per Rule.**
- Example: A single `ForwardFillViolationError` aggregates all affected rows and symbols. A single `VolumeConsistencyError` aggregates all high/low rule violations.

#### FundamentalValidator
- **One Exception per Validator.**
- All stale features must be aggregated into a single exception payload. Do not emit one exception per feature.
- Example payload:
```python
{
    "feature_violations": {
        "pbv": ["BBCA", "GOTO", ...],
        "roe": ["ASII", ...],
        "eps": [...]
    }
}
```

#### MacroValidator
- **One Exception per Validator.**
- All stale feeds must be aggregated into a single exception payload. Do not emit one exception per feed.
- Example payload:
```python
{
    "feed_violations": {
        "coal_price": {"current_age": 6, "limit": 5},
        "nickel_price": {"current_age": 7, "limit": 5},
        "usd_idr": ...
    }
}
```

---

## 5. Config Ownership Contract

Explicit boundaries are enforced for config management:

**ValidationEngine Responsibilities**:
- Opens `configs/base.yaml`.
- Parses the YAML into a Python dictionary.
- Validates that every threshold (e.g., `max_zero_volume_days_error`) exists, is an integer, and falls within the rigid `Min/Max` boundaries defined in the architecture.
- Handles `ValueError` if the config is invalid before the pipeline even starts.

**Validator Responsibilities**:
- Blindly trusts the injected `config` dictionary.
- Does NOT perform type checks on the config integers.
- Does NOT provide default fallback values (if a key is missing, it crashes immediately, exposing the engine's failure).

---

## 6. Validator Memory Model

Because `coerce=False` forces Parquet processing natively, memory pressure moves to the vectorized algorithms. All complexity is defined strictly in terms of $N$ rows in the DataFrame.

### Forward Fill Detection (OHLCV)
- **Representative temporary structures**: Diff masks, boolean masks, rolling window counters.
- **Asymptotic Memory Complexity**: $O(N)$. Memory scales linearly with dataset size regardless of the internal implementation details.
- **Asymptotic CPU Complexity**: $O(N)$. Highly vectorized element-wise comparisons and rolling sums.

### Flat Price Detection (OHLCV)
- **Representative temporary structures**: Equality masks, boolean masks, rolling window counters.
- **Asymptotic Memory Complexity**: $O(N)$. Memory scales linearly.
- **Asymptotic CPU Complexity**: $O(N)$. 

### Fundamental Staleness
- **Representative temporary structures**: `isna()` masks, forward-filled date indices, timedelta calculations.
- **Asymptotic Memory Complexity**: $O(N)$. Memory scales linearly based on the feature matrix size.
- **Asymptotic CPU Complexity**: $O(N)$. GroupBy forward-fill operations execute in linear time via C-backend.

### Macro Staleness
- **Representative temporary structures**: `isna()` masks, forward-filled date indices, timedelta calculations.
- **Asymptotic Memory Complexity**: $O(N)$. 
- **Asymptotic CPU Complexity**: $O(N)$.

---

## 7. OHLCV Consistency Rule Matrix

| Rule | Rationale | Exception Emitted | Payload |
|------|-----------|-------------------|---------|
| `high >= open` | Mathematically impossible for the highest trade to be lower than the first trade. | `VolumeConsistencyError` | `{"rule": "high_gte_open", "invalid_rows": [...]}` |
| `high >= close`| Mathematically impossible for the highest trade to be lower than the final trade. | `VolumeConsistencyError` | `{"rule": "high_gte_close", "invalid_rows": [...]}` |
| `high >= low` | Impossible for the ceiling to be beneath the floor. | `VolumeConsistencyError` | `{"rule": "high_gte_low", "invalid_rows": [...]}` |
| `low <= open` | Impossible for the lowest trade to be higher than the first trade. | `VolumeConsistencyError` | `{"rule": "low_lte_open", "invalid_rows": [...]}` |
| `low <= close` | Impossible for the lowest trade to be higher than the final trade. | `VolumeConsistencyError` | `{"rule": "low_lte_close", "invalid_rows": [...]}` |
| `volume >= 0` | Negative volume implies corrupt source aggregation. | `VolumeConsistencyError` | `{"rule": "volume_gte_zero", "invalid_rows": [...]}` |

---

## 8. Warning Threshold Policy

- **Formula**: `Warning Trigger Day = floor(max_limit * 0.80)`
- **Boundary Conditions**: The warning is emitted if `current_age >= warning_trigger_day` AND `current_age <= max_limit`. Once it exceeds `max_limit`, the warning is suppressed and the fatal Exception is thrown instead.

---

## 9. Final Review Checklist

Before approving this design for code generation, confirm:
- `[ ]` Is the Exception Cardinality Policy unambiguous for all validators?
- `[ ]` Is the aggregation strategy consistent with memory-safety objectives?
- `[ ]` Are Memory Model sections implementation-independent while preserving complexity guarantees?
- `[ ]` Is ValidationEngine still the sole owner of configuration validation?

---

**Code Generation Readiness Assessment**

**Status**: APPROVED

**Justification**: All cardinal ambiguities have been explicitly removed, freezing the aggregation behavior uniquely per validator (rule-based for OHLCV vs validator-based for Staleness). Complexity guarantees are preserved using implementation-independent representations, allowing flexibility in the Python source code structure without sacrificing asymptotic bounds. The overall architectural contract is final, safe, and robust. Code generation for Batch 3.4 may proceed.
