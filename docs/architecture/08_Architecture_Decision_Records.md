# Architecture Decision Records (ADR)

## ADR 001: Event-Driven Architecture over Synchronous REST
- **Context**: The platform requires 10 distinct agents to collaborate on a single trading decision. Synchronous REST calls would create a fragile, tightly-coupled chain susceptible to cascading timeouts.
- **Decision**: Adopt a fully Event-Driven Architecture (EDAA) using Redis Streams.
- **Alternatives**: RabbitMQ, Kafka, gRPC.
- **Trade-offs**: Redis Streams lacks the robust long-term disk persistence of Kafka, but offers significantly lower operational overhead and latency for the MVP.
- **Risks**: Data loss if Redis nodes crash before XACK. Mitigated by AOF persistence and future Kafka migration plan.

## ADR 002: Separation of Risk and Portfolio Agents
- **Context**: Deciding how much to buy and whether it is safe to buy are logically intertwined but governance-wise distinct.
- **Decision**: Separate Portfolio optimization (maximizing returns) from Risk management (minimizing ruin). The Risk Agent acts as a hard firewall that can unilaterally veto the Portfolio Agent.
- **Alternatives**: Merge into a single "Trading Agent".
- **Trade-offs**: Adds an extra network hop (event propagation) to execution time.
- **Risks**: Latency introduced between signal generation and execution. Mitigated by running Risk/Portfolio on the same local network subset.

## ADR 003: Use of TimescaleDB for Market Data
- **Context**: We need to store millions of 1-minute and tick-level rows for backtesting and real-time inference.
- **Decision**: Use PostgreSQL with the TimescaleDB extension.
- **Alternatives**: InfluxDB, ClickHouse, raw PostgreSQL.
- **Trade-offs**: Heavier resource footprint than raw Postgres, but provides automatic time-bucketing, continuous aggregates, and seamless JOINs with relational data (portfolios, models).
- **Risks**: Database bloat over time. Mitigated by implementing a strict 3-month retention policy for tick data and archival to S3/Parquet.

## ADR 004: Decoupling Skills from Agents
- **Context**: Both the Quant Agent and the Market Intelligence Agent need to calculate technical indicators. Both the MLOps agent and Monitoring agent need to parse logs.
- **Decision**: Implement a decoupled "Skill Architecture" where abilities are injected into generic agents.
- **Alternatives**: Hardcode logic into the specific agent microservices.
- **Trade-offs**: Slightly more complex object-oriented design and dependency injection.
- **Risks**: Versioning conflicts if a shared skill is updated and breaks one agent while fixing another. Mitigated by strict Semantic Versioning of skills.
