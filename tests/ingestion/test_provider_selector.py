import pytest
from idx_alpha.ingestion.providers.provider_selector import ProviderSelector
from idx_alpha.ingestion.models import ProvidersConfig, ProviderConfig
from idx_alpha.ingestion.strategies.strategy_idx import IdxV1Strategy
from idx_alpha.ingestion.strategies.strategy_yahoo import YahooFinanceStrategy
from idx_alpha.ingestion.exceptions import FatalProviderError

@pytest.fixture
def selector():
    p1 = ProviderConfig(name="idx", base_url="x", rate_limit_tps=1)
    p2 = ProviderConfig(name="yahoo", base_url="y", rate_limit_tps=1)
    conf = {"ohlcv": ProvidersConfig(primary=p1, secondary=p2)}
    return ProviderSelector(conf)

def test_get_primary(selector):
    config, strategy = selector.get_primary("ohlcv")
    assert config.name == "idx"
    assert isinstance(strategy, IdxV1Strategy)

def test_get_secondary(selector):
    config, strategy = selector.get_secondary("ohlcv")
    assert config.name == "yahoo"
    assert isinstance(strategy, YahooFinanceStrategy)

def test_missing_dataset(selector):
    with pytest.raises(KeyError):
        selector.get_primary("macro")

def test_secondary_missing_dataset(selector):
    with pytest.raises(KeyError):
        selector.get_secondary("macro")

def test_invalid_strategy_name():
    p1 = ProviderConfig(name="unknown", base_url="x", rate_limit_tps=1)
    conf = {"test": ProvidersConfig(primary=p1, secondary=p1)}
    sel = ProviderSelector(conf)
    with pytest.raises(FatalProviderError):
        sel.get_primary("test")
