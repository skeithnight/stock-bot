# Architecture Consistency Audit Report

**Review Board**: Principal Architecture Review Board
**Project**: AI-Powered IDX Trading Intelligence Platform
**Date**: 2026-06-04

## 1. Executive Summary
The architecture blueprint provides a robust foundational vision for transitioning the IDX platform to a fully Event-Driven Agentic Architecture (EDAA). The separation of concerns between Risk, Portfolio, and Execution is excellent, creating a fail-safe firewall against rogue AI behavior. However, the cross-document audit revealed significant gaps in database mapping, event catalog completeness, and MLOps storage consistency. The architecture is sound in principle but requires reconciliation before engineering implementation can begin safely.

## 2. Architecture Readiness Score
**Score: 72/100** (Conditionally Ready pending fixes)

## 3. Critical Issues
- **Unmapped Domain Entities**: The `01_Domain` specifies Entities like `Sector`, `MacroIndicator`, and `CapitalAccount`. However, `02_Database` omits tables for these entities. Where is macro data stored?
- **Event Catalog Mismatch**: `01_Domain` lists events like `PortfolioRebalanced` and `OrderFilled`, but `03_Event_Architecture` and `05_Agent_Interaction_Matrix` use different naming conventions (`Portfolio.RebalanceRequested`, `Execution.OrderFilled`) and omit `AlphaFactorDiscovered` entirely.
- **Missing Feature Store Persistence**: `01_Domain` and `08_ADR` reference a Feature Store for ML, but `02_Database_Design` lacks any tables/schemas for offline feature storage or lineage tracking.

## 4. High Priority Issues
- **Orphan Entities**: `01_Domain` defines `SlippageReport` as an Entity under Execution, but there is no mechanism to persist it in `02_Database_Design` and no event triggers downstream consumption of slippage data.
- **Skill Completeness**: `06_Skill_System_Specification` outlines the architecture but fails to explicitly map the 14 required skill groups (e.g., `macro-analysis-skill`, `backtesting-skill`) to their dependent Agents.
- **Service-to-Service Auth Gaps**: `04_MCP_Tool_Design` covers external JWT RBAC, but the blueprint lacks a concrete specification for internal service-to-service authentication (e.g., how the MLOps agent securely pushes models to the Registry).

## 5. Medium Priority Issues
- **Incomplete Topic Design**: Event topics defined in `03_Event` (`Market.Price.Tick`) do not cover the full lifecycle of data enrichment (e.g., News parsing, Fundamental data syncs).
- **Hardcoded Schema Definitions**: `07_Service_Contract` defines a unified OHLCV schema, but ignores the schema definitions required for Alternative Data (News, Fundamentals).
- **Missing DLQ Resolution**: While DLQs are monitored by the Monitoring Agent, there is no documented command/process for replaying or discarding dead letters.

## 6. Low Priority Issues
- **Agent Interaction Omissions**: The Data Intelligence Agent is shown emitting `Data.Tick.Received`, but the interaction matrix skips how `News Intelligence Agent` fits into the real-time event choreography.
- **Terminology Drift**: The term "Quant Agent" in `05_Agent_Matrix` refers to the "Quant Research Agent" defined in the initial spec. Naming must be rigorously standardized.

## 7. Missing Components
- **Data Catalog/Dictionary**: No centralized definition of what fields exist in the Feature Store.
- **Secret Rotation Strategy**: `08_ADR` mentions HashiCorp Vault, but the architecture lacks a rotation policy for external API keys (Twelve Data, OpenAI).
- **Offline ML Training DB**: No clear separation between the OLTP trading database and the OLAP/Data Warehouse required for deep reinforcement learning or heavy XGBoost retraining.

## 8. Overengineered Components
- **TimescaleDB for Audit Logs**: While Timescale is excellent for `market_candles`, storing JSONB `audit_logs` in the same hypertable infrastructure might be overkill compared to standard Postgres partitions or a dedicated log sink like Loki/Elasticsearch.

## 9. Recommended Simplifications
- **Consolidate Risk and Portfolio DBs**: Instead of complex event-sourcing for standard portfolio checks, rely on atomic SQL transactions for balance locks to prevent race conditions during execution.
- **Standardize Event Naming**: Enforce a strict `[Domain].[Aggregate].[PastTenseVerb]` format (e.g., `Risk.Limits.Updated`) universally across all docs.

## 10. Recommended Additions
- **State Machine Definition**: Add a formal state machine diagram for the `Order` aggregate (Pending -> Approved -> Routed -> Filled/Partial/Cancelled).
- **Feature Store Contract**: Add a specific schema contract for retrieving time-aligned ML features to prevent data leakage during backtesting.

## 11. Implementation Readiness Assessment
The blueprint is **NOT READY** for immediate coding. If handed to engineering today, the database team will build a schema that cannot support the Quant team's feature store, and the backend team will build event consumers that mismatch the publishers' topics. 

## 12. Final Go / No-Go Decision
**NO-GO**. A short reconciliation phase is required.

## 13. Recommended Implementation Order
Once the gaps are reconciled, implementation must strictly follow this dependency graph:
1. **Infrastructure Foundation**: Postgres, Redis, Prometheus/Grafana, Vault.
2. **Event Bus Core**: Redis Streams queues, Base Agent Consumer/Publisher classes, DLQ setup.
3. **Skill System**: Base classes, validation layers, tool wrappers.
4. **Data Intelligence Agent**: Connecting APIs, normalizing schemas, storing tick data.
5. **Market & News Agents**: Consuming data, producing intelligence events.
6. **Risk & Execution Agents**: Building the safety firewall and paper trading execution.
7. **Portfolio & Quant Agents**: Generating signals and sizing targets.
8. **MLOps & Research Agents**: Model training, drift detection, backtesting.
9. **MCP Server**: Exposing the entire ecosystem to LLM/human oversight.
