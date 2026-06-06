class BenchmarkError(Exception):
    """Base class for all Benchmark domain exceptions."""
    pass

class BenchmarkReplayError(BenchmarkError):
    """Raised when timestamp or config linkage validation fails."""
    pass

class BenchmarkStateError(BenchmarkError):
    """Raised when benchmark state requirements are violated."""
    pass

class BenchmarkCalculationError(BenchmarkError):
    """Raised when relative calculations encounter math or data failures."""
    pass
