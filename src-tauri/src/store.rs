use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use uuid::Uuid;

fn default_category() -> String {
    "Web 服务".to_string()
}
fn default_icon() -> String {
    "🚀".to_string()
}
fn default_color() -> String {
    "#6366f1".to_string()
}
fn default_auto_open() -> bool {
    true
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProjectItem {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    #[serde(default = "default_category")]
    pub category: String,
    #[serde(default = "default_icon")]
    pub icon: String,
    #[serde(default = "default_color")]
    pub color: String,
    pub working_dir: String,
    pub command: String,
    #[serde(default)]
    pub url: String,
    #[serde(default = "default_auto_open")]
    pub auto_open: bool,
    #[serde(default)]
    pub order: i32,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ProjectCreate {
    pub name: String,
    #[serde(default)]
    pub description: String,
    #[serde(default = "default_category")]
    pub category: String,
    #[serde(default = "default_icon")]
    pub icon: String,
    #[serde(default = "default_color")]
    pub color: String,
    pub working_dir: String,
    pub command: String,
    #[serde(default)]
    pub url: String,
    #[serde(default = "default_auto_open")]
    pub auto_open: bool,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ProjectUpdate {
    pub name: Option<String>,
    pub description: Option<String>,
    pub category: Option<String>,
    pub icon: Option<String>,
    pub color: Option<String>,
    pub working_dir: Option<String>,
    pub command: Option<String>,
    pub url: Option<String>,
    pub auto_open: Option<bool>,
    pub order: Option<i32>,
}

pub struct ProjectStore {
    file_path: PathBuf,
}

impl ProjectStore {
    pub fn new(file_path: PathBuf) -> Self {
        if let Some(parent) = file_path.parent() {
            let _ = fs::create_dir_all(parent);
        }
        if !file_path.exists() {
            let _ = fs::write(&file_path, "[]");
        }
        Self { file_path }
    }

    pub fn resolve_default_path() -> PathBuf {
        if let Ok(exe) = std::env::current_exe() {
            if let Some(dir) = exe.parent() {
                // When running DevDock.exe directly from project root
                let direct = dir.join("data").join("projects.json");
                if direct.exists() || dir.join("frontend").exists() {
                    return direct;
                }
                // When running from src-tauri/target/release or debug
                let mut cur: Option<&Path> = Some(dir);
                for _ in 0..4 {
                    if let Some(p) = cur {
                        let cand = p.join("data").join("projects.json");
                        if cand.exists() {
                            return cand;
                        }
                        cur = p.parent();
                    }
                }
                return direct;
            }
        }
        PathBuf::from("data").join("projects.json")
    }

    fn read_raw(&self) -> Vec<ProjectItem> {
        let Ok(text) = fs::read_to_string(&self.file_path) else {
            return Vec::new();
        };
        serde_json::from_str::<Vec<ProjectItem>>(&text).unwrap_or_default()
    }

    fn write_raw(&self, items: &[ProjectItem]) -> Result<(), String> {
        if let Some(parent) = self.file_path.parent() {
            fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        let json = serde_json::to_string_pretty(items).map_err(|e| e.to_string())?;
        fs::write(&self.file_path, json).map_err(|e| e.to_string())
    }

    pub fn list(&self) -> Vec<ProjectItem> {
        let mut items = self.read_raw();
        items.sort_by(|a, b| a.order.cmp(&b.order).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())));
        items
    }

    pub fn get(&self, id: &str) -> Option<ProjectItem> {
        self.list().into_iter().find(|p| p.id == id)
    }

    pub fn create(&self, body: ProjectCreate) -> Result<ProjectItem, String> {
        let mut items = self.list();
        let next_order = items.iter().map(|i| i.order).max().unwrap_or(-1) + 1;
        let id = Uuid::new_v4().simple().to_string()[..10].to_string();
        let item = ProjectItem {
            id,
            name: body.name.trim().to_string(),
            description: body.description.trim().to_string(),
            category: body.category,
            icon: body.icon,
            color: body.color,
            working_dir: body.working_dir.trim().to_string(),
            command: body.command.trim().to_string(),
            url: body.url.trim().to_string(),
            auto_open: body.auto_open,
            order: next_order,
        };
        items.push(item.clone());
        self.write_raw(&items)?;
        Ok(item)
    }

    pub fn update(&self, id: &str, body: ProjectUpdate) -> Result<ProjectItem, String> {
        let mut items = self.list();
        let mut updated: Option<ProjectItem> = None;
        for item in &mut items {
            if item.id == id {
                if let Some(v) = body.name { item.name = v.trim().to_string(); }
                if let Some(v) = body.description { item.description = v.trim().to_string(); }
                if let Some(v) = body.category { item.category = v; }
                if let Some(v) = body.icon { item.icon = v; }
                if let Some(v) = body.color { item.color = v; }
                if let Some(v) = body.working_dir { item.working_dir = v.trim().to_string(); }
                if let Some(v) = body.command { item.command = v.trim().to_string(); }
                if let Some(v) = body.url { item.url = v.trim().to_string(); }
                if let Some(v) = body.auto_open { item.auto_open = v; }
                if let Some(v) = body.order { item.order = v; }
                updated = Some(item.clone());
                break;
            }
        }
        let Some(res) = updated else {
            return Err("项目不存在".to_string());
        };
        self.write_raw(&items)?;
        Ok(res)
    }

    pub fn delete(&self, id: &str) -> Result<bool, String> {
        let items = self.list();
        let before = items.len();
        let filtered: Vec<ProjectItem> = items.into_iter().filter(|p| p.id != id).collect();
        if filtered.len() == before {
            return Ok(false);
        }
        self.write_raw(&filtered)?;
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crud_roundtrip() {
        let tmp = std::env::temp_dir().join(format!("devdock_store_{}.json", Uuid::new_v4()));
        let store = ProjectStore::new(tmp.clone());
        assert!(store.list().is_empty());

        let created = store.create(ProjectCreate {
            name: "Demo".into(),
            description: "Desc".into(),
            category: "脚本".into(),
            icon: "⚡".into(),
            color: "#6366f1".into(),
            working_dir: ".".into(),
            command: "echo hi".into(),
            url: "".into(),
            auto_open: false,
        }).unwrap();

        assert_eq!(store.list().len(), 1);
        let updated = store.update(&created.id, ProjectUpdate {
            name: Some("Demo2".into()),
            description: None, category: None, icon: None, color: None,
            working_dir: None, command: None, url: None, auto_open: None, order: None,
        }).unwrap();
        assert_eq!(updated.name, "Demo2");
        assert!(store.delete(&created.id).unwrap());
        assert!(store.list().is_empty());
        let _ = fs::remove_file(tmp);
    }
}
