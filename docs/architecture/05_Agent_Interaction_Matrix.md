# Agent-to-Agent Interaction Matrix

This matrix defines the choreography and dependencies between autonomous agents in the platform. Agents DO NOT call each other directly via synchronous APIs; all interaction is event-driven via the Event Bus.

## 1. Interaction Matrix & Triggers

| Source Agent | Emitted Event | Target Agent(s) | Target Action |
|--------------|---------------|-----------------|---------------|
| **Data Agent** | `Data.Tick.Received` | Market Agent, Quant Agent | Update technical/macro state. |
| **Market Agent** | `Intelligence.Regime.Changed`| Portfolio Agent, Risk Agent | Adjust beta targets; tighten/loosen VaR limits. |
| **Quant Agent** | `Signal.TradingSignal.Generated`| Portfolio Agent, Risk Agent | Formulate target portfolio allocation; size the trade. |
| **Portfolio Agent** | `Portfolio.RebalanceRequested`| Risk Agent | Veto or approve proposed allocations based on constraints. |
| **Risk Agent** | `Risk.Trade.Approved` | Execution Agent | Route the order to the broker/paper trading engine. |
| **Execution Agent**| `Execution.OrderFilled` | MLOps Agent, Portfolio Agent | Log actual execution price for ML slippage tracking; update capital. |
| **MLOps Agent** | `Model.Drift.Detected` | Quant Agent, Monitoring Agent | Halt trading for that specific model; alert human engineers. |
| **Monitoring Agent**| `System.EmergencyHalt` | ALL AGENTS | Cease all trading and event processing immediately. |

## 2. Dependency Graph
- **Layer 1 (Foundational)**: Data Intelligence Agent (Provides oxygen to the system).
- **Layer 2 (Analytical)**: Market Intelligence Agent, Quant Research Agent, News Agent (Consume Data).
- **Layer 3 (Decision)**: Portfolio Agent (Consumes Layer 2).
- **Layer 4 (Governance)**: Risk Agent, MLOps Agent (Vetoes and modulates Layer 3).
- **Layer 5 (Action)**: Execution Agent (Consumes Layer 4).
- **Layer 6 (Oversight)**: Monitoring Agent (Watches all layers).

## 3. Failure Propagation Analysis
- **If Data Agent Fails**: Stale data triggers Circuit Breaker in Risk Agent -> Halts Trading.
- **If Risk Agent Fails**: Portfolio Agent's rebalance requests timeout -> Fail-Closed (No trades executed).
- **If Execution Agent Fails**: Orders remain in OPEN state -> Monitoring Agent detects SLA breach -> Halts Trading.
- **If News Agent Fails**: Quant Agent proceeds with degraded confidence (News factor = 0) -> Risk Agent reduces Kelly fraction due to missing data.
