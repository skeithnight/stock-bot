class DatasetError(Exception):
    """Base exception for Dataset errors."""
    pass

class DatasetValidationError(DatasetError):
    """Raised when fatal matrix quality checks fail (e.g., duplicates, non-monotonic, empty)."""
    pass

class DatasetChecksumError(DatasetError):
    """Raised when the snapshot's raw data checksum does not match the spec."""
    pass

class SparseDatasetWarning(Warning):
    """Warning emitted when sparse symbols are detected and dropped or imputed."""
    pass
