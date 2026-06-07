from typing import List, Tuple, Dict, Any, Set
from idx_alpha.signals.ast import ASTNode, LiteralNode, VariableNode, UnaryOpNode, BinaryOpNode, FunctionNode
from idx_alpha.signals.exceptions import (
    UnknownNamespaceError, TypeMismatchError, SignatureMismatchError, ASTLimitExceededError
)
from idx_alpha.signals.models import DSLType
from idx_alpha.signals.operators import OperatorRegistry

class ASTValidator:
    """Validates namespaces, AST depth, and semantics/types of an AST tree."""
    def __init__(self, operator_registry: OperatorRegistry, allowed_namespaces: Set[str], max_depth: int = 50, max_nodes: int = 500):
        self.operator_registry = operator_registry
        self.allowed_namespaces = allowed_namespaces
        self.max_depth = max_depth
        self.max_nodes = max_nodes

    def validate(self, node: ASTNode) -> DSLType:
        """Validates the AST and returns the inferred type of the root node."""
        node_count = self._count_nodes(node)
        if node_count > self.max_nodes:
            raise ASTLimitExceededError(f"AST node count {node_count} exceeded maximum of {self.max_nodes}")
            
        self._check_depth(node, 1)
        return self._validate_node(node)

    def _check_depth(self, node: ASTNode, current_depth: int):
        if current_depth > self.max_depth:
            raise ASTLimitExceededError(f"AST depth exceeded maximum of {self.max_depth}")
        
        if isinstance(node, UnaryOpNode):
            self._check_depth(node.operand, current_depth + 1)
        elif isinstance(node, BinaryOpNode):
            self._check_depth(node.left, current_depth + 1)
            self._check_depth(node.right, current_depth + 1)
        elif isinstance(node, FunctionNode):
            for arg in node.arguments:
                self._check_depth(arg, current_depth + 1)

    def _count_nodes(self, node: ASTNode) -> int:
        count = 1
        if isinstance(node, UnaryOpNode):
            count += self._count_nodes(node.operand)
        elif isinstance(node, BinaryOpNode):
            count += self._count_nodes(node.left)
            count += self._count_nodes(node.right)
        elif isinstance(node, FunctionNode):
            for arg in node.arguments:
                count += self._count_nodes(arg)
        return count

    def _validate_node(self, node: ASTNode) -> DSLType:
        if isinstance(node, LiteralNode):
            return DSLType.SCALAR

        elif isinstance(node, VariableNode):
            if node.namespace not in self.allowed_namespaces:
                raise UnknownNamespaceError(f"Namespace '{node.namespace}' is not available in the dataset.")
            # Variables are always matrices
            return DSLType.MATRIX

        elif isinstance(node, UnaryOpNode):
            op_def = self.operator_registry.get(node.operator)
            if not op_def:
                raise SignatureMismatchError(f"Unknown operator: {node.operator}")
            
            operand_type = self._validate_node(node.operand)
            for sig in op_def.signatures:
                if len(sig.arguments) == 1 and sig.arguments[0] == operand_type:
                    return sig.return_type
            raise TypeMismatchError(f"Operator '{node.operator}' does not support type {operand_type}")

        elif isinstance(node, BinaryOpNode):
            op_def = self.operator_registry.get(node.operator)
            if not op_def:
                raise SignatureMismatchError(f"Unknown operator: {node.operator}")
            
            left_type = self._validate_node(node.left)
            right_type = self._validate_node(node.right)
            for sig in op_def.signatures:
                if len(sig.arguments) == 2 and sig.arguments[0] == left_type and sig.arguments[1] == right_type:
                    return sig.return_type
            raise TypeMismatchError(f"Operator '{node.operator}' does not support types ({left_type}, {right_type})")

        elif isinstance(node, FunctionNode):
            op_def = self.operator_registry.get(node.function_name)
            if not op_def:
                raise SignatureMismatchError(f"Unknown function: {node.function_name}")
            
            arg_types = [self._validate_node(arg) for arg in node.arguments]
            for sig in op_def.signatures:
                if sig.arguments == arg_types:
                    return sig.return_type
            
            expected_sigs = " or ".join([f"({', '.join(a.value for a in s.arguments)})" for s in op_def.signatures])
            raise SignatureMismatchError(f"Function '{node.function_name}' called with ({', '.join(a.value for a in arg_types)}). Expected: {expected_sigs}")

        raise ValueError(f"Unknown AST node type: {type(node)}")
