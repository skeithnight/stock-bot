class MarketDataError(Exception):
    """Base exception for market data operations."""
    pass

class VendorFetchError(MarketDataError):
    """Raised when the upstream provider fails to fetch data."""
    pass

class DataValidationError(MarketDataError):
    """Raised when the fetched data fails structural validation."""
    pass

class CacheError(MarketDataError):
    """Raised when a cache operation fails."""
    pass
