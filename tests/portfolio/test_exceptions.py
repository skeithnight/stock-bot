from idx_alpha.portfolio.exceptions import (
    BasePortfolioException,
    OptimizationError,
    CoverageViolationError,
    ConstraintViolationError,
    PortfolioReplayError,
    PortfolioStateError,
)

def test_exception_inheritance_hierarchy():
    # Verify all exceptions inherit from BasePortfolioException
    assert issubclass(OptimizationError, BasePortfolioException)
    assert issubclass(CoverageViolationError, BasePortfolioException)
    assert issubclass(ConstraintViolationError, BasePortfolioException)
    assert issubclass(PortfolioReplayError, BasePortfolioException)
    assert issubclass(PortfolioStateError, BasePortfolioException)
    
    # Verify BasePortfolioException inherits from Exception
    assert issubclass(BasePortfolioException, Exception)

def test_exception_instantiation():
    err1 = OptimizationError("Failed to converge")
    assert str(err1) == "Failed to converge"
    
    err2 = CoverageViolationError("Coverage too low")
    assert str(err2) == "Coverage too low"
    
    err3 = ConstraintViolationError("Max leverage exceeded")
    assert str(err3) == "Max leverage exceeded"
    
    err4 = PortfolioReplayError("Version mismatch")
    assert str(err4) == "Version mismatch"
    
    err5 = PortfolioStateError("T-1 missing")
    assert str(err5) == "T-1 missing"
