from idx_alpha.benchmark.exceptions import (
    BenchmarkError,
    BenchmarkReplayError,
    BenchmarkStateError,
    BenchmarkCalculationError
)

def test_exception_hierarchy():
    assert issubclass(BenchmarkReplayError, BenchmarkError)
    assert issubclass(BenchmarkStateError, BenchmarkError)
    assert issubclass(BenchmarkCalculationError, BenchmarkError)
    assert issubclass(BenchmarkError, Exception)
