import json
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

logger = logging.getLogger("talentsync.requests")


def install_monitoring(app: FastAPI) -> None:
    """Install once, on the application's shared FastAPI instance."""
    registry = CollectorRegistry()
    requests = Counter(
        "talentsync_http_requests",
        "HTTP request count",
        ["method", "route", "status"],
        registry=registry,
    )
    latency = Histogram(
        "talentsync_http_request_duration_seconds",
        "HTTP request duration in seconds",
        ["method", "route"],
        registry=registry,
    )

    @app.middleware("http")
    async def record_request(request: Request, call_next):
        request_id = str(uuid4())
        start = perf_counter()
        code = 500
        try:
            response = await call_next(request)
            code = response.status_code
            response.headers["X-Request-ID"] = request_id
            if request.url.path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            elapsed = perf_counter() - start
            route = getattr(request.scope.get("route"), "path", "unmatched")
            # Avoid unbounded labels from arbitrary URL paths, methods or query strings.
            method = (
                request.method
                if request.method
                in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
                else "OTHER"
            )
            if route != "/metrics":
                requests.labels(method, route, str(code)).inc()
                latency.labels(method, route).observe(elapsed)
                logger.info(
                    json.dumps(
                        {
                            "event": "http_request",
                            "request_id": request_id,
                            "method": method,
                            "route": route,
                            "status": code,
                            "duration_ms": round(elapsed * 1000, 2),
                        }
                    )
                )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        # Default validation errors may include submitted input (including passwords).
        errors = [
            {
                "type": error["type"],
                "loc": error["loc"],
                "msg": "Invalid request field.",
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        # Must remain accessible only on the private backend network.
        return Response(
            content=generate_latest(registry),
            media_type=CONTENT_TYPE_LATEST,
        )
