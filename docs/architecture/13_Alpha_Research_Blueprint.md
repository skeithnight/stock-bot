# Alpha Research Blueprint

**Role**: Head of Quantitative Research
**Objective**: Identify, rank, and validate potential alpha sources within the Indonesian Stock Exchange (IDX) before committing to engineering implementations.

## 1. Technical Alpha Factors

### A. Momentum
- **Economic Rationale**: Investors underreact to new information, causing trends to persist longer than theoretically expected before reverting.
- **Expected Holding Period**: 5 to 20 days.
- **Historical Persistence**: High. Works well in trending IDX markets (e.g., commodity booms).
- **Crowding Risk**: High (retail heavily trades RSI/MACD momentum).
- **Data Availability**: Perfect (OHLCV).
- **Implementation Complexity**: Low.

### B. Trend Following
- **Economic Rationale**: Macroeconomic cycles take time to price in completely.
- **Expected Holding Period**: 20 to 60 days.
- **Historical Persistence**: Medium. Fails during sideways consolidation.
- **Crowding Risk**: High.
- **Data Availability**: Perfect (OHLCV).
- **Implementation Complexity**: Low.

### C. Mean Reversion
- **Economic Rationale**: Overreaction to short-term news causes temporary price dislocations.
- **Expected Holding Period**: 2 to 5 days.
- **Historical Persistence**: Medium. Risky during genuine structural shifts (falling knife).
- **Crowding Risk**: Medium.
- **Data Availability**: Perfect.
- **Implementation Complexity**: Medium (Requires precise entry/exit limit orders).

### D. Volatility Breakout
- **Economic Rationale**: Volatility clusters; a sudden expansion in volume/ATR indicates institutional accumulation.
- **Expected Holding Period**: 3 to 10 days.
- **Historical Persistence**: High on IDX mid-caps (IDX80).
- **Crowding Risk**: Low.
- **Data Availability**: Perfect.
- **Implementation Complexity**: Medium (Requires real-time tick/volume profiles).

---

## 2. Fundamental Alpha Factors

### A. Valuation (PE, PBV)
- **Economic Rationale**: Mean reversion of cash flow multiples; cheap assets eventually attract capital.
- **Expected Holding Period**: 3 to 6 months.
- **Historical Persistence**: High (especially PBV for IDX banking sector).
- **Crowding Risk**: Medium (Value investing is popular but requires patience).
- **Data Availability**: Good (Requires quarterly parsed financials).
- **Implementation Complexity**: Medium.

### B. Quality & Growth (ROE, Revenue Growth, Earnings Growth)
- **Economic Rationale**: Companies that efficiently generate cash compound intrinsic value faster.
- **Expected Holding Period**: 3 to 6 months.
- **Historical Persistence**: High.
- **Crowding Risk**: Low.
- **Data Availability**: Good (Subject to reporting lag).
- **Implementation Complexity**: Medium.

---

## 3. Market Structure Alpha Factors

### A. Foreign Flow
- **Economic Rationale**: The IDX is heavily influenced by foreign institutional capital. Net foreign buy/sell acts as a massive momentum driver.
- **Expected Holding Period**: 5 to 30 days.
- **Historical Persistence**: Extremely High.
- **Crowding Risk**: Medium (Followed widely, but hard to front-run institution scale).
- **Data Availability**: Good (Requires end-of-day broker summary data).
- **Implementation Complexity**: High (Data must be cleaned of block trades / negotiated market anomalies).

### B. Sector Rotation
- **Economic Rationale**: Capital rotates predictably between Defensive (Consumer), Cyclical (Energy/Mining), and Financials based on macro cycles.
- **Expected Holding Period**: 1 to 3 months.
- **Historical Persistence**: High.
- **Crowding Risk**: Low.
- **Data Availability**: Good (Index values).
- **Implementation Complexity**: Medium.

### C. Relative Strength
- **Economic Rationale**: Stocks outperforming the IHSG during bear regimes will skyrocket when the market turns bull.
- **Expected Holding Period**: 10 to 30 days.
- **Historical Persistence**: High.
- **Crowding Risk**: Low.
- **Data Availability**: Perfect.
- **Implementation Complexity**: Low.

---

## 4. News Alpha Factors

### A. Earnings Sentiment & Corporate Actions
- **Economic Rationale**: LLMs can parse context (guidance, tone) faster and more accurately than retail investors.
- **Expected Holding Period**: 1 to 5 days.
- **Historical Persistence**: Untested on IDX (Historically manual).
- **Crowding Risk**: Very Low (High barrier to entry in Indonesian language NLP).
- **Data Availability**: Medium (Requires scraping Kontan, Bisnis, CNBC Indo).
- **Implementation Complexity**: Very High (Requires robust NLP pipelines and LLM context limits).

---

## 5. Macro Alpha Factors

### A. Interest Rates (BI Rate, USDIDR)
- **Economic Rationale**: High rates compress valuations; Weak IDR hurts importers but helps commodity exporters.
- **Expected Holding Period**: 1 to 6 months.
- **Historical Persistence**: High.
- **Crowding Risk**: High.
- **Data Availability**: Perfect (Monthly/Daily).
- **Implementation Complexity**: Low.

### B. Commodity Prices (Coal, Nickel, Oil)
- **Economic Rationale**: IDX is heavily commodity-weighted. Newcastle Coal or LME Nickel prices directly lead corporate earnings.
- **Expected Holding Period**: 10 to 60 days.
- **Historical Persistence**: High.
- **Crowding Risk**: High.
- **Data Availability**: Medium (Requires futures pricing APIs).
- **Implementation Complexity**: Medium.

---

## 6. Alpha Ranking Matrix

| Factor Group | Specific Factor | Expected Alpha Score (1-10) | Implementation Complexity | Crowding Risk | Validation Method |
|--------------|-----------------|-----------------------------|---------------------------|---------------|-------------------|
| **Market Structure** | Foreign Flow | 9.0 | High | Medium | Spearman Rank IC |
| **Market Structure** | Sector Relative Strength | 8.0 | Low | Low | Long/Short Quintile Spread |
| **Fundamental** | PBV & ROE (Banks) | 7.5 | Medium | Medium | Decile Sort Returns |
| **Macro** | Coal & Nickel Futures | 7.0 | Medium | High | Lead-Lag Correlation |
| **News** | Earnings Sentiment (LLM) | 8.5 | Very High | Very Low | Event Study Analysis |
| **Technical** | Volatility Breakout | 6.5 | Medium | Low | Walk-Forward Backtest |
| **Technical** | RSI Mean Reversion | 4.0 | Low | High | Walk-Forward Backtest |

---

## 7. Prioritized Research Roadmap

### Phase 1: The "Low Hanging Fruit" (High Alpha, Low/Medium Complexity)
*Target Completion: Weeks 1-2*
1. **Foreign Flow Analysis**: Establish the correlation between net foreign volume and T+5 returns.
2. **Sector Relative Strength**: Rank LQ45 stocks against IHSG.
3. **Coal/Nickel Futures Lead-Lag**: Validate if commodity spot prices predict IDX mining stock moves at T+1 to T+5.

### Phase 2: Fundamental & Volatility Baselines (Medium Complexity)
*Target Completion: Weeks 3-4*
1. **Value + Quality Composite**: Combine PBV and ROE specifically for the IDXFINANCE sector.
2. **Volatility Breakout**: Test ATR expansion combined with Volume spikes.

### Phase 3: The "Moat" (High Alpha, Very High Complexity)
*Target Completion: Weeks 5-6*
1. **Indonesian NLP Earnings Sentiment**: Prompt engineer LLMs to score local news announcements and evaluate T+1 gap-ups.

---

## 8. Kill Criteria (For Individual Factors)

A specific alpha factor MUST be discarded from the ensemble if:
1. **IC < 0.02**: The Spearman Rank Information Coefficient against forward returns is indistinguishable from noise.
2. **Negative Monotonicity**: The top decile of the factor does not consistently outperform the bottom decile.
3. **High Turnover Decay**: The factor requires executing >3 trades a week per asset, causing the 0.15% commission to consume all theoretical alpha.
4. **Data Leakage**: The factor is reliant on fundamental data that wasn't actually publicly available on the timestamp tested (e.g., Q1 earnings actually published in May, but tested as if known in March).
