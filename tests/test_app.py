"""Automated pytest suite for the DevOps Status Monitor Flask application.

These tests use Flask's built-in test client and pytest's ``tmp_path`` fixture
so every test runs against an isolated temporary directory and never modifies
the project's real ``data/status_log.json`` file.
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

# Ensure the project root is importable when pytest runs from any working dir.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create a Flask test client backed by an isolated temporary data directory.

    Because ``app/app.py`` reads ``APP_DATA_DIR`` and runs ``initialize_storage()``
    at module import time, we set the environment variable *before* importing or
    reloading the module so test data is always written inside ``tmp_path``.
    """
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))

    if "app.app" in sys.modules:
        app_module = importlib.reload(sys.modules["app.app"])
    else:
        app_module = importlib.import_module("app.app")

    app_module.app.config.update(TESTING=True)

    with app_module.app.test_client() as test_client:
        yield test_client


def test_dashboard_returns_html(client) -> None:
    """GET / should return HTTP 200 with the HTML monitoring dashboard."""
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.content_type

    html = response.get_data(as_text=True)
    assert "DevOps Status Monitor" in html
    assert "Persisted Monitoring Statistics" in html


def test_health_returns_healthy_json(client) -> None:
    """GET /health should return HTTP 200 and JSON with status 'healthy'."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.is_json

    payload = response.get_json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "DevOps Status Monitor"
    assert payload["storage_writable"] is True
    assert payload["health_checks_recorded"] == 1
    assert payload["timestamp_utc"].endswith("Z")


def test_health_check_increments_counter_without_recent_event(client, tmp_path: Path) -> None:
    """Routine /health checks should increment health_checks but stay out of recent_events."""
    response = client.get("/health")
    assert response.status_code == 200

    status_file = tmp_path / "status_log.json"
    assert status_file.exists()

    state = json.loads(status_file.read_text(encoding="utf-8"))
    assert state["health_checks"] == 1
    assert all(event["type"] != "HEALTH_CHECK" for event in state["recent_events"])


def test_api_status_returns_application_info_and_stats(client, tmp_path: Path) -> None:
    """GET /api/status should return HTTP 200 with app metadata and monitoring stats."""
    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.is_json

    payload = response.get_json()

    # Verify application metadata section
    application = payload["application"]
    assert application["name"] == "DevOps Status Monitor"
    assert application["status"] == "operational"
    assert "version" in application
    assert application["start_time_utc"].endswith("Z")
    assert application["uptime_seconds"] >= 0

    # Verify server health points to the isolated temp directory
    server = payload["server"]
    assert server["health"] == "healthy"
    assert server["storage_writable"] is True
    assert Path(server["data_directory"]) == tmp_path

    # Verify API health overview
    assert payload["api_health"]["status"] == "healthy"
    assert len(payload["api_health"]["endpoints"]) == 3

    # Verify persisted monitoring statistics
    stats = payload["monitoring_stats"]
    assert stats["app_starts"] == 1
    assert stats["status_requests"] == 1
    assert stats["dashboard_views"] == 0
    assert stats["health_checks"] == 0
    assert stats["total_recorded_hits"] == 1
