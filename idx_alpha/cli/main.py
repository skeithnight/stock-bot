import typer
import sys
from typing import Optional

from idx_alpha.observability.config import configure_logging
from idx_alpha.cli import research, audit_cmd, production, admin, health

app = typer.Typer(
    name="quant",
    help="Institutional Quant Platform CLI",
    no_args_is_help=True
)

app.add_typer(research.app, name="research", help="Safe, isolated research sandbox operations")
app.add_typer(audit_cmd.app, name="audit", help="Read-only verification operations")
app.add_typer(production.app, name="production", help="Destructive or state-mutating core operations")
app.add_typer(admin.app, name="admin", help="Infrastructure and cleanup operations")
app.add_typer(health.app, name="health", help="Liveness and readiness probes")

@app.callback()
def main_callback(
    format: str = typer.Option("auto", help="Log output format (auto, json, console)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose debug logging")
):
    import logging
    log_level = logging.DEBUG if verbose else logging.INFO
    
    if format == "auto":
        machine_readable = not sys.stdout.isatty()
    elif format == "json":
        machine_readable = True
    else:
        machine_readable = False
        
    configure_logging(machine_readable=machine_readable, log_level=log_level)

if __name__ == "__main__":
    app()
