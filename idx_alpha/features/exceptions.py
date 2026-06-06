"""Sprint 2 Feature Engineering Exceptions."""


class FeatureRegistryError(Exception):
    """Raised when the FeatureRegistry encounters an invalid state."""


class CyclicDependencyError(FeatureRegistryError):
    """Raised when a cyclic dependency is detected in the feature DAG."""


class MissingHistoricalImplementationError(FeatureRegistryError):
    """Raised when a historical feature version cannot be found during replay."""


class HashMismatchError(FeatureRegistryError):
    """Raised when the implementation hash of a feature does not match the stored manifest."""


class FeatureValidationError(Exception):
    """Raised when a feature DataFrame fails structural or statistical validation."""


class LeakageDetectedError(Exception):
    """Raised by LeakageScanner when a forbidden lookahead pattern is detected in source code."""


class NormalizationError(Exception):
    """Raised when a normalization transformation fails."""


class FeatureStoreError(Exception):
    """Raised when the FeatureStore fails to read or write feature data."""
