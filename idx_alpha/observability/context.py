import contextvars
from typing import Optional, Dict, Any

# Context variables with empty defaults
trace_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("trace_id", default=None)
experiment_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("experiment_id", default=None)
domain_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("domain", default=None)
execution_date_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("execution_date", default=None)

# Capability Engine Reservations
execution_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("execution_id", default=None)
capability_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("capability_id", default=None)
provider_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("provider_id", default=None)

def bind_trace_context(
    trace_id: Optional[str] = None,
    experiment_id: Optional[str] = None,
    domain: Optional[str] = None,
    execution_date: Optional[str] = None,
    execution_id: Optional[str] = None,
    capability_id: Optional[str] = None,
    provider_id: Optional[str] = None
) -> None:
    """Updates the current execution context."""
    if trace_id is not None:
        trace_id_var.set(trace_id)
    if experiment_id is not None:
        experiment_id_var.set(experiment_id)
    if domain is not None:
        domain_var.set(domain)
    if execution_date is not None:
        execution_date_var.set(execution_date)
    if execution_id is not None:
        execution_id_var.set(execution_id)
    if capability_id is not None:
        capability_id_var.set(capability_id)
    if provider_id is not None:
        provider_id_var.set(provider_id)

def clear_trace_context() -> None:
    """Clears the execution context."""
    trace_id_var.set(None)
    experiment_id_var.set(None)
    domain_var.set(None)
    execution_date_var.set(None)
    execution_id_var.set(None)
    capability_id_var.set(None)
    provider_id_var.set(None)

def get_trace_context() -> Dict[str, Any]:
    """Retrieves the current context for logging injection."""
    ctx = {}
    if trace_id_var.get(): ctx["trace_id"] = trace_id_var.get()
    if experiment_id_var.get(): ctx["experiment_id"] = experiment_id_var.get()
    if domain_var.get(): ctx["domain"] = domain_var.get()
    if execution_date_var.get(): ctx["execution_date"] = execution_date_var.get()
    if execution_id_var.get(): ctx["execution_id"] = execution_id_var.get()
    if capability_id_var.get(): ctx["capability_id"] = capability_id_var.get()
    if provider_id_var.get(): ctx["provider_id"] = provider_id_var.get()
    return ctx
