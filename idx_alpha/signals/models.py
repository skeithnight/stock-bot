from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class ExecutionModel(str, Enum):
    EXPRESSION_DSL = "EXPRESSION_DSL"
    ONNX_INFERENCE = "ONNX_INFERENCE"

class DSLType(str, Enum):
    MATRIX = "MATRIX"
    BOOLEAN_MATRIX = "BOOLEAN_MATRIX"
    SCALAR = "SCALAR"

class SignalSpec(BaseModel):
    """Canonical specification defining a deterministic quantitative signal."""
    dataset_id: str = Field(..., description="The ID of the parent dataset")
    execution_model: ExecutionModel = Field(..., description="The execution engine to route this to")
    logic: str = Field(..., description="The raw DSL string or ONNX path")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Execution parameters")
    author: str = Field(..., description="Provenance metadata")
    dsl_version: str = Field("1.0", description="Version of the execution DSL")
