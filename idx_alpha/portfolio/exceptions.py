class BasePortfolioException(Exception):
    """Base exception for all portfolio domain failures."""
    pass

class OptimizationError(BasePortfolioException):
    """Raised when the optimization algorithm fails to converge or hits iteration limits."""
    pass

class CoverageViolationError(BasePortfolioException):
    """Raised when valid risk assets fall below the minimum coverage ratio."""
    pass

class ConstraintViolationError(BasePortfolioException):
    """Raised when hard constraints cannot be satisfied mathematically."""
    pass

class PortfolioReplayError(BasePortfolioException):
    """Raised during replay hash mismatches or invalid T-1 version bridging."""
    pass

class PortfolioStateError(BasePortfolioException):
    """Raised when stateful dependencies (e.g. T-1 weights) are missing or corrupted."""
    pass
