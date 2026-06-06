from dataclasses import dataclass, field
from typing import Any, Union, Tuple, Dict

@dataclass(frozen=True)
class ValidationResult:
    errors: Tuple[Union[Dict[str, Any], str], ...] = field(default_factory=tuple)
    warnings: Tuple[Union[Dict[str, Any], str], ...] = field(default_factory=tuple)
    statistics: dict[str, int] = field(default_factory=dict)
    validation_time_ms: float = 0.0
    dataset_type: str = "unknown"
    validation_version: str = "1.0"
    validation_timestamp: str = ""

    @property
    def status(self) -> str:
        if len(self.errors) > 0:
            return "FAILED"
        return "PASSED"
