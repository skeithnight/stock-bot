import pytest
import pandas as pd
import datetime
from unittest.mock import Mock

from idx_alpha.providers.models import ProviderCapability, PriceHistoryRequest, ProviderMetadata, ProviderProvenance
from idx_alpha.providers.base import MarketDataProvider, enforce_canonical_contract
from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.policy import ProviderSelectionPolicy
from idx_alpha.providers.health import ProviderHealthProxy
from idx_alpha.providers.adapters.yahoo import YahooProviderAdapter
from idx_alpha.providers.exceptions import ProviderError, ProviderContractError

# --- Registry Tests ---
def test_provider_registry():
    registry = ProviderRegistry()
    adapter = YahooProviderAdapter()
    
    registry.register(adapter)
    
    with pytest.raises(ProviderError):
        registry.register(adapter)
        
    resolved = registry._resolve("yahoo")
    assert resolved.metadata.id == "yahoo"
    
    with pytest.raises(ProviderError):
        registry._resolve("unknown")
        
    matches = registry._resolve_by_capability(ProviderCapability.PRICE_HISTORY)
    assert len(matches) == 1
    assert matches[0].metadata.id == "yahoo"
    
    matches_none = registry._resolve_by_capability(ProviderCapability.FUNDAMENTALS)
    assert len(matches_none) == 0

# --- Policy Tests ---
def test_provider_selection_policy():
    registry = ProviderRegistry()
    adapter = YahooProviderAdapter()
    registry.register(adapter)
    
    rules = {ProviderCapability.PRICE_HISTORY: "yahoo"}
    policy = ProviderSelectionPolicy(registry, rules)
    
    resolved = policy.resolve(ProviderCapability.PRICE_HISTORY)
    assert resolved.metadata.id == "yahoo"
    
    with pytest.raises(ProviderError):
        policy.resolve(ProviderCapability.FUNDAMENTALS)
        
    assert policy.get_policy_rule(ProviderCapability.PRICE_HISTORY) == "ROUTED_PRICE_HISTORY_TO_yahoo"
    assert policy.get_policy_rule(ProviderCapability.FUNDAMENTALS) == "UNKNOWN_RULE"

def test_provider_selection_policy_invalid_capability():
    registry = ProviderRegistry()
    adapter = YahooProviderAdapter() # Only supports PRICE_HISTORY
    registry.register(adapter)
    
    rules = {ProviderCapability.FUNDAMENTALS: "yahoo"}
    policy = ProviderSelectionPolicy(registry, rules)
    
    with pytest.raises(ProviderError):
        policy.resolve(ProviderCapability.FUNDAMENTALS)

# --- Contract Validation Tests ---
def test_enforce_canonical_contract_success():
    @enforce_canonical_contract
    def mock_fetch(*args, **kwargs):
        dates = pd.date_range("2020-01-01", "2020-01-05", tz="UTC", name="timestamp")
        df = pd.DataFrame(index=dates)
        df["open"] = 1.0
        df["high"] = 2.0
        df["low"] = 0.5
        df["close"] = 1.5
        df["volume"] = 100.0
        df["adjusted_close"] = 1.5
        df["dividend_amount"] = 0.0
        df["split_ratio"] = 1.0
        return {"AAPL": df}
        
    res = mock_fetch()
    assert "AAPL" in res
    assert list(res["AAPL"].columns) == ["open", "high", "low", "close", "volume", "adjusted_close", "dividend_amount", "split_ratio"]

def test_enforce_canonical_contract_failures():
    # Not a dict
    @enforce_canonical_contract
    def mock_fetch_1(): return pd.DataFrame()
    with pytest.raises(ProviderContractError): mock_fetch_1()

    # Missing column
    @enforce_canonical_contract
    def mock_fetch_2(): 
        df = pd.DataFrame(index=pd.date_range("2020", periods=1, tz="UTC", name="timestamp"))
        df["open"] = 1.0 # missing others
        return {"AAPL": df}
    with pytest.raises(ProviderContractError, match="Missing required column"): mock_fetch_2()

    # Wrong timezone
    @enforce_canonical_contract
    def mock_fetch_3(): 
        dates = pd.date_range("2020", periods=1, tz="US/Eastern", name="timestamp")
        df = pd.DataFrame(index=dates)
        for col in ["open", "high", "low", "close", "volume", "adjusted_close", "dividend_amount", "split_ratio"]:
            df[col] = 1.0
        return {"AAPL": df}
    with pytest.raises(ProviderContractError, match="strictly UTC"): mock_fetch_3()

    # NaN in close
    @enforce_canonical_contract
    def mock_fetch_4(): 
        dates = pd.date_range("2020", periods=1, tz="UTC", name="timestamp")
        df = pd.DataFrame(index=dates)
        for col in ["open", "high", "low", "volume", "adjusted_close", "dividend_amount", "split_ratio"]:
            df[col] = 1.0
        df["close"] = float('nan')
        return {"AAPL": df}
    with pytest.raises(ProviderContractError, match="NaN values found"): mock_fetch_4()

# --- Health Proxy Tests ---
def test_provider_health_proxy():
    adapter = YahooProviderAdapter()
    proxy = ProviderHealthProxy(adapter)
    
    assert proxy.success_count == 0
    assert proxy.error_count == 0
    
    req = PriceHistoryRequest(symbols=["AAPL"], start_date="2020-01-01", end_date="2020-01-05")
    res = proxy.fetch_price_history(req)
    
    assert proxy.success_count == 1
    assert proxy.error_count == 0
    assert proxy.last_latency_ms > 0
    
    assert proxy.metadata.id == "yahoo"
    prov = proxy.get_provenance({}, "test")
    assert prov.provider_id == "yahoo"

    # Test error
    adapter.fetch_price_history = Mock(side_effect=Exception("Failed"))
    with pytest.raises(Exception):
        proxy.fetch_price_history(req)
        
    assert proxy.error_count == 1

# --- Adapter Normalization Tests ---
def test_yahoo_adapter():
    adapter = YahooProviderAdapter()
    req = PriceHistoryRequest(symbols=["AAPL", "TSLA"], start_date="2020-01-01", end_date="2020-01-05")
    res = adapter.fetch_price_history(req)
    
    assert "AAPL" in res
    assert "TSLA" in res
    assert len(res["AAPL"]) == 5
    assert list(res["AAPL"].columns) == ["open", "high", "low", "close", "volume", "adjusted_close", "dividend_amount", "split_ratio"]

# --- Dataset Integration Mock ---
from idx_alpha.datasets.operations import DatasetBuildOperation
from idx_alpha.datasets.models import DatasetSpec
from idx_alpha.artifacts.models import ArtifactMetadata, ArtifactStatus

class MockRegistry:
    def __init__(self):
        self.metadata_payload = None
    def register_artifact(self, **kwargs):
        from datetime import datetime
        return ArtifactMetadata(artifact_id="art_1", status=ArtifactStatus.BUILDING, type="DATASET", spec_hash="hash", metadata_payload={}, storage_path="", created_at=datetime.now(), updated_at=datetime.now())
    def transition_status(self, *args, **kwargs): pass
    def update_artifact_metadata(self, id, payload, dir):
        self.metadata_payload = payload
    def add_edge(self, *args, **kwargs): pass

class MockValidator:
    def validate_canonical(self, df, *args, **kwargs):
        return df, 1.0, []
    def validate_derived(self, *args, **kwargs): pass

class MockWriter:
    def write_dataset(self, *args, **kwargs):
        return "/path", "chksum", "shape", 100

def test_dataset_build_integration():
    art_reg = MockRegistry()
    prov_reg = ProviderRegistry()
    prov_reg.register(YahooProviderAdapter())
    policy = ProviderSelectionPolicy(prov_reg, {ProviderCapability.PRICE_HISTORY: "yahoo"})
    val = MockValidator()
    writer = MockWriter()
    
    op = DatasetBuildOperation(registry=art_reg, policy=policy, validator=val, writer=writer)
    spec = DatasetSpec(
        universe=["AAPL"], start_date="2020-01-01", end_date="2020-01-05",
        resolution="1d", adjustment_methodology="split_and_dividend",
        schema_version="1", builder_version="1"
    )
    
    art_id = op.execute(spec)
    assert art_id == "art_1"
    assert art_reg.metadata_payload is not None
    assert "provider_provenance" in art_reg.metadata_payload
    prov = art_reg.metadata_payload["provider_provenance"]
    assert prov["provider_id"] == "yahoo"
    assert prov["selection_policy_rule"] == "ROUTED_PRICE_HISTORY_TO_yahoo"
