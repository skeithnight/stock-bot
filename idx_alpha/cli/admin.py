import os
import shutil
import typer
from idx_alpha.observability.config import get_logger

app = typer.Typer()
_logger = get_logger("cli.admin")

from idx_alpha.cli.config import get_data_base_path

@app.command("sweep")
def sweep(
    apply: bool = typer.Option(False, "--apply", help="Apply deletions (default is report-only)")
):
    """Locate and clean up orphaned .tmp folders."""
    base_path = get_data_base_path()
    sandbox_path = os.path.join(base_path, "sandbox")
    
    _logger.info("Starting admin sweep", apply_mode=apply)
    typer.echo(f"Sweeping sandbox at {sandbox_path}")
    
    if not os.path.exists(sandbox_path):
        _logger.warning("Sandbox path does not exist", path=sandbox_path)
        typer.echo("Sandbox path not found.")
        return

    orphans_found = 0
    for root, dirs, files in os.walk(sandbox_path):
        for d in dirs:
            if d.startswith(".tmp_date="):
                orphans_found += 1
                full_path = os.path.join(root, d)
                if apply:
                    shutil.rmtree(full_path)
                    _logger.info("Deleted orphan", path=full_path)
                    typer.echo(f"Deleted {full_path}")
                else:
                    _logger.info("Found orphan (dry-run)", path=full_path)
                    typer.echo(f"[Dry Run] Would delete {full_path}")
                    
    if orphans_found == 0:
        typer.echo("No orphan .tmp folders found.")
        _logger.info("Sweep completed, no orphans found")
    else:
        typer.echo(f"Sweep completed. {orphans_found} orphans processed.")
        _logger.info("Sweep completed", orphans_processed=orphans_found)
