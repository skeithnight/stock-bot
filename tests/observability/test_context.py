import pytest
import logging
import structlog
from idx_alpha.observability.context import bind_trace_context, clear_trace_context, get_trace_context
from idx_alpha.observability.config import configure_logging, get_logger

def test_context_binding():
    clear_trace_context()
    
    ctx = get_trace_context()
    assert "trace_id" not in ctx
    
    bind_trace_context(trace_id="test_123", experiment_id="exp_abc", execution_date="2025-01-01")
    
    ctx = get_trace_context()
    assert ctx["trace_id"] == "test_123"
    assert ctx["experiment_id"] == "exp_abc"
    assert ctx["execution_date"] == "2025-01-01"
    assert "domain" not in ctx
    
    clear_trace_context()
    ctx = get_trace_context()
    assert "trace_id" not in ctx

def test_structlog_injection(caplog):
    caplog.set_level(logging.INFO)
    configure_logging(machine_readable=True)
    clear_trace_context()
    bind_trace_context(trace_id="t-999", domain="Analytics")
    
    logger = get_logger("test.logger")
    logger.info("Test message")
    
    import json
    log_line = caplog.records[-1].message
    out_dict = json.loads(log_line)
    
    assert out_dict["trace_id"] == "t-999"
    assert out_dict["domain"] == "Analytics"
    assert out_dict["event"] == "Test message"
    
    clear_trace_context()

def test_configure_logging_console():
    configure_logging(machine_readable=False)
    logger = get_logger("test.logger")
    logger.info("Test console message")
