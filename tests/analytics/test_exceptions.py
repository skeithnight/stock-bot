import pytest
from idx_alpha.analytics.exceptions import (
    AnalyticsException,
    AnalyticsReplayError,
    AnalyticsStateError,
    AnalyticsCalculationError
)

def test_exception_inheritance():
    assert issubclass(AnalyticsReplayError, AnalyticsException)
    assert issubclass(AnalyticsStateError, AnalyticsException)
    assert issubclass(AnalyticsCalculationError, AnalyticsException)

def test_exception_message_propagation():
    msg = "Test error message"
    e = AnalyticsReplayError(msg)
    assert str(e) == msg
    
    with pytest.raises(AnalyticsStateError, match="State invalid"):
        raise AnalyticsStateError("State invalid")
