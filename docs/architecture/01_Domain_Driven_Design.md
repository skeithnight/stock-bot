# Domain-Driven Design (DDD) Specification

## 1. Bounded Contexts

The IDX Trading Intelligence Platform is divided into several Bounded Contexts, each with its own ubiquitous language, domain models, and strict boundaries.

1. **Market Intelligence Context**: Understands the external world (prices, macro data, news).
2. **Quantitative Research Context**: Discovers and validates alpha factors and strategies.
3. **Trading & Execution Context**: Translates signals into concrete broker orders.
4. **Risk & Portfolio Context**: Manages capital allocation, constraints, and exposure.
5. **MLOps Context**: Governs the lifecycle of ML models, training, and drift.
6. **Data & Feature Context**: Manages data quality, normalization, and feature storage.

## 2. Aggregates, Entities, and Value Objects

### A. Risk & Portfolio Context
- **Aggregate Root**: `Portfolio`
- **Entities**: `Position`, `CapitalAccount`
- **Value Objects**: `Money` (Currency + Amount), `AllocationPercentage`, `RiskLimits` (MaxVaR, MaxDrawdown, SectorExposure).

### B. Trading & Execution Context
- **Aggregate Root**: `Order`
- **Entities**: `Execution`, `SlippageReport`
- **Value Objects**: `Price`, `Quantity`, `OrderType` (Limit, Market, StopLoss).

### C. Market Intelligence Context
- **Aggregate Root**: `MarketRegime`
- **Entities**: `Sector`, `MacroIndicator`
- **Value Objects**: `RegimeType` (Bull/Bear/Sideways), `SentimentScore` (-1.0 to 1.0).

### D. MLOps Context
- **Aggregate Root**: `Model`
- **Entities**: `ModelVersion`, `TrainingRun`
- **Value Objects**: `ReputationScore` (0-100), `Hyperparameters`, `DriftMetric` (PSI, KL-Divergence).

## 3. Domain Events
Domain events represent state changes within the system that other bounded contexts care about.
- `PortfolioRebalanced`: Emitted when the portfolio target allocations change.
- `OrderFilled`: Emitted when an order executes successfully.
- `ModelDriftDetected`: Emitted when a model's PSI exceeds thresholds.
- `RegimeShifted`: Emitted when the MarketRegime changes (e.g., Sideways -> Bear).
- `AlphaFactorDiscovered`: Emitted when research validates a new factor.

## 4. Commands and Queries

### Commands (Change State)
- `PlaceOrder(symbol, side, quantity, limit_price)`
- `UpdateRiskLimits(max_var, max_exposure)`
- `PromoteModel(model_id)`
- `RebalancePortfolio(target_allocations)`

### Queries (Read State)
- `GetPortfolioState(portfolio_id)`
- `GetModelReputation(model_id)`
- `GetSectorRankings()`

## 5. Context Map
- **Trading Context** depends on **Risk Context** (Conformist: Execution cannot happen without Risk Approval).
- **Portfolio Context** consumes events from **Market Intelligence Context** (Customer/Supplier: Portfolio needs regime shifts to adjust beta exposure).
- **MLOps Context** operates as a shared kernel supplying models to the **Trading Context**.
