import pytest
from idx_alpha.signals.parser import DSLParser
from idx_alpha.signals.exceptions import DSLSyntaxError
from idx_alpha.signals.ast import LiteralNode, VariableNode, UnaryOpNode, BinaryOpNode, FunctionNode

def test_parser_literal():
    parser = DSLParser()
    ast = parser.parse("20")
    assert isinstance(ast, LiteralNode)
    assert ast.value == 20

    ast = parser.parse("-20.5")
    assert isinstance(ast, UnaryOpNode)
    assert ast.operator == "-"
    assert isinstance(ast.operand, LiteralNode)
    assert ast.operand.value == 20.5

def test_parser_variable():
    parser = DSLParser()
    ast = parser.parse("price.close")
    assert isinstance(ast, VariableNode)
    assert ast.namespace == "price"
    assert ast.field == "close"

def test_parser_arithmetic():
    parser = DSLParser()
    ast = parser.parse("price.close + price.open")
    assert isinstance(ast, BinaryOpNode)
    assert ast.operator == "+"
    assert ast.left.field == "close"
    assert ast.right.field == "open"

def test_parser_precedence():
    parser = DSLParser()
    ast = parser.parse("price.close + price.volume * 2")
    # Tree should be Add(close, Mul(volume, 2))
    assert isinstance(ast, BinaryOpNode)
    assert ast.operator == "+"
    assert isinstance(ast.right, BinaryOpNode)
    assert ast.right.operator == "*"

def test_parser_function():
    parser = DSLParser()
    ast = parser.parse("ts_mean(price.close, 20)")
    assert isinstance(ast, FunctionNode)
    assert ast.function_name == "ts_mean"
    assert len(ast.arguments) == 2
    assert isinstance(ast.arguments[0], VariableNode)
    assert isinstance(ast.arguments[1], LiteralNode)
    assert ast.arguments[1].value == 20

def test_parser_complex():
    parser = DSLParser()
    ast = parser.parse("rank(ts_mean(price.close, 20)) > 0.5")
    assert isinstance(ast, BinaryOpNode)
    assert ast.operator == ">"
    assert isinstance(ast.left, FunctionNode)
    assert ast.left.function_name == "rank"
    assert isinstance(ast.right, LiteralNode)
    assert ast.right.value == 0.5

def test_parser_syntax_error():
    parser = DSLParser()
    with pytest.raises(DSLSyntaxError):
        parser.parse("rank(price.close") # missing paren
    
    with pytest.raises(DSLSyntaxError):
        parser.parse("price.close + ") # missing operand
    
    with pytest.raises(DSLSyntaxError):
        parser.parse("for x in price.close") # invalid keyword

def test_parser_version():
    with pytest.raises(ValueError):
        DSLParser(version="2.0")
