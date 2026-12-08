"""HTTP middleware helpers (Flask request hooks)."""
from __future__ import annotations

import logging
import time

from flask import Flask, g, request

from . import settings
from .guards import allowed_origins
from .metrics import observe_request
from .utils import generate_request_id

_CORS_METHODS = "GET, POST, PUT, DELETE, OPTIONS"
_CORS_HEADERS = "Content-Type, Authorization"


def _cors_origin() -> str | None:
    """Return the request's origin when it is allowlisted, else None.

    The embeddable forms are same-origin, so this used to be `*` for no reason. Echoing an
    allowlisted origin keeps third-party JS working while removing the blanket permission.
    """
    origin = (request.headers.get("Origin") or "").rstrip("/")
    if not origin:
        return None
    allowed = allowed_origins()
    return origin if origin in allowed else None


def _apply_cors(response, origin: str | None):
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = _CORS_METHODS
        response.headers["Access-Control-Allow-Headers"] = _CORS_HEADERS
    response.headers.setdefault("Vary", "Origin")
    return response


def register_request_hooks(app: Flask) -> None:
    """Attach before/after request handlers for logging and correlation."""
    if settings.STRICT_ORIGIN_CHECK and not allowed_origins():
        logging.warning(
            "STRICT_ORIGIN_CHECK is enabled but no ALLOWED_ORIGINS is configured; "
            "the origin check is skipped until one is set")

    @app.before_request
    def attach_request_id_and_log():  # type: ignore[unused-ignore]
        rid = request.headers.get("X-Request-Id")
        if not rid:
            rid = generate_request_id()
            request.environ["HTTP_X_REQUEST_ID"] = rid
        request.request_id = rid  # type: ignore[attr-defined]

        if settings.ENABLE_REQUEST_LOGS:
            try:
                logging.info(
                    "request.start",
                    extra={
                        "request_id": rid,
                        "method": request.method,
                        "path": request.path,
                        "remote_addr": request.remote_addr,
                    },
                )
            except Exception:
                pass

        try:
            g._start_time = time.time()
        except Exception:
            g._start_time = None  # type: ignore[attr-defined]

    @app.after_request
    def add_request_id_header(response):  # type: ignore[unused-ignore]
        try:
            rid = getattr(request, "request_id", None) or request.environ.get(
                "HTTP_X_REQUEST_ID")
            if rid:
                response.headers["X-Request-Id"] = rid

            if settings.ENABLE_REQUEST_LOGS:
                try:
                    logging.info(
                        "request.end",
                        extra={
                            "request_id": rid,
                            "status": response.status_code,
                            "path": request.path,
                        },
                    )
                except Exception:
                    pass

            start_time = getattr(g, "_start_time", None)
            observe_request(request.method, request.path,
                            start_time, response.status_code)
        except Exception:
            pass
        return response

    @app.after_request
    def add_cors_headers(response):  # type: ignore[unused-ignore]
        if request.path.startswith("/api/"):
            _apply_cors(response, _cors_origin())
        return response

    @app.before_request
    def handle_options():  # type: ignore[unused-ignore]
        if request.method == "OPTIONS":
            response = _apply_cors(app.response_class(), _cors_origin())
            response.headers["Access-Control-Max-Age"] = "600"
            return response
