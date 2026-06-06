# Event-Driven Architecture Specification

## 1. Topic Naming Convention
Topics follow the domain hierarchy: `<Domain>.<Entity>.<Action>`
Example: `Signal.TradingSignal.Generated`, `Risk.Limits.Updated`

## 2. Event Catalog
| Topic | Publisher | Consumer(s) | Description |
|-------|-----------|-------------|-------------|
| `Market.Price.Tick` | Data Agent | Market Agent, Execution Agent | Real-time price updates |
| `Intelligence.Regime.Changed` | Market Agent | Portfolio Agent, Risk Agent | Market shifted (e.g., Bull to Bear) |
| `Signal.TradingSignal.Generated` | Quant Agent | Risk Agent | A new BUY/SELL signal is formulated |
| `Risk.Trade.Approved` | Risk Agent | Execution Agent | Risk has vetted and sized the trade |
| `Model.Drift.Detected` | Monitoring Agent | MLOps Agent | Feature/Concept drift threshold breached |

## 3. Event Schemas (CloudEvents Standard)
All events MUST adhere to the CloudEvents JSON format.
```json
{
  "specversion": "1.0",
  "type": "Signal.TradingSignal.Generated",
  "source": "/agents/quant-research",
  "id": "A234-1234-1234",
  "time": "2026-06-04T18:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "symbol": "BBCA",
    "action": "BUY",
    "confidence": 0.85,
    "horizon_days": 5
  }
}
```

## 4. Event Versioning
Version tags are appended to the event type.
e.g., `Signal.TradingSignal.Generated.v1` -> `Signal.TradingSignal.Generated.v2`.
Consumers must support both versions during a 30-day deprecation window.

## 5. Redis Streams Design
Currently utilizing Redis Streams (XADD, XREADGROUP).
- **Consumer Groups**: Each Agent type has its own consumer group (e.g., `cg_risk_agent`, `cg_portfolio_agent`). This allows horizontal scaling of agents (Agent instances compete for messages in the same group).
- **ACK Strategy**: Agents MUST explicitly XACK after successful processing.

## 6. Retry & Dead Letter Queue (DLQ) Strategy
- If an agent fails to process an event, the framework catches the exception and schedules a retry with exponential backoff: 1s -> 5s -> 30s.
- After 3 failures, the event is XACKed from the primary stream and XADDed to a special `DLQ.Events` stream.
- The Monitoring Agent listens to `DLQ.Events` and alerts engineering via Slack/PagerDuty.

## 7. Idempotency Design
Every agent maintains a Redis SET: `processed_events:<agent_id>`.
Before processing, it checks `EXISTS processed_events:<agent_id>:<event.id>`.
If it exists, the event is skipped and XACKed. The key expires after 24 hours to prevent memory bloat.

## 8. Future Kafka Migration Plan
When throughput exceeds 10,000 msg/sec or log retention > 7 days is required:
1. Replace `XADD` with Kafka Producer.
2. Replace `XREADGROUP` with Kafka Consumer Groups.
3. Redis SET idempotency remains identical.
4. CloudEvent schemas remain identical.
