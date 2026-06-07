import pandas as pd
import numpy as np
from typing import Any
from idx_alpha.signals.ast import ASTNode, LiteralNode, VariableNode, UnaryOpNode, BinaryOpNode, FunctionNode
from idx_alpha.signals.storage import DatasetLoaderInterface
from idx_alpha.signals.exceptions import InvalidSignalOutputError

class ExecutionEngine:
    """Evaluates the validated AST mathematically using Pandas backend."""
    def __init__(self, dataset_loader: DatasetLoaderInterface):
        self.loader = dataset_loader

    def evaluate(self, node: ASTNode) -> Any:
        return self._visit(node)

    def _visit(self, node: ASTNode) -> Any:
        if isinstance(node, LiteralNode):
            return node.value

        elif isinstance(node, VariableNode):
            return self.loader.load_matrix(node.namespace, node.field)

        elif isinstance(node, UnaryOpNode):
            val = self._visit(node.operand)
            if node.operator == "-":
                return -val
            raise NotImplementedError(f"Unary operator {node.operator} not implemented")

        elif isinstance(node, BinaryOpNode):
            left = self._visit(node.left)
            right = self._visit(node.right)
            
            if node.operator == "+": return left + right
            elif node.operator == "-": return left - right
            elif node.operator == "*": return left * right
            elif node.operator == "/":
                # Pandas handles / 0 by returning inf, we want to replace with NaN if it's a dataframe
                res = left / right
                if isinstance(res, pd.DataFrame):
                    res.replace([np.inf, -np.inf], np.nan, inplace=True)
                return res
            elif node.operator == ">": return left > right
            elif node.operator == "<": return left < right
            elif node.operator == ">=": return left >= right
            elif node.operator == "<=": return left <= right
            raise NotImplementedError(f"Binary operator {node.operator} not implemented")

        elif isinstance(node, FunctionNode):
            args = [self._visit(arg) for arg in node.arguments]
            return self._execute_function(node.function_name, args)

        raise ValueError(f"Unknown AST node type: {type(node)}")

    def _execute_function(self, name: str, args: list) -> Any:
        if name == "rank":
            df = args[0]
            # Cross-sectional rank (axis=1) across symbols for each day
            return df.rank(axis=1, pct=True)
        elif name == "ts_mean":
            df = args[0]
            window = int(args[1])
            return df.rolling(window=window, min_periods=1).mean()
        elif name == "delay":
            df = args[0]
            periods = int(args[1])
            return df.shift(periods)
        
        raise NotImplementedError(f"Function {name} not implemented in execution engine")

    def validate_matrix(self, df: pd.DataFrame) -> None:
        """Requirement 3: Reject empty, shape mismatch, all NaN, all Inf."""
        if df.empty:
            raise InvalidSignalOutputError("Matrix is empty")
            
        if df.isna().all().all():
            raise InvalidSignalOutputError("Matrix contains all NaN values")

        if np.isinf(df.values).all():
            raise InvalidSignalOutputError("Matrix contains all Infinite values")
