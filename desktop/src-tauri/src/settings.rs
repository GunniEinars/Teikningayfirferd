//! Local application settings.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::{Deserialize, Serialize};

use crate::error::AppResult;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Settings {
    #[serde(default = "default_theme")]
    pub theme: String,
    #[serde(default)]
    pub python_path: Option<String>,
    #[serde(default)]
    pub engine_dir: Option<String>,
    #[serde(default = "default_locale")]
    pub locale: String,
    // -- AI settings (NON-secret only; the API key lives in DPAPI storage) ----
    #[serde(default = "default_ai_provider")]
    pub ai_provider: String,
    #[serde(default = "default_ai_model")]
    pub ai_model: String,
    #[serde(default)]
    pub ai_last_verified_at: Option<String>,
    #[serde(default)]
    pub ai_last_status: Option<String>,
}

fn default_theme() -> String {
    "system".to_string()
}

fn default_locale() -> String {
    "is".to_string()
}

fn default_ai_provider() -> String {
    "deepseek".to_string()
}

fn default_ai_model() -> String {
    "deepseek-flash".to_string()
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            theme: default_theme(),
            python_path: None,
            engine_dir: None,
            locale: default_locale(),
            ai_provider: default_ai_provider(),
            ai_model: default_ai_model(),
            ai_last_verified_at: None,
            ai_last_status: None,
        }
    }
}

pub struct SettingsStore {
    path: PathBuf,
    /// Serializes read-modify-write mutations so two concurrent commands (for
    /// example a settings save racing a connection test that records its
    /// status) cannot lose each other's update.
    lock: Mutex<()>,
}

impl SettingsStore {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        fs::create_dir_all(app_data_dir)?;
        Ok(Self {
            path: app_data_dir.join("settings.json"),
            lock: Mutex::new(()),
        })
    }

    pub fn load(&self) -> Settings {
        match fs::read_to_string(&self.path) {
            Ok(text) if !text.trim().is_empty() => serde_json::from_str(&text).unwrap_or_default(),
            _ => Settings::default(),
        }
    }

    pub fn save(&self, settings: &Settings) -> AppResult<()> {
        let text = serde_json::to_string_pretty(settings)?;
        fs::write(&self.path, text)?;
        Ok(())
    }

    /// Apply a mutation under the store lock.
    ///
    /// The closure receives the *currently persisted* settings, so a caller
    /// that only wants to change one field never has to send — or trust — a
    /// whole stale object from the frontend. This is the fix for the
    /// `save_settings` race: a frontend that still holds an old
    /// `ai_last_status` can no longer overwrite a newer status written by a
    /// connection test.
    pub fn update<F, T>(&self, f: F) -> AppResult<T>
    where
        F: FnOnce(&mut Settings) -> T,
    {
        let _guard = self.lock.lock().unwrap();
        let mut settings = self.load();
        let result = f(&mut settings);
        self.save(&settings)?;
        Ok(result)
    }
}

/// A settings object as submitted by the generic `save_settings` command.
///
/// Only the fields a user can actually edit in the Stillingar UI are carried;
/// the AI provider/model and the connection-verification status are owned by the
/// credential commands (`save_ai_key`, `delete_ai_key`, `test_ai_connection`)
/// and must never be overwritten by a generic save carrying stale frontend
/// state. Unknown fields in the request are ignored.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default)]
pub struct UserSettings {
    pub theme: String,
    pub python_path: Option<String>,
    pub engine_dir: Option<String>,
    pub locale: String,
}

impl SettingsStore {
    /// Apply a user-submitted settings object with a server-side merge.
    ///
    /// The persisted document is the base; only the user-editable fields from
    /// `incoming` are copied over. In particular `ai_last_status` /
    /// `ai_last_verified_at` / `ai_provider` / `ai_model` are preserved, so a
    /// stale frontend object can no longer clobber a newer connection status.
    pub fn save_user(&self, incoming: &UserSettings) -> AppResult<Settings> {
        self.update(|persisted| {
            if let Some(theme) = valid_theme(&incoming.theme) {
                persisted.theme = theme;
            }
            persisted.python_path = incoming.python_path.clone();
            persisted.engine_dir = incoming.engine_dir.clone();
            if !incoming.locale.trim().is_empty() {
                persisted.locale = incoming.locale.trim().to_string();
            }
            // AI fields (provider, model, verification status) are intentionally
            // left untouched: they belong to the credential commands.
        })?;
        Ok(self.load())
    }
}

fn valid_theme(value: &str) -> Option<String> {
    match value.trim() {
        "system" => Some("system".to_string()),
        "light" => Some("light".to_string()),
        "dark" => Some("dark".to_string()),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_store(tag: &str) -> (SettingsStore, PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "bim-settings-test-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        (SettingsStore::new(&dir).expect("store"), dir)
    }

    #[test]
    fn stale_save_cannot_clobber_newer_ai_status() {
        let (store, dir) = temp_store("race");
        // A connection test records a fresh status.
        store
            .update(|s| {
                s.ai_last_status = Some("ok".to_string());
                s.ai_last_verified_at = Some("2026-10-09T00:00:00Z".to_string());
            })
            .unwrap();
        // A frontend that loaded settings *before* the test now saves a stale
        // object (theme change) with `ai_last_status: None`.
        let stale = UserSettings {
            theme: "dark".to_string(),
            python_path: None,
            engine_dir: None,
            locale: "is".to_string(),
        };
        let merged = store.save_user(&stale).unwrap();
        assert_eq!(merged.theme, "dark");
        assert_eq!(merged.ai_last_status.as_deref(), Some("ok"));
        assert_eq!(
            merged.ai_last_verified_at.as_deref(),
            Some("2026-10-09T00:00:00Z")
        );
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn save_user_persists_editable_fields_and_clears_paths() {
        let (store, dir) = temp_store("editable");
        let incoming = UserSettings {
            theme: "light".to_string(),
            python_path: Some("C:/python.exe".to_string()),
            engine_dir: None,
            locale: "is".to_string(),
        };
        let saved = store.save_user(&incoming).unwrap();
        assert_eq!(saved.theme, "light");
        assert_eq!(saved.python_path.as_deref(), Some("C:/python.exe"));
        assert_eq!(saved.engine_dir, None);
        // An invalid theme must not corrupt the stored value.
        let bad = UserSettings {
            theme: "neon".to_string(),
            ..incoming.clone()
        };
        let after = store.save_user(&bad).unwrap();
        assert_eq!(after.theme, "light");
        let _ = fs::remove_dir_all(&dir);
    }
}
