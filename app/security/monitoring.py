"""HTTP observability without logging raw URLs, bodies or credentials."""

import json
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.security.metrics import HTTP_DURATION, HTTP_REQUESTS, REGISTRY

logger = logging.getLogger("talentsync.requests")
METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})


class RequestTelemetryMiddleware:
    """Measure HTTP requests including streamed responses."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        start = perf_counter()
        status_code = 500
        method = scope["method"] if scope["method"] in METHODS else "OTHER"

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                if scope["path"].startswith("/api/"):
                    headers["Cache-Control"] = "no-store"

            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        finally:
            elapsed = perf_counter() - start
            # Route templates are bounded; raw resource IDs and queries are not.
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            HTTP_REQUESTS.labels(
                method=method, route=route, status=str(status_code)
            ).inc()
            HTTP_DURATION.labels(method=method, route=route).observe(elapsed)

            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "method": method,
                        "route": route,
                        "status": status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                )
            )


def install_monitoring(app: FastAPI) -> None:
    """Attach telemetry once to the existing FastAPI application."""
    if getattr(app.state, "monitoring_installed", False):
        return

    app.state.monitoring_installed = True
    app.add_middleware(RequestTelemetryMiddleware)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Never echo passwords, uploaded content, tokens, or submitted values.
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
        # This endpoint is private: do not proxy or expose it publicly.
        return Response(
            content=generate_latest(REGISTRY),
            headers={
                "Content-Type": CONTENT_TYPE_LATEST,
                "Cache-Control": "no-store",
            },
        )
