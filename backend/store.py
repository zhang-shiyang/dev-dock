from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROJECTS_FILE = DATA_DIR / "projects.json"


class ProjectItem(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:10])
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=200)
    category: str = Field(default="Web 服务")
    icon: str = Field(default="🚀")
    color: str = Field(default="#4f46e5")
    working_dir: str = Field(..., min_length=1)
    command: str = Field(..., min_length=1)
    url: str = Field(default="")
    auto_open: bool = Field(default=True)
    order: int = Field(default=0)


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(default="", max_length=200)
    category: str = Field(default="Web 服务")
    icon: str = Field(default="🚀")
    color: str = Field(default="#4f46e5")
    working_dir: str = Field(..., min_length=1)
    command: str = Field(..., min_length=1)
    url: str = Field(default="")
    auto_open: bool = Field(default=True)


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    icon: str | None = None
    color: str | None = None
    working_dir: str | None = None
    command: str | None = None
    url: str | None = None
    auto_open: bool | None = None
    order: int | None = None


class ProjectStore:
    def __init__(self, file_path: Path | str = PROJECTS_FILE, seed_defaults: bool = True) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            initial = self._detect_default_projects() if seed_defaults else []
            self._write_raw([p.model_dump() for p in initial])

    def _detect_default_projects(self) -> list[ProjectItem]:
        defaults: list[ProjectItem] = []
        sibling_omni = ROOT_DIR.parent / "omni-tutor"
        if sibling_omni.exists():
            py_exe = sibling_omni / ".venv" / "Scripts" / "python.exe"
            cmd = f'"{py_exe}" run.py' if py_exe.exists() else "python run.py"
            defaults.append(
                ProjectItem(
                    name="OmniTutor",
                    description="AI 全能私人名师 · 自动联网备课与费曼学习",
                    category="AI 工具",
                    icon="🎓",
                    color="#6366f1",
                    working_dir=str(sibling_omni),
                    command=cmd,
                    url="http://127.0.0.1:8000",
                    auto_open=True,
                    order=0,
                )
            )
        return defaults

    def _read_raw(self) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            return []
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _write_raw(self, items: list[dict[str, Any]]) -> None:
        self.file_path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def list_projects(self) -> list[ProjectItem]:
        items = [ProjectItem(**d) for d in self._read_raw()]
        items.sort(key=lambda x: (x.order, x.name.lower()))
        return items

    def get_project(self, project_id: str) -> ProjectItem | None:
        for item in self.list_projects():
            if item.id == project_id:
                return item
        return None

    def create_project(self, body: ProjectCreate) -> ProjectItem:
        items = self.list_projects()
        next_order = (max((i.order for i in items), default=-1) + 1)
        new_item = ProjectItem(**body.model_dump(), order=next_order)
        items.append(new_item)
        self._write_raw([i.model_dump() for i in items])
        return new_item

    def update_project(self, project_id: str, body: ProjectUpdate) -> ProjectItem | None:
        items = self.list_projects()
        updated: ProjectItem | None = None
        patch = body.model_dump(exclude_none=True)
        for idx, item in enumerate(items):
            if item.id == project_id:
                merged = item.model_dump()
                merged.update(patch)
                updated = ProjectItem(**merged)
                items[idx] = updated
                break
        if updated is None:
            return None
        self._write_raw([i.model_dump() for i in items])
        return updated

    def delete_project(self, project_id: str) -> bool:
        items = self.list_projects()
        filtered = [i for i in items if i.id != project_id]
        if len(filtered) == len(items):
            return False
        self._write_raw([i.model_dump() for i in filtered])
        return True
