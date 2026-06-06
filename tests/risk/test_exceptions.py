from idx_alpha.risk.exceptions import RiskError, RiskCalculationError, RiskReplayError

def test_exception_hierarchy():
    assert issubclass(RiskCalculationError, RiskError)
    assert issubclass(RiskReplayError, RiskError)
