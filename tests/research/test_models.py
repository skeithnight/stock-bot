import pytest
from dataclasses import FrozenInstanceError
from idx_alpha.research.models import ResearchManifest, ResearchResult

def test_manifest_immutable():
    manifest = ResearchManifest("id1", "hash1", "PENDING", "2026-06-01", "2026-06-30", "ts")
    with pytest.raises(FrozenInstanceError):
        manifest.status = "RUNNING"

def test_manifest_status_validation():
    with pytest.raises(ValueError, match="status must be one of"):
        ResearchManifest("id1", "hash1", "INVALID", "2026-06-01", "2026-06-30", "ts")

def test_manifest_success_validation_valid():
    manifest = ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", completion_timestamp="ts2")
    assert manifest.status == "SUCCESS"

def test_manifest_success_validation_invalid():
    with pytest.raises(ValueError, match="SUCCESS status must not have error fields"):
        ResearchManifest("id1", "hash1", "SUCCESS", "2026-06-01", "2026-06-30", "ts", error_type="Err")

def test_manifest_failed_validation_valid():
    manifest = ResearchManifest("id1", "hash1", "FAILED", "2026-06-01", "2026-06-30", "ts", completion_timestamp="ts2", error_type="Err", error_message="Msg")
    assert manifest.status == "FAILED"

def test_manifest_failed_validation_invalid():
    with pytest.raises(ValueError, match="FAILED status must have error fields"):
        ResearchManifest("id1", "hash1", "FAILED", "2026-06-01", "2026-06-30", "ts")

def test_manifest_lifecycle_validation_invalid():
    with pytest.raises(ValueError, match="PENDING status must have completion_timestamp=None"):
        ResearchManifest("id1", "hash1", "PENDING", "2026-06-01", "2026-06-30", "ts", completion_timestamp="ts2")
        
    with pytest.raises(ValueError, match="RUNNING status must have completion_timestamp=None"):
        ResearchManifest("id1", "hash1", "RUNNING", "2026-06-01", "2026-06-30", "ts", completion_timestamp="ts2")

def test_research_result():
    manifest = ResearchManifest("id1", "hash1", "PENDING", "2026-06-01", "2026-06-30", "ts")
    result = ResearchResult(manifest)
    assert result.manifest == manifest
