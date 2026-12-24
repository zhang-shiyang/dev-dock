> **English** | [简体中文](README.zh-CN.md)

# ⚡ DevDock

> Ultra-lightweight native Windows developer project dock built with **Rust + Tauri v2 (WebView2)** — organize all your script-launched local apps in a single native icon wall, start/stop with one click, inspect live logs, and pin cleanly to the Windows Taskbar.

![Rust](https://img.shields.io/badge/Rust-Tauri%20v2-DEA584?style=flat-square&logo=rust&logoColor=black)
![Windows](https://img.shields.io/badge/Windows-WebView2%20%7C%206.1MB-0078D4?style=flat-square&logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

## Key Features

- **Single 6.1 MB Native Binary (Zero Runtime Dependencies)**: Pure Rust + Tauri v2 with embedded HTML/CSS/JS assets and native IPC (`window.__TAURI__.core.invoke`) — no Python, no Node.js runtime, no localhost HTTP port required.
- **Launchpad Icon Wall**: Manage Python, Node.js, C++, and script-based projects with custom icons, colors, category filters, and instant search (`data/projects.json`).
- **One-Click Start/Stop & Port Readiness Detection**: Runs commands silently (`CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`), waits for local TCP ports to actually listen before opening the browser, and stops both DevDock-managed process trees (`taskkill /F /T`) and externally started local-port services (`netstat -ano`).
- **Built-In Live Log Drawer**: Streams stdout/stderr into an in-memory 400-line ring buffer per project without spawning console windows.
- **Strict Single-Instance + Unified Taskbar Icon**: Uses Win32 `CreateMutexW` + `FindWindowW` so clicking the pinned taskbar icon always focuses the existing native `DevDock.exe` window — zero duplicate windows, zero split taskbar icons.

## Build from Source

```powershell
cd src-tauri
cargo test
cargo build --release
Copy-Item .\target\release\dev-dock.exe ..\DevDock.exe
```

Double-click `DevDock.exe` (or right-click → **Pin to taskbar**).
