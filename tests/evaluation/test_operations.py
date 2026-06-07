import pytest
import os
import pandas as pd
import pyarrow.feather as feather
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.evaluation.operations import EvaluationOperation
from idx_alpha.evaluation.models import EvaluationSpec
from idx_alpha.evaluation.storage import EvaluationArtifactWriter
from idx_alpha.evaluation.exceptions import AlignmentError, LineageError

@pytest.fixture
def registry(tmp_path):
    db_path = str(tmp_path / "test_registry.db")
    return ArtifactRegistry(db_path)

@pytest.fixture
def paths(tmp_path):
    dataset_path = str(tmp_path / "datasets")
    signal_path = str(tmp_path / "signals")
    eval_path = str(tmp_path / "evaluations")
    os.makedirs(dataset_path, exist_ok=True)
    os.makedirs(signal_path, exist_ok=True)
    os.makedirs(eval_path, exist_ok=True)
    return dataset_path, signal_path, eval_path

def setup_mock_data(registry, paths):
    dataset_path, signal_path, eval_path = paths
    
    # Register Dataset
    ds_art = registry.register_artifact(ArtifactType.DATASET, "ds_hash", {"namespaces": ["price"]}, "")
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.READY)
    ds_id = ds_art.artifact_id
    
    # Write Dataset Returns files
    ds_dir = os.path.join(dataset_path, ds_id)
    os.makedirs(ds_dir, exist_ok=True)
    
    idx = pd.date_range("2026-01-01", periods=5)
    cols = ["AAPL", "MSFT"]
    
    for h in [1, 5, 10, 20]:
        ret_df = pd.DataFrame([[0.01, -0.01]] * 5, index=idx, columns=cols)
        ret_df.to_parquet(os.path.join(ds_dir, f"returns_{h}d.parquet"))
    
    # Register Signal
    sig_art = registry.register_artifact(ArtifactType.SIGNAL, "sig_hash", {"shape_hash": "mock"}, "")
    registry.transition_status(sig_art.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(sig_art.artifact_id, ArtifactStatus.READY)
    sig_id = sig_art.artifact_id
    
    # Link Lineage
    registry.add_edge(ds_id, sig_id, "GENERATED_ON")
    
    # Write Signal Arrow file
    sig_dir = os.path.join(signal_path, sig_id)
    os.makedirs(sig_dir, exist_ok=True)
    
    sig_df = pd.DataFrame([[1.0, 2.0]] * 5, index=idx, columns=cols)
    sig_df.index.name = "date" # ensures index has name
    feather.write_feather(sig_df, os.path.join(sig_dir, "signal.arrow"))
    
    return ds_id, sig_id

def test_evaluation_success_path(registry, paths):
    dataset_path, signal_path, eval_path = paths
    ds_id, sig_id = setup_mock_data(registry, paths)
    
    writer = EvaluationArtifactWriter(eval_path)
    op = EvaluationOperation(registry, writer, dataset_path, signal_path)
    
    spec = EvaluationSpec(signal_id=sig_id, dataset_id=ds_id)
    eval_id = op.execute(spec)
    
    art = registry.validate_artifact_exists(eval_id)
    assert art.status == ArtifactStatus.READY
    
    # Validate Metadata Flattening
    meta = art.metadata_payload
    assert "mean_ic_1d" in meta
    assert "ic_ir_5d" in meta
    assert "coverage" in meta
    assert "turnover" in meta
    
    # Validate storage
    eval_dir = os.path.join(eval_path, eval_id)
    metrics_path = os.path.join(eval_dir, "evaluation_timeseries.parquet")
    assert os.path.exists(metrics_path)
    
    metrics_df = pd.read_parquet(metrics_path)
    assert "date" in metrics_df.columns
    assert "ic_1d" in metrics_df.columns
    assert "ic_20d" in metrics_df.columns
    assert "coverage" in metrics_df.columns
    assert "turnover" in metrics_df.columns
    assert "top_05_quantile_stability" in metrics_df.columns
    
def test_evaluation_lineage_failure(registry, paths):
    dataset_path, signal_path, eval_path = paths
    ds_id, sig_id = setup_mock_data(registry, paths)
    
    # Create a completely separate dataset without lineage
    ds_art2 = registry.register_artifact(ArtifactType.DATASET, "ds_hash2", {}, "")
    registry.transition_status(ds_art2.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(ds_art2.artifact_id, ArtifactStatus.READY)
    
    writer = EvaluationArtifactWriter(eval_path)
    op = EvaluationOperation(registry, writer, dataset_path, signal_path)
    
    spec = EvaluationSpec(signal_id=sig_id, dataset_id=ds_art2.artifact_id)
    with pytest.raises(LineageError):
        op.execute(spec)

def test_evaluation_alignment_failure(registry, paths):
    dataset_path, signal_path, eval_path = paths
    ds_id, sig_id = setup_mock_data(registry, paths)
    
    # Overwrite signal arrow file with misaligned columns
    idx = pd.date_range("2026-01-01", periods=5)
    misaligned_df = pd.DataFrame([[1.0, 2.0]] * 5, index=idx, columns=["MSFT", "AAPL"]) # Swapped columns
    feather.write_feather(misaligned_df, os.path.join(signal_path, sig_id, "signal.arrow"))
    
    writer = EvaluationArtifactWriter(eval_path)
    op = EvaluationOperation(registry, writer, dataset_path, signal_path)
    
    spec = EvaluationSpec(signal_id=sig_id, dataset_id=ds_id)
    with pytest.raises(AlignmentError, match="Column alignment failed"):
        op.execute(spec)

def test_evaluation_deduplication(registry, paths):
    dataset_path, signal_path, eval_path = paths
    ds_id, sig_id = setup_mock_data(registry, paths)
    
    writer = EvaluationArtifactWriter(eval_path)
    op = EvaluationOperation(registry, writer, dataset_path, signal_path)
    
    spec = EvaluationSpec(signal_id=sig_id, dataset_id=ds_id)
    eval_id1 = op.execute(spec)
    eval_id2 = op.execute(spec)
    
    assert eval_id1 == eval_id2

def test_evaluation_missing_files(registry, paths):
    dataset_path, signal_path, eval_path = paths
    ds_id, sig_id = setup_mock_data(registry, paths)
    
    # Remove signal
    os.remove(os.path.join(signal_path, sig_id, "signal.arrow"))
    
    writer = EvaluationArtifactWriter(eval_path)
    op = EvaluationOperation(registry, writer, dataset_path, signal_path)
    spec = EvaluationSpec(signal_id=sig_id, dataset_id=ds_id)
    with pytest.raises(FileNotFoundError):
        op.execute(spec)
