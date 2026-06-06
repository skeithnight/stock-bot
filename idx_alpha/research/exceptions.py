class ResearchError(Exception):
    """Base exception for Research domain."""
    pass

class ResearchReplayError(ResearchError):
    """Raised when deterministic replay is violated in the Research Sandbox."""
    pass

class ResearchStateError(ResearchError):
    """Raised when an experiment enters an invalid lifecycle state."""
    pass
