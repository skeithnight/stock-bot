import pytest
import os
import json
import pandas as pd
from idx_alpha.signals.storage import SignalArtifactWriter
from idx_alpha.signals.ast import LiteralNode

def test_signal_artifact_writer(tmp_path):
    writer = SignalArtifactWriter(str(tmp_path))
    df = pd.DataFrame({"AAPL": [1, 2, 3]})
    ast = LiteralNode(1)
    meta = {"test": 123}
    
    artifact_dir = writer.write_artifact("sig-123", df, ast, meta, 50.0)
    
    assert os.path.exists(os.path.join(artifact_dir, "signal.arrow"))
    assert os.path.exists(os.path.join(artifact_dir, "ast.json"))
    assert os.path.exists(os.path.join(artifact_dir, "metadata.json"))
    assert os.path.exists(os.path.join(artifact_dir, "execution_report.json"))
    
    with open(os.path.join(artifact_dir, "execution_report.json")) as f:
        report = json.load(f)
        assert report["runtime_ms"] == 50.0
        assert report["nan_ratio"] == 0.0
        assert "Matrix is constant across cross-section" not in report["warnings"]

def test_signal_artifact_writer_constant_matrix(tmp_path):
    writer = SignalArtifactWriter(str(tmp_path))
    # std deviation of 1, 1, 1 is 0 -> constant matrix
    df = pd.DataFrame({"AAPL": [1, 1, 1], "MSFT": [1, 1, 1]})
    ast = LiteralNode(1)
    
    artifact_dir = writer.write_artifact("sig-456", df, ast, {}, 10.0)
    
    with open(os.path.join(artifact_dir, "execution_report.json")) as f:
        report = json.load(f)
        assert report["constant_matrix"] is True
        assert "Matrix is constant across cross-section" in report["warnings"]
