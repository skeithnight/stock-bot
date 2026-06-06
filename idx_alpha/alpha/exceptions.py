class BaseAlphaException(Exception):
    """Base exception for all Alpha domain errors."""
    pass


class AlphaRegistryError(BaseAlphaException):
    pass


class CyclicDependencyError(AlphaRegistryError):
    pass


class MissingHistoricalImplementationError(AlphaRegistryError):
    pass


class HashMismatchError(AlphaRegistryError):
    pass


class AlphaValidationError(BaseAlphaException):
    pass


class StaticLeakageError(BaseAlphaException):
    pass
