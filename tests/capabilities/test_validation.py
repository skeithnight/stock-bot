import pytest
import os
import tempfile
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.capabilities.exceptions import CapabilityValidationError

@pytest.fixture
def temp_definitions():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir

def write_yaml(path, content):
    with open(path, "w") as f:
        f.write(content)

def test_malformed_yaml(temp_definitions):
    yaml_content = """
capability_id: market.price
version: [this is malformed
"""
    write_yaml(os.path.join(temp_definitions, "malformed.yaml"), yaml_content)
    
    registry = CapabilityRegistry()
    with pytest.raises(CapabilityValidationError) as excinfo:
        registry.discover_all(temp_definitions)
    assert "Malformed YAML" in str(excinfo.value)

def test_missing_metadata(temp_definitions):
    yaml_content = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: active
# Missing ownership, ai_discovery, etc.
"""
    write_yaml(os.path.join(temp_definitions, "missing.yaml"), yaml_content)
    
    registry = CapabilityRegistry()
    with pytest.raises(CapabilityValidationError) as excinfo:
        registry.discover_all(temp_definitions)
    assert "Schema validation failed" in str(excinfo.value)

def test_invalid_lifecycle(temp_definitions):
    yaml_content = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: UNKNOWN_LIFECYCLE
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {}
outputs_schema: {}
"""
    write_yaml(os.path.join(temp_definitions, "invalid_lifecycle.yaml"), yaml_content)
    
    registry = CapabilityRegistry()
    with pytest.raises(CapabilityValidationError) as excinfo:
        registry.discover_all(temp_definitions)
    assert "Schema validation failed" in str(excinfo.value)
