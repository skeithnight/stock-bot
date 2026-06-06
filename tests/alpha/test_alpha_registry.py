import pytest
import pandas as pd
from idx_alpha.alpha.models import AlphaDefinition
from idx_alpha.alpha.exceptions import (
    CyclicDependencyError,
    AlphaRegistryError,
    HashMismatchError,
    MissingHistoricalImplementationError,
)
from idx_alpha.alpha.alpha_registry import AlphaRegistry, generate_dependency_hash

# ---------------------------------------------------------------------------
# Helpers for AST hashing tests
# ---------------------------------------------------------------------------

def _helper_func(df):
    return df['close'] * 2

def dummy_alpha_a(df):
    return _helper_func(df)

def dummy_alpha_b(df):
    return df['close'] + 1

# Different helper body, same signature
def _helper_func_v2(df):
    return df['close'] * 3

def dummy_alpha_a_mutated(df):
    return _helper_func_v2(df)

# ---------------------------------------------------------------------------
# Test Registry Methods
# ---------------------------------------------------------------------------

def test_alpha_registry_register_and_get():
    registry = AlphaRegistry()
    registry.register("AlphaA", "1.0", dummy_alpha_a)
    
    defn = registry.get("AlphaA", "1.0")
    assert isinstance(defn, AlphaDefinition)
    assert defn.name == "AlphaA"
    assert defn.version == "1.0"
    assert defn.compute_fn == dummy_alpha_a
    assert defn.implementation_hash.startswith("sha256:")

def test_alpha_registry_get_missing_raises():
    registry = AlphaRegistry()
    with pytest.raises(MissingHistoricalImplementationError):
        registry.get("NonExistent", "1.0")

def test_alpha_registry_verify_hash_success():
    registry = AlphaRegistry()
    registry.register("AlphaA", "1.0", dummy_alpha_a)
    defn = registry.get("AlphaA", "1.0")
    
    # Should not raise
    registry.verify_hash("AlphaA", "1.0", defn.implementation_hash)

def test_alpha_registry_verify_hash_mismatch():
    registry = AlphaRegistry()
    registry.register("AlphaA", "1.0", dummy_alpha_a)
    
    with pytest.raises(HashMismatchError, match="Hash mismatch"):
        registry.verify_hash("AlphaA", "1.0", "sha256:fakehash")

# ---------------------------------------------------------------------------
# Test AST Hashing
# ---------------------------------------------------------------------------

def test_generate_dependency_hash_captures_helpers():
    hash_a = generate_dependency_hash(dummy_alpha_a)
    hash_a_mutated = generate_dependency_hash(dummy_alpha_a_mutated)
    
    # Prove that changing the helper function body changes the parent's hash
    assert hash_a != hash_a_mutated

def test_generate_dependency_hash_is_deterministic():
    hash1 = generate_dependency_hash(dummy_alpha_a)
    hash2 = generate_dependency_hash(dummy_alpha_a)
    assert hash1 == hash2

# ---------------------------------------------------------------------------
# Test DAG Sorting and Cycle Detection
# ---------------------------------------------------------------------------

def test_build_execution_plan_linear():
    registry = AlphaRegistry()
    registry.register("A", "1.0", dummy_alpha_a, dependencies=[])
    registry.register("B", "1.0", dummy_alpha_a, dependencies=["A"])
    registry.register("C", "1.0", dummy_alpha_a, dependencies=["B"])
    
    plan = registry.build_execution_plan({"A": "1.0", "B": "1.0", "C": "1.0"})
    names = [defn.name for defn in plan]
    
    # A has 0 in-degree, B depends on A, C depends on B.
    # Sorted order must be A, B, C.
    assert names == ["A", "B", "C"]

def test_build_execution_plan_independent():
    registry = AlphaRegistry()
    registry.register("A", "1.0", dummy_alpha_a, dependencies=[])
    registry.register("B", "1.0", dummy_alpha_a, dependencies=[])
    
    plan = registry.build_execution_plan({"A": "1.0", "B": "1.0"})
    names = set([defn.name for defn in plan])
    
    assert names == {"A", "B"}

def test_build_execution_plan_detects_cycle():
    registry = AlphaRegistry()
    registry.register("A", "1.0", dummy_alpha_a, dependencies=["B"])
    registry.register("B", "1.0", dummy_alpha_a, dependencies=["A"])
    
    with pytest.raises(CyclicDependencyError, match="Cycle detected"):
        registry.build_execution_plan({"A": "1.0", "B": "1.0"})

def test_build_execution_plan_missing_dependency():
    registry = AlphaRegistry()
    registry.register("A", "1.0", dummy_alpha_a, dependencies=["B"])
    registry.register("B", "1.0", dummy_alpha_a, dependencies=[])
    
    # We request A but forget to request B
    with pytest.raises(AlphaRegistryError, match="depends on 'B'"):
        registry.build_execution_plan({"A": "1.0"})
