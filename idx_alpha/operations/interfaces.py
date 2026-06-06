from typing import Protocol, Dict, Any

class OperationInterface(Protocol):
    __slots__ = ()

    @classmethod
    def capability_id(cls) -> str:
        """Return the capability this operation implements."""
        ...
        
    @classmethod
    def provider_id(cls) -> str:
        """Return the provider this operation uses."""
        ...
        
    def estimate_cost(self, inputs: Dict[str, Any]) -> float:
        """Return estimated USD cost for executing the request."""
        ...
        
    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the capability and return standardized outputs."""
        ...
