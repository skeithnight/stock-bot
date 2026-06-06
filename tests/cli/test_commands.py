import pytest
import os
import yaml
import json
from typer.testing import CliRunner
from idx_alpha.cli.main import app

runner = CliRunner()

@pytest.fixture(autouse=True)
def setup_env():
    os.environ["DATA_BASE_PATH"] = "/tmp/test_cli_sandbox"
    if "QUANT_ALLOW_DESTRUCTIVE_EXECUTION" in os.environ:
        del os.environ["QUANT_ALLOW_DESTRUCTIVE_EXECUTION"]
    yield
    if os.path.exists("/tmp/test_cli_sandbox"):
        import shutil
        shutil.rmtree("/tmp/test_cli_sandbox")

# --- HEALTH ---
def test_health_check_fail():
    os.environ["DATA_BASE_PATH"] = "/root/unreadable_sandbox_123"
    result = runner.invoke(app, ["health", "check"])
    assert result.exit_code == 1
    assert "Base path does not exist" in result.stdout

def test_health_check_success():
    os.makedirs("/tmp/test_cli_sandbox")
    result = runner.invoke(app, ["health", "check"])
    assert result.exit_code == 0
    assert "Health check passed" in result.stdout

# --- ADMIN SWEEP ---
def test_admin_sweep_dry_run():
    sandbox_path = "/tmp/test_cli_sandbox/sandbox"
    os.makedirs(os.path.join(sandbox_path, ".tmp_date=2025-01-01"))
    
    result = runner.invoke(app, ["admin", "sweep"])
    assert result.exit_code == 0
    assert "[Dry Run] Would delete" in result.stdout
    assert os.path.exists(os.path.join(sandbox_path, ".tmp_date=2025-01-01"))

def test_admin_sweep_apply():
    sandbox_path = "/tmp/test_cli_sandbox/sandbox"
    os.makedirs(os.path.join(sandbox_path, ".tmp_date=2025-01-01"))
    
    result = runner.invoke(app, ["admin", "sweep", "--apply"])
    assert result.exit_code == 0
    assert "Deleted" in result.stdout
    assert not os.path.exists(os.path.join(sandbox_path, ".tmp_date=2025-01-01"))

def test_admin_sweep_not_found():
    result = runner.invoke(app, ["admin", "sweep"])
    assert result.exit_code == 0
    assert "Sandbox path not found" in result.stdout

def test_admin_sweep_no_orphans():
    sandbox_path = "/tmp/test_cli_sandbox/sandbox"
    os.makedirs(sandbox_path)
    result = runner.invoke(app, ["admin", "sweep"])
    assert result.exit_code == 0
    assert "No orphan" in result.stdout

# --- RESEARCH DELETE ---
def test_research_delete_no_force():
    result = runner.invoke(app, ["research", "delete", "exp_123"])
    assert result.exit_code == 1
    assert "Error: --force flag is required" in result.stdout

def test_research_delete_no_env():
    result = runner.invoke(app, ["research", "delete", "exp_123", "--force"])
    assert result.exit_code == 1
    assert "Error: QUANT_ALLOW_DESTRUCTIVE_EXECUTION=true is required" in result.stdout

def test_research_delete_success():
    os.environ["QUANT_ALLOW_DESTRUCTIVE_EXECUTION"] = "true"
    sandbox_path = "/tmp/test_cli_sandbox/sandbox/exp_123"
    os.makedirs(sandbox_path)
    
    manifest = {
        "experiment_id": "exp_123",
        "experiment_hash": "hash",
        "status": "SUCCESS",
        "start_date": "2025-01-01",
        "end_date": "2025-01-10",
        "execution_timestamp": "2026-01-01T00:00:00"
    }
    with open(os.path.join(sandbox_path, "manifest.json"), "w") as f:
        json.dump(manifest, f)
        
    result = runner.invoke(app, ["research", "delete", "exp_123", "--force"])
    assert result.exit_code == 0
    assert "Deleted exp_123" in result.stdout
    assert not os.path.exists(sandbox_path)

def test_research_delete_not_found():
    os.environ["QUANT_ALLOW_DESTRUCTIVE_EXECUTION"] = "true"
    result = runner.invoke(app, ["research", "delete", "exp_999", "--force"])
    assert result.exit_code == 0
    assert "Not found" in result.stdout

# --- RESEARCH LIST & SHOW ---
def test_research_list_and_show():
    sandbox_path = "/tmp/test_cli_sandbox/sandbox/exp_123"
    os.makedirs(sandbox_path)
    manifest = {
        "experiment_id": "exp_123",
        "experiment_hash": "hash123",
        "status": "SUCCESS",
        "start_date": "2025-01-01",
        "end_date": "2025-01-10",
        "execution_timestamp": "2026-01-01T00:00:00"
    }
    with open(os.path.join(sandbox_path, "manifest.json"), "w") as f:
        json.dump(manifest, f)
        
    # List
    res_list = runner.invoke(app, ["research", "list"])
    assert res_list.exit_code == 0
    assert "exp_123" in res_list.stdout
    assert "SUCCESS" in res_list.stdout
    
    # Show
    res_show = runner.invoke(app, ["research", "show", "exp_123"])
    assert res_show.exit_code == 0
    assert "Experiment ID: exp_123" in res_show.stdout

def test_research_show_not_found():
    res = runner.invoke(app, ["research", "show", "exp_999"])
    assert res.exit_code == 0
    assert "Not found" in res.stdout

# --- RESEARCH RUN ---
def test_research_run_config_load(tmp_path):
    config = {
        "strategy_name": "TestStrat",
        "parameter_set": {"a": 1},
        "universe": ["AAPL"],
        "benchmark_symbol": "SPY",
        "risk_free_rate": 0.02,
        "schema_version": "1.0"
    }
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(config, f)
        
    result = runner.invoke(app, ["research", "run", "-c", str(config_path), "-s", "2025-01-01", "-e", "2025-01-10", "--id", "exp_123"])
    assert result.exit_code == 1
    assert os.path.exists("/tmp/test_cli_sandbox/sandbox/exp_123")

def test_research_run_invalid_config():
    result = runner.invoke(app, ["research", "run", "-c", "nonexistent.yaml", "-s", "2025-01-01", "-e", "2025-01-10"])
    assert result.exit_code == 1

# --- PRODUCTION REBUILD ---
def test_production_rebuild_no_force():
    result = runner.invoke(app, ["production", "rebuild"])
    assert result.exit_code == 1
    assert "Error: --force flag is required" in result.stdout

def test_production_rebuild_no_env():
    result = runner.invoke(app, ["production", "rebuild", "--force"])
    assert result.exit_code == 1
    assert "QUANT_ALLOW_DESTRUCTIVE_EXECUTION=true is required" in result.stdout

def test_production_rebuild_success():
    os.environ["QUANT_ALLOW_DESTRUCTIVE_EXECUTION"] = "true"
    result = runner.invoke(app, ["production", "rebuild", "--force"])
    assert result.exit_code == 0
    assert "Rebuild completed" in result.stdout

def test_production_run_daily():
    result = runner.invoke(app, ["production", "run-daily"])
    assert result.exit_code == 0
    assert "Daily run completed" in result.stdout

# --- AUDIT ---
def test_audit_verify():
    result = runner.invoke(app, ["audit", "verify", "exp_123"])
    assert result.exit_code == 0
    assert "Verified exp_123" in result.stdout
