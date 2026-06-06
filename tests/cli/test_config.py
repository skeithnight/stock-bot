import os
import pytest
import typer
from idx_alpha.cli.config import get_data_base_path

def test_config_missing_variable(monkeypatch):
    monkeypatch.delenv("DATA_BASE_PATH", raising=False)
    
    with pytest.raises(typer.Exit) as exc_info:
        get_data_base_path()
    assert exc_info.value.exit_code == 1

def test_config_empty_variable(monkeypatch):
    monkeypatch.setenv("DATA_BASE_PATH", "   ")
    
    with pytest.raises(typer.Exit) as exc_info:
        get_data_base_path()
    assert exc_info.value.exit_code == 1

def test_config_relative_path(monkeypatch):
    monkeypatch.setenv("DATA_BASE_PATH", "data/sandbox")
    
    path = get_data_base_path()
    assert os.path.isabs(path)
    assert path.endswith("data/sandbox")

def test_config_absolute_path(monkeypatch):
    monkeypatch.setenv("DATA_BASE_PATH", "/absolute/path/to/data/sandbox")
    
    path = get_data_base_path()
    assert path == "/absolute/path/to/data/sandbox"
