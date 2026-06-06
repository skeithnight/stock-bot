from fastapi import FastAPI
from .scoring import MultiFactorScoringEngine
from .paper_trading import PaperTradingEngine
from prometheus_client import make_asgi_app, Counter

app = FastAPI(title="Stock Bot Core Engine")

# Add prometheus asgi middleware to route /metrics
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

trading_requests = Counter("trading_requests_total", "Total trading decision requests")

scoring_engine = MultiFactorScoringEngine()
trading_engine = PaperTradingEngine()

@app.get("/")
def health_check():
    return {"status": "ok", "service": "stock-bot"}

@app.post("/analyze")
def analyze_stock(symbol: str, mock_scores: dict = None):
    trading_requests.inc()
    
    if not mock_scores:
        mock_scores = {
            "technical": 85,
            "ml": 90,
            "fundamental": 60,
            "news": 75,
            "macro": 55,
            "sector": 80,
            "foreign_flow": 70
        }
        
    result = scoring_engine.calculate_final_score(mock_scores)
    return {
        "symbol": symbol,
        "analysis": result
    }

@app.post("/trade")
def execute_trade(symbol: str, side: str, price: float, quantity: float):
    result = trading_engine.execute_trade(symbol, side, price, quantity)
    return result
