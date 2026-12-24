from __future__ import annotations

import ctypes
import logging
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn
import webview

HOST = "127.0.0.1"
PORT = 8090
WINDOW_TITLE = "DevDock"
APP_USER_MODEL_ID = "DevDock.Desktop.App.1"
MUTEX_NAME = "Local\\DevDock_SingleInstance_Mutex"

ROOT_DIR = Path(__file__).resolve().parent
ICON_PATH = ROOT_DIR / "assets" / "dev_dock.ico"
LOG_FILE = ROOT_DIR / "data" / "devdock_server.log"


def _ensure_streams() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None or sys.stderr is None:
        log_fp = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_fp  # type: ignore[assignment]
        if sys.stderr is None:
            sys.stderr = log_fp  # type: ignore[assignment]


def _focus_existing_window() -> bool:
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, WINDOW_TITLE)
    if not hwnd:
        return False
    SW_RESTORE = 9
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
    user32.SetForegroundWindow(hwnd)
    return True


def _acquire_single_instance() -> int | None:
    if sys.platform != "win32":
        return 1
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, True, MUTEX_NAME)
    ERROR_ALREADY_EXISTS = 183
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        _focus_existing_window()
        return None
    return handle


def _set_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def _apply_win32_icon() -> None:
    """Ensure both small (titlebar) and big (Alt-Tab / taskbar) icons use dev_dock.ico."""
    if sys.platform != "win32" or not ICON_PATH.exists():
        return
    user32 = ctypes.windll.user32
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x00000010
    WM_SETICON = 0x0080

    for _ in range(30):
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            hicon_big = user32.LoadImageW(None, str(ICON_PATH), IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
            hicon_small = user32.LoadImageW(None, str(ICON_PATH), IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            if hicon_big:
                user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_big)
            if hicon_small:
                user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_small)
            return
        time.sleep(0.1)


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return True
    except OSError:
        return False


def _start_backend_server() -> uvicorn.Server:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stderr,
    )
    config = uvicorn.Config(
        "backend.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(60):
        if _port_open(HOST, PORT):
            break
        time.sleep(0.15)
    return server


def main() -> None:
    _ensure_streams()

    mutex_handle = _acquire_single_instance()
    if mutex_handle is None:
        return

    _set_app_user_model_id()

    server = None
    if not _port_open(HOST, PORT):
        server = _start_backend_server()

    window = webview.create_window(
        WINDOW_TITLE,
        f"http://{HOST}:{PORT}",
        width=1160,
        height=760,
        min_size=(860, 580),
        background_color="#0b1020",
    )

    threading.Thread(target=_apply_win32_icon, daemon=True).start()
    try:
        webview.start(icon=str(ICON_PATH) if ICON_PATH.exists() else None)
    finally:
        if server is not None:
            server.should_exit = True


if __name__ == "__main__":
    main()
