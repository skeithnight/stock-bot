# idx-alpha-lab Implementation Blueprint

**Role**: Lead Quant Engineer
**Status**: Sprint 0 Planning
**Approved Decisions**:
- Framework: VectorBT (Primary)
- Tracking: Local MLflow
- Notebook Workflow: 01_data_quality -> 08_final_tearsheet
- Data Rules: OHLCV is NEVER forward-filled. Fundamentals/Macro ARE forward-filled based on reporting cadence.

---

## 1. Final Repository Structure
The repository is a standalone environment for rigorous quant research, fully decoupled from the production platform. It utilizes a local Python package (`idx_alpha`) to share logic across notebooks.

## 2. Detailed Folder Tree
```text
idx-alpha-lab/
├── data/
│   ├── raw/                 # Unaltered CSV/Parquet dumps
│   ├── interim/             # Cleaned, standardized schemas
│   └── processed/           # Final feature matrices (X) and targets (y)
├── idx_alpha/               # Core Python package
│   ├── __init__.py
│   ├── data/                # Data ingestion & schema validation
│   ├── features/            # Feature computation & Registry
│   ├── models/              # Ensemble combinations
│   └── evaluation/          # Alphalens/VectorBT wrappers
├── notebooks/
│   ├── 01_data_quality.ipynb
│   ├── 02_factor_research.ipynb
│   ├── 03_factor_ic_analysis.ipynb
│   ├── 04_factor_combination.ipynb
│   ├── 05_walk_forward.ipynb
│   ├── 06_backtest.ipynb
│   ├── 07_monte_carlo.ipynb
│   └── 08_final_tearsheet.ipynb
├── tests/                   # Pytest suite
├── mlflow_runs/             # Local SQLite DB and artifacts
├── results/                 # Output tearsheets & experiment logs
├── pyproject.toml           # Package metadata and build instructions
├── requirements.txt         # Dependency lockfile
└── README.md
```

## 3. Python Package Structure (`idx_alpha`)

### `idx_alpha.data.loaders`
- **Purpose**: Load parquet files and enforce Dataset Contracts.
- **Inputs**: File paths, date ranges, tickers.
- **Outputs**: Multi-indexed pandas DataFrames.
- **Validation**: Enforce no ffill on OHLCV; enforce correct ffill on macro.
- **Example Usage**: `df = load_ohlcv("data/raw/idx_daily.parquet")`

### `idx_alpha.features.technical` (and `fundamental`, `macro`, `nlp`)
- **Purpose**: Compute alpha factors.
- **Inputs**: Raw DataFrames.
- **Outputs**: Series or DataFrames with computed feature values.
- **Validation**: Strict `shift(1)` enforcement to prevent look-ahead bias.
- **Example Usage**: `rsi = compute_rsi(close_prices, window=14)`

### `idx_alpha.features.registry`
- **Purpose**: Maintain the Feature Registry (metadata about available factors).
- **Inputs**: Factor names.
- **Outputs**: Dictionary of feature metadata (group, expected holding period, complexity).

### `idx_alpha.evaluation.metrics`
- **Purpose**: Wrappers for VectorBT and Alphalens scoring.
- **Inputs**: Factor scores, forward returns.
- **Outputs**: Information Coefficient (IC), Quantile returns.

## 4. `requirements.txt`
```text
pandas==2.2.0
numpy==1.26.4
scipy==1.12.0
xgboost==2.0.3
alphalens-reloaded==0.4.3
vectorbt==0.26.0
pyarrow==15.0.0
mlflow==2.10.2
jupyterlab==4.1.2
pytest==8.0.1
flake8==7.0.0
black==24.2.0
pydantic==2.6.1
```

## 5. `pyproject.toml`
```toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "idx_alpha"
version = "0.1.0"
description = "Quantitative research package for IDX Alpha factors"
dependencies = [
    "pandas>=2.2.0",
    "numpy>=1.26.4",
    "vectorbt>=0.26.0"
]

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.black]
line-length = 88
```

## 6. Feature Registry Design
A JSON or Python Dict structure inside `idx_alpha/features/registry.py` that catalogs every feature.
```json
{
  "momentum_rsi_14": {
    "group": "Technical",
    "description": "14-day Relative Strength Index",
    "version": "1.0",
    "function": "idx_alpha.features.technical.compute_rsi",
    "requires": ["close"]
  },
  "value_pbv": {
    "group": "Fundamental",
    "description": "Price to Book Value (Trailing)",
    "version": "1.1",
    "function": "idx_alpha.features.fundamental.compute_pbv",
    "requires": ["close", "book_value_per_share"]
  }
}
```

## 7. Dataset Contracts
Using `pydantic` or Pandera to enforce schemas on load.
- **OHLCV Contract**:
  - `date`: datetime64[ns]
  - `symbol`: string
  - `open`, `high`, `low`, `close`: float64 (No NaNs allowed, no forward-filling permitted).
  - `volume`: int64
- **Fundamental Contract**:
  - `date`: datetime64[ns]
  - `symbol`: string
  - `eps`, `pbv`, `roe`: float64 (Forward-filled up to 90 days, NaNs allowed if no historical report exists).

## 8. Data Validation Rules
1. **Look-Ahead Bias Check**: Any function returning a technical indicator must verify it only uses data strictly $<=$ the row timestamp.
2. **Volume Consistency**: `high >= open`, `high >= low`, `high >= close`. `volume >= 0`.
3. **Delisting/Survivorship**: The dataset must contain tickers that no longer exist on the exchange today.

## 9. MLflow Experiment Structure
- **Tracking URI**: `sqlite:///mlflow_runs/mlflow.db`
- **Experiment Hierarchy**:
  - `Factor_Screening`: Logs IC, turnover, and quantile spreads for individual features.
  - `Ensemble_XGBoost`: Logs hyperparams (depth, learning rate), Walk-Forward Train/Test Sharpe ratios.
- **Artifacts**: Saves the serialized XGBoost model `.json` and SHAP summary plots.

## 10. Research Results Structure
Output artifacts stored in `results/`.
- `results/YYYY-MM-DD_ExperimentName/`
  - `tearsheet.pdf` (VectorBT output)
  - `factor_ic_summary.csv`
  - `monte_carlo_distribution.png`

## 11. Notebook Specifications
- **01_data_quality.ipynb**: Ingests raw parquet, enforces contracts, checks for zero-volume anomalies, outputs `interim` data.
- **02_factor_research.ipynb**: Computes all features listed in the Registry, outputs `processed` data.
- **03_factor_ic_analysis.ipynb**: Uses Alphalens to calculate rank IC and monotonicity. Rejects factors with IC < 0.02.
- **04_factor_combination.ipynb**: Trains the Meta-Learner (XGBoost) on the accepted factors.
- **05_walk_forward.ipynb**: Simulates the expanding window cross-validation (e.g. Train 2015-18, Test 2019).
- **06_backtest.ipynb**: VectorBT simulation of the combined signals applying 0.15% commissions and T+1 slippage.
- **07_monte_carlo.ipynb**: Shuffles trade sequences 1,000 times to prove the Sharpe ratio is $>95$th percentile of randomness.
- **08_final_tearsheet.ipynb**: Generates the final PDF report deciding the Go/No-Go.

## 12. Coding Standards
- **Formatter**: `black`
- **Linter**: `flake8`
- **Type Hints**: Required for all functions in `idx_alpha`.
- **Vectorization**: `pandas.apply` is banned for feature engineering; use vectorized Numpy/Pandas operations only.

## 13. Testing Standards
- **Framework**: `pytest`
- **Coverage Requirement**: 100% coverage on `idx_alpha/features/` and `idx_alpha/data/loaders.py`.
- **Key Test**: The `test_no_lookahead_bias` module passes synthetic future data to a feature function and asserts the current output does not change.

## 14. First Implementation Order (Sprint 0)
1. Initialize Git repository and Virtual Environment.
2. Create `pyproject.toml` and `requirements.txt`.
3. Scaffold folder tree (`data/`, `idx_alpha/`, `notebooks/`, `tests/`).
4. Implement `idx_alpha/data/loaders.py` and Dataset Contracts.
5. Create empty Notebooks 01 through 08.

## 15. Development Checklist
- `[ ]` Setup virtual environment & install requirements.
- `[ ]` Configure MLflow SQLite backend.
- `[ ]` Write OHLCV and Fundamental Pandera/Pydantic schemas.
- `[ ]` Implement `compute_rsi` and `compute_pbv` as initial test features.
- `[ ]` Write `pytest` for the initial features.
- `[ ]` Verify Jupyter Lab loads the `idx_alpha` package correctly.

## 16. Definition of Done (Sprint 0)
- Repository exists with the exact folder structure.
- `pip install -e .` runs without errors.
- `pytest` executes successfully.
- MLflow UI launches locally.
- A researcher can open `01_data_quality.ipynb` and import `from idx_alpha.data import loaders` successfully.
- Successful loading and validation of a sample OHLCV parquet dataset via the `loaders` module.
