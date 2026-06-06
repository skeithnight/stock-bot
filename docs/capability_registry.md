# Capability Registry

## Architecture
The Capability Registry manages dynamic metadata for execution modules in `idx_alpha`. 
Instead of a database, it uses a multi-file YAML discovery system inside `idx_alpha/capabilities/definitions/`.

## Discovery Flow
At startup, FastAPI and Celery initialize the `CapabilityRegistry` singleton which performs:
1. Recursive `.yaml` sweep
2. Pydantic schema validation
3. In-memory caching
4. Observability metric emission

## YAML Example
```yaml
capability_id: market.price.historical
version: 1.0.0
category: market_data
lifecycle: active

ownership:
  team: quantitative_research
  maintainer: qa_automation

ai_discovery:
  description: "Fetches historical daily adjusted close prices for a given equity symbol."
  context: "Use for volatility calculations. Do not use for intraday latency logic."
  examples:
    - input: {"symbol": "AAPL", "start": "2023-01-01", "end": "2023-12-31"}

execution:
  timeout_seconds: 30
  retry_policy: exponential_backoff
  max_retries: 3
  idempotent: true

routing:
  strategy: fallback
  providers:
    - id: polygon
      tier: primary
    - id: yfinance
      tier: secondary

inputs_schema:
  type: object
  properties:
    symbol: { type: string }
    start: { type: string, format: date }
  required: [symbol, start]

outputs_schema:
  type: array
  items:
    type: object
```

## Versioning Rules
Capabilities are versioned strictly using Semantic Versioning. 
`capability_id` is kept strictly decoupled from `version`. 
The registry handles coexistence of multiple versions in memory simultaneously.

## Lifecycle Rules
- `draft`: In development.
- `experimental`: Alpha/Beta testing.
- `active`: Production grade.
- `deprecated`: Supported, but flags warnings.
- `removed`: No longer executable.

## Future Integration Points
- **Sprint 10.2**: Providers will be matched dynamically via the `RoutingMetadata`.
- **Sprint 10.3**: `CapabilityEngine` will validate `inputs_schema` dynamically.
- **Sprint 11**: `AI Researcher` will map LLM functions to `ai_discovery` context blocks.
