import pytest
import os
import json
import pyarrow.feather as feather
from idx_alpha.signals.operation import SignalGenerateOperation
from idx_alpha.signals.models import SignalSpec, ExecutionModel
from idx_alpha.signals.operators import OperatorRegistry
from idx_alpha.signals.storage import SignalArtifactWriter
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from tests.signals.test_execution import MockDatasetLoader

@pytest.fixture
def registry(tmp_path):
    db_path = str(tmp_path.absolute() / "test_registry.db")
    return ArtifactRegistry(db_path)

@pytest.fixture
def artifact_writer(tmp_path):
    return SignalArtifactWriter(str(tmp_path / "signals"))

def test_signal_generate_operation(registry, artifact_writer):
    ds_id = "dataset-123"
    ds_art = registry.register_artifact(
        type=ArtifactType.DATASET,
        spec_hash="ds-hash",
        payload={"namespaces": ["price"], "shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"},
        path="/tmp/ds"
    )
    ds_id = ds_art.artifact_id
    registry.transition_status(ds_id, ArtifactStatus.BUILDING)
    registry.transition_status(ds_id, ArtifactStatus.READY)
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"}
    )
    
    spec = SignalSpec(
        dataset_id=ds_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(ts_mean(price.close, 2))",
        author="agent-007"
    )
    
    signal_id = op.execute(spec)
    
    # Verify Registry
    art = registry.validate_artifact_exists(signal_id)
    assert art.status == ArtifactStatus.READY
    assert art.type == ArtifactType.SIGNAL
    assert art.metadata_payload.get("shape_hash") == "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"
    
    # Verify Lineage
    assert registry.validate_lineage(ancestor_id=ds_id, descendant_id=signal_id)
    
    # Verify Files
    signal_dir = os.path.join(artifact_writer.base_path, signal_id)
    assert os.path.exists(os.path.join(signal_dir, "signal.arrow"))
    assert os.path.exists(os.path.join(signal_dir, "metadata.json"))
    assert os.path.exists(os.path.join(signal_dir, "ast.json"))
    assert os.path.exists(os.path.join(signal_dir, "execution_report.json"))
    
    # Verify Arrow Content
    df = feather.read_feather(os.path.join(signal_dir, "signal.arrow"))
    assert "AAPL" in df.columns
    assert "MSFT" in df.columns
    assert len(df) == 3

def test_signal_generate_invalid_syntax(registry, artifact_writer):
    ds_art = registry.register_artifact(ArtifactType.DATASET, "dshash2", {"shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"}, "/path")
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"}
    )
    
    spec = SignalSpec(
        dataset_id=ds_art.artifact_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(price.close", # missing paren
        author="agent-007"
    )
    
    with pytest.raises(Exception):
        op.execute(spec)

def test_signal_generate_missing_dataset_hash(registry, artifact_writer):
    # Dataset missing shape_hash
    ds_art = registry.register_artifact(ArtifactType.DATASET, "dshash3", {"namespaces": ["price"]}, "/path")
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"}
    )
    
    spec = SignalSpec(
        dataset_id=ds_art.artifact_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(price.close)",
        author="agent-007"
    )
    
    with pytest.raises(ValueError, match="missing shape_hash metadata"):
        op.execute(spec)

def test_signal_generate_shape_hash_mismatch(registry, artifact_writer):
    # Dataset with WRONG shape_hash
    ds_art = registry.register_artifact(ArtifactType.DATASET, "dshash4", {"shape_hash": "wrong-hash"}, "/path")
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"}
    )
    
    spec = SignalSpec(
        dataset_id=ds_art.artifact_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(price.close)",
        author="agent-007"
    )
    
    from idx_alpha.signals.exceptions import InvalidSignalOutputError
    with pytest.raises(InvalidSignalOutputError, match="does not match dataset shape hash"):
        op.execute(spec)

def test_signal_generate_concurrent_build(registry, artifact_writer):
    # Setup dataset
    ds_id = "dataset-concurrent"
    ds_art = registry.register_artifact(
        type=ArtifactType.DATASET,
        spec_hash="ds-hash-conc",
        payload={"namespaces": ["price"], "shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"},
        path="/tmp/ds"
    )
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.READY)
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"},
        build_wait_timeout_seconds=1,
        poll_interval_seconds=0.1
    )
    
    spec = SignalSpec(
        dataset_id=ds_art.artifact_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(price.close)",
        author="agent-007"
    )
    
    # Pre-register the signal artifact and set to BUILDING
    import json
    import hashlib
    hash_payload = json.dumps({
        "dataset_id": spec.dataset_id,
        "execution_model": spec.execution_model.value,
        "logic": spec.logic,
        "parameters": spec.parameters,
        "dsl_version": spec.dsl_version
    }, sort_keys=True)
    spec_hash = hashlib.sha256(hash_payload.encode()).hexdigest()
    
    pre_art = registry.register_artifact(ArtifactType.SIGNAL, spec_hash, {"shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"}, "")
    registry.transition_status(pre_art.artifact_id, ArtifactStatus.BUILDING)
    
    # Executing should now block and timeout
    with pytest.raises(TimeoutError, match="Timeout waiting for artifact"):
        op.execute(spec)

def test_signal_generate_failed_build(registry, artifact_writer):
    ds_id = "dataset-failed"
    ds_art = registry.register_artifact(
        type=ArtifactType.DATASET,
        spec_hash="ds-hash-failed",
        payload={"namespaces": ["price"], "shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"},
        path="/tmp/ds"
    )
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.BUILDING)
    registry.transition_status(ds_art.artifact_id, ArtifactStatus.READY)
    
    op = SignalGenerateOperation(
        registry=registry,
        dataset_loader=MockDatasetLoader(),
        artifact_writer=artifact_writer,
        operator_registry=OperatorRegistry(),
        dataset_namespaces={"price"},
        build_wait_timeout_seconds=1,
        poll_interval_seconds=0.1
    )
    
    spec = SignalSpec(
        dataset_id=ds_art.artifact_id,
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="rank(price.close)",
        author="agent-007"
    )
    
    # Pre-register the signal artifact and set to FAILED
    import json
    import hashlib
    hash_payload = json.dumps({
        "dataset_id": spec.dataset_id,
        "execution_model": spec.execution_model.value,
        "logic": spec.logic,
        "parameters": spec.parameters,
        "dsl_version": spec.dsl_version
    }, sort_keys=True)
    spec_hash = hashlib.sha256(hash_payload.encode()).hexdigest()
    
    pre_art = registry.register_artifact(ArtifactType.SIGNAL, spec_hash, {"shape_hash": "50e0bf3e79a6f97bd1692efb048e5773cb2c617b8556383fbb40892a4696d9a4"}, "")
    registry.transition_status(pre_art.artifact_id, ArtifactStatus.FAILED)
    
    # Executing should immediately fail
    with pytest.raises(RuntimeError, match="is in FAILED state"):
        op.execute(spec)
