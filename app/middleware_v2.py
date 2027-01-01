"""Production-grade security, request tracing & latency middleware for Flask IT Help Desk (v2.0)."""

import time
import uuid

from flask import g, request


def register_v2_middleware(app):
    """Attach security headers, request IDs, and response-time telemetry to a Flask app."""

    @app.before_request
    def _start_trace():
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        g.start_time = time.perf_counter()

    @app.after_request
    def _apply_headers(response):
        elapsed_ms = round((time.perf_counter() - getattr(g, "start_time", time.perf_counter())) * 1000, 2)
        response.headers["X-Request-ID"] = getattr(g, "request_id", str(uuid.uuid4()))
        response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/api/v2/status")
    def _v2_status():
        return {
            "status": "ok",
            "version": "2.0",
            "features": ["request_tracing", "latency_telemetry", "security_headers"],
        }

    return app
