# Complete Database Design

The primary persistence layer relies on **PostgreSQL (with TimescaleDB extension)** for OLTP and time-series data, and **Redis** for state caching and queues.

## 1. Table Definitions

### A. Time-Series Data (TimescaleDB Hypertable)
**Table: `market_candles`**
- `time` (TIMESTAMPTZ, NOT NULL)
- `symbol` (VARCHAR, NOT NULL)
- `open`, `high`, `low`, `close` (NUMERIC)
- `volume` (BIGINT)
- `provider_id` (INT)

### B. Portfolio & Execution
**Table: `portfolios`**
- `id` (UUID, PK)
- `capital` (NUMERIC)
- `updated_at` (TIMESTAMPTZ)

**Table: `positions`**
- `id` (UUID, PK)
- `portfolio_id` (UUID, FK)
- `symbol` (VARCHAR)
- `quantity` (NUMERIC)
- `average_price` (NUMERIC)

**Table: `orders`**
- `id` (UUID, PK)
- `symbol` (VARCHAR)
- `side` (VARCHAR) - BUY/SELL
- `status` (VARCHAR) - OPEN/FILLED/CANCELLED
- `created_at` (TIMESTAMPTZ)
- `filled_at` (TIMESTAMPTZ, NULL)

### C. MLOps & Governance
**Table: `model_registry`**
- `id` (UUID, PK)
- `name` (VARCHAR)
- `status` (VARCHAR) - CHAMPION/CHALLENGER/ARCHIVED
- `reputation_score` (NUMERIC)
- `accuracy` (NUMERIC)
- `updated_at` (TIMESTAMPTZ)

## 2. Index Strategy
- **`market_candles`**: Compound index on `(symbol, time DESC)`. TimescaleDB automatically indexes the `time` dimension.
- **`orders`**: Index on `(status, created_at)` for fast polling of open orders.
- **`positions`**: Index on `(portfolio_id, symbol)` for quick exposure lookups.

## 3. Partitioning & Time-Series Strategy
- `market_candles` is converted to a TimescaleDB hypertable partitioned by `time` with a chunk time interval of 1 month.
- `model_predictions` (storing every model's historical output) is partitioned by `time` (1 month chunks).

## 4. Audit Strategy (Event Sourcing / Append-Only)
**Table: `audit_logs`**
- `id` (UUID, PK)
- `aggregate_id` (UUID) - e.g., Portfolio ID
- `event_type` (VARCHAR) - e.g., "LimitsUpdated"
- `payload` (JSONB)
- `created_at` (TIMESTAMPTZ)
- *Constraint*: No UPDATE or DELETE allowed. Append only.

## 5. Data Retention Policy
- **Raw Tick Data**: 3 Months -> Then aggregated/archived to S3 (Parquet).
- **1-Minute OHLCV**: 1 Year -> Then archived to S3.
- **1-Day OHLCV**: Kept indefinitely in hot storage.
- **Audit Logs**: Kept indefinitely.
- **Model Predictions**: 6 Months -> Then aggregated into weekly performance metrics and archived.
