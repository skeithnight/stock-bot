from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional
from idx_alpha.signals.models import DSLType

@dataclass(frozen=True)
class Signature:
    """Represents a specific argument signature and its return type."""
    arguments: List[DSLType]
    return_type: DSLType

@dataclass(frozen=True)
class OperatorDefinition:
    """Metadata and signatures for a DSL operator/function."""
    name: str
    signatures: List[Signature]

class OperatorRegistry:
    """Registry containing all valid DSL operators and their type signatures."""
    def __init__(self):
        self._operators: Dict[str, OperatorDefinition] = {}
        self._register_defaults()

    def register(self, definition: OperatorDefinition) -> None:
        self._operators[definition.name] = definition

    def get(self, name: str) -> Optional[OperatorDefinition]:
        return self._operators.get(name)

    def _register_defaults(self):
        # Arithmetic
        for op in ["+", "-", "*", "/"]:
            self.register(OperatorDefinition(
                name=op,
                signatures=[
                    Signature([DSLType.MATRIX, DSLType.MATRIX], DSLType.MATRIX),
                    Signature([DSLType.MATRIX, DSLType.SCALAR], DSLType.MATRIX),
                    Signature([DSLType.SCALAR, DSLType.MATRIX], DSLType.MATRIX),
                    Signature([DSLType.SCALAR, DSLType.SCALAR], DSLType.SCALAR),
                ]
            ))
        
        # Unary
        self.register(OperatorDefinition(
            name="-",
            signatures=[
                Signature([DSLType.MATRIX], DSLType.MATRIX),
                Signature([DSLType.SCALAR], DSLType.SCALAR),
            ]
        ))

        # Comparisons
        for op in [">", "<", ">=", "<="]:
            self.register(OperatorDefinition(
                name=op,
                signatures=[
                    Signature([DSLType.MATRIX, DSLType.MATRIX], DSLType.BOOLEAN_MATRIX),
                    Signature([DSLType.MATRIX, DSLType.SCALAR], DSLType.BOOLEAN_MATRIX),
                    Signature([DSLType.SCALAR, DSLType.MATRIX], DSLType.BOOLEAN_MATRIX),
                ]
            ))

        # Functions
        self.register(OperatorDefinition(
            name="rank",
            signatures=[
                Signature([DSLType.MATRIX], DSLType.MATRIX)
            ]
        ))
        
        self.register(OperatorDefinition(
            name="ts_mean",
            signatures=[
                Signature([DSLType.MATRIX, DSLType.SCALAR], DSLType.MATRIX)
            ]
        ))
        
        self.register(OperatorDefinition(
            name="delay",
            signatures=[
                Signature([DSLType.MATRIX, DSLType.SCALAR], DSLType.MATRIX)
            ]
        ))
