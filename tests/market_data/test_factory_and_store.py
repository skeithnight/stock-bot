import pytest
import os
from unittest.mock import patch
import pandas as pd

from idx_alpha.market_data.factory import create_market_data_service
from idx_alpha.market_data.store import MarketDataStore
from idx_alpha.market_data.exceptions import CacheError

@patch.dict(os.environ, {"IDX_MARKET_DATA_DIR": "/tmp/test_idx_market"})
def test_create_market_data_service():
    service = create_market_data_service()
    assert service is not None
    assert service.store.base_path == "/tmp/test_idx_market"
    assert service.client.provider_id() == "yfinance"

def test_store_save_prices_exception(tmp_path):
    store = MarketDataStore(str(tmp_path))
    df = pd.DataFrame({"A": [1]})
    
    with patch("pandas.DataFrame.to_parquet", side_effect=Exception("mocked fail")):
        with pytest.raises(CacheError) as exc:
            store.save_prices("key", df)
        assert "mocked fail" in str(exc.value)

def test_store_load_prices_exception(tmp_path):
    store = MarketDataStore(str(tmp_path))
    df = pd.DataFrame({"A": [1]})
    store.save_prices("key123", df)
    
    with patch("pandas.read_parquet", side_effect=Exception("mocked load fail")):
        with pytest.raises(CacheError) as exc:
            store.load_prices("key123")
        assert "mocked load fail" in str(exc.value)
