# Sprint 0: Source Code Generation Plan

**Role**: Principal Quant Engineer
**Objective**: Break down the implementation of `idx-alpha-lab` into atomic, verifiable code generation batches to ensure flawless execution of Sprint 0.

## 1. File Generation Order & Dependency Graph
The generation MUST follow a strict dependency order to ensure the package builds correctly at every step.
1. **Root Configs** (No dependencies)
2. **Package Scaffolding** (Depends on Root Configs)
3. **Data Schemas** (Depends on Pydantic/Pandera)
4. **Data Loaders** (Depends on Data Schemas)
5. **Feature Registry** (Depends on built-in Dict/JSON)
6. **Feature Implementations** (Depends on Data Loaders & Feature Registry)
7. **Testing Suite** (Depends on all package code)
8. **Notebooks** (Depends on Testing Suite passing)

## 2. Batch Plan

### Batch 1: Root Configuration
- **Purpose**: Establish the Python environment and build system.
- **Files**:
  - `requirements.txt`
  - `pyproject.toml`
  - `README.md`
- **Dependencies**: None.
- **Validation Steps**: Run `pip install -r requirements.txt`.
- **Definition of Done**: Dependencies resolve without conflicts.

### Batch 2: Package Scaffolding
- **Purpose**: Create the structural bones of the `idx_alpha` package.
- **Files**:
  - `idx_alpha/__init__.py`
  - `idx_alpha/data/__init__.py`
  - `idx_alpha/features/__init__.py`
  - `idx_alpha/models/__init__.py`
  - `idx_alpha/evaluation/__init__.py`
- **Dependencies**: Batch 1.
- **Validation Steps**: Run `pip install -e .` from the root directory.
- **Definition of Done**: The `idx_alpha` package is successfully installed in editable mode and can be imported in a Python shell.

### Batch 3: Data Schemas & Contracts
- **Purpose**: Define the strict validation rules for incoming Parquet datasets.
- **Files**:
  - `idx_alpha/data/schemas.py`
  - `idx_alpha/data/validators.py`
- **Dependencies**: Batch 2, Pydantic/Pandera.
- **Validation Steps**: Import schemas in shell; instantiate a dummy model to test failure on NaN.
- **Definition of Done**: Schema models successfully reject forward-filled OHLCV data.

### Batch 4: Data Loaders
- **Purpose**: Implement the I/O logic to read Parquet files and apply the schemas.
- **Files**:
  - `idx_alpha/data/loaders.py`
- **Dependencies**: Batch 3.
- **Validation Steps**: Write a dummy script to load a mock CSV/Parquet.
- **Definition of Done**: `load_ohlcv()` returns a validated, multi-indexed DataFrame.

### Batch 5: Feature Registry
- **Purpose**: Scaffold the central registry for alpha factors.
- **Files**:
  - `idx_alpha/features/registry.py`
  - `idx_alpha/features/base.py` (Base class for features)
- **Dependencies**: Batch 2.
- **Validation Steps**: Import the registry dict/class.
- **Definition of Done**: Registry successfully logs dummy metadata.

### Batch 6: Initial Feature Implementations
- **Purpose**: Write the first functional alpha calculations (RSI, PBV).
- **Files**:
  - `idx_alpha/features/technical.py`
  - `idx_alpha/features/fundamental.py`
- **Dependencies**: Batch 4, Batch 5.
- **Validation Steps**: Apply `compute_rsi` on dummy data.
- **Definition of Done**: Functions execute via vectorized operations (no `apply` loops) and register themselves in the Feature Registry.

### Batch 7: Testing Suite
- **Purpose**: Lock in data integrity and prevent look-ahead bias.
- **Files**:
  - `tests/conftest.py`
  - `tests/test_schemas.py`
  - `tests/test_loaders.py`
  - `tests/test_features_no_lookahead.py`
- **Dependencies**: Batches 1-6.
- **Validation Steps**: Execute `pytest tests/`.
- **Definition of Done**: 100% pass rate on initial test suite.

### Batch 8: Notebook Scaffolding
- **Purpose**: Create the exploratory research environments for the Quants.
- **Files**:
  - `notebooks/01_data_quality.ipynb`
  - `notebooks/02_factor_research.ipynb`
  - `notebooks/03_factor_ic_analysis.ipynb`
  - `notebooks/04_factor_combination.ipynb`
  - `notebooks/05_walk_forward.ipynb`
  - `notebooks/06_backtest.ipynb`
  - `notebooks/07_monte_carlo.ipynb`
  - `notebooks/08_final_tearsheet.ipynb`
- **Dependencies**: Batch 7.
- **Validation Steps**: Open notebooks in Jupyter Lab.
- **Definition of Done**: Notebooks render correctly and can import `idx_alpha`.

## 3. Build Verification Plan
After all 8 batches are generated, the final build verification will consist of:
1. Running `flake8 idx_alpha/` to ensure PEP8 compliance.
2. Running `black --check idx_alpha/` to verify formatting.
3. Running `pytest tests/` to confirm behavioral integrity.

## 4. Risk Areas
- **Circular Imports**: High risk between `features/registry.py` and `features/technical.py`. *Mitigation: Registry will only store metadata, not function pointers directly, or functions will register themselves post-initialization.*
- **Pandera Schema Complexity**: Multi-index validation in Pandera can be notoriously strict. *Mitigation: Start with simple flat schemas before enforcing multi-index rules if errors arise.*

## 5. Expected Outputs
By the end of this generation plan, the `idx-alpha-lab` repository will be a fully functional, test-driven Python package ready for a Quant Researcher to drop data into `/data/raw/` and begin feature engineering in Notebook 01.

## 6. Recommended Generation Order
**Batch 1 $\rightarrow$ Batch 2 $\rightarrow$ Batch 3 $\rightarrow$ Batch 4 $\rightarrow$ Batch 5 $\rightarrow$ Batch 6 $\rightarrow$ Batch 7 $\rightarrow$ Batch 8**
