# AI-Powered IDX Trading Intelligence Platform

## 1. Project Definition
The AI-Powered IDX Trading Intelligence Platform is a comprehensive, institutional-grade algorithmic trading infrastructure built specifically for the Indonesian Stock Exchange (IDX). It is designed to continuously monitor the LQ45 and IDX80 universes, ingest real-time market and alternative data, and generate trading signals using a hybrid Multi-Factor approach combining traditional Technical Analysis, modern Machine Learning Ensembles, and LLM-driven reasoning.

The system is fully containerized, distributed across microservices, and designed to survive rate limits, handle missing data, and automatically size positions based on strict risk criteria.

## 2. Technology Stack

### Core Architecture
- **Language**: Python 3.11
- **Orchestration**: Docker & Docker Compose
- **Web Framework**: FastAPI (for all synchronous APIs and microservices)

### Data & Messaging
- **Primary Database**: PostgreSQL 15 (Relational storage for stocks, trades, fundamentals, and model metrics)
- **Migrations**: Alembic
- **Message Broker & Cache**: Redis 7
- **Background Task Processing**: Celery (for data ingestion and offline training)

### Machine Learning & Analytics
- **Quantitative/Technical**: `ta` library, `pandas`, `numpy`, `scipy`
- **Machine Learning**: `xgboost`, `lightgbm`, `catboost`, `scikit-learn`
- **LLM Reasoning**: OpenAI API Integration (`gpt-4`)

### Observability & Monitoring
- **Metrics Scraping**: Prometheus
- **Dashboarding**: Grafana
- **Agentic Monitoring**: Model Context Protocol (FastMCP) for direct LLM system administration

## 3. Microservice Architecture

The platform is split into specialized, isolated microservices that communicate via HTTP APIs or Redis queues.

### 1. `stock-bot` (Core Decision Engine)
- The central brain of the platform.
- Houses the **Multi-Factor Scoring Engine** (combining Technical, Fundamental, ML, Macro, News, and Sector scores).
- Executes paper trades and logs PnL.

### 2. `stock-worker` (Data Intelligence Agent)
- Runs asynchronously via Celery and Redis.
- Manages API resilience by cycling through multiple data providers (Twelve Data, Finnhub, YFinance) based on dynamic health scores.
- Runs the **Data Quality Engine** to clean anomalies (e.g., missing candles, erroneous High/Low prices).

### 3. `stock-llm` (Reasoning Service)
- A dedicated FastAPI service interfacing with Large Language Models.
- Interprets numeric scores and technical contexts to generate human-readable trading explanations in real-time.

### 4. `stock-risk-engine` (Risk & Portfolio Manager)
- Standalone service strictly enforcing risk parameters.
- Calculates Historical Value at Risk (VaR), Expected Shortfall (CVaR), and the Kelly Criterion.
- Ensures the portfolio never breaches the `MAX_OPEN_POSITIONS` (5), `MAX_POSITION_SIZE` (10%), or `MAX_SECTOR_EXPOSURE` (30%) rules.

### 5. `stock-mcp` (Monitor Server)
- An MCP server exposing real-time monitoring tools directly to LLMs, allowing autonomous agents to query portfolio health, check recent trades, and evaluate ML model drift.

### 6. Observability Stack (`prometheus` & `grafana`)
- Scrapes `/metrics` endpoints across all FastAPI services to visualize API health, prediction accuracy, and worker status.

## 4. Service Flow

### A. Data Ingestion Flow (Background)
1. **Trigger**: Celery beat schedules `fetch_market_data` task.
2. **Fetch**: `MultiProviderAPIClient` attempts Twelve Data. If rate-limited, it falls back to Finnhub.
3. **Clean**: Raw data passes through `DataQualityEngine` to fix outliers.
4. **Persist**: Cleaned OHLCV data is committed to the PostgreSQL `candles` table.

### B. Trading Signal Flow (Real-Time)
1. **Trigger**: User or scheduler hits `POST /analyze?symbol=BBCA` on `stock-bot`.
2. **Factor Calculation**:
   - `ta_engine` calculates technical indicators (RSI, MACD, etc.).
   - `fundamental_engine` queries DB and computes health score.
   - `ensemble` ML models generate probability forecasts.
3. **Scoring**: `MultiFactorScoringEngine` weights the factors and produces a final score (0-100).
4. **LLM Reasoning**: `stock-bot` makes an internal HTTP call to `stock-llm` to get a human-readable explanation of the score.

### C. Execution & Risk Flow
1. **Validation**: If Score > 75 (BUY signal), the bot pings `stock-risk-engine`.
2. **Sizing**: Risk Engine calculates the Kelly fraction and checks portfolio constraints.
3. **Execution**: If constraints pass, the trade is sent to `PaperTradingEngine`.
4. **Logging**: The executed trade (with IDX taxes applied) is saved to the `trades` table.

## 5. Machine Learning Lifecycle
- **Labeling**: Target labels (BUY/HOLD/SELL) are dynamically generated based on a T+5 horizon.
- **Ensemble**: Predictions are a weighted average of models (e.g., XGBoost, LSTM). Weights are determined by a continuous `ModelReputation` score tracking historical accuracy.
- **Drift**: A `DriftDetector` monitors PSI/KL Divergence. If data distributions shift significantly, models scoring below 60 are automatically excluded from the ensemble until retrained.
