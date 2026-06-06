import json
import logging
import pytest
from idx_alpha.observability.audit import (
    audit_replay_success,
    audit_replay_hash_mismatch,
    audit_replay_timestamp_mismatch,
    audit_orchestrator_abandoned,
    audit_experiment_started,
    audit_experiment_completed,
    audit_experiment_failed,
    audit_rebuild_started,
    audit_rebuild_completed
)
from idx_alpha.observability.config import configure_logging

def test_audit_logging_schema(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    
    audit_replay_success("Analytics", "2025-01-01", "hash_abc")
    
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    
    assert out_dict["event"] == "AUDIT_REPLAY_SUCCESS"
    assert out_dict["audit_payload"]["domain"] == "Analytics"
    assert out_dict["audit_payload"]["hash"] == "hash_abc"

def test_audit_error_level(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    
    audit_experiment_failed("exp_123", "ValueError", "bad config")
    
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    
    assert out_dict["event"] == "AUDIT_EXPERIMENT_FAILED"
    assert out_dict["level"] == "error"
    assert out_dict["audit_payload"]["error_type"] == "ValueError"

def test_audit_hash_mismatch(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    
    audit_replay_hash_mismatch("Risk", "2025-01-01", "hash_a", "hash_b")
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    assert out_dict["event"] == "AUDIT_REPLAY_HASH_MISMATCH"
    assert out_dict["level"] == "error"

def test_audit_ts_mismatch(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    audit_replay_timestamp_mismatch("Risk", "2025-01-01", "ts_a", "ts_b")
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    assert out_dict["event"] == "AUDIT_REPLAY_TIMESTAMP_MISMATCH"

def test_audit_abandoned(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    audit_orchestrator_abandoned("exp_123", "RUNNING")
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    assert out_dict["event"] == "AUDIT_ORCHESTRATOR_ABANDONED"
    assert out_dict["level"] == "warning"

def test_audit_rebuilds(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    audit_rebuild_started("Execution", "2025-01-01", "2025-01-10")
    audit_rebuild_completed("Execution")
    
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    assert out_dict["event"] == "AUDIT_REBUILD_COMPLETED"
