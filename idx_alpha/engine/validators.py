import jsonschema
from typing import Dict, Any
from idx_alpha.engine.exceptions import ValidationFailureError

def validate_schema(data: Dict[str, Any], schema: Dict[str, Any], stage: str) -> None:
    """
    Validate data against a JSON schema.
    :param data: The input or output data dictionary
    :param schema: The JSON schema to validate against
    :param stage: "input" or "output" for error context
    """
    if not schema:
        return
        
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.exceptions.ValidationError as e:
        raise ValidationFailureError(
            f"Schema validation failed during {stage}: {e.message}"
        ) from e
    except jsonschema.exceptions.SchemaError as e:
        raise ValidationFailureError(
            f"Invalid schema definition encountered during {stage} validation: {e.message}"
        ) from e
