from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
import structlog
from idx_alpha.observability.config import configure_logging, get_logger
from idx_alpha.api.routers import health, experiments, capabilities, providers, executions, workers
from idx_alpha.api.middleware import TraceContextMiddleware

# Initialize structlog natively to override standard logging
configure_logging()
_logger = get_logger("api.main")

app = FastAPI(
    title="IDX Alpha API",
    version="1.0.0",
    description="Quantitative Research API Control Plane"
)

# Add Middleware
app.add_middleware(TraceContextMiddleware)

# Include Routers
app.include_router(health.router)
app.include_router(experiments.router)
app.include_router(capabilities.router)
app.include_router(providers.router)
app.include_router(executions.router)
app.include_router(workers.router)

@app.on_event("startup")
async def startup_event():
    _logger.info("FastAPI starting up", environment="production")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    _logger.error("Unhandled exception", error=str(exc), path=request.url.path, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"}
    )
