#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod runner;
mod store;

use runner::{open_browser_url, open_explorer_folder, ProcessManager, RuntimeStatus};
use serde::Serialize;
use store::{ProjectCreate, ProjectItem, ProjectStore, ProjectUpdate};
use tauri::State;

struct AppState {
    store: ProjectStore,
    runner: ProcessManager,
}

#[derive(Serialize)]
struct EnrichedProject {
    #[serde(flatten)]
    item: ProjectItem,
    runtime: RuntimeStatus,
}

#[tauri::command]
fn list_projects(state: State<'_, AppState>) -> Vec<EnrichedProject> {
    state
        .store
        .list()
        .into_iter()
        .map(|item| {
            let runtime = state.runner.get_status(&item);
            EnrichedProject { item, runtime }
        })
        .collect()
}

#[tauri::command]
fn create_project(state: State<'_, AppState>, body: ProjectCreate) -> Result<EnrichedProject, String> {
    let item = state.store.create(body)?;
    let runtime = state.runner.get_status(&item);
    Ok(EnrichedProject { item, runtime })
}

#[tauri::command]
fn update_project(
    state: State<'_, AppState>,
    id: String,
    body: ProjectUpdate,
) -> Result<EnrichedProject, String> {
    let item = state.store.update(&id, body)?;
    let runtime = state.runner.get_status(&item);
    Ok(EnrichedProject { item, runtime })
}

#[tauri::command]
fn delete_project(state: State<'_, AppState>, id: String) -> Result<bool, String> {
    if let Some(item) = state.store.get(&id) {
        state.runner.stop(&item);
    }
    state.store.delete(&id)
}

#[tauri::command]
fn start_project(state: State<'_, AppState>, id: String) -> Result<String, String> {
    let item = state.store.get(&id).ok_or_else(|| "项目不存在".to_string())?;
    state.runner.start(&item)
}

#[tauri::command]
fn stop_project(state: State<'_, AppState>, id: String) -> Result<bool, String> {
    let item = state.store.get(&id).ok_or_else(|| "项目不存在".to_string())?;
    Ok(state.runner.stop(&item))
}

#[tauri::command]
fn stop_all_projects(state: State<'_, AppState>) -> usize {
    let items = state.store.list();
    state.runner.stop_all(&items)
}

#[tauri::command]
fn open_project_url(state: State<'_, AppState>, id: String) -> Result<(), String> {
    let item = state.store.get(&id).ok_or_else(|| "项目不存在".to_string())?;
    open_browser_url(&item.url)
}

#[tauri::command]
fn open_project_folder(state: State<'_, AppState>, id: String) -> Result<(), String> {
    let item = state.store.get(&id).ok_or_else(|| "项目不存在".to_string())?;
    open_explorer_folder(&item.working_dir)
}

#[tauri::command]
fn get_project_logs(state: State<'_, AppState>, id: String) -> Vec<String> {
    state.runner.get_logs(&id)
}

#[cfg(windows)]
fn enforce_single_instance() -> bool {
    use windows_sys::Win32::Foundation::{GetLastError, ERROR_ALREADY_EXISTS};
    use windows_sys::Win32::System::Threading::CreateMutexW;
    use windows_sys::Win32::UI::WindowsAndMessaging::{
        FindWindowW, IsIconic, SetForegroundWindow, ShowWindow, SW_RESTORE, SW_SHOW,
    };

    let mutex_name: Vec<u16> = "Local\\DevDock_Rust_SingleInstance_Mutex\0".encode_utf16().collect();
    let title: Vec<u16> = "DevDock\0".encode_utf16().collect();

    unsafe {
        let handle = CreateMutexW(std::ptr::null(), 1, mutex_name.as_ptr());
        if !handle.is_null() && GetLastError() == ERROR_ALREADY_EXISTS {
            let hwnd = FindWindowW(std::ptr::null(), title.as_ptr());
            if !hwnd.is_null() {
                ShowWindow(hwnd, if IsIconic(hwnd) != 0 { SW_RESTORE } else { SW_SHOW });
                SetForegroundWindow(hwnd);
            }
            return false;
        }
    }
    true
}

#[cfg(not(windows))]
fn enforce_single_instance() -> bool {
    true
}

fn main() {
    if !enforce_single_instance() {
        return;
    }

    let store = ProjectStore::new(ProjectStore::resolve_default_path());
    let runner = ProcessManager::new();

    tauri::Builder::default()
        .manage(AppState { store, runner })
        .invoke_handler(tauri::generate_handler![
            list_projects,
            create_project,
            update_project,
            delete_project,
            start_project,
            stop_project,
            stop_all_projects,
            open_project_url,
            open_project_folder,
            get_project_logs,
        ])
        .run(tauri::generate_context!())
        .expect("error while running DevDock");
}
