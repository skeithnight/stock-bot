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
    result = operation.execute({"symbol": "AAPL"})
    assert result["symbol"] == "AAPL"
    assert len(result["data"]) > 0
    assert result["data"][0]["adjusted_close"] == 150.0
