# Engineering Execution Plan

**Project**: AI-Powered IDX Trading Intelligence Platform
**Target Audience**: Engineering Teams (Jira Import Ready)

## 1. Team Allocation

| Role | Responsibilities | Epic Ownership |
|------|------------------|----------------|
| **Principal Engineer** | Architecture oversight, ADRs, Code Review, Security. | All Epics |
| **Backend Engineers (x2)** | Agent orchestration, API dev, Event Bus (Redis), Skills. | Epic 2, Epic 5 |
| **Data Engineers (x2)** | TimescaleDB, Data pipelines, Feature Store, APIs. | Epic 1, Epic 3 |
| **MLOps Engineers (x1)** | Model Registry, CI/CD for models, Drift Detection. | Epic 4 |
| **AI Engineers (x2)** | Alpha factors, Ensemble models, Prompt engineering. | Epic 4, Epic 6 |
| **DevOps Engineers (x1)** | K8s clustering, Docker Compose, Terraform, Monitoring. | Epic 1, Epic 7 |

## 2. Project Scope Definitions

### MVP (Minimum Viable Product)
- **Goal**: End-to-end event flow proving agents can generate and execute a paper trade.
- **Scope**: Data Intelligence Agent (fetching price only), Quant Agent (basic MA crossover), Risk Agent (static sizing), Execution Agent (Paper trading). Redis Streams configured. TimescaleDB configured.

### Production v1
- **Goal**: Real-money ready infrastructure with full multi-factor scoring.
- **Scope**: All 10 Agents active. Full Feature Store. ML Ensembles deployed. Deep NLP for News Intelligence. Fully governed MLOps pipeline. Robust MCP server.

### Future v2
- **Goal**: Full autonomy and multi-asset capability.
- **Scope**: Kafka migration. Reinforcement Learning implementation. Auto-discovery of alpha factors. Live broker integration (FIX protocol).

## 3. Delivery Milestones & Critical Path

- **M1**: Infrastructure Ready (DevOps + Data).
- **M2**: Data Pipelines Active (Data).
- **M3**: Core Event Bus & Agent Base Classes (Backend). *[CRITICAL PATH]*
- **M4**: Paper Trading Engine & Risk Bounds (Backend).
- **M5**: ML Pipelines & Feature Store (Data + MLOps).
- **M6**: E2E Autonomous Loop (AI + Backend). *[CRITICAL PATH]*
- **M7**: MCP & Observability Complete (DevOps + Backend).

## 4. Project Roadmap (Jira Hierarchy)

### EPIC 1: Foundational Infrastructure (Data & DevOps)
- **Feature 1.1: Database Provisioning**
  - **Story 1.1.1**: Setup PostgreSQL + TimescaleDB. (Complexity: S)
    - *Task A*: Define Docker compose network.
    - *Task B*: Write initial Alembic migrations for `market_candles`.
    - *AC (Acceptance Criteria)*: DB accepts connections, partitioned hypertables exist.
  - **Story 1.1.2**: Deploy Redis for Event Bus. (Complexity: XS)
- **Feature 1.2: Base Project Structure**
  - **Story 1.2.1**: Implement BaseAgent class and CloudEvent Publisher/Consumer wrappers. (Complexity: M)
    - *Dependencies*: Redis deployment.
    - *AC*: Integration tests prove an agent can publish and consume a generic event with retries.

### EPIC 2: Core Trading & Execution (Backend)
- **Feature 2.1: Risk Agent Firewall**
  - **Story 2.1.1**: Implement Portfolio Constraint Checkers. (Complexity: M)
    - *AC*: Rejects trades breaching 10% max allocation.
  - **Story 2.1.2**: Implement VaR and Kelly Calculators. (Complexity: M)
- **Feature 2.2: Paper Execution Engine**
  - **Story 2.2.1**: Implement simulated order fills and PnL logging. (Complexity: S)
    - *AC*: Commission and taxes accurately deducted.

### EPIC 3: Data Intelligence Pipeline (Data)
- **Feature 3.1: API Ingestion**
  - **Story 3.1.1**: Fetch OHLCV data with fallback logic. (Complexity: M)
    - *AC*: Successfully falls back from Twelve Data to Finnhub on HTTP 429.
  - **Story 3.1.2**: Data Quality Engine (Anomaly detection). (Complexity: S)
- **Feature 3.2: Feature Store**
  - **Story 3.2.1**: Compute and persist online technical features (RSI, MACD). (Complexity: L)
    - *Dependencies*: Story 3.1.1.

### EPIC 4: ML Operations & Governance (MLOps)
- **Feature 4.1: Model Registry**
  - **Story 4.1.1**: Deploy MLFlow / Custom Model tracking schemas. (Complexity: M)
- **Feature 4.2: Drift Detection**
  - **Story 4.2.1**: Implement PSI calculation on incoming features vs training set. (Complexity: L)
    - *AC*: Emits `MLOps.Model.Drifted` if PSI > 0.2.

### EPIC 5: Intelligence Agents (Backend & AI)
- **Feature 5.1: LLM News Integration**
  - **Story 5.1.1**: Implement News Intelligence Agent. (Complexity: M)
    - *AC*: Accurately parses financial news and emits JSON sentiment via OpenAI.
- **Feature 5.2: Quant Agent**
  - **Story 5.2.1**: Implement Multi-Factor Scoring logic. (Complexity: M)
    - *Dependencies*: Stories 3.2.1, 5.1.1.
    - *AC*: Successfully generates a final score weighting 7 different data points.

### EPIC 6: Monitoring & MCP (DevOps & Backend)
- **Feature 6.1: FastMCP Server**
  - **Story 6.1.1**: Build the MCP API layer. (Complexity: M)
    - *AC*: Claude/LLM clients can successfully list and execute `get_portfolio_state`.
- **Feature 6.2: Observability**
  - **Story 6.2.1**: Instrument Prometheus metrics and Grafana Dashboards. (Complexity: L)
    - *AC*: Dashboard displays active agents, open positions, and event throughput.

## 5. Sprint Plan (2-Week Sprints)

- **Sprint 1 (Weeks 1-2)**: Epic 1 (Infrastructure) & Epic 3, Feature 3.1 (API Ingestion).
- **Sprint 2 (Weeks 3-4)**: Epic 1 (BaseAgent) & Epic 2 (Paper Trading & Risk).
- **Sprint 3 (Weeks 5-6)**: Epic 3 (Feature Store) & Epic 5 (Intelligence Agents).
- **Sprint 4 (Weeks 7-8)**: Epic 4 (MLOps) & Integration Testing (E2E Loop).
- **Sprint 5 (Weeks 9-10)**: Epic 6 (MCP & Observability) & Hardening.

## 6. Risk Matrix

| Risk | Probability | Impact | Mitigation Strategy |
|------|-------------|--------|---------------------|
| **Redis Event Bus Bottleneck** | Medium | High | Monitor Consumer Group lag. Prepare Kafka migration (v2) if throughput exceeds 10k/sec. |
| **Data Provider Rate Limits** | High | Medium | Data Agent fallback logic must be rigorously unit tested. Cache aggressive reads. |
| **Model Drift Silently Fails** | Low | Critical | Monitoring Agent MUST alert if Model accuracy updates haven't been written in 24h. |
| **Scope Creep in Factor Research** | High | Low | AI team is timeboxed. Push new alpha factors to v1.1 backlog. Stick to MVP factors. |
