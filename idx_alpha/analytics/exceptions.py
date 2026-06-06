class AnalyticsException(Exception):
    """Base exception for the Analytics Domain."""
    pass

class AnalyticsReplayError(AnalyticsException):
    """Raised when Analytics state drifts from Execution state."""
    pass

class AnalyticsStateError(AnalyticsException):
    """Raised when upstream execution data is missing or invalid."""
    pass

class AnalyticsCalculationError(AnalyticsException):
    """Raised when a mathematical operation yields invalid results."""
    pass
