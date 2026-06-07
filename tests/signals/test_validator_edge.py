import pytest
from idx_alpha.signals.validator import ASTValidator
from idx_alpha.signals.ast import ASTNode, FunctionNode, LiteralNode
from idx_alpha.signals.operators import OperatorRegistry
from idx_alpha.signals.exceptions import ASTLimitExceededError, SignatureMismatchError
from idx_alpha.signals.parser import DSLParser

class DummyNode(ASTNode):
    pass

def test_validator_unknown_node():
    registry = OperatorRegistry()
    validator = ASTValidator(registry, {"price"})
    
    with pytest.raises(ValueError, match="Unknown AST node type"):
        validator.validate(DummyNode())

def test_validator_unknown_function():
    registry = OperatorRegistry()
    validator = ASTValidator(registry, {"price"})
    
    node = FunctionNode(function_name="does_not_exist", arguments=[])
    with pytest.raises(SignatureMismatchError, match="Unknown function: does_not_exist"):
        validator.validate(node)

def test_validator_bad_function_args():
    registry = OperatorRegistry()
    validator = ASTValidator(registry, {"price"})
    parser = DSLParser()
    
    # rank takes 1 arg (Matrix)
    ast = parser.parse("rank(price.close, 10)")
    with pytest.raises(SignatureMismatchError, match="Expected"):
        validator.validate(ast)

def test_validator_unknown_unary_op():
    from idx_alpha.signals.ast import UnaryOpNode
    registry = OperatorRegistry()
    validator = ASTValidator(registry, {"price"})
    node = UnaryOpNode(operator="~", operand=LiteralNode(1))
    with pytest.raises(SignatureMismatchError, match="Unknown operator"):
        validator.validate(node)

def test_validator_unknown_binary_op():
    from idx_alpha.signals.ast import BinaryOpNode
    registry = OperatorRegistry()
    validator = ASTValidator(registry, {"price"})
    node = BinaryOpNode(operator="^", left=LiteralNode(1), right=LiteralNode(2))
    with pytest.raises(SignatureMismatchError, match="Unknown operator"):
        validator.validate(node)
