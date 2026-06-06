from typing import Any

class BaseValidationWarning(Warning):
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

class FlatPriceWarning(BaseValidationWarning):
    pass

class StaleDataWarning(BaseValidationWarning):
    pass
