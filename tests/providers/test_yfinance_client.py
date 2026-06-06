import pytest
from idx_alpha.providers.clients.yfinance_client import YFinanceClient
from idx_alpha.providers.models import ProviderStatus

def test_yfinance_client_id():
    client = YFinanceClient()
    assert client.provider_id() == "yfinance"

def test_yfinance_health():
    client = YFinanceClient()
    health = client.health()
    assert health.status == ProviderStatus.HEALTHY
