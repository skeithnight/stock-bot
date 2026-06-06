from typing import Any

class BaseValidationError(Exception):
    def __init__(self, message: str, payload: dict[str, Any] = None):
        super().__init__(message)
        self.message = message
        self.payload = payload or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.__class__.__name__,
            "message": self.message,
            "payload": self.payload
        }

class DataQualityError(BaseValidationError):
    pass

class DateOrderingError(BaseValidationError):
    pass

class DuplicateIndexError(BaseValidationError):
    pass

class SchemaValidationError(BaseValidationError):
    pass

class VolumeConsistencyError(BaseValidationError):
    pass

class ForwardFillViolationError(BaseValidationError):
    pass

class StalenessLimitExceededError(BaseValidationError):
    pass
