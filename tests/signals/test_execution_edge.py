import pytest
from idx_alpha.signals.execution import ExecutionEngine
from idx_alpha.signals.ast import UnaryOpNode, BinaryOpNode, FunctionNode, LiteralNode
from tests.signals.test_execution import MockDatasetLoader

def test_execution_unimplemented_unary():
    engine = ExecutionEngine(MockDatasetLoader())
    node = UnaryOpNode(operator="~", operand=LiteralNode(1))
    with pytest.raises(NotImplementedError):
        engine.evaluate(node)

def test_execution_unimplemented_binary():
    engine = ExecutionEngine(MockDatasetLoader())
    node = BinaryOpNode(operator="^", left=LiteralNode(1), right=LiteralNode(2))
    with pytest.raises(NotImplementedError):
        engine.evaluate(node)

def test_execution_unimplemented_function():
    engine = ExecutionEngine(MockDatasetLoader())
    node = FunctionNode(function_name="unknown", arguments=[])
    with pytest.raises(NotImplementedError):
        engine.evaluate(node)
