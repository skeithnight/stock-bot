import pytest
from idx_alpha.signals.ast import (
    ASTNode, LiteralNode, VariableNode, UnaryOpNode, BinaryOpNode, FunctionNode
)

def test_ast_immutability():
    node = LiteralNode(value=10)
    with pytest.raises(Exception): # dataclasses.FrozenInstanceError
        node.value = 20

def test_ast_serialization():
    node = FunctionNode(
        function_name="ts_mean",
        arguments=[
            VariableNode(namespace="price", field="close"),
            LiteralNode(value=20)
        ]
    )
    
    expected = {
        "type": "FunctionNode",
        "function_name": "ts_mean",
        "arguments": [
            {
                "type": "VariableNode",
                "namespace": "price",
                "field": "close"
            },
            {
                "type": "LiteralNode",
                "value": 20
            }
        ]
    }
    
    assert node.to_dict() == expected

def test_ast_structural_equality():
    node1 = BinaryOpNode(
        operator="+",
        left=VariableNode("price", "close"),
        right=LiteralNode(1)
    )
    
    node2 = BinaryOpNode(
        operator="+",
        left=VariableNode("price", "close"),
        right=LiteralNode(1)
    )
    
    node3 = BinaryOpNode(
        operator="-",
        left=VariableNode("price", "close"),
        right=LiteralNode(1)
    )
    
    assert node1 == node2
    assert node1 != node3
    assert hash(node1) == hash(node2)
