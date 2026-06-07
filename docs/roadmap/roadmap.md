# Stock Bot Roadmap

## Phase 1: The Foundation (Completed)
The goal of the Foundation Phase was to replace legacy ad-hoc scripts with a mathematically rigorous, distributed backend capable of managing cryptographic executions natively.

- [x] **Sprint 10.13: Capability Engine**
  - Standardized the definitions for Datasets, Signals, and Evaluations.
- [x] **Sprint 10.14: Provider Abstraction**
  - Decoupled research logic from market data vendors. Enforced strict Selection Policies and Health Proxies.
- [x] **Sprint 10.15: Discovery Layer**
  - Created REST APIs exposing capability schemas and metadata to future UI layers.
- [x] **Sprint 10.16: Operations Backend**
  - Implemented the Redis worker registry and the system observability endpoints.
- [x] **Sprint 10.17: Execution Orchestration**
  - Delivered the automated worker-pull queue, inline DAG promotion, and atomic file staging guarantees.

---

## Phase 2: Production Readiness Validation (Current)
Before introducing AI or autonomous workflows, the Foundation must be violently tested.

- [ ] **Sprint 10.18: Reliability Validation**
  - Chaos engineering tests targeting Redis disconnects, Postgres lock contention, and worker OOM crashes.
- [ ] **Sprint 10.19: Scalability Validation**
  - Simulating 100k+ edge DAG traversals to ensure SQL Recursive CTEs maintain sub-second latencies.
- [ ] **Sprint 10.20: Deployment Readiness**
  - Finalizing Dockerfiles, Kubernetes manifests, and environment injection for true multi-node deployments.

---

## Phase 3: AI & Research Evolution (Future Vision)
With a bulletproof orchestration foundation, the platform will pivot back to trading intelligence and autonomous research.

- **Research Pipeline**
  - Complex hyperparameter sweeps scaling massively across the worker fleet.
- **Analysis Strategy Layer**
  - Aggregation of evaluation results into cohesive trading strategies.
- **AI Researcher**
  - A Large Language Model integrated agent capable of hypothesizing signals and autonomously queueing execution graphs.
- **Paper Trading**
  - Connecting the execution layer to broker APIs using the Provider Abstraction patterns.
- **Multi-Agent Runtime**
  - Introducing autonomous Portfolio Agents, Risk Agents, and a CIO Agent to govern strategy allocation.
