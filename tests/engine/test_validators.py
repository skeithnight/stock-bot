import pytest
from idx_alpha.engine.validators import validate_schema
from idx_alpha.engine.exceptions import ValidationFailureError

def test_validate_schema_success():
    schema = {
        "type": "object",
        "properties": {"symbol": {"type": "string"}},
        "required": ["symbol"]
    }
    data = {"symbol": "AAPL"}
    validate_schema(data, schema, "input")

def test_validate_schema_failure():
    schema = {
        "type": "object",
        "properties": {"symbol": {"type": "string"}},
        "required": ["symbol"]
    }
    data = {"ticker": "AAPL"}
    with pytest.raises(ValidationFailureError):
        validate_schema(data, schema, "input")

def test_validate_schema_empty():
    validate_schema({"a": 1}, {}, "output")
