import os
import uuid
import yaml
import typer
from typing import Optional

from idx_alpha.observability.context import bind_trace_context, clear_trace_context
from idx_alpha.observability.config import get_logger
from idx_alpha.observability.audit import (
    audit_experiment_started,
    audit_experiment_completed,
    audit_experiment_failed
)
from idx_alpha.research.config import ResearchConfig
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.research_orchestrator import ResearchOrchestrator

app = typer.Typer()
_logger = get_logger("cli.research")

from idx_alpha.cli.config import get_data_base_path

@app.command("run")
def run(
    config_file: str = typer.Option(..., "--config", "-c", help="Path to YAML config"),
    start_date: str = typer.Option(..., "--start", "-s", help="Start date (YYYY-MM-DD)"),
    end_date: str = typer.Option(..., "--end", "-e", help="End date (YYYY-MM-DD)"),
    exp_id: str = typer.Option(None, "--id", help="Experiment ID (auto-generated if omitted)")
):
    """Run an isolated research experiment."""
    trace_id = str(uuid.uuid4())
    experiment_id = exp_id or f"exp_{uuid.uuid4().hex[:8]}"
    
    bind_trace_context(trace_id=trace_id, experiment_id=experiment_id, domain="Research")
    
    try:
        with open(config_file, "r") as f:
            raw_config = yaml.safe_load(f)
            
        if "risk_free_rate" in raw_config:
            raw_config["risk_free_rate"] = round(float(raw_config["risk_free_rate"]), 6)
            
        config = ResearchConfig(**raw_config)
        _logger.info("Config loaded and validated", config_hash=config.generate_hash())
        
        audit_experiment_started(experiment_id, start_date, end_date)
        
        base_path = get_data_base_path()
        store = ResearchStore(base_path)
        orch = ResearchOrchestrator(store)
        
        orch.run_experiment(
            experiment_id, config, start_date, end_date,
            None, None, {}, None, None, {}, None, None, {}, None, None, {}
        )
        
        res = store.load_experiment(experiment_id)
        if res and res.manifest.status == "FAILED":
            _logger.error("Experiment failed during execution", error_type=res.manifest.error_type)
            audit_experiment_failed(experiment_id, res.manifest.error_type or "Unknown", res.manifest.error_message or "Unknown")
            raise typer.Exit(code=1)
            
        audit_experiment_completed(experiment_id)
        
    except typer.Exit:
        raise
    except Exception as e:
        _logger.error("Failed to initialize experiment", exc_info=True)
        raise typer.Exit(code=1)
    finally:
        clear_trace_context()

@app.command("list")
def list_experiments():
    """List all experiments in the sandbox."""
    base_path = get_data_base_path()
    store = ResearchStore(base_path)
    
    _logger.info("Listing experiments")
    experiments = store.list_experiments()
                
    for exp_id in experiments:
        res = store.load_experiment(exp_id)
        if res:
            typer.echo(f"{exp_id} - {res.manifest.status} - {res.manifest.experiment_hash}")

@app.command("show")
def show(exp_id: str = typer.Argument(..., help="Experiment ID")):
    """Show details of a specific experiment."""
    base_path = get_data_base_path()
    store = ResearchStore(base_path)
    try:
        res = store.load_experiment(exp_id)
        if res:
            typer.echo(f"Experiment ID: {res.manifest.experiment_id}")
            typer.echo(f"Status: {res.manifest.status}")
            typer.echo(f"Hash: {res.manifest.experiment_hash}")
            typer.echo(f"Start: {res.manifest.start_date}")
            typer.echo(f"End: {res.manifest.end_date}")
            if res.manifest.error_type:
                typer.echo(f"Error: {res.manifest.error_type} - {res.manifest.error_message}")
        else:
            typer.echo("Not found")
    except Exception as e:
        _logger.error("Failed to load experiment", error=str(e))
        typer.echo("Failed to load experiment")

@app.command("delete")
def delete(
    exp_id: str = typer.Argument(..., help="Experiment ID to delete"),
    force: bool = typer.Option(False, "--force", help="Force deletion without prompt")
):
    """Delete an experiment (Destructive)."""
    if not force:
        _logger.warning("Deletion requires --force flag")
        typer.echo("Error: --force flag is required for destructive operations.")
        raise typer.Exit(code=1)
        
    allow_destructive = os.environ.get("QUANT_ALLOW_DESTRUCTIVE_EXECUTION", "").lower() == "true"
    if not allow_destructive:
        _logger.error("Destructive execution not authorized by environment")
        typer.echo("Error: QUANT_ALLOW_DESTRUCTIVE_EXECUTION=true is required in the environment.")
        raise typer.Exit(code=1)
        
    base_path = get_data_base_path()
    store = ResearchStore(base_path)
    
    res = store.load_experiment(exp_id)
    if res:
        store.delete_experiment(exp_id)
        _logger.info("Experiment deleted", experiment_id=exp_id)
        typer.echo(f"Deleted {exp_id}")
    else:
        _logger.warning("Experiment not found", experiment_id=exp_id)
        typer.echo("Not found")
