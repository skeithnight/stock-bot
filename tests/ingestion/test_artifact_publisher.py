import pytest
import os
import json
import tempfile
from unittest.mock import patch
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher, ArtifactPublisherError
from idx_alpha.ingestion.models import StorageConfig, JobManifest, FailureArtifact

@pytest.fixture
def artifact_publisher():
    with tempfile.TemporaryDirectory() as tmpdirname:
        config = StorageConfig(
            raw_path=os.path.join(tmpdirname, "raw"),
            validated_path=os.path.join(tmpdirname, "validated"),
            failed_path=os.path.join(tmpdirname, "failed"),
            manifests_path=os.path.join(tmpdirname, "manifests")
        )
        yield ArtifactPublisher(config)

def test_publish_manifest(artifact_publisher):
    manifest = JobManifest(
        logical_job_id="job_ohlcv",
        execution_id="exec_123",
        dataset_type="ohlcv",
        start_time_iso="2026-06-04T00:00:00Z",
        end_time_iso="2026-06-04T00:01:00Z",
        status="PASSED",
        watermark_updated_to="2026-06-01",
        provider_used="idx",
        records_fetched=100,
        strategy_name="IdxV1Strategy",
        strategy_version="1.0.0",
        validation_version="1.0.0"
    )
    artifact_publisher.publish_manifest(manifest)
    
    expected_path = os.path.join(artifact_publisher.config.manifests_path, "job_ohlcv_exec_123.json")
    assert os.path.exists(expected_path)
    
    with open(expected_path, "r") as f:
        data = json.load(f)
        assert data["logical_job_id"] == "job_ohlcv"
        assert data["status"] == "PASSED"

def test_publish_failure(artifact_publisher):
    failure = FailureArtifact(
        execution_id="exec_123",
        failure_type="SchemaDriftError",
        traceback="Traceback...",
        is_fatal=True
    )
    artifact_publisher.publish_failure(failure)
    
    expected_path = os.path.join(artifact_publisher.config.failed_path, "exec_123_failure.json")
    assert os.path.exists(expected_path)
    
    with open(expected_path, "r") as f:
        data = json.load(f)
        assert data["failure_type"] == "SchemaDriftError"
        assert data["is_fatal"] is True

def test_atomic_write_failure_cleans_tmp(artifact_publisher):
    failure = FailureArtifact(
        execution_id="exec_123",
        failure_type="SchemaDriftError",
        traceback="Traceback...",
        is_fatal=True
    )
    with patch("os.replace") as mock_replace:
        mock_replace.side_effect = Exception("Crash")
        with pytest.raises(ArtifactPublisherError):
            artifact_publisher.publish_failure(failure)
            
    tmp_path = os.path.join(artifact_publisher.config.failed_path, "exec_123_failure.json.tmp")
    assert not os.path.exists(tmp_path)
