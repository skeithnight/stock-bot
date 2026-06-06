# Alpha Portfolio Construction Blueprint

**Role**: Chief Quantitative Strategist
**Objective**: Transform validated standalone alpha factors into a unified, risk-controlled, and dynamically optimized portfolio strategy for the Indonesian Stock Exchange (IDX).

---

## 1. Factor Combination Framework
Validating individual factors is not enough. Alpha generation requires combining orthogonal (uncorrelated) factors. Our framework uses a **Hierarchical ML Ensemble Approach**.
- **Level 1**: Raw features (Technical, Fundamental, Macro, Sentiment) are calculated.
- **Level 2**: Specialized models predict probability scores for each category (e.g., an XGBoost model specifically for Technicals).
- **Level 3**: A Meta-Learner (Logistic Regression or simple weighted average) combines the categorical probabilities into a final aggregate `Target_Return_Score`.

## 2. Factor Correlation Analysis
We must ensure our factors are not providing the exact same signal. We monitor cross-factor correlation using Spearman Rank Correlation of their forward 5-day predictive scores.
- **Highly Correlated (>0.6)**: RSI and Bollinger Band Mean Reversion. (We drop one or PCA them together).
- **Uncorrelated (<0.2)**: Foreign Flow and Value (PBV). These are orthogonal and excellent candidates for combination.

## 3. Factor Diversification Strategy
We aim for a "Factor Risk Parity" approach rather than capital weighting. If Technical factors historically exhibit 2x the volatility of Fundamental factors, we weight Fundamental signals heavier to ensure equal risk contribution from both domains.

## 4. Dynamic Weighting Methodology
Factor efficacies decay and revive. We use **Rolling 30-Day Information Coefficient (IC)** to dynamically adjust the meta-learner weights. If the ML Technical model's IC drops below 0.01 for 30 days, its weight in the final ensemble is penalized by 50% until its predictive power returns.

## 5. Regime-Based Factor Switching
Certain factors only work in specific environments. We use the Market Regime Engine to modulate weights:
- **Bull Regime**: Maximize Momentum and Foreign Flow weights.
- **Bear Regime**: Maximize Quality (ROE) and Mean Reversion weights.
- **High Volatility / Crisis**: Maximize Macro and Value weights; hard penalize Trend Following.

## 6. Confidence Scoring Framework
Every trade signal generated must include a `Confidence Score` (0.0 to 1.0).
- Calculated as the prediction probability from the XGBoost meta-learner minus the baseline uncertainty (using conformal prediction bounds). 
- A signal is only passed to the Risk Agent if `Confidence > 0.70`.

## 7. Signal Aggregation Method
When multiple factors trigger concurrently for the same stock (e.g., BBCA triggers a Fundamental BUY and a Foreign Flow BUY), the aggregate score is NOT linear. We use a non-linear log-odds summation to exponentially increase confidence when uncorrelated factors align.

## 8. Portfolio Construction Logic
We utilize a **Constrained Mean-Variance Optimization** overlaid with Hierarchical Risk Parity (HRP). HRP ensures the portfolio naturally groups correlated assets (e.g., banking stocks) and limits over-allocation to highly correlated clusters.

## 9. Risk Budget Allocation
The portfolio has a strict Global Risk Budget: **95% Daily VaR cannot exceed 2% of total capital.**
This budget is sub-divided:
- Max 40% of Risk Budget to Financials.
- Max 30% of Risk Budget to Commodities.
- Max 30% of Risk Budget to specific factor exposures (e.g., Value vs Momentum).

## 10. Capacity Constraints
The strategy must be executable in the real market without massive slippage.
- **Constraint**: Our total position size cannot exceed 1% of a stock's Average Daily Volume (ADV). If a stock's ADV is Rp 50 Billion, our max allocation is Rp 500 Million.

## 11. Position Sizing Logic (Fractional Kelly)
Once a signal passes the threshold, sizing is dictated by the **Half-Kelly Criterion**.
- `Kelly_Fraction = Win_Rate - ((1 - Win_Rate) / Win_Loss_Ratio)`
- The final position size is `Total_Capital * (Kelly_Fraction * 0.5)`, bounded by the hard caps below.

## 12. Sector Exposure Logic
- **Hard Limit**: No single sector can exceed **30%** of total portfolio capital.
- If a signal suggests buying BBRI but the IDXFINANCE sector is already at 30%, the trade is categorically rejected, regardless of the Confidence Score.

## 13. Rebalancing Logic
- **Frequency**: End of Day (EOD) only. Intra-day rebalancing incurs too much commission drag (0.15% per trade on IDX).
- **Threshold**: Rebalance only if the target allocation differs from the current allocation by > 20% relative (e.g., Target is 10%, Current is 8%). This minimizes turnover.

## 14. Factor Decay Monitoring
The ML Operations Agent constantly monitors the rolling 90-day Sharpe Ratio of individual factor buckets. If a factor bucket drops below a Sharpe of 0.5 for 90 days, it is flagged for manual review and its dynamic weight is clamped to 0.

## 15. Alpha Attribution Framework
We must know WHY we made money. Post-trade analysis uses **Brinson-Fachler attribution**:
- How much return came from holding the IHSG (Beta)?
- How much return came from overweighting the Banking Sector (Allocation)?
- How much return came from stock picking BBCA over BMRI (Selection)?

---

## Per-Factor Definitions

| Factor | Expected Contribution | Correlation Matrix Notes | Failure Modes | Monitoring Metrics |
|--------|-----------------------|--------------------------|---------------|--------------------|
| **Foreign Flow** | High (Primary driver of large-cap breakouts). | High corr w/ Momentum. Low corr w/ Value. | Institutional traps (fake walls), block trades obfuscating data. | Rolling 5-day IC of Net Foreign Volume vs Price. |
| **Momentum/Trend** | Medium (Captures sustained bull runs). | Low corr w/ Value. Negative corr w/ Mean Reversion. | Whipsaw markets (sideways chop). | Strategy Max Drawdown, Daily Turnover. |
| **Value (PBV/PE)** | Medium (Provides downside protection). | Low corr w/ Momentum. | Value traps (stocks cheap for a reason). | Spread between top and bottom quintile returns. |
| **News Sentiment** | High (Captures sudden EPS surprises). | Zero corr w/ Technicals. | LLM hallucinations, failure to parse Indonesian slang/sarcasm. | Precision/Recall of the LLM against manual tags. |
| **Macro (Rates/FX)** | Low (Acts primarily as a regime filter). | High corr w/ Sector Rotation. | Sudden central bank surprises (e.g., unexpected BI hike). | Beta to USDIDR exchange rate. |
