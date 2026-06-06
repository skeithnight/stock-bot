from typing import Optional, Any

class BaseIngestionException(Exception):
    """Base exception for all ingestion-related errors."""
    pass

class ConfigurationValidationError(BaseIngestionException):
    """Fatal exception raised when the ingestion configuration is invalid."""
    pass

class TransientNetworkError(BaseIngestionException):
    """Transient exception raised for temporary network failures that can be retried."""
    pass

class TimeoutError(TransientNetworkError):
    """Raised when an HTTP connection times out."""
    pass

class RateLimitError(TransientNetworkError):
    """Raised when the provider API rate limit (HTTP 429) is exceeded."""
    pass

class FatalProviderError(BaseIngestionException):
    """Fatal exception raised when the provider endpoint is definitively broken or unauthorized."""
    pass

class AuthError(FatalProviderError):
    """Raised when API authentication fails (HTTP 401/403)."""
    pass

class SchemaDriftError(FatalProviderError):
    """Raised when the provider payload is missing required keys or has changed format."""
    pass

class FileSystemError(BaseIngestionException):
    """Fatal exception raised when there is an issue writing data to disk."""
    pass

class DatabaseLockError(BaseIngestionException):
    """Transient exception raised when the SQLite StateStore is locked."""
    pass

class SchedulingError(BaseIngestionException):
    """Fatal exception raised when a cron expression or job definition is invalid."""
    pass

class StateStoreError(BaseIngestionException):
    pass

class StateStoreLockError(StateStoreError):
    pass

class StateStoreMonotonicityError(StateStoreError):
    pass

class StorageWriterError(BaseIngestionException):
    pass
