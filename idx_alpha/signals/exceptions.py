class DSLError(Exception):
    """Base exception for all DSL related errors."""
    pass

class DSLSyntaxError(DSLError):
    """Raised when the DSL expression cannot be parsed."""
    pass

class DSLSemanticError(DSLError):
    """Base class for all semantic errors after parsing."""
    pass

class UnknownNamespaceError(DSLSemanticError):
    """Raised when a namespace or field does not exist in the dataset."""
    pass

class TypeMismatchError(DSLSemanticError):
    """Raised when an operation is applied to incompatible types."""
    pass

class SignatureMismatchError(DSLSemanticError):
    """Raised when a function is called with incorrect arguments or types."""
    pass

class ASTLimitExceededError(DSLSemanticError):
    """Raised when the AST exceeds the maximum allowed depth or node count."""
    pass

class InvalidSignalOutputError(Exception):
    """Raised when the generated signal matrix fails validation (e.g. all NaN)."""
    pass
