"""Tests for GET /health."""

from __future__ import annotations

from fastapi.testclient import TestClient

from oshey.main import create_app


def test_health_returns_200_with_db_connected():
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db_connected"] is True
    assert "version" in body
    assert "environment" in body
