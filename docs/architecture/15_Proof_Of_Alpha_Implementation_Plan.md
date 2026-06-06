# Proof of Alpha: Research Implementation Plan

**Role**: Head of Quant Research
**Objective**: Build a standalone, offline research environment to rigorously validate the top-ranked alpha factors (Foreign Flow, Sector Relative Strength, PBV+ROE, Commodity Lead-Lag, Volatility Breakout, Earnings Sentiment) before any production code is written.

---

## 1. Repository Structure
The research repository will be completely decoupled from the production platform.
```text
idx-alpha-research/
├── data/
│   ├── raw/                 # Unaltered CSV/Parquet dumps
│   ├── interim/             # Cleaned, survivorship-bias adjusted data
│   └── processed/           # Final feature matrices (X) and targets (y)
├── notebooks/
│   ├── 01_data_cleaning.ipynb
│   ├── 02_feature_engineering_technical.ipynb
│   ├── 03_feature_engineering_fundamental.ipynb
│   ├── 04_feature_engineering_nlp.ipynb
│   ├── 05_alpha_evaluation_alphalens.ipynb
│   └── 06_backtest_zipline.ipynb
├── src/
│   ├── data_loaders/        # Python modules for fetching data
│   ├── features/            # Pandas/Numpy feature calculation logic
│   ├── models/              # XGBoost/LSTM training wrappers
│   └── evaluation/          # Metrics and plotting helpers
├── tests/                   # Unit tests for feature logic to prevent look-ahead bias
├── requirements.txt         # e.g., pandas, alphalens, zipline-reloaded, xgboost
└── README.md
```

## 2. Dataset Requirements
To avoid false positives, the dataset MUST be institutional-grade.
- **Time Horizon**: Jan 1, 2015 to Present.
- **Universe**: All stocks that were historically part of the IHSG and LQ45, including delisted entities (to eliminate survivorship bias).
- **Required Columns (OHLCV)**: `date`, `symbol`, `open`, `high`, `low`, `close`, `volume`, `net_foreign_buy`, `net_foreign_sell`.
- **Required Columns (Fundamental)**: `date`, `symbol`, `pbv`, `roe`, `eps`.
- **Required Columns (Macro)**: `date`, `coal_price`, `nickel_price`, `usd_idr`.

## 3. Data Acquisition Plan
Since live API connections are out of scope:
1. **OHLCV + Foreign Flow**: Purchase a bulk historical CSV dump from a local vendor (e.g., IDX Data Service or Yahoo Finance premium).
2. **Fundamental Data**: Scrape or acquire quarterly historical snapshots from local aggregators (e.g., Stockbit/TradingView).
3. **Macro Data**: Export historical daily closing prices for Coal/Nickel from Investing.com or FRED.
4. **Sentiment Data**: Scrape headline archives (2015-2025) from CNBC Indonesia/Kontan and batch-process through the OpenAI API to generate daily sentiment scores.

## 4. Feature Engineering Plan
Features will be computed in `src/features/` and saved to `data/processed/`.
- **Foreign Flow**: Calculate `Net Foreign Flow / Total Volume` rolling 5-day and 20-day averages.
- **Sector Relative Strength**: Calculate `Stock_Return_20d - Sector_Return_20d`.
- **PBV+ROE**: Z-score normalize PBV (lower is better) and ROE (higher is better), then sum them into a `ValueQuality_Score`.
- **Commodity Lead-Lag**: Calculate the rolling 5-day correlation between Coal futures and individual mining stock returns.
- **Volatility Breakout**: Boolean flag: `(Volume > 20d_Avg_Vol * 2) & (Close > 20d_High)`.

## 5. Research Notebook Plan
Jupyter Notebooks will serve as the exploratory scratchpads:
- **Notebook 01**: Verify data integrity (e.g., check for missing days, 0 volume days, stock splits).
- **Notebook 02-04**: Map the raw data into the specific feature engineering matrices.
- **Notebook 05**: The core evaluation. Use `alphalens` to run quantile tear sheets on every individual factor.
- **Notebook 06**: The final simulation. Pass the combined ensemble predictions into the backtester.

## 6. Backtesting Framework
We will use **Zipline Reloaded** or **VectorBT** for vectorized, event-driven backtesting.
- **Friction Models**: Hardcode a 0.15% buy commission and 0.25% sell commission.
- **Execution**: Signals generated at T_close execute at T+1_open.
- **Slippage Model**: Volume-share slippage (price degrades if our order exceeds 5% of a bar's volume).

## 7. Walk Forward Framework
To prove the ML ensemble isn't overfit:
- **Phase 1**: Train on 2015-2018. Test on 2019.
- **Phase 2**: Train on 2015-2019. Test on 2020.
- **Phase N**: Continue expanding the window through 2024.
- *Crucial Rule*: Hyperparameter tuning can ONLY be done on the Train set. The Test set is entirely blind.

## 8. Alpha Evaluation Framework
For each factor evaluated in Alphalens, we must observe:
1. **Information Coefficient (IC)**: The Spearman rank correlation between the factor score and the forward return.
2. **Monotonicity**: A perfect staircase pattern where Quintile 5 > Quintile 4 > Quintile 3 > Quintile 2 > Quintile 1 returns.
3. **Turnover Analysis**: How often a stock moves between quintiles day-to-day. High turnover kills alpha on the IDX.

## 9. Statistical Significance Testing
We will not accept a good backtest blindly.
- **T-Test on IC**: Is the mean IC significantly different from 0 (p-value < 0.05)?
- **White's Reality Check / Bootstrap**: Resample the daily returns 10,000 times with replacement to prove the Sharpe ratio isn't the result of a few lucky outliers.

## 10. Monte Carlo Analysis
- Run 1,000 randomized simulations of the backtest by randomly shuffling the trade entry dates (while keeping the duration and sizing).
- **Goal**: Prove that our strategy's CAGR sits in the 99th percentile of the randomized distributions. If random monkeys can achieve the same return, the strategy is void.

## 11. Benchmark Comparison
The output of Notebook 06 must plot an equity curve overlaying:
1. The Strategy (Net of fees).
2. The IHSG Index.
3. The LQ45 ETF.
4. BBCA (Buy and Hold).

## 12. Result Reporting
The final output of this repository will be a **Quantitative Tearsheet (PDF)** containing:
- Cumulative Returns Plot.
- Rolling 6-month Sharpe Ratio.
- Top 5 Drawdowns (Dates, Depth, Recovery Time).
- Monthly Returns Heatmap.
- Feature Importance Plot (SHAP values from the XGBoost model).

## 13. Go / No-Go Decision Framework
The Chief Quantitative Strategist will review the Tearsheet and execute this logic:
- **IF** Net CAGR < 15% OR Sharpe < 1.2 OR Max Drawdown > 25%: **ABANDON PROJECT**. The alpha does not exist or is consumed by fees.
- **IF** IC < 0.02 for the primary factors: **ABANDON PROJECT**. The theory was flawed.
- **IF** the strategy beats BBCA/LQ45 with statistical significance and survives the Monte Carlo bounds: **APPROVE FOR PRODUCTION**. The Engineering Execution Plan can be initiated.
