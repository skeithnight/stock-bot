from typing import Any, Dict
from idx_alpha.observability.config import get_logger

_logger = get_logger("audit_logger")

def emit_audit_event(event_name: str, payload: Dict[str, Any], level: str = "info") -> None:
    """Emits a structured audit log."""
    log_func = getattr(_logger, level, _logger.info)
    log_func(event_name, audit_payload=payload)

def audit_replay_success(domain: str, execution_date: str, target_hash: str) -> None:
    emit_audit_event("AUDIT_REPLAY_SUCCESS", {
        "domain": domain,
        "execution_date": execution_date,
        "hash": target_hash
    })

def audit_replay_hash_mismatch(domain: str, execution_date: str, expected_hash: str, actual_hash: str) -> None:
    emit_audit_event("AUDIT_REPLAY_HASH_MISMATCH", {
        "domain": domain,
        "execution_date": execution_date,
        "expected_hash": expected_hash,
        "actual_hash": actual_hash
    }, level="error")

def audit_replay_timestamp_mismatch(domain: str, execution_date: str, expected_ts: str, actual_ts: str) -> None:
    emit_audit_event("AUDIT_REPLAY_TIMESTAMP_MISMATCH", {
        "domain": domain,
        "execution_date": execution_date,
        "expected_timestamp": expected_ts,
        "actual_timestamp": actual_ts
    }, level="error")

def audit_orchestrator_abandoned(experiment_id: str, last_known_state: str) -> None:
    emit_audit_event("AUDIT_ORCHESTRATOR_ABANDONED", {
        "experiment_id": experiment_id,
        "last_known_state": last_known_state
    }, level="warning")

def audit_experiment_started(experiment_id: str, start_date: str, end_date: str) -> None:
    emit_audit_event("AUDIT_EXPERIMENT_STARTED", {
        "experiment_id": experiment_id,
        "start_date": start_date,
        "end_date": end_date
    })

def audit_experiment_completed(experiment_id: str) -> None:
    emit_audit_event("AUDIT_EXPERIMENT_COMPLETED", {
        "experiment_id": experiment_id
    })

def audit_experiment_failed(experiment_id: str, error_type: str, error_message: str) -> None:
    emit_audit_event("AUDIT_EXPERIMENT_FAILED", {
        "experiment_id": experiment_id,
        "error_type": error_type,
        "error_message": error_message
    }, level="error")

def audit_rebuild_started(domain: str, start_date: str, end_date: str) -> None:
    emit_audit_event("AUDIT_REBUILD_STARTED", {
        "domain": domain,
        "start_date": start_date,
        "end_date": end_date
    })

def audit_rebuild_completed(domain: str) -> None:
    emit_audit_event("AUDIT_REBUILD_COMPLETED", {
        "domain": domain
    })
