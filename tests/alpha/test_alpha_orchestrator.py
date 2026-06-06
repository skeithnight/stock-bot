import pytest
import pandas as pd
from unittest.mock import MagicMock

from idx_alpha.alpha.alpha_orchestrator import AlphaOrchestrator
from idx_alpha.alpha.alpha_pipeline import PipelineExecutionResult
from idx_alpha.alpha.exceptions import HashMismatchError
from idx_alpha.ingestion.persistence.artifact_publisher import JobManifest

@pytest.fixture
def orchestrator_setup():
    mock_pipeline = MagicMock()
    mock_pipeline.name = "test_pipe"
    
    mock_state = MagicMock()
    mock_publisher = MagicMock()
    mock_fs = MagicMock()
    
    # Return dummy dataframe
    mock_fs.read_feature_set.return_value = pd.DataFrame({'a': [1]})
    
    orch = AlphaOrchestrator(
        pipeline=mock_pipeline,
        state_store=mock_state,
        artifact_publisher=mock_publisher,
        feature_store=mock_fs
    )
    return orch, mock_pipeline, mock_state, mock_publisher

def test_orchestrator_success(orchestrator_setup):
    orch, pipe, state, pub = orchestrator_setup
    
    pipe.execute.return_value = PipelineExecutionResult(
        success=True, 
        manifest_metadata={"execution_stats": {"records_processed": 100}}
    )
    
    res = orch.execute("f_pipe", "1.0", "2026-01-01", 10)
    
    assert res is True
    # Verify triple commit step 2 & 3
    assert pub.publish_manifest.call_count == 1
    manifest = pub.publish_manifest.call_args[0][0]
    assert manifest.status == "SUCCESS"
    assert manifest.logical_job_id == "alpha_pipeline_test_pipe"
    assert manifest.watermark_updated_to == "2026-01-01"
    
    assert state.update_watermark.call_count == 1
    state.update_watermark.assert_called_with("alpha_pipeline_test_pipe", "2026-01-01")

def test_orchestrator_domain_failure(orchestrator_setup):
    orch, pipe, state, pub = orchestrator_setup
    
    # Domain failure
    pipe.execute.side_effect = HashMismatchError("Bad hash")
    
    res = orch.execute("f_pipe", "1.0", "2026-01-01", 10)
    
    assert res is False
    assert pub.publish_failure.call_count == 1
    assert pub.publish_manifest.call_count == 1
    
    manifest = pub.publish_manifest.call_args[0][0]
    assert manifest.status == "FAILED"
    assert manifest.watermark_updated_to == ""
    
    # Watermark must NOT be updated
    assert state.update_watermark.call_count == 0

def test_orchestrator_system_failure(orchestrator_setup):
    orch, pipe, state, pub = orchestrator_setup
    
    # System failure
    pipe.execute.side_effect = ValueError("System crashed")
    
    with pytest.raises(ValueError, match="System crashed"):
        orch.execute("f_pipe", "1.0", "2026-01-01", 10)
        
    assert pub.publish_failure.call_count == 1
    assert pub.publish_manifest.call_count == 1
    assert state.update_watermark.call_count == 0

def test_orchestrator_replay_success(orchestrator_setup):
    orch, pipe, state, pub = orchestrator_setup
    
    pipe.execute.return_value = PipelineExecutionResult(
        success=True, 
        manifest_metadata={"execution_stats": {"records_processed": 100}}
    )
    
    hist_manifest = JobManifest(
        logical_job_id="x", execution_id="orig_123", dataset_type="y", 
        start_time_iso="z", end_time_iso="z", status="SUCCESS", 
        watermark_updated_to="a", provider_used="b", records_fetched=1, metadata={}
    )
    
    res = orch.replay_execution("f_pipe", "1.0", "2026-01-01", 10, hist_manifest)
    
    assert res is True
    # Watermark NEVER updated in replay
    assert state.update_watermark.call_count == 0
    
    # Replay manifest published
    assert pub.publish_manifest.call_count == 1
    manifest = pub.publish_manifest.call_args[0][0]
    assert manifest.metadata.get("replay") is True
    assert manifest.metadata.get("original_execution_id") == "orig_123"

def test_orchestrator_replay_domain_failure(orchestrator_setup):
    orch, pipe, state, pub = orchestrator_setup
    
    pipe.execute.side_effect = HashMismatchError("Replay bad hash")
    
    hist_manifest = JobManifest(
        logical_job_id="x", execution_id="orig_123", dataset_type="y", 
        start_time_iso="z", end_time_iso="z", status="SUCCESS", 
        watermark_updated_to="a", provider_used="b", records_fetched=1, metadata={}
    )
    
    res = orch.replay_execution("f_pipe", "1.0", "2026-01-01", 10, hist_manifest)
    
    assert res is False
    manifest = pub.publish_manifest.call_args[0][0]
    assert manifest.status == "FAILED"
    assert manifest.metadata.get("replay") is True
