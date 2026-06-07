from fastapi.testclient import TestClient
from datetime import datetime, timezone
import pytest

from idx_alpha.api.main import app
from idx_alpha.api.dependencies import get_capability_registry, get_provider_registry
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.capabilities.models import CapabilityMetadata, CapabilityCoordinate, LifecycleState, CapabilityCategory
from idx_alpha.capabilities.base import CapabilityProxy, ExecutionContext

from idx_alpha.providers.registry import ProviderRegistry
from idx_alpha.providers.base import MarketDataProvider
from idx_alpha.providers.models import ProviderMetadata, ProviderCapability, HealthMetadata, AvailabilityState

# --- Mocks ---
class MockCapabilityProxy(CapabilityProxy):
    def __init__(self, id: str, version: str):
        self._metadata = CapabilityMetadata(
            coordinate=CapabilityCoordinate(id=id, version=version, commit_hash="123"),
            description="Mock capability",
            input_schema={},
            lifecycle_state=LifecycleState.STABLE,
            category=CapabilityCategory.DATASETS
        )
    @property
    def metadata(self) -> CapabilityMetadata: return self._metadata
    def execute(self, context, payload): pass

class MockProviderAdapter(MarketDataProvider):
    def __init__(self, id: str):
        self._metadata = ProviderMetadata(
            id=id, name="Mock", api_version="1", adapter_version="1", supported_capabilities=[]
        )
    @property
    def metadata(self) -> ProviderMetadata: return self._metadata
    def get_provenance(self, fetch_parameters, selection_policy_rule): pass
    def fetch_price_history(self, request): pass
    def get_health_metadata(self) -> HealthMetadata:
        return HealthMetadata(
            provider_id=self._metadata.id,
            availability=AvailabilityState.UP,
            success_count=10,
            error_count=0,
            last_latency_ms=50.0,
            last_call_time_utc=datetime.now(timezone.utc)
        )

# --- Overrides ---
capability_registry = CapabilityRegistry()
capability_registry.register(MockCapabilityProxy("cap.a", "1.0.0"))

provider_registry = ProviderRegistry()
provider_registry.register(MockProviderAdapter("prov.1"))

app.dependency_overrides[get_capability_registry] = lambda: capability_registry
app.dependency_overrides[get_provider_registry] = lambda: provider_registry

client = TestClient(app)

# --- Tests ---
def test_list_capabilities():
    response = client.get("/capabilities")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["coordinate"]["id"] == "cap.a"
    assert data[0]["lifecycle_state"] == "STABLE"

def test_get_capability_versions():
    response = client.get("/capabilities/cap.a")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["coordinate"]["version"] == "1.0.0"

def test_get_capability_version_specific():
    response = client.get("/capabilities/cap.a/versions/1.0.0")
    assert response.status_code == 200
    data = response.json()
    assert data["coordinate"]["id"] == "cap.a"

def test_list_providers():
    response = client.get("/providers")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "prov.1"

def test_get_provider_specific():
    response = client.get("/providers/prov.1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "prov.1"

def test_get_providers_health():
    response = client.get("/providers/health")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["provider_id"] == "prov.1"
    assert data[0]["availability"] == "UP"
    assert data[0]["success_count"] == 10
