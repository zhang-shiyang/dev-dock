use crate::store::ProjectItem;
use chrono::Local;
use serde::Serialize;
use std::collections::{HashMap, HashSet, VecDeque};
use std::io::{BufRead, BufReader};
use std::net::{SocketAddr, TcpStream};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;
#[cfg(windows)]
const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;

#[derive(Debug, Clone, Serialize)]
pub struct RuntimeStatus {
    pub running: bool,
    pub ready: bool,
    pub managed: bool,
    pub pid: Option<u32>,
    pub started_at: Option<String>,
}

struct ManagedProcess {
    child: Child,
    started_at: String,
    logs: Arc<Mutex<VecDeque<String>>>,
}

pub struct ProcessManager {
    processes: Mutex<HashMap<String, ManagedProcess>>,
    last_logs: Mutex<HashMap<String, Arc<Mutex<VecDeque<String>>>>>,
}

fn now_hms() -> String {
    Local::now().format("%H:%M:%S").to_string()
}

fn push_log(logs: &Arc<Mutex<VecDeque<String>>>, line: String) {
    if let Ok(mut guard) = logs.lock() {
        if guard.len() >= 400 {
            guard.pop_front();
        }
        guard.push_back(line);
    }
}

pub fn extract_local_port(url: &str) -> Option<u16> {
    let trimmed = url.trim();
    if trimmed.is_empty() {
        return None;
    }
    let after_scheme = trimmed
        .strip_prefix("http://")
        .or_else(|| trimmed.strip_prefix("https://"))?;
    let host_port = after_scheme.split('/').next()?;
    let (host, port_str) = match host_port.rsplit_once(':') {
        Some((h, p)) => (h.to_lowercase(), Some(p)),
        None => (host_port.to_lowercase(), None),
    };
    if host != "127.0.0.1" && host != "localhost" && host != "0.0.0.0" {
        return None;
    }
    if let Some(ps) = port_str {
        ps.parse::<u16>().ok()
    } else if trimmed.starts_with("https://") {
        Some(443)
    } else {
        Some(80)
    }
}

pub fn is_port_open(port: u16, timeout_ms: u64) -> bool {
    let addr: SocketAddr = ([127, 0, 0, 1], port).into();
    TcpStream::connect_timeout(&addr, Duration::from_millis(timeout_ms)).is_ok()
}

fn find_listening_pids_on_port(port: u16) -> Vec<u32> {
    let mut cmd = Command::new("netstat");
    cmd.args(["-ano", "-p", "TCP"]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);

    let Ok(output) = cmd.output() else {
        return Vec::new();
    };
    let text = String::from_utf8_lossy(&output.stdout);
    let suffix = format!(":{port}");
    let self_pid = std::process::id();
    let mut pids = HashSet::new();

    for line in text.lines() {
        let parts: Vec<&str> = line.split_whitespace().collect();
        if parts.len() < 5 || !parts[3].eq_ignore_ascii_case("LISTENING") {
            continue;
        }
        if parts[1].ends_with(&suffix) {
            if let Ok(pid) = parts[4].parse::<u32>() {
                if pid > 0 && pid != self_pid {
                    pids.insert(pid);
                }
            }
        }
    }
    let mut list: Vec<u32> = pids.into_iter().collect();
    list.sort();
    list
}

fn kill_pid_tree(pid: u32) {
    let mut cmd = Command::new("taskkill");
    cmd.args(["/F", "/T", "/PID", &pid.to_string()]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    let _ = cmd.stdout(Stdio::null()).stderr(Stdio::null()).status();
}

pub fn open_browser_url(url: &str) -> Result<(), String> {
    if url.trim().is_empty() {
        return Err("该项目未配置访问地址".to_string());
    }
    let mut cmd = Command::new("cmd");
    cmd.args(["/C", "start", "", url.trim()]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    cmd.spawn().map_err(|e| format!("无法打开浏览器: {e}"))?;
    Ok(())
}

pub fn open_explorer_folder(dir: &str) -> Result<(), String> {
    if !Path::new(dir).exists() {
        return Err(format!("目录不存在：{dir}"));
    }
    Command::new("explorer")
        .arg(dir)
        .spawn()
        .map_err(|e| format!("无法打开目录: {e}"))?;
    Ok(())
}

impl ProcessManager {
    pub fn new() -> Self {
        Self {
            processes: Mutex::new(HashMap::new()),
            last_logs: Mutex::new(HashMap::new()),
        }
    }

    pub fn get_status(&self, project: &ProjectItem) -> RuntimeStatus {
        let mut alive_pid: Option<(u32, String)> = None;
        if let Ok(mut guard) = self.processes.lock() {
            if let Some(m) = guard.get_mut(&project.id) {
                match m.child.try_wait() {
                    Ok(None) => {
                        alive_pid = Some((m.child.id(), m.started_at.clone()));
                    }
                    _ => {}
                }
            }
        }

        if let Some((pid, started_at)) = alive_pid {
            let ready = match extract_local_port(&project.url) {
                Some(port) => is_port_open(port, 120),
                None => true,
            };
            return RuntimeStatus {
                running: true,
                ready,
                managed: true,
                pid: Some(pid),
                started_at: Some(started_at),
            };
        }

        if let Some(port) = extract_local_port(&project.url) {
            if is_port_open(port, 120) {
                return RuntimeStatus {
                    running: true,
                    ready: true,
                    managed: false,
                    pid: None,
                    started_at: None,
                };
            }
        }

        RuntimeStatus {
            running: false,
            ready: false,
            managed: false,
            pid: None,
            started_at: None,
        }
    }

    pub fn start(&self, project: &ProjectItem) -> Result<String, String> {
        let st = self.get_status(project);
        if st.running {
            if !project.url.is_empty() && project.auto_open {
                let _ = open_browser_url(&project.url);
            }
            return Ok("already_running".to_string());
        }

        let cwd = Path::new(&project.working_dir);
        if !cwd.exists() {
            return Err(format!("工作目录不存在：{}", project.working_dir));
        }

        let mut cmd = Command::new("cmd");
        #[cfg(windows)]
        {
            cmd.raw_arg("/S")
                .raw_arg("/C")
                .raw_arg(format!("\"{}\"", project.command));
            cmd.creation_flags(CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP);
        }
        #[cfg(not(windows))]
        {
            cmd.args(["/C", &project.command]);
        }
        cmd.current_dir(cwd)
            .env("PYTHONIOENCODING", "utf-8")
            .env("PYTHONUNBUFFERED", "1")
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());

        let mut child = cmd.spawn().map_err(|e| format!("启动失败：{e}"))?;
        let pid = child.id();

        let logs = Arc::new(Mutex::new(VecDeque::with_capacity(400)));
        push_log(&logs, format!("[{}] >>> 启动命令: {}", now_hms(), project.command));
        push_log(&logs, format!("[{}] >>> 工作目录: {}", now_hms(), project.working_dir));

        if let Some(stdout) = child.stdout.take() {
            let logs_c = Arc::clone(&logs);
            thread::spawn(move || {
                let reader = BufReader::new(stdout);
                for line in reader.lines().map_while(Result::ok) {
                    if !line.trim().is_empty() {
                        push_log(&logs_c, format!("[{}] {}", now_hms(), line));
                    }
                }
            });
        }
        if let Some(stderr) = child.stderr.take() {
            let logs_c = Arc::clone(&logs);
            thread::spawn(move || {
                let reader = BufReader::new(stderr);
                for line in reader.lines().map_while(Result::ok) {
                    if !line.trim().is_empty() {
                        push_log(&logs_c, format!("[{}] {}", now_hms(), line));
                    }
                }
            });
        }

        let managed = ManagedProcess {
            child,
            started_at: now_hms(),
            logs: Arc::clone(&logs),
        };

        if let Ok(mut guard) = self.processes.lock() {
            guard.insert(project.id.clone(), managed);
        }
        if let Ok(mut guard) = self.last_logs.lock() {
            guard.insert(project.id.clone(), logs);
        }

        // Wait up to 90s for local port readiness before opening browser
        if project.auto_open {
            if let Some(port) = extract_local_port(&project.url) {
                let url = project.url.clone();
                thread::spawn(move || {
                    for _ in 0..300 {
                        if is_port_open(port, 200) {
                            thread::sleep(Duration::from_millis(250));
                            let _ = open_browser_url(&url);
                            return;
                        }
                        thread::sleep(Duration::from_millis(300));
                    }
                });
            }
        }

        let _ = pid;
        Ok("started".to_string())
    }

    pub fn stop(&self, project: &ProjectItem) -> bool {
        let mut stopped_any = false;
        let mut managed_pid: Option<(u32, Arc<Mutex<VecDeque<String>>>)> = None;

        if let Ok(mut guard) = self.processes.lock() {
            if let Some(m) = guard.get_mut(&project.id) {
                if matches!(m.child.try_wait(), Ok(None)) {
                    managed_pid = Some((m.child.id(), Arc::clone(&m.logs)));
                }
            }
        }

        if let Some((pid, logs)) = managed_pid {
            kill_pid_tree(pid);
            push_log(&logs, format!("[{}] >>> 已由 DevDock 停止", now_hms()));
            stopped_any = true;
        }

        if let Some(port) = extract_local_port(&project.url) {
            for ext_pid in find_listening_pids_on_port(port) {
                kill_pid_tree(ext_pid);
                stopped_any = true;
            }
        }

        stopped_any
    }

    pub fn stop_all(&self, projects: &[ProjectItem]) -> usize {
        let mut count = 0;
        for p in projects {
            if self.stop(p) {
                count += 1;
            }
        }
        count
    }

    pub fn get_logs(&self, project_id: &str) -> Vec<String> {
        if let Ok(guard) = self.last_logs.lock() {
            if let Some(logs) = guard.get(project_id) {
                if let Ok(q) = logs.lock() {
                    return q.iter().cloned().collect();
                }
            }
        }
        Vec::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn port_extraction_works() {
        assert_eq!(extract_local_port("http://127.0.0.1:8000"), Some(8000));
        assert_eq!(extract_local_port("http://localhost:3005/path"), Some(3005));
        assert_eq!(extract_local_port("https://example.com"), None);
    }

    #[test]
    fn start_capture_logs_and_stop() {
        let mgr = ProcessManager::new();
        let proj = ProjectItem {
            id: "test1".into(),
            name: "EchoTest".into(),
            description: "".into(),
            category: "脚本".into(),
            icon: "⚡".into(),
            color: "#6366f1".into(),
            working_dir: std::env::temp_dir().to_string_lossy().to_string(),
            command: "ping -n 6 127.0.0.1".into(),
            url: "".into(),
            auto_open: false,
            order: 0,
        };
        assert_eq!(mgr.start(&proj).unwrap(), "started");
        assert!(mgr.get_status(&proj).running);
        thread::sleep(Duration::from_millis(300));
        assert!(!mgr.get_logs(&proj.id).is_empty());
        assert!(mgr.stop(&proj));
    }

    #[test]
    fn start_quoted_executable_command_works() {
        let mgr = ProcessManager::new();
        let proj = ProjectItem {
            id: "test_quoted".into(),
            name: "QuotedPing".into(),
            description: "".into(),
            category: "脚本".into(),
            icon: "⚡".into(),
            color: "#6366f1".into(),
            working_dir: std::env::temp_dir().to_string_lossy().to_string(),
            command: "\"C:\\Windows\\System32\\PING.EXE\" -n 6 127.0.0.1".into(),
            url: "".into(),
            auto_open: false,
            order: 0,
        };
        assert_eq!(mgr.start(&proj).unwrap(), "started");
        thread::sleep(Duration::from_millis(400));
        assert!(mgr.get_status(&proj).running);
        assert!(mgr.stop(&proj));
    }
}
