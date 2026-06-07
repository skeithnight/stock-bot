class ArtifactError(Exception):
    """Base exception for artifacts."""
    pass

class ArtifactNotFoundError(ArtifactError):
    """Raised when an artifact cannot be found."""
    pass

class DuplicateArtifactError(ArtifactError):
    """Raised when a duplicate artifact is detected (internal use)."""
    pass

class InvalidStateTransitionError(ArtifactError):
    """Raised when an invalid lifecycle state transition is attempted."""
    pass

class IncompatibleArtifactError(ArtifactError):
    """Raised when lineage validation fails for compatibility."""
    pass

class DuplicateEdgeError(ArtifactError):
    """Raised when an artifact edge already exists."""
    pass
