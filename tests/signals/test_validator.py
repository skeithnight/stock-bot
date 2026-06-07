import pytest
from idx_alpha.signals.parser import DSLParser
from idx_alpha.signals.validator import ASTValidator
from idx_alpha.signals.operators import OperatorRegistry
from idx_alpha.signals.models import DSLType
from idx_alpha.signals.exceptions import (
    UnknownNamespaceError, TypeMismatchError, SignatureMismatchError, ASTLimitExceededError
)

@pytest.fixture
def validator():
    registry = OperatorRegistry()
    return ASTValidator(operator_registry=registry, allowed_namespaces={"price"})

def test_validator_valid_expression(validator):
    parser = DSLParser()
    ast = parser.parse("rank(ts_mean(price.close, 20))")
    return_type = validator.validate(ast)
    assert return_type == DSLType.MATRIX

def test_validator_unknown_namespace(validator):
    parser = DSLParser()
    ast = parser.parse("sentiment.score + 1")
    with pytest.raises(UnknownNamespaceError):
        validator.validate(ast)

def test_validator_type_mismatch(validator):
    parser = DSLParser()
    # rank expects MATRIX, but 20 is SCALAR
    ast = parser.parse("rank(20)")
    with pytest.raises(SignatureMismatchError):
        validator.validate(ast)

    # BooleanMatrix + Matrix
    ast2 = parser.parse("(price.close > price.open) + price.close")
    with pytest.raises(TypeMismatchError):
        validator.validate(ast2)

def test_validator_max_depth(validator):
    # Construct a deeply nested expression
    parser = DSLParser()
    expr = "price.close"
    for _ in range(55):
        expr = f"rank({expr})"
    
    ast = parser.parse(expr)
    with pytest.raises(ASTLimitExceededError):
        validator.validate(ast)

def test_validator_binary_types(validator):
    parser = DSLParser()
    ast = parser.parse("price.close + 20")
    assert validator.validate(ast) == DSLType.MATRIX
    
    ast = parser.parse("20 + price.close")
    assert validator.validate(ast) == DSLType.MATRIX

    ast = parser.parse("20 + 20")
    assert validator.validate(ast) == DSLType.SCALAR
    
    ast = parser.parse("price.close > 20")
    assert validator.validate(ast) == DSLType.BOOLEAN_MATRIX
