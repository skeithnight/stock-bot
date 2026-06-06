# Quantitative Validation Plan

**Role**: Head of Quant Research
**Objective**: Determine whether the proposed Hybrid Multi-Factor Strategy has a realistic, statistically significant probability of generating alpha over the IHSG, LQ45, and IDX80 benchmarks before committing engineering resources to build the full platform.

---

## 1. Research Framework
The research phase will act as a strict gating mechanism. Before any microservices are built, the Quant Team will use static CSV dumps of IDX data (2015-2025) in Jupyter/Python to simulate the core ensemble logic. 

**Hypothesis**: A dynamic ensemble of Technical, Fundamental, and NLP-driven Sentiment features can outperform a naive buy-and-hold strategy on the IDX LQ45 universe on a risk-adjusted basis (Sharpe > 1.5).

## 2. Baseline Strategies
To prove alpha, our strategy must outcompete these exact baselines over a 5-year out-of-sample period (accounting for fees and slippage):
1. **Buy and Hold IHSG**: The total market index return.
2. **Buy and Hold BBCA**: As the most dominant stock on the IDX, outperforming BBCA's risk-adjusted return is a key benchmark.
3. **Buy and Hold LQ45 ETF**: The realistic investable benchmark for large-cap Indonesian equities.
4. **SMA Crossover (50/200)**: Classic trend-following baseline.
5. **RSI Reversion**: Buy when RSI < 30, Sell when RSI > 70.

## 3. Feature Evaluation Framework
Before feeding features into XGBoost/LSTM, they must individually show predictive power.
- **Metric**: Spearman Rank Information Coefficient (IC).
- **Process**: Calculate the correlation between the feature value at $T$ and the forward 5-day return ($T+5$).
- **Threshold**: Only features with an absolute average IC > 0.02 and an IC decay slower than 3 days will be included in the ML models.

## 4. Alpha Factor Evaluation Framework
Alpha factors (composite formulas) will be evaluated using Alphalens.
- **Quantile Analysis**: The top quintile of the factor score must yield a positive forward return, and the bottom quintile must yield a negative/flat forward return (monotonicity).
- **Turnover Penalty**: Factors requiring >20% daily portfolio turnover are severely penalized due to IDX 0.15% commission fees.

## 5. Walk Forward Methodology
We will strictly avoid standard K-Fold cross-validation, which causes look-ahead bias in time-series data.
- **Expanding Window**:
  - Train: 2015-2018 -> Test: 2019
  - Train: 2015-2019 -> Test: 2020
  - Train: 2015-2020 -> Test: 2021
- Models will be refit at the start of every year, simulating the MLOps retraining agent.

## 6. Backtesting Methodology
Backtesting will be conducted using an event-driven engine (e.g., Zipline or Backtrader).
- **Execution Assumption**: Trades execute at the next day's Open.
- **Friction**: 0.15% Buy Commission, 0.25% Sell Commission + Tax.
- **Slippage**: Assumed 2 ticks worse than the opening price.
- **Universe Constraints**: Only stocks in the top 80 by market cap and > Rp 5,000,000,000 daily volume are tradeable.

## 7. Leakage Prevention Rules
1. **No Future Data**: Technical indicators must strictly use `shift(1)` relative to the execution day.
2. **Fundamental Lag**: Quarterly earnings data (PE, ROE) can only be used 45 days AFTER the quarter ends to simulate IDX reporting delays.
3. **Survivorship Bias**: Delisted stocks and stocks that fell out of the LQ45 during the backtest period MUST be included in historical universes.

## 8. Performance Metrics
The backtest must generate the following tearsheet metrics:
- **CAGR**: Compound Annual Growth Rate.
- **Sharpe Ratio**: Risk-adjusted return (Risk-free rate = BI Rate, ~6%).
- **Sortino Ratio**: Downside risk-adjusted return.
- **Max Drawdown**: Peak-to-trough drop.
- **Win Rate**: Percentage of profitable trades.
- **Profit Factor**: Gross Profit / Gross Loss.

## 9. Minimum Success Criteria (The "Go" Conditions)
To approve engineering implementation, the backtest MUST achieve:
- **CAGR**: > 15% net of all fees.
- **Sharpe Ratio**: > 1.2 (Ideal > 1.5).
- **Max Drawdown**: < 15% during market crashes (e.g., March 2020).
- **Win Rate**: > 55%.
- **Profit Factor**: > 1.5.

## 10. Kill Criteria (The "No-Go" Conditions)
The project MUST BE STOPPED and abandoned if any of the following occur:
1. **Fails to Beat BBCA/LQ45**: If the net CAGR and Sharpe are lower than simply holding BBCA or the LQ45 ETF over the 5-year out-of-sample period.
2. **High Turnover Ruin**: If the strategy is profitable on paper, but commissions and slippage drag the CAGR below 5%.
3. **Factor Decay**: If the Information Coefficient (IC) of the combined ensemble drops below 0.01 in the most recent years (2023-2025), indicating the alpha has been arbed away.
4. **Overfitting**: If Train Sharpe is 3.0 but Test Sharpe is 0.5.

---

## Research Roadmap (Pre-Implementation)

| Phase | Task | Duration | Deliverable |
|-------|------|----------|-------------|
| **1** | Data Acquisition & Cleaning (IDX survivorship-bias free data) | 1 Week | Clean Parquet Datasets |
| **2** | Feature Engineering & IC Testing | 2 Weeks | List of Validated Features |
| **3** | Model Training (XGBoost/LSTM) via Walk-Forward | 2 Weeks | Trained Model Artifacts |
| **4** | Event-Driven Backtesting with Fees & Slippage | 1 Week | Backtest Tearsheet |
| **5** | Review Board: Go / No-Go Decision | 1 Day | Final Verdict |
