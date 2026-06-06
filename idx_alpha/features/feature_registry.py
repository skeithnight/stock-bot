"""
Feature Registry — Sprint 2 Batch 1

Responsibilities:
- Version-aware registration of FeatureDefinitions.
- Dependency DAG construction via topological sort (Kahn's Algorithm).
- Cycle detection with immediate CyclicDependencyError.
- Dependency Tree Hash computation using canonical AST + recursive helper hashing.
- Historical implementation lookup for replay.
"""

import ast
import hashlib
import inspect
import logging
import textwrap
from collections import deque
from typing import Callable, Optional

from idx_alpha.features.exceptions import (
    CyclicDependencyError,
    FeatureRegistryError,
    HashMismatchError,
    MissingHistoricalImplementationError,
)
from idx_alpha.features.models import FeatureDefinition

logger = logging.getLogger(__name__)


def _canonical_ast_string(func: Callable) -> str:
    """Returns a canonical AST string for the given function, stripped of comments and formatting."""
    source = textwrap.dedent(inspect.getsource(func))
    tree = ast.parse(source)
    return ast.dump(tree, indent=None)


def _extract_internal_calls(func: Callable, module_prefix: str) -> list[Callable]:
    """Walks the AST of func and returns any top-level functions that belong to module_prefix."""
    found = []
    source = textwrap.dedent(inspect.getsource(func))
    tree = ast.parse(source)
    func_globals = getattr(func, "__globals__", {})

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # Simple calls: some_func(...)
            if isinstance(node.func, ast.Name):
                name = node.func.id
                ref = func_globals.get(name)
                if ref and callable(ref):
                    mod = getattr(ref, "__module__", "") or ""
                    if mod.startswith(module_prefix):
                        found.append(ref)
            # Attribute calls: module.func(...)
            elif isinstance(node.func, ast.Attribute):
                name = node.func.attr
                ref = func_globals.get(name)
                if ref and callable(ref):
                    mod = getattr(ref, "__module__", "") or ""
                    if mod.startswith(module_prefix):
                        found.append(ref)
    return found


def generate_dependency_hash(func: Callable, module_prefix: str = "idx_alpha") -> str:
    """
    Compute a deterministic Dependency Tree Hash for func.

    Algorithm:
    1. Recursively traverse internal idx_alpha function calls (Depth-First).
    2. Collect the canonical AST string of each unique function visited.
    3. Sort all AST strings lexicographically.
    4. SHA-256 hash the concatenated sorted strings.
    """
    visited: set[str] = set()
    source_strings: list[str] = []

    def _traverse(target: Callable) -> None:
        qualified_name = f"{getattr(target, '__module__', '')}.{getattr(target, '__qualname__', '')}"
        if qualified_name in visited:
            return
        visited.add(qualified_name)

        try:
            ast_str = _canonical_ast_string(target)
            source_strings.append(ast_str)
        except (TypeError, OSError):
            # Cannot introspect built-ins or C extensions; treat as leaf.
            return

        for child in _extract_internal_calls(target, module_prefix):
            _traverse(child)

    _traverse(func)
    source_strings.sort()
    combined = "".join(source_strings).encode("utf-8")
    return "sha256:" + hashlib.sha256(combined).hexdigest()


class FeatureRegistry:
    """
    Central registry for versioned FeatureDefinitions.

    Key contracts:
    - Each (name, version) pair maps to exactly one FeatureDefinition.
    - Dependency DAG is constructed on demand via topological sort.
    - CyclicDependencyError is always raised explicitly (never swallowed).
    - Historical versions are never deleted; MissingHistoricalImplementationError raised if missing.
    """

    def __init__(self):
        # _store[(name, version)] -> FeatureDefinition
        self._store: dict[tuple[str, str], FeatureDefinition] = {}

    def register(
        self,
        name: str,
        version: str,
        compute_fn: Callable,
        dependencies: Optional[list[str]] = None,
    ) -> None:
        """Register a versioned feature implementation. Computes implementation_hash automatically."""
        deps = dependencies or []
        impl_hash = generate_dependency_hash(compute_fn)
        definition = FeatureDefinition(
            name=name,
            version=version,
            compute_fn=compute_fn,
            dependencies=deps,
            implementation_hash=impl_hash,
        )
        self._store[(name, version)] = definition
        logger.debug(f"Registered feature '{name}' v{version} [hash={impl_hash[:16]}...]")

    def get(self, name: str, version: str) -> FeatureDefinition:
        """Retrieve a specific versioned FeatureDefinition."""
        key = (name, version)
        if key not in self._store:
            raise MissingHistoricalImplementationError(
                f"Feature '{name}' version '{version}' is not registered. "
                "Historical implementations must never be deleted."
            )
        return self._store[key]

    def verify_hash(self, name: str, version: str, expected_hash: str) -> None:
        """
        Verify that the loaded implementation hash matches the expected hash from a manifest.

        Raises HashMismatchError if they differ (indicates source mutation).
        """
        defn = self.get(name, version)
        if defn.implementation_hash != expected_hash:
            raise HashMismatchError(
                f"Hash mismatch for feature '{name}' v{version}. "
                f"Expected: {expected_hash}, Got: {defn.implementation_hash}. "
                "The source code may have been mutated since this manifest was generated."
            )

    def build_execution_plan(self, feature_version_map: dict[str, str]) -> list[FeatureDefinition]:
        """
        Build a topologically sorted execution plan for the requested features.

        Uses Kahn's Algorithm:
        1. Build adjacency list and in-degree count.
        2. Initialize queue with all zero-in-degree nodes.
        3. Process queue; decrement downstream in-degrees.
        4. If output length < input length, a cycle exists.

        Raises CyclicDependencyError immediately on cycle detection.
        """
        # Resolve all definitions
        definitions: dict[str, FeatureDefinition] = {}
        for name, version in feature_version_map.items():
            definitions[name] = self.get(name, version)

        # Validate all declared dependencies are also in the requested set
        for name, defn in definitions.items():
            for dep in defn.dependencies:
                if dep not in definitions:
                    raise FeatureRegistryError(
                        f"Feature '{name}' depends on '{dep}', "
                        "but '{dep}' is not in the requested feature_version_map."
                    )

        # Build in-degree map and adjacency list
        in_degree: dict[str, int] = {n: 0 for n in definitions}
        adjacency: dict[str, list[str]] = {n: [] for n in definitions}

        for name, defn in definitions.items():
            for dep in defn.dependencies:
                adjacency[dep].append(name)
                in_degree[name] += 1

        # Kahn's Algorithm
        queue: deque[str] = deque(n for n, deg in in_degree.items() if deg == 0)
        result: list[str] = []

        while queue:
            node = queue.popleft()
            result.append(node)
            for downstream in adjacency[node]:
                in_degree[downstream] -= 1
                if in_degree[downstream] == 0:
                    queue.append(downstream)

        if len(result) != len(definitions):
            cyclic = [n for n in definitions if n not in result]
            raise CyclicDependencyError(
                f"Cycle detected in feature dependency graph. "
                f"Involved nodes: {cyclic}. "
                "A FailureArtifact must be published by the calling orchestrator."
            )

        return [definitions[name] for name in result]

