# MCP Tool Design

The Model Context Protocol (MCP) Server exposes system internals to LLMs and Autonomous Agents.

## 1. Complete MCP Tool Catalog

### A. Market Tools
- `get_market_regime()`: Returns current Bull/Bear state.
- `get_sector_flow()`: Returns top 3 inflowing and outflowing sectors.

### B. Research & Model Tools
- `run_backtest(strategy_name, start_date, end_date)`: Triggers historical backtest.
- `get_model_reputation(model_name)`: Returns rolling accuracy, Sharpe, and PSI drift scores.
- `force_retrain_model(model_name)`: Spawns an MLOps Agent task to retrain on recent data.

### C. Portfolio & Risk Tools
- `get_portfolio_state()`: Returns current capital, positions, and total PnL.
- `get_var()`: Returns current 95% and 99% Value at Risk.
- `adjust_risk_limits(max_var, max_drawdown)`: Updates global risk parameters.

### D. Execution & Monitoring Tools
- `get_open_orders()`: Lists unfilled orders.
- `cancel_all_orders()`: Emergency kill switch for execution.
- `get_dlq_status()`: Returns count of messages in Dead Letter Queues.
- `system_halt()`: Triggers `System.EmergencyHalt` event.

## 2. Input/Output Schemas
*Example: `adjust_risk_limits`*
- **Input JSON Schema**:
  ```json
  {
    "max_var": {"type": "number", "description": "Maximum allowed VaR percentage (e.g. 0.02 for 2%)"},
    "max_drawdown": {"type": "number", "description": "Maximum allowed portfolio drawdown (e.g. 0.15 for 15%)"}
  }
  ```
- **Output JSON Schema**:
  ```json
  {
    "status": {"type": "string"},
    "previous_limits": {"type": "object"},
    "new_limits": {"type": "object"}
  }
  ```

## 3. Authorization Model
The MCP Server implements Role-Based Access Control (RBAC) via JWTs.
- **Role: ReadOnly**: Can query state (e.g., `get_portfolio_state`, `get_model_reputation`).
- **Role: Trader**: Can trigger research, backtests, and standard operations.
- **Role: Admin**: Can execute dangerous commands (`system_halt`, `cancel_all_orders`, `adjust_risk_limits`).

## 4. Agent Access Matrix
Agents connecting to the MCP server are assigned specific roles:
- **Monitoring Agent**: Admin (needs ability to `system_halt`).
- **Research Agent**: Trader (needs ability to `run_backtest`).
- **General LLM Chat**: ReadOnly (default) unless explicitly elevated by the human user.
