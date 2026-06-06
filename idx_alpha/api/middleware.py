import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from idx_alpha.observability.context import bind_trace_context, clear_trace_context

class TraceContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id") or str(uuid.uuid4())
        
        bind_trace_context(trace_id=trace_id, domain="API")
        try:
            response = await call_next(request)
            response.headers["X-Trace-Id"] = trace_id
            return response
        finally:
            clear_trace_context()
