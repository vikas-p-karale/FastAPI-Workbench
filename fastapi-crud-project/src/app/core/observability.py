
"""
Enterprise FastAPI Observability
--------------------------------
Features:
- Structured JSON logging
- Request correlation IDs
- PostgreSQL health checks
- Redis health checks
- Prometheus metrics
- Sentry error monitoring
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

import sentry_sdk
import structlog
from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sqlalchemy import text
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings

# ============================================================
# 1. CONFIGURATION
# ============================================================

APP_NAME = settings.APP_NAME
APP_VERSION = settings.APP_VERSION
ENVIRONMENT = settings.APP_ENV

LOG_LEVEL = settings.LOG_LEVEL

REQUEST_ID_HEADER = "X-Request-ID"

SENTRY_DSN = settings.SENTRY_DSN
SENTRY_TRACES_SAMPLE_RATE = (
    settings.SENTRY_TRACES_SAMPLE_RATE
)

HEALTH_CHECK_TIMEOUT = settings.HEALTH_CHECK_TIMEOUT


# ============================================================
# 2. STRUCTURED JSON LOGGING
# ============================================================

def configure_logging() -> None:
    """Configure structured JSON logging."""

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(
            fmt="iso",
            utc=True,
        ),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )

    root_logger = logging.getLogger()

    if not root_logger.handlers:
        root_logger.addHandler(logging.StreamHandler())

    for handler in root_logger.handlers:
        handler.setFormatter(formatter)

    root_logger.setLevel(LOG_LEVEL)

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


configure_logging()

logger = structlog.get_logger(__name__)


# ============================================================
# 3. PROMETHEUS METRICS
# ============================================================

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status_code"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(
        0.005,
        0.01,
        0.025,
        0.05,
        0.1,
        0.25,
        0.5,
        1.0,
        2.5,
        5.0,
        10.0,
    ),
)

HTTP_REQUEST_EXCEPTIONS = Counter(
    "http_request_exceptions_total",
    "Total unhandled HTTP request exceptions",
    ["method", "path"],
)


# ============================================================
# 4. REQUEST CORRELATION ID MIDDLEWARE
# ============================================================

class RequestContextMiddleware:
    """
    Pure ASGI middleware.

    Responsibilities:
    - Generate unique request ID.
    - Return request ID in response headers.
    - Add request ID to structured logs.
    - Track request duration and status.
    - Record Prometheus metrics.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())

        method = scope.get("method", "UNKNOWN")
        raw_path = scope.get("path", "/")

        start_time = time.perf_counter()
        status_code = 500

        # Exclude metrics scraping from application metrics.
        track_metrics = raw_path != "/metrics"

        async def send_wrapper(message: MutableMapping[str, Any]) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":

                status_code = message["status"]

                headers = list(message.get("headers", []))

                # Remove any existing request ID header.
                headers = [
                    (key, value)
                    for key, value in headers
                    if key.lower() != REQUEST_ID_HEADER.lower().encode()
                ]

                headers.append(
                    (
                        REQUEST_ID_HEADER.lower().encode(),
                        request_id.encode(),
                    )
                )

                message["headers"] = headers

            await send(message)

        try:
            # Preserve and restore the previous context.
            with structlog.contextvars.bound_contextvars(
                request_id=request_id,
            ):
                await self.app(
                    scope,
                    receive,
                    send_wrapper,
                )

        except Exception:
            route = scope.get("route")
            metric_path = getattr(route, "path", "unmatched")

            if track_metrics:
                HTTP_REQUEST_EXCEPTIONS.labels(
                    method=method,
                    path=metric_path,
                ).inc()

            logger.exception(
                "Unhandled request exception",
                method=method,
                path=metric_path,
            )

            raise

        finally:
            duration = time.perf_counter() - start_time

            route = scope.get("route")

            # Avoid raw URL parameters in metric labels.
            metric_path = getattr(route, "path", "unmatched")

            if track_metrics:

                HTTP_REQUESTS_TOTAL.labels(
                    method=method,
                    path=metric_path,
                    status_code=str(status_code),
                ).inc()

                HTTP_REQUEST_DURATION.labels(
                    method=method,
                    path=metric_path,
                ).observe(duration)

            with structlog.contextvars.bound_contextvars(
                request_id=request_id,
            ):
                logger.info(
                    "HTTP request completed",
                    method=method,
                    path=metric_path,
                    status_code=status_code,
                    duration_seconds=round(duration, 4),
                )


# ============================================================
# 5. DATABASE HEALTH CHECK
# ============================================================

async def check_postgresql(
    db_session_factory: Callable[..., Any] | None,
) -> dict[str, str]:

    if db_session_factory is None:
        return {"status": "not_configured"}

    try:
        async with db_session_factory() as session:
            await session.execute(text("SELECT 1"))

        return {"status": "healthy"}

    except Exception:
        logger.exception(
            "PostgreSQL health check failed"
        )

        return {"status": "unhealthy"}


# ============================================================
# 6. REDIS HEALTH CHECK
# ============================================================

async def check_redis(
    redis_client: Any | None,
) -> dict[str, str]:

    if redis_client is None:
        return {"status": "not_configured"}

    try:
        result = await redis_client.ping()

        if result:
            return {"status": "healthy"}

        return {"status": "unhealthy"}

    except Exception:
        logger.exception(
            "Redis health check failed"
        )

        return {"status": "unhealthy"}


# ============================================================
# 7. HEALTH CHECK TIMEOUT HANDLING
# ============================================================

async def run_health_check(
    check: Callable[..., Awaitable[dict[str, str]]],
    *args: Any,
) -> dict[str, str]:

    try:
        return await asyncio.wait_for(
            check(*args),
            timeout=HEALTH_CHECK_TIMEOUT,
        )

    except TimeoutError:
        logger.warning(
            "Health check timed out",
            check=check.__name__,
        )

        return {"status": "unhealthy"}

    except Exception:
        logger.exception(
            "Health check execution failed",
            check=check.__name__,
        )

        return {"status": "unhealthy"}


# ============================================================
# 8. SENTRY ERROR MONITORING
# ============================================================

def configure_error_monitoring() -> None:
    """Initialize Sentry error monitoring."""

    if not SENTRY_DSN:
        logger.warning(
            "Sentry disabled: SENTRY_DSN is not configured"
        )
        return

    if sentry_sdk.is_initialized():
        logger.info(
            "Sentry already initialized"
        )
        return

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=ENVIRONMENT,
        release=f"{APP_NAME}@{APP_VERSION}",
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
        ],
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
    )

    logger.info(
        "Sentry error monitoring initialized",
        environment=ENVIRONMENT,
        release=f"{APP_NAME}@{APP_VERSION}",
    )


# ============================================================
# 9. OBSERVABILITY REGISTRATION
# ============================================================

def configure_observability(
    app: FastAPI,
    db_session_factory: Callable[..., Any] | None = None,
    redis_client: Any | None = None,
) -> None:
    """
    Register application observability.

    Args:
        app:
            FastAPI application.

        db_session_factory:
            SQLAlchemy async session factory.

        redis_client:
            Redis async client.
    """

    # --------------------------------------------------------
    # Initialize Sentry
    # --------------------------------------------------------

    configure_error_monitoring()

    # --------------------------------------------------------
    # Request middleware
    # --------------------------------------------------------

    app.add_middleware(RequestContextMiddleware)

    # --------------------------------------------------------
    # LIVENESS CHECK
    # --------------------------------------------------------

    async def liveness() -> JSONResponse:

        return JSONResponse(
            {
                "status": "alive",
                "application": APP_NAME,
                "version": APP_VERSION,
            }
        )

    # --------------------------------------------------------
    # READINESS CHECK
    # --------------------------------------------------------

    async def readiness() -> JSONResponse:

        database, redis = await asyncio.gather(

            run_health_check(
                check_postgresql,
                db_session_factory,
            ),

            run_health_check(
                check_redis,
                redis_client,
            ),
        )

        components = {
            "postgresql": database["status"],
            "redis": redis["status"],
        }

        # Both configured dependencies are required.
        ready = all(
            status == "healthy"
            for status in components.values()
        )

        return JSONResponse(
            status_code=200 if ready else 503,
            content={
                "status": "ready" if ready else "not_ready",
                "application": APP_NAME,
                "version": APP_VERSION,
                "environment": ENVIRONMENT,
                "components": components,
            },
        )

    # --------------------------------------------------------
    # PROMETHEUS METRICS
    # --------------------------------------------------------

    async def metrics() -> Response:

        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

    # --------------------------------------------------------
    # REGISTER ENDPOINTS
    # --------------------------------------------------------

    app.add_api_route(
        "/health/live",
        liveness,
        methods=["GET"],
        include_in_schema=False,
    )

    app.add_api_route(
        "/health/ready",
        readiness,
        methods=["GET"],
        include_in_schema=False,
    )

    app.add_api_route(
        "/metrics",
        metrics,
        methods=["GET"],
        include_in_schema=False,
    )

    logger.info(
        "Observability initialized",
        application=APP_NAME,
        version=APP_VERSION,
        environment=ENVIRONMENT,
    )
