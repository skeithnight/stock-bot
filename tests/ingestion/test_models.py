import pytest
from idx_alpha.ingestion.models import JobManifest, FailureArtifact

class TestJobManifest:
    def test_manifest_to_dict(self):
        manifest = JobManifest(
            logical_job_id="test_id",
            execution_id="test_exec",
            dataset_type="ohlcv",
            start_time_iso="2026-06-04T00:00:00Z",
            end_time_iso="2026-06-04T00:01:00Z",
            status="PASSED",
            watermark_updated_to="2026-06-04",
            provider_used="idx_v1",
            records_fetched=100,
            strategy_name="IdxV1Strategy",
            strategy_version="1.0.0",
            validation_version="1.0"
        )
        d = manifest.to_dict()
        assert d["logical_job_id"] == "test_id"
        assert d["records_fetched"] == 100
        assert d["status"] == "PASSED"
        assert d["schema_version"] == "1.0"
        assert d["metadata"] == {}

    def test_manifest_defaults(self):
        manifest = JobManifest(
            logical_job_id="test_id", execution_id="test_exec", dataset_type="ohlcv",
            start_time_iso="2026", end_time_iso="2026", status="PASSED",
            watermark_updated_to="2026", provider_used="idx", records_fetched=0
        )
        assert manifest.schema_version == "1.0"
        assert manifest.metadata == {}

    def test_manifest_serialization(self):
        manifest = JobManifest(
            logical_job_id="test_id", execution_id="test_exec", dataset_type="ohlcv",
            start_time_iso="2026", end_time_iso="2026", status="PASSED",
            watermark_updated_to="2026", provider_used="idx", records_fetched=0,
            metadata={"future_field": "value", "feature_version": "99.99"}
        )
        d = manifest.to_dict()
        assert d["schema_version"] == "1.0"
        assert d["metadata"] == {"future_field": "value", "feature_version": "99.99"}

    def test_legacy_manifest_loading(self):
        legacy_json = {
            "logical_job_id": "test_id",
            "execution_id": "test_exec",
            "dataset_type": "ohlcv",
            "start_time_iso": "2026",
            "end_time_iso": "2026",
            "status": "PASSED",
            "watermark_updated_to": "2026",
            "provider_used": "idx",
            "records_fetched": 0,
            "strategy_name": "idx",
            "strategy_version": "1.0",
            "validation_version": "1.0"
        }
        # Unpack legacy JSON; missing schema_version and metadata should get defaults
        manifest = JobManifest(**legacy_json)
        assert manifest.schema_version == "1.0"
        assert manifest.metadata == {}

class TestFailureArtifact:
    def test_failure_artifact_creation(self):
        artifact = FailureArtifact(
            execution_id="test_exec",
            failure_type="SchemaDriftError",
            traceback="Traceback...",
            is_fatal=True
        )
        d = artifact.to_dict()
        assert d["failure_type"] == "SchemaDriftError"
        assert d["is_fatal"] is True

    def test_immutability(self):
        artifact = FailureArtifact(
            execution_id="test_exec",
            failure_type="SchemaDriftError",
            traceback="Traceback...",
            is_fatal=True
        )
        from dataclasses import FrozenInstanceError
        with pytest.raises(FrozenInstanceError):
            artifact.execution_id = "new_exec"
