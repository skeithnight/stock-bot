from typing import Dict, List, Type
from idx_alpha.operations.interfaces import OperationInterface
from idx_alpha.operations.exceptions import DuplicateOperationError, OperationNotFoundError

class OperationRegistry:
    def __init__(self):
        # Maps capability_id -> dict(provider_id -> Type[OperationInterface])
        self._operations: Dict[str, Dict[str, Type[OperationInterface]]] = {}

    def register(self, operation_cls: Type[OperationInterface]) -> None:
        capability_id = operation_cls.capability_id()
        provider_id = operation_cls.provider_id()
        
        if capability_id not in self._operations:
            self._operations[capability_id] = {}
            
        if provider_id in self._operations[capability_id]:
            raise DuplicateOperationError(
                f"Operation for {capability_id} and {provider_id} already registered."
            )
            
        self._operations[capability_id][provider_id] = operation_cls

    def get(self, capability_id: str, provider_id: str) -> Type[OperationInterface]:
        if capability_id not in self._operations or provider_id not in self._operations[capability_id]:
            raise OperationNotFoundError(
                f"Operation {capability_id} for provider {provider_id} not found."
            )
        return self._operations[capability_id][provider_id]

    def find_supporting(self, capability_id: str) -> List[Type[OperationInterface]]:
        if capability_id not in self._operations:
            return []
        # Return a new list
        return list(self._operations[capability_id].values())

operation_registry = OperationRegistry()
