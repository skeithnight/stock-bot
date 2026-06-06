import os
import typer
from idx_alpha.observability.config import get_logger

app = typer.Typer()
_logger = get_logger("cli.production")

@app.command("run-daily")
def run_daily():
    """Executes a single-day step in production."""
    _logger.info("Executing daily production run")
    typer.echo("Daily run completed")

@app.command("rebuild")
def rebuild(
    force: bool = typer.Option(False, "--force", help="Force rebuild without prompt")
):
    """Highly protected destructive command to rebuild production state."""
    if not force:
        _logger.warning("Rebuild requires --force flag")
        typer.echo("Error: --force flag is required for destructive operations.")
        raise typer.Exit(code=1)
        
    allow_destructive = os.environ.get("QUANT_ALLOW_DESTRUCTIVE_EXECUTION", "").lower() == "true"
    if not allow_destructive:
        _logger.error("Destructive execution not authorized by environment")
        typer.echo("Error: QUANT_ALLOW_DESTRUCTIVE_EXECUTION=true is required in the environment.")
        raise typer.Exit(code=1)
        
    _logger.warning("Starting production rebuild", authorized=True)
    typer.echo("Rebuild authorized and starting...")
    # Rebuild logic here
    _logger.info("Production rebuild completed")
    typer.echo("Rebuild completed")
