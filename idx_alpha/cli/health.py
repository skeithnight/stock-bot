import os
import typer
from idx_alpha.observability.config import get_logger

app = typer.Typer()
_logger = get_logger("cli.health")

from idx_alpha.cli.config import get_data_base_path

@app.command("check")
def check():
    """Verify read/write access to sandbox directories and print status."""
    base_path = get_data_base_path()
    _logger.info("Running health check", path=base_path)
    
    issues = []
    
    if not os.path.exists(base_path):
        issues.append(f"Base path does not exist: {base_path}")
    else:
        if not os.access(base_path, os.R_OK):
            issues.append(f"Base path is not readable: {base_path}")
        if not os.access(base_path, os.W_OK):
            issues.append(f"Base path is not writable: {base_path}")
            
        # Check inode availability (POSIX specific)
        try:
            st = os.statvfs(base_path)
            free_inodes = st.f_ffree
            if free_inodes < 1000:
                issues.append(f"Low inode availability: {free_inodes} remaining")
        except Exception as e:
            _logger.warning("Could not check inodes", error=str(e))
            
    if issues:
        _logger.error("Health check failed", issues=issues)
        typer.echo("Health check failed:")
        for issue in issues:
            typer.echo(f" - {issue}")
        raise typer.Exit(code=1)
    else:
        _logger.info("Health check passed")
        typer.echo("Health check passed. Platform is ready.")
