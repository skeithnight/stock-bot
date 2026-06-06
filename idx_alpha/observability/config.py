import logging
import structlog
from typing import Any, Dict

from idx_alpha.observability.context import get_trace_context

def inject_trace_context(logger: logging.Logger, log_method: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Injects current context variables into the structured log."""
    ctx = get_trace_context()
    event_dict.update(ctx)
    return event_dict

def configure_logging(machine_readable: bool = False, log_level: int = logging.INFO) -> None:
    """Configures structlog natively."""
    
    # Processors applied to all log entries
    shared_processors = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        inject_trace_context,
    ]
    
    if machine_readable:
        formatter = structlog.processors.JSONRenderer()
    else:
        formatter = structlog.dev.ConsoleRenderer()
        
    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.UnicodeDecoder(),
            formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure stdlib logging backend
    logging.basicConfig(
        format="%(message)s",
        level=log_level,
    )
    
def get_logger(name: str) -> structlog.BoundLogger:
    return structlog.get_logger(name)
