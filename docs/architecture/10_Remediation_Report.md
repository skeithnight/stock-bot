# Architecture Remediation Report

**Project**: AI-Powered IDX Trading Intelligence Platform
**Date**: 2026-06-04

## 1. Critical and High Priority Issues Analysis

### Issue ID: CRIT-001 (Unmapped Domain Entities)
1. **Affected Documents**: `01_Domain_Driven_Design.md`, `02_Database_Design.md`
2. **Root Cause Analysis**: The domain model defined entities for macro and sector data, but the database design only focused on core trading tables (candles, orders, portfolios), missing the persistence layer for alternative intelligence.
3. **Business Impact**: Sector rotation and macro analysis cannot function if their foundational data is not persisted.
4. **Technical Impact**: The Market Intelligence Agent will fail to store or retrieve historical regime state, leading to stateless, inaccurate analysis.
5. **Risk Level**: Critical
6. **Recommended Fix**: Add `sectors`, `macro_indicators`, and `capital_accounts` tables to `02_Database_Design.md`.
7. **Exact Sections That Must Be Updated**: Section 1.A (Time-Series Data) and 1.B (Portfolio) in `02_Database_Design.md`.
8. **Dependencies**: None.
9. **Estimated Complexity**: Low
10. **Implementation Risk**: Low
11. **Validation Criteria**: Every Entity in `01_Domain` must have a corresponding table in `02_Database`.

### Issue ID: CRIT-002 (Event Catalog Mismatch)
1. **Affected Documents**: `01_Domain_Driven_Design.md`, `03_Event_Driven_Architecture.md`, `05_Agent_Interaction_Matrix.md`
2. **Root Cause Analysis**: Lack of a centralized event dictionary during drafting led to inconsistent naming conventions (e.g., `OrderFilled` vs `Execution.OrderFilled`).
3. **Business Impact**: Delayed integration between agent teams; broken event routing.
4. **Technical Impact**: Consumers listening to `OrderFilled` will never receive `Execution.OrderFilled` from the publisher, causing catastrophic workflow breaks (e.g., execution completes but portfolio never updates).
5. **Risk Level**: Critical
6. **Recommended Fix**: Enforce strict `[Domain].[Aggregate].[PastTenseVerb]` naming universally. Update all docs to use the Canonical names.
7. **Exact Sections That Must Be Updated**: Section 3 in `01_Domain`, Section 2 in `03_Event`, Section 1 in `05_Agent_Matrix`.
8. **Dependencies**: None.
9. **Estimated Complexity**: Low (Search & Replace)
10. **Implementation Risk**: High (if missed, breaks system)
11. **Validation Criteria**: A single regex `^[A-Z][a-zA-Z]+\.[A-Z][a-zA-Z]+\.[A-Z][a-zA-Z]+$` matches all events across all documents.

### Issue ID: CRIT-003 (Missing Feature Store Persistence)
1. **Affected Documents**: `02_Database_Design.md`, `08_Architecture_Decision_Records.md`
2. **Root Cause Analysis**: The Feature Store was treated as an abstract concept in the domain rather than a concrete technical requirement requiring schemas.
3. **Business Impact**: Quant researchers cannot reliably backtest models without time-aligned, versioned feature data.
4. **Technical Impact**: ML pipelines will suffer from data leakage (look-ahead bias) if features are computed on the fly against raw updated databases.
5. **Risk Level**: Critical
6. **Recommended Fix**: Define explicit Feature Store tables (Online Redis hash schemas + Offline Postgres/Parquet schemas).
7. **Exact Sections That Must Be Updated**: Create a new Section 1.D in `02_Database_Design.md`.
8. **Dependencies**: Data engineering tooling definitions.
9. **Estimated Complexity**: High
10. **Implementation Risk**: Medium
11. **Validation Criteria**: Database design includes tables for feature metadata, values, and lineage.

### Issue ID: HIGH-001 (Orphan Slippage Entity)
1. **Affected Documents**: `01_Domain_Driven_Design.md`, `02_Database_Design.md`, `03_Event_Driven_Architecture.md`
2. **Root Cause Analysis**: `SlippageReport` was defined in the domain but forgotten in the database and event catalog.
3. **Business Impact**: Inability to track execution quality, leading to hidden costs and model inaccuracy.
4. **Technical Impact**: Data loss of execution metrics.
5. **Risk Level**: High
6. **Recommended Fix**: Add `slippage_reports` table and `Execution.Slippage.Calculated` event.
7. **Exact Sections That Must Be Updated**: Sec 1.B in `02_Database`, Sec 2 in `03_Event`.
8. **Dependencies**: `02_Database_Design.md` completion.
9. **Estimated Complexity**: Low
10. **Implementation Risk**: Low
11. **Validation Criteria**: `SlippageReport` mapped to DB and triggers an event.

### Issue ID: HIGH-002 (Skill Completeness Mapping)
1. **Affected Documents**: `05_Agent_Interaction_Matrix.md`, `06_Skill_System_Specification.md`
2. **Root Cause Analysis**: Skills were defined generically without an explicit mapping to which Agents depend on them.
3. **Business Impact**: Unclear ownership of skills.
4. **Technical Impact**: Potential duplication of effort (e.g., two agents implementing different fundamental analysis logic).
5. **Risk Level**: High
6. **Recommended Fix**: Create a strict Agent-to-Skill mapping table.
7. **Exact Sections That Must Be Updated**: Add Section 5 to `06_Skill_System_Specification`.
8. **Dependencies**: None.
9. **Estimated Complexity**: Medium
10. **Implementation Risk**: Low
11. **Validation Criteria**: Every one of the 14 skill groups is assigned to at least one Agent.

### Issue ID: HIGH-003 (Service-to-Service Auth Gaps)
1. **Affected Documents**: `04_MCP_Tool_Design.md`, `07_Service_Contract_Design.md`
2. **Root Cause Analysis**: Security design focused heavily on external MCP interactions, neglecting internal zero-trust boundaries.
3. **Business Impact**: Compliance violations.
4. **Technical Impact**: A compromised container could issue raw commands to the Execution Agent.
5. **Risk Level**: High
6. **Recommended Fix**: Define mTLS and internal JWT issuance for all service-to-service REST/gRPC calls.
7. **Exact Sections That Must Be Updated**: Add "Authentication Header" requirements to `07_Service_Contract_Design.md`.
8. **Dependencies**: None.
9. **Estimated Complexity**: Medium
10. **Implementation Risk**: Medium
11. **Validation Criteria**: API contracts specify required auth scopes.

---

## 2. Orphan Entities Table

| Entity | Bounded Context | Aggregate | Expected Table | Missing Mapping |
|--------|-----------------|-----------|----------------|-----------------|
| `CapitalAccount` | Risk & Portfolio | `Portfolio` | `capital_accounts` | Missing in `02_Database_Design.md` |
| `Sector` | Market Intelligence | `MarketRegime`| `sectors` | Missing in `02_Database_Design.md` |
| `MacroIndicator` | Market Intelligence | `MarketRegime`| `macro_indicators` | Missing in `02_Database_Design.md` |
| `SlippageReport` | Trading & Execution | `Order` | `slippage_reports` | Missing in `02_Database_Design.md` and `03_Event_Architecture.md` |

---

## 3. Event Terminology Drift Mapping

| Current Event Name (Inconsistent) | Conflicting Event Name | Canonical Event Name (Required) |
|-----------------------------------|------------------------|---------------------------------|
| `PortfolioRebalanced` | `Portfolio.RebalanceRequested` | `Portfolio.Allocation.Rebalanced` |
| `OrderFilled` | `Execution.OrderFilled` | `Execution.Order.Filled` |
| `ModelDriftDetected` | `Model.Drift.Detected` | `MLOps.Model.Drifted` |
| `RegimeShifted` | `Intelligence.Regime.Changed` | `Market.Regime.Shifted` |
| `AlphaFactorDiscovered` | N/A (Missing in Catalog) | `Research.Factor.Discovered` |
| `Data.Tick.Received` | N/A | `Data.Tick.Ingested` |

---

## 4. Feature Store Gaps

- **Missing Feature Types**: Explicit schemas for Technical (e.g. RSI_14), Fundamental (e.g. PBV_Trailing), Macro (e.g. BI_Rate_Change), and Sentiment (e.g. Daily_News_Score).
- **Missing Schemas**: No relational tables designed for feature metadata, feature groups, or the actual time-series vectors storing the float arrays.
- **Missing Ownership**: It is unclear whether the Data Intelligence Agent or Quant Research Agent owns the writes to the Feature Store.
- **Missing Storage Strategy**: Ambiguity between what is stored in Redis (online serving) vs PostgreSQL/Parquet (offline training).
- **Missing Versioning Strategy**: No mechanism to handle schema evolution of a feature (e.g., changing the calculation logic for a momentum indicator without breaking historical backtests).

---

## 5. Prioritized Remediation Roadmap

### Phase 1 (Critical) - Foundational Alignment
- **Tasks**:
  1. Resolve CRIT-002: Establish the Canonical Event Dictionary across all docs.
  2. Resolve CRIT-001: Define all orphan entity tables (`capital_accounts`, `sectors`, `macro_indicators`) in the DB design.
  3. Resolve CRIT-003: Design the comprehensive Feature Store schema and versioning strategy.
- **Estimated Effort**: 3 Engineering Days.

### Phase 2 (High) - Boundaries & Security
- **Tasks**:
  1. Resolve HIGH-002: Publish the definitive Agent-to-Skill mapping matrix.
  2. Resolve HIGH-003: Define mTLS and JWT service-to-service contracts.
  3. Resolve HIGH-001: Implement `SlippageReport` tracking in DB and Events.
- **Estimated Effort**: 2 Engineering Days.

### Phase 3 (Medium) - Operational Clarity
- **Tasks**:
  1. Define Dead Letter Queue replay/discard operational runbooks.
  2. Solidify alternative data (News/Fundamentals) API schemas.
  3. Add formal State Machine diagram for the `Order` aggregate.
- **Estimated Effort**: 1.5 Engineering Days.

---

## 6. Expected Readiness Score After Remediation

Upon completion of Phase 1, Phase 2, and Phase 3:
**Score: 98/100** (Ready for Implementation)
