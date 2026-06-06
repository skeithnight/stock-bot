from mcp.server.fastmcp import FastMCP
import httpx
from stock_db.database import SessionLocal
from stock_db.models import Trade, ModelReputation
from sqlalchemy import func

# Initialize FastMCP server
mcp = FastMCP("stock-mcp")

@mcp.tool()
def get_portfolio_status() -> str:
    """Returns the current portfolio status including capital and open trades."""
    db = SessionLocal()
    try:
        open_trades = db.query(Trade).filter(Trade.status == "OPEN").count()
        total_pnl = db.query(func.sum(Trade.pnl)).scalar() or 0.0
        return f"Portfolio Status:\nOpen Positions: {open_trades}\nTotal PnL: {total_pnl}"
    except Exception as e:
        return f"Failed to fetch portfolio: {str(e)}"
    finally:
        db.close()

@mcp.tool()
def get_recent_trades(limit: int = 5) -> str:
    """Fetches the most recent trades from the database."""
    db = SessionLocal()
    try:
        trades = db.query(Trade).order_by(Trade.timestamp.desc()).limit(limit).all()
        if not trades:
            return "No recent trades found."
        
        result = "Recent Trades:\n"
        for t in trades:
            result += f"- {t.timestamp.strftime('%Y-%m-%d %H:%M')}: {t.side} at {t.price} (Qty: {t.quantity}) Status: {t.status}\n"
        return result
    except Exception as e:
        return f"Failed to fetch trades: {str(e)}"
    finally:
        db.close()

@mcp.tool()
def get_model_reputation() -> str:
    """Fetches the current reputation and accuracy scores of the ML ensemble models."""
    db = SessionLocal()
    try:
        models = db.query(ModelReputation).all()
        if not models:
            return "No models found in the database."
            
        result = "Model Reputations:\n"
        for m in models:
            active_status = "Active" if m.is_active else "Inactive"
            result += f"- {m.model_name} | Score: {m.score}/100 | Accuracy: {m.accuracy}% | {active_status}\n"
        return result
    except Exception as e:
        return f"Failed to fetch model reputation: {str(e)}"
    finally:
        db.close()

@mcp.tool()
def trigger_stock_analysis(symbol: str) -> str:
    """
    Calls the stock-bot core API to run a real-time analysis on a specific symbol.
    """
    try:
        # Assuming stock-bot is running on port 8000 internally
        response = httpx.post(f"http://stock-bot:8000/analyze?symbol={symbol}")
        response.raise_for_status()
        data = response.json()
        analysis = data.get("analysis", {})
        
        return (
            f"Analysis for {symbol}:\n"
            f"Action: {analysis.get('action')}\n"
            f"Score: {analysis.get('score')}/100\n"
            f"Breakdown: {analysis.get('breakdown')}"
        )
    except Exception as e:
        return f"Failed to trigger analysis for {symbol}: {str(e)}"

if __name__ == "__main__":
    # Start the MCP server using stdin/stdout transport
    mcp.run()
