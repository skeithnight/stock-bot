import os
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import ValidationError

from idx_alpha.capabilities.models import CapabilityDefinition, LifecycleState
from idx_alpha.capabilities.exceptions import (
    CapabilityRegistryError,
    DuplicateCapabilityError,
    CapabilityValidationError,
    InvalidLifecycleError
)
from idx_alpha.observability.config import get_logger

_logger = get_logger("capabilities.registry")

class CapabilityRegistry:
    def __init__(self):
        self._cache: Dict[str, Dict[str, CapabilityDefinition]] = {}
        self._is_discovered = False

    def discover_all(self, base_path: str):
        if self._is_discovered:
            return

        path = Path(base_path)
        if not path.exists() or not path.is_dir():
            _logger.warning("Capabilities definitions path does not exist", path=base_path)
            self._is_discovered = True
            self._emit_report()
            return

        for yaml_file in path.rglob("*.yaml"):
            self._load_file(yaml_file)

        self._is_discovered = True
        self._emit_report()

    def _load_file(self, yaml_file: Path):
        try:
            with open(yaml_file, "r") as f:
                data = yaml.safe_load(f)
        except Exception as e:
            raise CapabilityValidationError(f"Malformed YAML in {yaml_file}: {e}")
            
        if not isinstance(data, dict):
            raise CapabilityValidationError(f"YAML in {yaml_file} is not a dictionary.")

        try:
            definition = CapabilityDefinition(**data)
        except ValidationError as e:
            raise CapabilityValidationError(f"Schema validation failed for {yaml_file}: {e}")

        cap_id = definition.capability_id
        version = definition.version

        if cap_id not in self._cache:
            self._cache[cap_id] = {}

        if version in self._cache[cap_id]:
            raise DuplicateCapabilityError(f"Duplicate capability found: {cap_id} v{version}")

        self._cache[cap_id][version] = definition

    def get(self, capability_id: str, version: str) -> Optional[CapabilityDefinition]:
        if capability_id in self._cache and version in self._cache[capability_id]:
            import copy
            return copy.deepcopy(self._cache[capability_id][version])
        return None

    def get_latest(self, capability_id: str) -> Optional[CapabilityDefinition]:
        if capability_id not in self._cache:
            return None
            
        versions = self._cache[capability_id]
        if not versions:
            return None

        from packaging.version import parse as parse_version
        
        # Sort versions semantically using packaging.version
        def semver_key(v: str):
            return parse_version(v)
            
        sorted_versions = sorted(versions.keys(), key=semver_key, reverse=True)
        
        for v in sorted_versions:
            cap = versions[v]
            if cap.lifecycle != LifecycleState.REMOVED:
                import copy
                return copy.deepcopy(cap)
                
        return None

    def list_all(self) -> List[CapabilityDefinition]:
        import copy
        result = []
        for cap_id, versions in self._cache.items():
            for version, cap in versions.items():
                result.append(copy.deepcopy(cap))
        return result

    def list_active(self) -> List[CapabilityDefinition]:
        return [cap for cap in self.list_all() if cap.lifecycle == LifecycleState.ACTIVE]

    def exists(self, capability_id: str, version: str) -> bool:
        return self.get(capability_id, version) is not None

    def _emit_report(self):
        all_caps = self.list_all()
        active = [c for c in all_caps if c.lifecycle == LifecycleState.ACTIVE]
        deprecated = [c for c in all_caps if c.lifecycle == LifecycleState.DEPRECATED]
        removed = [c for c in all_caps if c.lifecycle == LifecycleState.REMOVED]
        
        categories = list(set([c.category.value for c in all_caps]))
        versions = list(set([c.version for c in all_caps]))

        report = {
            "total_capabilities": len(all_caps),
            "active_count": len(active),
            "deprecated_count": len(deprecated),
            "removed_count": len(removed),
            "categories": categories,
            "versions": versions
        }
        
        _logger.info("Capability Registry Discovery Complete", **report)
        return report

registry = CapabilityRegistry()
