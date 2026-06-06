import os
import sys
import typer
from idx_alpha.observability.config import get_logger

_logger = get_logger("cli.config")

def get_data_base_path() -> str:
    path = os.getenv("IDX_DATA_BASE_PATH")
    if not path:
        path = os.getenv("DATA_BASE_PATH")
        if path:
            import warnings
            warnings.warn("DATA_BASE_PATH is deprecated. Use IDX_DATA_BASE_PATH instead.", DeprecationWarning)
            
    if not path or not path.strip():
        _logger.error("DATA_BASE_PATH environment variable is required")
        typer.echo("Error: DATA_BASE_PATH environment variable is required")
        raise typer.Exit(code=1)
    
    return os.path.abspath(path.strip())
