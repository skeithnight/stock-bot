import pytest
from pydantic import ValidationError
from idx_alpha.providers.models import ProviderHealth, ProviderStatus, ProviderExecutionMetadata, ProviderDefinition

def test_provider_health_model():
    ph = ProviderHealth(status=ProviderStatus.HEALTHY, latency_ms=10.0, message="OK")
    assert ph.status == ProviderStatus.HEALTHY
    
    with pytest.raises(ValidationError):
        ProviderHealth(status="invalid", latency_ms=10.0, message="OK")

def test_provider_execution_metadata_model():
    meta = ProviderExecutionMetadata(cost_usd=0.01, latency_ms=100.0, rate_limit_remaining=99)
    assert meta.cost_usd == 0.01
    
    with pytest.raises(ValidationError):
        ProviderExecutionMetadata(cost_usd=0.01, latency_ms=100.0, rate_limit_remaining=99, extra_field="forbidden")

def test_provider_definition_model():
    pd = ProviderDefinition(provider_id="test", description="Test provider")
    assert pd.provider_id == "test"
    
    with pytest.raises(ValidationError):
        ProviderDefinition(provider_id="test", description="Test provider", extra="forbidden")
