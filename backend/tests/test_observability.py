"""Request ids and log formatting (Module 15)."""

import json
import logging

from uuid import uuid4

from app.core.logging import JsonFormatter, RequestIdFilter
from app.core.request_context import request_id_var, resolve_request_id


BASE_URL = "/api/v1"


def test_every_response_has_a_request_id(client):

    response = client.get(f"{BASE_URL}/health")

    assert len(response.headers["X-Request-ID"]) == 32


def test_valid_incoming_request_id_is_reused(client):

    response = client.get(f"{BASE_URL}/health", headers={"X-Request-ID": "ci-run-42.step_3"})

    assert response.headers["X-Request-ID"] == "ci-run-42.step_3"


def test_unsafe_incoming_request_id_is_replaced(client):

    response = client.get(f"{BASE_URL}/health", headers={"X-Request-ID": "bad id\nwith newline"})

    assert response.headers["X-Request-ID"] != "bad id\nwith newline"
    assert len(response.headers["X-Request-ID"]) == 32


def test_error_bodies_include_the_request_id(client):

    response = client.get(f"{BASE_URL}/experiments/{uuid4()}", headers={"X-Request-ID": "trace-12345678"})

    assert response.status_code == 404
    assert response.json()["error"]["request_id"] == "trace-12345678"

    invalid = client.get(f"{BASE_URL}/experiments/not-a-uuid")
    assert invalid.json()["error"]["request_id"] == invalid.headers["X-Request-ID"]


def test_access_log_line(client, caplog):

    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get(f"{BASE_URL}/health")

    assert any("GET /api/v1/health 200" in record.getMessage() for record in caplog.records)


def test_resolve_request_id_rules():

    assert resolve_request_id("abcdefgh") == "abcdefgh"
    assert resolve_request_id("short") != "short"
    assert resolve_request_id("x" * 65) != "x" * 65
    assert resolve_request_id(None)


def test_json_formatter_includes_request_id():

    record = logging.LogRecord("app.test", logging.WARNING, __file__, 1, "hello %s", ("world",), None)
    token = request_id_var.set("req-abcdef12")

    try:
        RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)

    payload = json.loads(JsonFormatter().format(record))

    assert payload["message"] == "hello world"
    assert payload["level"] == "WARNING"
    assert payload["request_id"] == "req-abcdef12"
    assert payload["ts"].endswith("+00:00")
