import pytest
from idx_alpha.providers.clients.yfinance_client import YFinanceClient

def test_yfinance_client_is_stateless():
    client = YFinanceClient()
    
    with pytest.raises(AttributeError):
        client.cache = {}
        
    with pytest.raises(AttributeError):
        client.state = True
