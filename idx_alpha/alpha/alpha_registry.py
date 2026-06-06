import ast
import hashlib
import inspect
import logging
import textwrap
from collections import deque
from typing import Callable, Optional, Dict, Tuple, List, Set

from idx_alpha.alpha.exceptions import (
    CyclicDependencyError,
    AlphaRegistryError,
    HashMismatchError,
    MissingHistoricalImplementationError,
)
from idx_alpha.alpha.models import AlphaDefinition

logger = logging.getLogger(__name__)


def _canonical_ast_string(func: Callable) -> str:
    """Returns a canonical AST string for the given function, stripped of comments and formatting."""
    source = textwrap.dedent(inspect.getsource(func))
    tree = ast.parse(source)
    return ast.dump(tree, indent=None)


def _extract_internal_calls(func: Callable, module_prefix: str) -> List[Callable]:
    """Walks the AST of func and returns any top-level functions that belong to module_prefix."""
    found = []
    source = textwrap.dedent(inspect.getsource(func))
    tree = ast.parse(source)
    func_globals = getattr(func, "__globals__", {})

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                name = node.func.id
                ref = func_globals.get(name)
                if ref and callable(ref):
                    mod = getattr(ref, "__module__", "") or ""
                    if mod.startswith(module_prefix):
                        found.append(ref)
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
    """
    visited: Set[str] = set()
    source_strings: List[str] = []

    def _traverse(target: Callable) -> None:
        qualified_name = f"{getattr(target, '__module__', '')}.{getattr(target, '__qualname__', '')}"
        if qualified_name in visited:
            return
        visited.add(qualified_name)

        try:
            ast_str = _canonical_ast_string(target)
            source_strings.append(ast_str)
        except (TypeError, OSError):
            return

        for child in _extract_internal_calls(target, module_prefix):
            _traverse(child)

    _traverse(func)
    source_strings.sort()
    combined = "".join(source_strings).encode("utf-8")
    return "sha256:" + hashlib.sha256(combined).hexdigest()


class AlphaRegistry:
    """
    Central registry for versioned AlphaDefinitions.
    """

    def __init__(self):
        self._store: Dict[Tuple[str, str], AlphaDefinition] = {}

    def register(
        self,
        name: str,
        version: str,
        compute_fn: Callable,
        dependencies: Optional[List[str]] = None,
    ) -> None:
        deps = dependencies or []
        impl_hash = generate_dependency_hash(compute_fn)
        definition = AlphaDefinition(
            name=name,
            version=version,
            compute_fn=compute_fn,
            dependencies=deps,
            implementation_hash=impl_hash,
        )
        self._store[(name, version)] = definition
        logger.debug(f"Registered alpha '{name}' v{version} [hash={impl_hash[:16]}...]")

    def get(self, name: str, version: str) -> AlphaDefinition:
        key = (name, version)
        if key not in self._store:
            raise MissingHistoricalImplementationError(
                f"Alpha '{name}' version '{version}' is not registered."
            )
        return self._store[key]

    def verify_hash(self, name: str, version: str, expected_hash: str) -> None:
        defn = self.get(name, version)
        if defn.implementation_hash != expected_hash:
            raise HashMismatchError(
                f"Hash mismatch for alpha '{name}' v{version}. "
                f"Expected: {expected_hash}, Got: {defn.implementation_hash}."
            )

    def build_execution_plan(self, alpha_version_map: Dict[str, str]) -> List[AlphaDefinition]:
        """Build a topologically sorted execution plan for the requested alphas."""
        definitions: Dict[str, AlphaDefinition] = {}
        for name, version in alpha_version_map.items():
            definitions[name] = self.get(name, version)

        for name, defn in definitions.items():
            for dep in defn.dependencies:
                if dep not in definitions:
                    raise AlphaRegistryError(
                        f"Alpha '{name}' depends on '{dep}', "
                        "but '{dep}' is not in the requested alpha_version_map."
                    )

        in_degree: Dict[str, int] = {n: 0 for n in definitions}
        adjacency: Dict[str, List[str]] = {n: [] for n in definitions}

        for name, defn in definitions.items():
            for dep in defn.dependencies:
                adjacency[dep].append(name)
                in_degree[name] += 1

        queue: deque[str] = deque(n for n, deg in in_degree.items() if deg == 0)
        result: List[str] = []

        while queue:
            node = queue.popleft()
            result.append(node)
            for downstream in adjacency[node]:
                in_degree[downstream] -= 1
                if in_degree[downstream] == 0:
                    queue.append(downstream)

        if len(result) != len(definitions):
            cyclic = [n for n in definitions if n not in result]
            raise CyclicDependencyError(f"Cycle detected in alpha dependency graph: {cyclic}")

        return [definitions[name] for name in result]
