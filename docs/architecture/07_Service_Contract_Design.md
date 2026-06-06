# Service Contract Design

This document defines the schema contracts for APIs and Events across the platform.

## 1. Internal APIs (gRPC / FastAPI)
While most communication is event-driven, synchronous RPC is used when immediate validation is required (e.g., UI dashboards querying current state).

### `GET /api/v1/portfolio/state`
**Response (200 OK)**
```json
{
  "portfolio_id": "uuid",
  "total_capital": 105000000.0,
  "free_margin": 25000000.0,
  "positions": [
    {"symbol": "BBCA", "sector": "IDXFINANCE", "value": 40000000.0, "pnl_pct": 5.2}
  ],
  "risk_metrics": {
    "current_var_95": 1200000.0,
    "beta_to_ihsg": 1.1
  }
}
```

## 2. External APIs
The system interacts with external providers (Twelve Data, Finnhub). The Data Intelligence Agent abstracts these behind a unified internal schema.

### Standardized OHLCV Output Schema
No matter the external provider, the Data Agent normalizes output to:
```json
{
  "symbol": "string",
  "timestamp": "iso8601",
  "open": "number",
  "high": "number",
  "low": "number",
  "close": "number",
  "volume": "integer",
  "provider": "string"
}
```

## 3. OpenAPI Specifications
All FastAPI services (`stock-bot`, `stock-risk-engine`, `stock-llm`) automatically generate OpenAPI 3.0 (Swagger) documentation at `/docs`.
- The `stock-mcp` server exposes its tool catalog via the MCP JSON-RPC protocol, which clients (like Claude/Gemini desktop apps) natively parse to understand input/output schemas.
