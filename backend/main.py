from __future__ import annotations

import os
import subprocess
import webbrowser
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.runner import ProcessManager
from backend.store import ProjectCreate, ProjectStore, ProjectUpdate, ROOT_DIR

FRONTEND_DIR = ROOT_DIR / "frontend"


def create_app(
    projects_file: Path | str | None = None,
    seed_defaults: bool = True,
) -> FastAPI:
    app = FastAPI(title="DevDock", version="1.0.0")
    store = ProjectStore(projects_file, seed_defaults=seed_defaults) if projects_file else ProjectStore(seed_defaults=seed_defaults)
    runner = ProcessManager()
    app.state.store = store
    app.state.runner = runner

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    async def serve_index() -> FileResponse:
        index_path = FRONTEND_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="index.html not found")
        return FileResponse(index_path)

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "DevDock"}

    @app.get("/api/projects")
    async def list_projects() -> dict[str, Any]:
        projects = store.list_projects()
        enriched = []
        for p in projects:
            data = p.model_dump()
            data["runtime"] = runner.get_status(p)
            enriched.append(data)
        return {"projects": enriched}

    @app.post("/api/projects")
    async def create_project(body: ProjectCreate) -> dict[str, Any]:
        item = store.create_project(body)
        data = item.model_dump()
        data["runtime"] = runner.get_status(item)
        return data

    @app.put("/api/projects/{project_id}")
    async def update_project(project_id: str, body: ProjectUpdate) -> dict[str, Any]:
        item = store.update_project(project_id, body)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        data = item.model_dump()
        data["runtime"] = runner.get_status(item)
        return data

    @app.delete("/api/projects/{project_id}")
    async def delete_project(project_id: str) -> dict[str, bool]:
        item = store.get_project(project_id)
        runner.stop(project_id, project=item)
        ok = store.delete_project(project_id)
        if not ok:
            raise HTTPException(status_code=404, detail="项目不存在")
        return {"deleted": True}

    @app.post("/api/projects/{project_id}/start")
    async def start_project(project_id: str) -> dict[str, Any]:
        item = store.get_project(project_id)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        try:
            return runner.start(item)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"启动失败：{exc}") from exc

    @app.post("/api/projects/{project_id}/stop")
    async def stop_project(project_id: str) -> dict[str, Any]:
        item = store.get_project(project_id)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        return runner.stop(project_id, project=item)

    @app.post("/api/projects/{project_id}/restart")
    async def restart_project(project_id: str) -> dict[str, Any]:
        item = store.get_project(project_id)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        runner.stop(project_id, project=item)
        try:
            return runner.start(item)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/projects/{project_id}/open-url")
    async def open_project_url(project_id: str) -> dict[str, bool]:
        item = store.get_project(project_id)
        if not item or not item.url:
            raise HTTPException(status_code=400, detail="该项目未配置访问地址")
        webbrowser.open(item.url)
        return {"opened": True}

    @app.post("/api/projects/{project_id}/open-folder")
    async def open_project_folder(project_id: str) -> dict[str, bool]:
        item = store.get_project(project_id)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        folder = Path(item.working_dir)
        if not folder.exists():
            raise HTTPException(status_code=400, detail=f"目录不存在：{item.working_dir}")
        if os.name == "nt":
            os.startfile(str(folder))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(folder)])
        return {"opened": True}

    @app.get("/api/projects/{project_id}/logs")
    async def get_project_logs(project_id: str) -> dict[str, Any]:
        item = store.get_project(project_id)
        if not item:
            raise HTTPException(status_code=404, detail="项目不存在")
        return {"project_id": project_id, "logs": runner.get_logs(project_id)}

    @app.post("/api/stop-all")
    async def stop_all_projects() -> dict[str, int]:
        stopped = runner.stop_all(store.list_projects())
        return {"stopped_count": stopped}

    return app


app = create_app()
