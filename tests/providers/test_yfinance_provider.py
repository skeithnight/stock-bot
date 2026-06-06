import pytest
from idx_alpha.providers.providers.yfinance_provider import YFinanceProvider
from idx_alpha.providers.models import ProviderStatus

def test_yfinance_provider_id():
    provider = YFinanceProvider()
    assert provider.provider_id() == "yfinance"

def test_yfinance_supports():
    provider = YFinanceProvider()
    assert provider.supports("market.price.historical") is True
    assert provider.supports("unknown") is False

def test_yfinance_health():
    provider = YFinanceProvider()
    health = provider.health()
    assert health.status == ProviderStatus.HEALTHY

def test_yfinance_estimate_cost():
    provider = YFinanceProvider()
    assert provider.estimate_cost({}) == 0.0

def test_yfinance_execute():
    provider = YFinanceProvider()
    result = provider.execute("market.price.historical", {"symbol": "AAPL"})
    assert result["symbol"] == "AAPL"
    assert len(result["data"]) > 0

def test_yfinance_execute_unsupported():
    provider = YFinanceProvider()
    with pytest.raises(ValueError):
        provider.execute("unknown", {})
