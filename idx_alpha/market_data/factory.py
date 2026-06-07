import os

from idx_alpha.market_data.store import MarketDataStore
from idx_alpha.market_data.service import MarketDataService
from idx_alpha.providers.clients.yfinance_client import YFinanceClient

def create_market_data_service() -> MarketDataService:
    """Composition factory for MarketDataService."""
    base_path = os.environ.get("IDX_MARKET_DATA_DIR", "/tmp/idx_market_data")
    store = MarketDataStore(base_path)
    client = YFinanceClient()
    return MarketDataService(store, client)
