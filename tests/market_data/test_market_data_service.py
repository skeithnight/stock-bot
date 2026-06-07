import pytest
import os
import tempfile
import pandas as pd
from unittest.mock import MagicMock

from idx_alpha.market_data.store import MarketDataStore
from idx_alpha.market_data.models import MarketDataRequest
from idx_alpha.market_data.service import MarketDataService
from idx_alpha.market_data.exceptions import VendorFetchError, DataValidationError, CacheError
from idx_alpha.providers.clients.yfinance_client import YFinanceClient

@pytest.fixture
def temp_store():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield MarketDataStore(base_path=temp_dir)

@pytest.fixture
def mock_client():
    client = MagicMock(spec=YFinanceClient)
    client.provider_id.return_value = "mock_provider"
    return client

@pytest.fixture
def service(temp_store, mock_client):
    return MarketDataService(store=temp_store, client=mock_client)

def test_market_data_request_hashing():
    req1 = MarketDataRequest("p1", "AAPL", "2020-01-01", "2020-01-05", "1d")
    req2 = MarketDataRequest("p1", "AAPL", "2020-01-01", "2020-01-05", "1d")
    req3 = MarketDataRequest("p1", "MSFT", "2020-01-01", "2020-01-05", "1d")
    
    assert req1.generate_cache_key() == req2.generate_cache_key()
    assert req1.generate_cache_key() != req3.generate_cache_key()

def test_service_standardize_columns(service):
    # Missing date -> Error
    with pytest.raises(DataValidationError):
        service._standardize_columns(pd.DataFrame({"close": [100.0]}))
        
    # Standard format via index
    df = pd.DataFrame({"Close": [100.0]}, index=pd.Index(["2020-01-01"], name="Date"))
    res = service._standardize_columns(df)
    assert "date" in res.columns
    assert "adjusted_close" in res.columns
    assert res.iloc[0]["adjusted_close"] == 100.0
    
    # Standard format via column
    df2 = pd.DataFrame({
        "Date": ["2020-01-01"],
        "Open": [90.0],
        "High": [110.0],
        "Low": [80.0],
        "Close": [100.0],
        "Adj Close": [95.0],
        "Volume": [1000]
    })
    res2 = service._standardize_columns(df2)
    assert res2.iloc[0]["open"] == 90.0
    assert res2.iloc[0]["adjusted_close"] == 95.0

def test_fetch_historical_prices_cache_miss(service, mock_client):
    mock_df = pd.DataFrame({
        "Date": ["2020-01-01"],
        "Close": [100.0]
    })
    mock_client.fetch_raw_historical_prices.return_value = mock_df
    
    res = service.fetch_historical_prices("AAPL", "2020-01-01", "2020-01-05")
    assert res.iloc[0]["close"] == 100.0
    mock_client.fetch_raw_historical_prices.assert_called_once()

def test_fetch_historical_prices_cache_hit(service, mock_client):
    # Seed cache
    cached_df = pd.DataFrame({"date": ["2020-01-01"], "close": [150.0], "open": [0.0], "high": [0.0], "low": [0.0], "adjusted_close": [150.0], "volume": [0.0]})
    req = MarketDataRequest("mock_provider", "AAPL", "2020-01-01", "2020-01-05", "1d")
    service.store.save_prices(req.generate_cache_key(), cached_df)
    
    res = service.fetch_historical_prices("AAPL", "2020-01-01", "2020-01-05")
    assert res.iloc[0]["close"] == 150.0
    # Should NOT hit network
    mock_client.fetch_raw_historical_prices.assert_not_called()

def test_fetch_historical_prices_vendor_error(service, mock_client):
    mock_client.fetch_raw_historical_prices.side_effect = Exception("API down")
    
    with pytest.raises(VendorFetchError):
        service.fetch_historical_prices("AAPL", "2020-01-01", "2020-01-05")

def test_fetch_historical_prices_empty_data(service, mock_client):
    mock_client.fetch_raw_historical_prices.return_value = pd.DataFrame()
    
    with pytest.raises(VendorFetchError):
        service.fetch_historical_prices("AAPL", "2020-01-01", "2020-01-05")

def test_store_cache_errors(temp_store):
    # Try to load invalid path
    # Actually just test load returns None
    assert temp_store.load_prices("missing_key") is None
    
    # Try to save invalid obj
    with pytest.raises(CacheError):
        temp_store.save_prices("bad_key", "not_a_dataframe")
