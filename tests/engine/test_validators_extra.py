import pytest
from idx_alpha.engine.validators import validate_schema
from idx_alpha.engine.exceptions import ValidationFailureError

def test_validate_schema_invalid_schema_definition():
    data = {"symbol": "AAPL"}
    schema = {
        "type": "invalid_type",
    }
    with pytest.raises(ValidationFailureError) as exc:
        validate_schema(data, schema, "input")
    assert "Invalid schema definition" in str(exc.value)
