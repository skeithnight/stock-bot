from .celery_app import app
from .api_client import MultiProviderAPIClient
from .data_quality import DataQualityEngine
from stock_db.database import SessionLocal
from stock_db.models import Candle
from datetime import datetime

api_client = MultiProviderAPIClient()
quality_engine = DataQualityEngine()

@app.task(bind=True, max_retries=3)
def fetch_market_data(self, symbol: str):
    """
    Background task to fetch, clean, and store OHLCV data.
    """
    try:
        raw_data = api_client.fetch_ohlcv(symbol)
        clean_data = quality_engine.process(raw_data)
        
        db = SessionLocal()
        # Find stock id by symbol (simplified)
        stock_id = 1 # Assume 1 for testing
        
        for row in clean_data:
            dt = datetime.strptime(row["timestamp"], "%Y-%m-%d")
            candle = Candle(
                stock_id=stock_id,
                timestamp=dt,
                open=row["open"],
                high=row["high"],
                low=row["low"],
                close=row["close"],
                volume=row["volume"]
            )
            db.add(candle)
        db.commit()
        db.close()
        
        return {"status": "success", "symbol": symbol, "records_inserted": len(clean_data)}
    except Exception as exc:
        self.retry(exc=exc, countdown=60) # retry in 60s
