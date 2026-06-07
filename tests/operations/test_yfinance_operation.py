import pytest
from idx_alpha.providers.clients.yfinance_client import YFinanceClient
from idx_alpha.operations.implementations.yfinance_historical_price_operation import YFinanceHistoricalPriceOperation

def test_yfinance_operation_identifiers():
    assert YFinanceHistoricalPriceOperation.capability_id() == "market.price.historical"
    assert YFinanceHistoricalPriceOperation.provider_id() == "yfinance"

def test_yfinance_operation_cost():
    client = YFinanceClient()
    operation = YFinanceHistoricalPriceOperation(client)
    assert operation.estimate_cost({}) == 0.0

def test_yfinance_operation_execute():
    client = YFinanceClient()
    operation = YFinanceHistoricalPriceOperation(client)
    
    with pytest.MonkeyPatch.context() as m:
        # Mock the factory to return a dummy service
        from unittest.mock import MagicMock
        import pandas as pd
        
        mock_service = MagicMock()
        mock_df = pd.DataFrame({"date": [pd.Timestamp("2023-01-01")], "adjusted_close": [150.0]})
        mock_service.fetch_historical_prices.return_value = mock_df
        
        m.setattr("idx_alpha.operations.implementations.yfinance_historical_price_operation.create_market_data_service", lambda: mock_service)
        
        result = operation.execute({"symbol": "AAPL"})
        
        assert result["symbol"] == "AAPL"
        assert len(result["data"]) > 0
        assert result["data"][0]["adjusted_close"] == 150.0

