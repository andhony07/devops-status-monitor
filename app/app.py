"""DevOps Status Monitor — Flask Web Application.

Provides a lightweight, beginner-friendly monitoring dashboard and JSON API
endpoints that persist real request and startup counters to disk so Docker
volume persistence can be verified directly.
"""

from __future__ import annotations

import json
import os
import platform
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request

APP_NAME = "DevOps Status Monitor"
APP_VERSION = "1.0.0"

# Base directory is the repository/container root (one level above app/).
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(BASE_DIR / "data")))
STATUS_FILE = DATA_DIR / "status_log.json"

MAX_RECENT_EVENTS = 12
_file_lock = threading.Lock()

START_TIME_UTC = datetime.now(timezone.utc)
START_MONOTONIC = time.monotonic()

app = Flask(__name__)


def _utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _format_uptime(seconds: float) -> str:
    """Format elapsed seconds into a readable duration string."""
    total_seconds = max(0, int(seconds))
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)

    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0 or days > 0:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def _default_state() -> dict[str, Any]:
    """Return the initial structure for the persisted monitoring file."""
    now = _utc_now_iso()
    return {
        "first_recorded_at": now,
        "last_updated_at": now,
        "app_starts": 0,
        "dashboard_views": 0,
        "health_checks": 0,
        "status_requests": 0,
        "recent_events": [],
    }


def _ensure_data_dir() -> tuple[bool, str | None]:
    """Ensure the persistent data directory exists and is writable."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not os.access(DATA_DIR, os.W_OK):
            return False, f"Data directory is not writable: {DATA_DIR}"
        return True, None
    except OSError as exc:
        return False, str(exc)


def _read_state_unlocked() -> dict[str, Any]:
    """Load persisted state from disk. Caller must hold _file_lock."""
    if not STATUS_FILE.exists():
        return _default_state()

    try:
        raw = STATUS_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return _default_state()
    except (OSError, json.JSONDecodeError):
        return _default_state()

    default = _default_state()
    for key, value in default.items():
        data.setdefault(key, value)
    if not isinstance(data.get("recent_events"), list):
        data["recent_events"] = []
    return data


def _write_state_unlocked(state: dict[str, Any]) -> None:
    """Atomically write state JSON to disk. Caller must hold _file_lock."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".status_", suffix=".tmp", dir=str(DATA_DIR))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            json.dump(state, tmp_file, indent=2)
        os.replace(tmp_path, STATUS_FILE)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def record_event(
    counter_key: str,
    event_type: str,
    detail: str,
    *,
    add_to_recent: bool = True,
) -> tuple[dict[str, Any], bool, str | None]:
    """Increment a real event counter and persist it to the data volume."""
    writable, error = _ensure_data_dir()
    if not writable:
        return _default_state(), False, error

    with _file_lock:
        try:
            state = _read_state_unlocked()
            now = _utc_now_iso()
            state[counter_key] = int(state.get(counter_key, 0)) + 1
            state["last_updated_at"] = now

            if add_to_recent:
                event = {
                    "timestamp": now,
                    "type": event_type,
                    "detail": detail,
                }
                events = [event] + state.get("recent_events", [])
                state["recent_events"] = events[:MAX_RECENT_EVENTS]

            _write_state_unlocked(state)
            return state, True, None
        except OSError as exc:
            return _default_state(), False, str(exc)


def build_status_payload(
    state: dict[str, Any],
    storage_ok: bool,
    storage_error: str | None,
) -> dict[str, Any]:
    """Assemble live runtime and persisted monitoring status data."""
    uptime_seconds = round(time.monotonic() - START_MONOTONIC, 2)
    overall_status = "healthy" if storage_ok else "degraded"

    return {
        "application": {
            "name": APP_NAME,
            "version": APP_VERSION,
            "status": "operational" if storage_ok else "degraded",
            "environment": os.getenv("APP_ENV", "development"),
            "start_time_utc": START_TIME_UTC.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "uptime_seconds": uptime_seconds,
            "uptime_formatted": _format_uptime(uptime_seconds),
            "checked_at_utc": _utc_now_iso(),
        },
        "server": {
            "health": overall_status,
            "hostname": platform.node() or "unknown",
            "os": f"{platform.system()} {platform.release()}",
            "python_version": platform.python_version(),
            "pid": os.getpid(),
            "data_directory": str(DATA_DIR),
            "status_file": str(STATUS_FILE),
            "storage_writable": storage_ok,
            "storage_error": storage_error,
        },
        "api_health": {
            "status": overall_status,
            "endpoints": [
                {"path": "/", "method": "GET", "purpose": "Monitoring Dashboard", "status": "ok"},
                {"path": "/health", "method": "GET", "purpose": "JSON Health Check", "status": overall_status},
                {"path": "/api/status", "method": "GET", "purpose": "JSON Status & Metrics", "status": overall_status},
            ],
        },
        "monitoring_stats": {
            "app_starts": int(state.get("app_starts", 0)),
            "dashboard_views": int(state.get("dashboard_views", 0)),
            "health_checks": int(state.get("health_checks", 0)),
            "status_requests": int(state.get("status_requests", 0)),
            "total_recorded_hits": (
                int(state.get("dashboard_views", 0))
                + int(state.get("health_checks", 0))
                + int(state.get("status_requests", 0))
            ),
            "first_recorded_at": state.get("first_recorded_at", _utc_now_iso()),
            "last_updated_at": state.get("last_updated_at", _utc_now_iso()),
        },
        "recent_events": state.get("recent_events", []),
    }


@app.route("/")
def dashboard():
    """Render the DevOps Status Monitor dashboard."""
    state, storage_ok, storage_error = record_event(
        counter_key="dashboard_views",
        event_type="DASHBOARD_VIEW",
        detail=f"GET / from {request.remote_addr or 'unknown'}",
    )
    payload = build_status_payload(state, storage_ok, storage_error)
    return render_template("index.html", data=payload)


@app.route("/health")
def health():
    """Return JSON health status for container and uptime checks."""
    state, storage_ok, storage_error = record_event(
        counter_key="health_checks",
        event_type="HEALTH_CHECK",
        detail="GET /health",
        add_to_recent=False,
    )
    uptime_seconds = round(time.monotonic() - START_MONOTONIC, 2)
    status_code = 200 if storage_ok else 503

    return (
        jsonify(
            {
                "status": "healthy" if storage_ok else "degraded",
                "service": APP_NAME,
                "version": APP_VERSION,
                "uptime_seconds": uptime_seconds,
                "storage_writable": storage_ok,
                "storage_error": storage_error,
                "health_checks_recorded": int(state.get("health_checks", 0)),
                "timestamp_utc": _utc_now_iso(),
            }
        ),
        status_code,
    )


@app.route("/api/status")
def api_status():
    """Return detailed JSON application status and persisted counters."""
    state, storage_ok, storage_error = record_event(
        counter_key="status_requests",
        event_type="API_STATUS",
        detail=f"GET /api/status from {request.remote_addr or 'unknown'}",
    )
    payload = build_status_payload(state, storage_ok, storage_error)
    return jsonify(payload), (200 if storage_ok else 503)


def initialize_storage() -> None:
    """Record application startup in the persistent status file."""
    record_event(
        counter_key="app_starts",
        event_type="APP_START",
        detail=f"Process started (PID {os.getpid()}) on {platform.node() or 'unknown'}",
    )


initialize_storage()


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "5000"))
    app.run(host=host, port=port, debug=False)
