from dataclasses import dataclass, asdict
from typing import List, Union, Any, Dict

@dataclass(frozen=True)
class ASTNode:
    """Base class for all immutable AST Nodes."""
    def to_dict(self) -> Dict[str, Any]:
        result = {"type": self.__class__.__name__}
        for k, v in self.__dict__.items():
            if isinstance(v, ASTNode):
                result[k] = v.to_dict()
            elif isinstance(v, list):
                result[k] = [x.to_dict() if isinstance(x, ASTNode) else x for x in v]
            else:
                result[k] = v
        return result

@dataclass(frozen=True)
class LiteralNode(ASTNode):
    """Represents a scalar constant (e.g., 20 or 0.5)."""
    value: Union[int, float]

@dataclass(frozen=True)
class VariableNode(ASTNode):
    """Represents a dataset vector (e.g., price.close)."""
    namespace: str
    field: str

@dataclass(frozen=True)
class UnaryOpNode(ASTNode):
    """Represents a single-operand operation (e.g., -x)."""
    operator: str
    operand: ASTNode

@dataclass(frozen=True)
class BinaryOpNode(ASTNode):
    """Represents a two-operand math operation (e.g., x + y)."""
    operator: str
    left: ASTNode
    right: ASTNode

@dataclass(frozen=True)
class FunctionNode(ASTNode):
    """Represents a registered DSL function (e.g., rank(x))."""
    function_name: str
    arguments: List[ASTNode]
