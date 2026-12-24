> [English](README.md) | **简体中文**

# ⚡ DevDock — 极轻量 Rust 原生项目启动台

> 基于 **Rust + Tauri v2 (WebView2)** 重构的 Windows 个人项目一键启动坞：单文件 **6.1 MB**、零运行时依赖、毫秒级启动、点击图标一键启停并直接固定到 Windows 任务栏。

![Rust](https://img.shields.io/badge/Rust-Tauri%20v2-DEA584?style=flat-square&logo=rust&logoColor=black)
![Windows](https://img.shields.io/badge/Windows-WebView2%20%7C%206.1MB-0078D4?style=flat-square&logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

## 核心特性

- **6.1 MB 纯原生单文件（零外部运行环境）**：纯 Rust + Tauri v2 内嵌前端界面并通过原生 IPC 直接通信，**彻底去掉 Python / FastAPI / 本地端口依赖**，双击秒开。
- **Launchpad 图标墙管理**：统一管理 Python / Node / C++ / 脚本项目，支持自定义图标、配色、分类筛选与即时搜索（配置保存在 `data/projects.json`）。
- **一键启停与端口就绪探测**：后台无黑框运行（`CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`），等待本地 TCP 端口真正就绪后再打开浏览器；停止时同时清理 DevDock 托管进程树（`taskkill /F /T`）与外部启动的同端口进程。
- **内置实时日志抽屉**：后台线程实时捕获每个项目的 stdout / stderr 到 400 行环形缓冲，无需弹黑框终端。
- **严格单实例 + 任务栏天然单图标**：Win32 `CreateMutexW` + `FindWindowW` 保证全局唯一实例，且 `DevDock.exe` 本身即是原生窗口宿主，直接固定到任务栏绝不分裂。

## 从源码编译

```powershell
cd src-tauri
cargo test
cargo build --release
Copy-Item .\target\release\dev-dock.exe ..\DevDock.exe
```

双击 `DevDock.exe` 即可使用（右键 `DevDock.exe` → **固定到任务栏**）。
