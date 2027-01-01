"""Unit tests for Flask IT Help Desk v2.0 security & tracing middleware."""

import sys
from pathlib import Path

from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.middleware_v2 import register_v2_middleware


def test_v2_middleware_headers_and_status():
    app = Flask(__name__)
    register_v2_middleware(app)

    client = app.test_client()
    r = client.get("/api/v2/status")
    assert r.status_code == 200
    assert r.get_json()["version"] == "2.0"
    assert "X-Request-ID" in r.headers
    assert "X-Response-Time-Ms" in r.headers
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
