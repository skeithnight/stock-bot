from typing import Dict, Any
from idx_alpha.operations.interfaces import OperationInterface
from idx_alpha.market_data.factory import create_market_data_service
import pandas as pd

class YFinanceHistoricalPriceOperation:
    __slots__ = ()

    def __init__(self, *args, **kwargs):
        pass

    @classmethod
    def capability_id(cls) -> str:
        return "market.price.historical"

    @classmethod
    def provider_id(cls) -> str:
        return "yfinance"

    def estimate_cost(self, inputs: Dict[str, Any]) -> float:
        return 0.0

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        symbol = inputs.get("symbol", "UNKNOWN")
        start = inputs.get("start", "2023-01-01")
        end = inputs.get("end", "2023-01-31")
        
        service = create_market_data_service()
        df = service.fetch_historical_prices(symbol, start, end)
        
        # Format date back to string for JSON serialization
        if "date" in df.columns:
            df["date"] = df["date"].dt.strftime("%Y-%m-%d")
            
        return {
            "symbol": symbol,
            "data": df.to_dict(orient="records")
        }
