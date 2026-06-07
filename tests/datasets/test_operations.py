import pytest
import pandas as pd
from unittest.mock import Mock
from idx_alpha.artifacts.models import ArtifactMetadata, ArtifactType, ArtifactStatus
from idx_alpha.datasets.models import DatasetSpec
from idx_alpha.datasets.operations import DatasetBuildOperation
from idx_alpha.datasets.validation import DatasetValidator
from idx_alpha.datasets.storage import DatasetWriter

def test_dataset_build_operation():
    registry = Mock()
    
    # Mock optimistic insert
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="ds_art", type=ArtifactType.DATASET, status=ArtifactStatus.PENDING,
        spec_hash="hash", metadata_payload={}, storage_path="", created_at="now", updated_at="now"
    )

    snapshot_loader = Mock()
    # Mock raw data: 2 symbols, 2 days
    df_aapl = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
        "close": [100.0, 101.0],
        "volume": [1000, 1100]
    })
    df_msft = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
        "close": [200.0, 202.0],
        "volume": [2000, 2200]
    })
    snapshot_loader.load_snapshot.return_value = {"aapl": df_aapl, "msft": df_msft}

    validator = DatasetValidator()
    
    writer = Mock()
    writer.write_dataset.return_value = ("/tmp/ds_art", "checksum_123", "shape_123", 1024)

    op = DatasetBuildOperation(registry, snapshot_loader, validator, writer)

    spec = DatasetSpec(
        provider_id="poly",
        universe=["aapl", "msft"],
        start_date="2020-01-01",
        end_date="2020-01-02",
        resolution="1d",
        adjustment_methodology="none",
        schema_version="v1",
        builder_version="v1",
        snapshot_id="snap1"
    )

    art_id = op.execute(spec)
    
    assert art_id == "ds_art"
    
    # Check transitions
    calls = registry.transition_status.call_args_list
    assert calls[0][0] == ("ds_art", ArtifactStatus.BUILDING)
    assert calls[1][0] == ("ds_art", ArtifactStatus.READY)
    
    # Check lineage
    registry.add_edge.assert_called_with(parent_id="snap1", child_id="ds_art", relationship="BUILT_FROM")
    
    # Check writer
    writer_args = writer.write_dataset.call_args[1]["matrices"]
    assert "close" in writer_args
    assert "volume" in writer_args
    assert list(writer_args["close"].columns) == ["aapl", "msft"]
    assert len(writer_args["close"]) == 2

    # Check returns
    assert "returns_1d" in writer_args
    assert "returns_5d" in writer_args
    assert "returns_10d" in writer_args
    assert "returns_20d" in writer_args
    
    # Check returns_1d logic
    ret_1d = writer_args["returns_1d"]
    # close aapl: 100, 101 -> ret_1d: 0.01, NaN
    assert abs(ret_1d.iloc[0]["aapl"] - 0.01) < 1e-5
    assert pd.isna(ret_1d.iloc[1]["aapl"])

    # Check metadata payload
    metadata_payload = registry.update_artifact_metadata.call_args[0][1]
    assert "price" in metadata_payload["namespace_catalog"]
    assert "returns" in metadata_payload["namespace_catalog"]
    assert metadata_payload["namespace_catalog"]["returns"] == ["1d", "5d", "10d", "20d"]
    assert metadata_payload["return_definition"] == "(close[t+h] / close[t]) - 1"

def test_operation_concurrent_ready():
    registry = Mock()
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="ds_art", type=ArtifactType.DATASET, status=ArtifactStatus.READY,
        spec_hash="hash", metadata_payload={}, storage_path="", created_at="now", updated_at="now"
    )
    
    op = DatasetBuildOperation(registry, Mock(), Mock(), Mock())
    spec = DatasetSpec(provider_id="poly", universe=["aapl"], start_date="2020", end_date="2021", resolution="1d", adjustment_methodology="none", schema_version="v1", builder_version="v1", snapshot_id="1")
    
    assert op.execute(spec) == "ds_art"
    registry.transition_status.assert_not_called()

def test_operation_checksum_failure():
    registry = Mock()
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="ds_art", type=ArtifactType.DATASET, status=ArtifactStatus.PENDING,
        spec_hash="hash", metadata_payload={}, storage_path="", created_at="now", updated_at="now"
    )
    
    snapshot_loader = Mock()
    snapshot_loader.load_snapshot.return_value = {"aapl": pd.DataFrame()}

    op = DatasetBuildOperation(registry, snapshot_loader, Mock(), Mock())
    
    spec = DatasetSpec(
        provider_id="poly", universe=["aapl"], start_date="2020", end_date="2021",
        resolution="1d", adjustment_methodology="none", schema_version="v1", builder_version="v1",
        snapshot_id="1", raw_data_checksum="invalid_checksum"
    )
    
    with pytest.raises(Exception, match="Checksum mismatch"):
        op.execute(spec)
        
    registry.transition_status.assert_any_call("ds_art", ArtifactStatus.FAILED)

def test_operation_unexpected_exception():
    registry = Mock()
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="ds_art", type=ArtifactType.DATASET, status=ArtifactStatus.PENDING,
        spec_hash="hash", metadata_payload={}, storage_path="", created_at="now", updated_at="now"
    )
    
    snapshot_loader = Mock()
    snapshot_loader.load_snapshot.side_effect = RuntimeError("Database down")

    op = DatasetBuildOperation(registry, snapshot_loader, Mock(), Mock())
    
    spec = DatasetSpec(provider_id="poly", universe=["aapl"], start_date="2020", end_date="2021", resolution="1d", adjustment_methodology="none", schema_version="v1", builder_version="v1", snapshot_id="1")
    
    with pytest.raises(RuntimeError, match="Database down"):
        op.execute(spec)
        
    registry.transition_status.assert_any_call("ds_art", ArtifactStatus.FAILED)
