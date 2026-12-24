> **English** | [简体中文](README.zh-CN.md)

# ⚡ DevDock

> Lightweight Windows developer project dock — manage all your script-launched local apps in a single native icon wall, start/stop with one click, inspect live logs, and pin cleanly to the Windows Taskbar.

![Windows](https://img.shields.io/badge/Windows-WebView2%20%7C%20C%23-0078D4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-FastAPI%20%7C%20pywebview-3776AB?style=flat-square&logo=python&logoColor=white)

## Key Features

- **Launchpad Icon Wall**: Organize Python, Node.js, C++, and script-based projects with custom icons, colors, category filters, and instant search.
- **One-Click Start/Stop & Port Readiness Detection**: Runs commands silently in each project's working directory, waits up to 90s for local ports to actually listen before opening the browser, and stops both DevDock-managed process trees (`taskkill /F /T`) and externally started local-port services.
- **Built-In Live Log Drawer**: Stream stdout/stderr logs in a sleek bottom terminal drawer without cluttering your screen with console windows.
- **Single-Process Native Window + Unified Taskbar Icon**:
  - Hosts FastAPI and a native Edge WebView2 window inside one lightweight Python process (`desktop_app.py`).
  - Compiled ~12KB C# launcher (`DevDock.exe`) + Win32 `FindWindowW` & named mutex enforce **strict single-instance** behavior.
  - Binds a matching `System.AppUserModel.ID` via COM `IPropertyStore` on the shortcut and `SetCurrentProcessExplicitAppUserModelID` in the app so the pinned taskbar icon and running window merge into **one single icon**.

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Build native DevDock.exe, custom icon, and AUMID Desktop shortcut
powershell -ExecutionPolicy Bypass -File .\scripts\build_launcher.ps1
```

Right-click the generated Desktop `DevDock` shortcut → **Pin to taskbar**.

## Run Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
