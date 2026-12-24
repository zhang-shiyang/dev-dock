from __future__ import annotations

import os
import socket
import subprocess
import threading
import time
import webbrowser
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from backend.store import ProjectItem


def _extract_local_port(url: str) -> int | None:
    if not url:
        return None
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host not in {"127.0.0.1", "localhost", "::1", "0.0.0.0"}:
            return None
        return parsed.port or (443 if parsed.scheme == "https" else 80)
    except Exception:
        return None


def _find_listening_pids_on_port(port: int) -> list[int]:
    """Find PIDs currently listening on a local TCP port (Windows netstat)."""
    if os.name != "nt":
        return []
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return []

    pids: set[int] = set()
    self_pid = os.getpid()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[3].upper() != "LISTENING":
            continue
        local_addr = parts[1]
        if local_addr.endswith(f":{port}"):
            try:
                pid = int(parts[4])
                if pid > 0 and pid != self_pid:
                    pids.add(pid)
            except ValueError:
                continue
    return sorted(pids)


def _kill_pid_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def _is_url_port_open(url: str, timeout: float = 0.25) -> bool:
    if not url:
        return False
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


@dataclass
class ManagedProcess:
    project_id: str
    proc: subprocess.Popen[str]
    started_at: str
    logs: deque[str] = field(default_factory=lambda: deque(maxlen=400))

    @property
    def alive(self) -> bool:
        return self.proc.poll() is None


class ProcessManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._processes: dict[str, ManagedProcess] = {}
        self._last_logs: dict[str, deque[str]] = {}

    def _reader_thread(self, managed: ManagedProcess) -> None:
        stream = managed.proc.stdout
        if stream is None:
            return
        try:
            for line in iter(stream.readline, ""):
                text = line.rstrip("\r\n")
                if text:
                    stamp = datetime.now().strftime("%H:%M:%S")
                    managed.logs.append(f"[{stamp}] {text}")
        except Exception:
            pass
        finally:
            code = managed.proc.poll()
            stamp = datetime.now().strftime("%H:%M:%S")
            managed.logs.append(f"[{stamp}] --- 进程已退出 (code={code}) ---")

    def get_status(self, project: ProjectItem) -> dict[str, Any]:
        with self._lock:
            managed = self._processes.get(project.id)
        if managed and managed.alive:
            ready = True
            if project.url and _extract_local_port(project.url) is not None:
                ready = _is_url_port_open(project.url, timeout=0.15)
            return {
                "running": True,
                "ready": ready,
                "managed": True,
                "pid": managed.proc.pid,
                "started_at": managed.started_at,
            }
        # Also detect externally started services via local URL port check
        if project.url and _is_url_port_open(project.url):
            return {
                "running": True,
                "ready": True,
                "managed": False,
                "pid": None,
                "started_at": None,
            }
        return {
            "running": False,
            "ready": False,
            "managed": False,
            "pid": None,
            "started_at": None,
        }

    def start(self, project: ProjectItem) -> dict[str, Any]:
        status = self.get_status(project)
        if status["running"]:
            if project.url and project.auto_open:
                webbrowser.open(project.url)
            return {"status": "already_running", **status}

        cwd = Path(project.working_dir)
        if not cwd.exists():
            raise FileNotFoundError(f"工作目录不存在：{project.working_dir}")

        creationflags = 0
        if os.name == "nt":
            creationflags = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        proc = subprocess.Popen(
            project.command,
            cwd=str(cwd),
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creationflags,
        )

        logs: deque[str] = deque(maxlen=400)
        stamp = datetime.now().strftime("%H:%M:%S")
        logs.append(f"[{stamp}] >>> 启动命令: {project.command}")
        logs.append(f"[{stamp}] >>> 工作目录: {project.working_dir}")

        managed = ManagedProcess(
            project_id=project.id,
            proc=proc,
            started_at=datetime.now().strftime("%H:%M:%S"),
            logs=logs,
        )
        with self._lock:
            self._processes[project.id] = managed
            self._last_logs[project.id] = logs

        threading.Thread(target=self._reader_thread, args=(managed,), daemon=True).start()

        if project.url and project.auto_open:
            threading.Thread(
                target=self._open_url_when_ready,
                args=(project.url, managed),
                daemon=True,
            ).start()

        return {
            "status": "started",
            "running": True,
            "managed": True,
            "pid": proc.pid,
            "started_at": managed.started_at,
        }

    def _open_url_when_ready(self, url: str, managed: ManagedProcess) -> None:
        # Wait up to 90s for heavy apps like ComfyUI/Next.js to bind their port.
        # Only open the browser once the port is actually accepting connections!
        for _ in range(300):
            if not managed.alive:
                return
            if _is_url_port_open(url, timeout=0.25):
                time.sleep(0.3)
                webbrowser.open(url)
                return
            time.sleep(0.3)

    def stop(self, project_id: str, project: ProjectItem | None = None) -> dict[str, Any]:
        stopped_any = False
        with self._lock:
            managed = self._processes.get(project_id)

        if managed and managed.alive:
            _kill_pid_tree(managed.proc.pid)
            stamp = datetime.now().strftime("%H:%M:%S")
            managed.logs.append(f"[{stamp}] >>> 已由 DevDock 停止")
            stopped_any = True

        # Also stop externally started processes listening on the project's local port
        if project and project.url:
            port = _extract_local_port(project.url)
            if port is not None:
                for ext_pid in _find_listening_pids_on_port(port):
                    _kill_pid_tree(ext_pid)
                    stopped_any = True

        return {"status": "stopped" if stopped_any else "not_running", "running": False}

    def stop_all(self, projects: list[ProjectItem] | None = None) -> int:
        stopped = 0
        seen: set[str] = set()
        if projects:
            for p in projects:
                seen.add(p.id)
                res = self.stop(p.id, project=p)
                if res.get("status") == "stopped":
                    stopped += 1
        with self._lock:
            remaining = [pid for pid, m in self._processes.items() if m.alive and pid not in seen]
        for project_id in remaining:
            res = self.stop(project_id)
            if res.get("status") == "stopped":
                stopped += 1
        return stopped

    def get_logs(self, project_id: str) -> list[str]:
        with self._lock:
            logs = self._last_logs.get(project_id)
            return list(logs) if logs else []
