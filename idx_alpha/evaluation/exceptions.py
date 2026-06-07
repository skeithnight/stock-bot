class EvaluationError(Exception):
    """Base exception for evaluation failures."""
    pass

class AlignmentError(EvaluationError):
    """Raised when Signal and Returns matrices lack strict positional alignment."""
    pass

class LineageError(EvaluationError):
    """Raised when Signal does not trace back to the evaluated Dataset."""
    pass
