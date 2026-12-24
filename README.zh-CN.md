> [English](README.md) | **简体中文**

# ⚡ DevDock — 个人项目一键启动台

> 把所有需要脚本启动的本地项目收进一个轻量桌面启动坞，点击图标一键启停，直接固定到 Windows 任务栏随时呼出。

## 核心特性

- **🎨 图标墙管理**：将所有 Python / Node / C++ / 脚本项目统一以图标卡片管理，支持分类筛选与即时搜索。
- **⚡ 点图标一键启停**：自动切换工作目录并后台无黑框运行启动脚本；若配置了本地 URL，待端口就绪自动打开浏览器。
- **🟢 实时状态监控**：同时识别 DevDock 托管进程与外部手动启动的端口服务，支持一键停止、全部停止。
- **📄 内置实时日志抽屉**：无需开一堆黑框终端，直接在面板底部查看每个项目的标准输出/错误日志。
- **📌 原生任务栏固定**：内置极轻量的原生 `DevDock.exe`（约 12KB，基于独立 App 窗口模式，无浏览器标签栏干扰），右键即可直接「固定到任务栏」。

## 快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 编译原生任务栏启动器 DevDock.exe 并生成图标
powershell -ExecutionPolicy Bypass -File .\scripts\build_launcher.ps1
```

双击 `DevDock.exe`（或桌面 `DevDock` 快捷方式）即可秒开独立窗口。

## 运行测试

```powershell
.\.venv\Scripts\pytest.exe -v
```
