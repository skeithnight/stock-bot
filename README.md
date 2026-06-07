# Stock Bot Platform

## Status

**Foundation Milestone Complete**  
**Current Phase:** Production Readiness Validation

---

## Overview
Stock Bot is a mathematically rigorous, distributed quantitative research and execution platform. The system is designed to compute cryptographically reproducible DAGs (Directed Acyclic Graphs) of financial datasets, alpha signals, and strategy evaluations. 

We have explicitly rejected generic workflow engines and speculative AI-agent bloat. Instead, the platform is built on hyper-efficient SQL-native coordination, atomic file staging, and strict capability contracts.

---

## Foundation Milestone Summary
The `v0.1.0` Foundation release marks the completion of Sprints 10.13 through 10.17. 

**What was built:** The core execution, dependency, and discovery infrastructure. 
**Why it matters:** Execution is completely automated. Distributed workers autonomously pull jobs via optimistic database locking (`SKIP LOCKED`), instantly promote dependencies via recursive CTEs, and record exact retry histories separated from immutable artifact outcomes.
**Current Capabilities:** The platform can orchestrate and resolve complex dependency graphs across Datasets, Signals, and Evaluations with zero operator intervention.

---

## Architecture Overview

The platform operates across five tightly coupled, highly observed layers:

1. **Capability Engine:** Defines the explicit schema and deterministic logic for Datasets, Signals, and Evaluations. Owns the mathematical correctness of computations.
2. **Execution Orchestration:** Automatically resolves the dependency DAG, manages worker-pull queues, and handles failure cascades. Owns distributed concurrency and state promotion.
3. **Provider Layer:** Abstracts external data ingestion (e.g., market data APIs). Enforces strict circuit breakers, selection policies, and data normalizations. Owns external stability.
4. **Artifact Registry:** The immutable, cryptographic source of truth for all computed outcomes and lineage edges. Owns storage paths, spec hashes, and dependency storage.
5. **Operations Console:** The unified observability layer tracking worker heartbeats, execution queues, and system bottlenecks. Owns infrastructure visibility.

---

## Roadmap

### Completed Foundation
- [x] **Sprint 10.13** Capability Engine
- [x] **Sprint 10.14** Provider Abstraction Layer
- [x] **Sprint 10.15** Discovery Layer
- [x] **Sprint 10.16** Operations Console Backend
- [x] **Sprint 10.17** Execution Orchestration Engine

### Current Phase
- [ ] **Sprint 10.18** Reliability Validation
- [ ] **Sprint 10.19** Scalability Validation
- [ ] **Sprint 10.20** Deployment Readiness

### Future Evolution
- Research Pipeline
- Analysis Strategy Layer
- AI Researcher
- Paper Trading
- Portfolio Agents
- Risk Agents
- CIO Agent

---

## Release Metadata
- **Version**: `v0.1.0`
- **Tag**: `v0.1.0-foundation`
- **Release Name**: Foundation Milestone

---

## Documentation Links
- [Architecture Overview](docs/architecture/foundation-overview.md)
- [Provider Layer](docs/providers/provider-layer.md)
- [Operations Console](docs/operations/operations-console.md)
- [Execution Engine](docs/orchestration/execution-engine.md)
- [Detailed Roadmap](docs/roadmap/roadmap.md)
