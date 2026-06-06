import pytest
import os
import tempfile
from pathlib import Path
from idx_alpha.capabilities.registry import CapabilityRegistry
from idx_alpha.capabilities.models import LifecycleState
from idx_alpha.capabilities.exceptions import CapabilityValidationError, DuplicateCapabilityError

@pytest.fixture
def temp_definitions():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir

def write_yaml(path, content):
    with open(path, "w") as f:
        f.write(content)

def test_registry_discovery(temp_definitions):
    valid_yaml = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: active
ownership:
  team: core
  maintainer: qa
ai_discovery:
  description: desc
  context: ctx
  examples: []
execution:
  timeout_seconds: 10
  retry_policy: none
  max_retries: 0
  idempotent: true
routing:
  strategy: random
  providers: []
inputs_schema: {}
outputs_schema: {}
"""
    write_yaml(os.path.join(temp_definitions, "valid.yaml"), valid_yaml)
    registry = CapabilityRegistry()
    registry.discover_all(temp_definitions)
    
    # second call should return early
    registry.discover_all(temp_definitions)
    
    assert len(registry.list_all()) == 1
    assert registry.exists("market.price", "1.0.0")
    assert registry.exists("market.price", "2.0.0") is False
    assert registry.exists("unknown", "1.0.0") is False
    
    cap = registry.get("market.price", "1.0.0")
    assert cap.lifecycle == LifecycleState.ACTIVE
    assert registry.get("unknown", "1.0.0") is None

    # Test list_active
    assert len(registry.list_active()) == 1

def test_registry_latest_resolution(temp_definitions):
    yaml_v1 = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: active
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {}
outputs_schema: {}
"""
    yaml_v2 = yaml_v1.replace("version: 1.0.0", "version: 2.0.0").replace("lifecycle: active", "lifecycle: removed")
    yaml_v1_5 = yaml_v1.replace("version: 1.0.0", "version: 1.5.0")
    
    write_yaml(os.path.join(temp_definitions, "v1.yaml"), yaml_v1)
    write_yaml(os.path.join(temp_definitions, "v2.yaml"), yaml_v2)
    write_yaml(os.path.join(temp_definitions, "v1_5.yaml"), yaml_v1_5)
    
    registry = CapabilityRegistry()
    registry.discover_all(temp_definitions)
    
    latest = registry.get_latest("market.price")
    assert latest is not None
    assert latest.version == "1.5.0"
    
    # Missing cap
    assert registry.get_latest("unknown") is None

def test_registry_duplicate_fails(temp_definitions):
    yaml_v1 = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: active
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {}
outputs_schema: {}
"""
    write_yaml(os.path.join(temp_definitions, "v1.yaml"), yaml_v1)
    write_yaml(os.path.join(temp_definitions, "v1_dup.yaml"), yaml_v1)

    registry = CapabilityRegistry()
    with pytest.raises(DuplicateCapabilityError):
        registry.discover_all(temp_definitions)

def test_registry_missing_dir():
    registry = CapabilityRegistry()
    registry.discover_all("/tmp/this_dir_does_not_exist_at_all_123")
    assert len(registry.list_all()) == 0

def test_registry_not_dict_yaml(temp_definitions):
    yaml_content = "- list item"
    write_yaml(os.path.join(temp_definitions, "list.yaml"), yaml_content)
    
    registry = CapabilityRegistry()
    with pytest.raises(CapabilityValidationError) as exc:
        registry.discover_all(temp_definitions)
    assert "not a dictionary" in str(exc.value)

def test_registry_semver_resolution(temp_definitions):
    yaml_template = """
capability_id: market.price
version: {version}
category: market_data
lifecycle: active
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {}
outputs_schema: {}
"""
    versions = ["1.0.0", "1.2.0", "1.10.0", "2.0.0", "10.0.0"]
    for v in versions:
        write_yaml(os.path.join(temp_definitions, f"v_{v}.yaml"), yaml_template.replace("{version}", v))
    
    registry = CapabilityRegistry()
    registry.discover_all(temp_definitions)
    
    latest = registry.get_latest("market.price")
    assert latest.version == "10.0.0"

def test_registry_semver_prerelease(temp_definitions):
    yaml_template = """
capability_id: market.price
version: {version}
category: market_data
lifecycle: active
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {}
outputs_schema: {}
"""
    versions = ["1.10.0a1", "1.10.0b1", "1.10.0rc1", "1.10.0", "1.9.0"]
    for v in versions:
        write_yaml(os.path.join(temp_definitions, f"v_{v}.yaml"), yaml_template.replace("{version}", v))
    
    registry = CapabilityRegistry()
    registry.discover_all(temp_definitions)
    
    latest = registry.get_latest("market.price")
    assert latest.version == "1.10.0"

def test_registry_immutability(temp_definitions):
    yaml_v1 = """
capability_id: market.price
version: 1.0.0
category: market_data
lifecycle: active
ownership: {team: a, maintainer: b}
ai_discovery: {description: d, context: c, examples: []}
execution: {timeout_seconds: 10, retry_policy: n, max_retries: 0, idempotent: true}
routing: {strategy: s, providers: []}
inputs_schema: {original: true}
outputs_schema: {}
"""
    write_yaml(os.path.join(temp_definitions, "v1.yaml"), yaml_v1)
    
    registry = CapabilityRegistry()
    registry.discover_all(temp_definitions)
    
    # Attempt mutation on fetched capability
    cap1 = registry.get("market.price", "1.0.0")
    cap1.inputs_schema["hacked"] = True
    
    # Verify cache remains unchanged
    cap2 = registry.get("market.price", "1.0.0")
    assert "hacked" not in cap2.inputs_schema
    assert cap2.inputs_schema.get("original") is True
    
    # Verify get_latest immutability
    cap_latest = registry.get_latest("market.price")
    cap_latest.inputs_schema["hacked_latest"] = True
    cap_latest_again = registry.get_latest("market.price")
    assert "hacked_latest" not in cap_latest_again.inputs_schema
    
    # Verify list_all immutability
    all_caps = registry.list_all()
    all_caps[0].inputs_schema["hacked_list"] = True
    all_caps_again = registry.list_all()
    assert "hacked_list" not in all_caps_again[0].inputs_schema
