"""FastAPI application entry point for AnalytIQ backend."""

from contextlib import asynccontextmanager
import time
from typing import AsyncGenerator
import uuid
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from app.api.v1.endpoints.health import check_health
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import setup_exception_handlers
from app.core.logging import get_logger, request_id_ctx, setup_logging
from app.schemas.health import HealthResponse

logger = get_logger(__name__)


class RequestTrackingMiddleware(BaseHTTPMiddleware):
    """Enforces request tracing, latency tracking, and HTTP security headers."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # Resolve or generate X-Request-ID
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_ctx.set(request_id)
        start_time = time.monotonic()

        try:
            response: Response = await call_next(request)
        except Exception:
            duration_ms = (time.monotonic() - start_time) * 1000
            logger.exception(
                "%s %s - Exception unhandled (%.2f ms)",
                request.method,
                request.url.path,
                duration_ms,
            )
            request_id_ctx.reset(token)
            raise

        duration_ms = (time.monotonic() - start_time) * 1000

        # Attach standard security and tracing headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Redact sensitive parameters from access logs
        logger.info(
            "%s %s -> %d (%.2f ms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )

        request_id_ctx.reset(token)
        return response


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifecycle management."""
    setup_logging()
    settings = get_settings()
    logger.info("Starting %s v%s in [%s] mode", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AnalytIQ API - AI-Powered Data Investigation Platform",
        docs_url=f"{settings.API_V1_PREFIX}/docs" if settings.APP_ENV != "production" else None,
        redoc_url=f"{settings.API_V1_PREFIX}/redoc" if settings.APP_ENV != "production" else None,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json" if settings.APP_ENV != "production" else None,
        lifespan=lifespan,
    )

    # Attach Request Tracking & Security Header Middleware
    app.add_middleware(RequestTrackingMiddleware)

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=["*"],
    )

    # Register centralized exception handlers
    setup_exception_handlers(app)

    # Root health endpoint for deployment platform health checks (e.g. Render /health)
    app.add_api_route(
        "/health",
        check_health,
        methods=["GET"],
        response_model=HealthResponse,
        tags=["Health"],
        summary="Service Health Probe",
    )

    # Register API routers
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_application()
