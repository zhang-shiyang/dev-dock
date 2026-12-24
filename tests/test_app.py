from __future__ import annotations

import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app(projects_file=tmp_path / "projects.json", seed_defaults=False)
    return TestClient(app)


def test_health_and_ui(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.get("/api/health").json()["status"] == "ok"
    res = client.get("/")
    assert res.status_code == 200
    assert "DevDock" in res.text


def test_project_crud_start_logs_stop(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    # Create a lightweight Python sleep process to test real start/logs/stop lifecycle
    cmd = f'"{sys.executable}" -c "import time; print(\'DEV_DOCK_HELLO\', flush=True); time.sleep(30)"'
    create_resp = client.post(
        "/api/projects",
        json={
            "name": "DemoWorker",
            "description": "Test background worker",
            "category": "脚本",
            "icon": "⚡",
            "color": "#6366f1",
            "working_dir": str(tmp_path),
            "command": cmd,
            "url": "",
            "auto_open": False,
        },
    )
    assert create_resp.status_code == 200
    proj = create_resp.json()
    pid_id = proj["id"]
    assert proj["runtime"]["running"] is False

    # Update project
    upd = client.put(f"/api/projects/{pid_id}", json={"description": "Updated worker"})
    assert upd.status_code == 200
    assert upd.json()["description"] == "Updated worker"

    # Start project
    start_resp = client.post(f"/api/projects/{pid_id}/start")
    assert start_resp.status_code == 200
    assert start_resp.json()["running"] is True

    # Wait briefly for stdout log capture
    logs: list[str] = []
    for _ in range(15):
        logs = client.get(f"/api/projects/{pid_id}/logs").json()["logs"]
        if any("DEV_DOCK_HELLO" in line for line in logs):
            break
        time.sleep(0.15)
    assert any("DEV_DOCK_HELLO" in line for line in logs)

    # Stop project
    stop_resp = client.post(f"/api/projects/{pid_id}/stop")
    assert stop_resp.status_code == 200
    assert stop_resp.json()["running"] is False

    # Delete project
    del_resp = client.delete(f"/api/projects/{pid_id}")
    assert del_resp.status_code == 200
    assert client.get("/api/projects").json()["projects"] == []
