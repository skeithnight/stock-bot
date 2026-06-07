from typing import Dict, List, Optional
from packaging import version

from idx_alpha.capabilities.base import CapabilityProxy
from idx_alpha.capabilities.models import CapabilityMetadata
from idx_alpha.capabilities.exceptions import CapabilityRegistrationError, CapabilityNotFoundError

class CapabilityRegistry:
    def __init__(self):
        # Dictionary of id -> version -> CapabilityProxy
        self._capabilities: Dict[str, Dict[str, CapabilityProxy]] = {}

    def register(self, proxy: CapabilityProxy) -> None:
        meta = proxy.metadata
        cid = meta.coordinate.id
        cver = meta.coordinate.version
        
        if cid not in self._capabilities:
            self._capabilities[cid] = {}
            
        if cver in self._capabilities[cid]:
            raise CapabilityRegistrationError(f"Capability {cid} version {cver} is already registered.")
            
        self._capabilities[cid][cver] = proxy

    def resolve(self, id: str, req_version: Optional[str] = None) -> CapabilityProxy:
        if id not in self._capabilities:
            raise CapabilityNotFoundError(f"Capability {id} not found.")
            
        versions = self._capabilities[id]
        if not versions:
            raise CapabilityNotFoundError(f"No versions available for capability {id}.")
            
        if req_version:
            if req_version not in versions:
                raise CapabilityNotFoundError(f"Version {req_version} of capability {id} not found.")
            return versions[req_version]
        
        # Sort semantic versions and get the highest
        sorted_versions = sorted(versions.keys(), key=version.parse, reverse=True)
        latest_version = sorted_versions[0]
        return versions[latest_version]

    def list_capabilities(self) -> List[CapabilityMetadata]:
        result = []
        for cid, versions in self._capabilities.items():
            sorted_versions = sorted(versions.keys(), key=version.parse, reverse=True)
            if sorted_versions:
                result.append(versions[sorted_versions[0]].metadata)
        return result
