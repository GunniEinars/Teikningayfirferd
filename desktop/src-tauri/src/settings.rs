//! Local application settings.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::{Deserialize, Serialize};

use crate::error::{AppError, AppResult};

/// The settings-document schema version this build understands.
///
/// A document that declares a *newer* schema version was written by a newer
/// application; this build must not deserialize it and silently discard the
/// fields it does not know (which a later save would then persist). Such a
/// document is refused, is never rewritten, and the refusal is surfaced with an
/// explicit diagnostic.
pub const SETTINGS_VERSION: u32 = 1;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Settings {
    /// Schema version of the persisted document. Server-owned: the generic
    /// `save_settings` command never carries it, and a document that omits it
    /// (written before this field existed) defaults to the current version.
    #[serde(default = "default_schema_version")]
    pub schema_version: u32,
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

fn default_schema_version() -> u32 {
    SETTINGS_VERSION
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
            schema_version: SETTINGS_VERSION,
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

/// The declared schema version of `text`, when it can be read at all.
///
/// * `Ok(None)` — no `schema_version` key (a document written before the field
///   existed); handled by the ordinary lenient parse.
/// * `Ok(Some(v))` — a declared version.
/// * `Err(())` — the key is present but is not a non-negative integer (a string,
///   a float, a negative or an out-of-range number). Such a declaration cannot
///   be proven compatible, so it is treated as fail-closed rather than as
///   "current".
fn declared_schema_version(text: &str) -> Result<Option<u64>, ()> {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else {
        // Not JSON at all: not a version declaration; the typed parse handles it.
        return Ok(None);
    };
    match value.get("schema_version") {
        None => Ok(None),
        Some(v) => v.as_u64().map(Some).ok_or(()),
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

    /// Load the persisted settings.
    ///
    /// A missing or empty file yields defaults; a syntactically corrupt file
    /// yields defaults (existing lenient behaviour). A document that declares a
    /// **newer schema version** is refused with an explicit diagnostic instead
    /// of being silently defaulted, so it is never rewritten with a lossy view.
    pub fn load(&self) -> AppResult<Settings> {
        match fs::read_to_string(&self.path) {
            Ok(text) if !text.trim().is_empty() => {
                match declared_schema_version(&text) {
                    Ok(Some(found)) if found > SETTINGS_VERSION as u64 => {
                        return Err(AppError::Message(format!(
                            "Stillingaskráin ({}) er frá nýrri útgáfu forritsins \
                             (útgáfa {found}, þessi útgáfa þekkir {SETTINGS_VERSION}). \
                             Hún er hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    Err(()) => {
                        return Err(AppError::Message(format!(
                            "Stillingaskráin ({}) tilgreinir ógilda skemaútgáfu; hún er \
                             hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    _ => {}
                }
                Ok(serde_json::from_str(&text).unwrap_or_default())
            }
            _ => Ok(Settings::default()),
        }
    }

    pub fn save(&self, settings: &Settings) -> AppResult<()> {
        if settings.schema_version > SETTINGS_VERSION {
            return Err(AppError::Message(format!(
                "Neitað að skrifa stillingar með óstuddri útgáfu {} (þessi útgáfa \
                 þekkir {SETTINGS_VERSION}).",
                settings.schema_version
            )));
        }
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
    ///
    /// Because the persisted document is the base, a document with an
    /// unsupported newer schema version loads as an error and the mutation is
    /// refused, so an incompatible store is never rewritten.
    pub fn update<F, T>(&self, f: F) -> AppResult<T>
    where
        F: FnOnce(&mut Settings) -> T,
    {
        let _guard = self.lock.lock().unwrap();
        let mut settings = self.load()?;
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
/// state. Unknown fields in the request are ignored (including `schema_version`,
/// which is server-owned).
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
            if let Some(locale) = valid_locale(&incoming.locale) {
                persisted.locale = locale;
            }
            // AI fields (provider, model, verification status) are intentionally
            // left untouched: they belong to the credential commands.
        })?;
        self.load()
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

/// EV-15A: only the two interface languages are accepted. Anything else (an
/// empty string, a stale value or a tampered request) is ignored so the
/// persisted locale is never corrupted; a missing stored value is Icelandic.
pub(crate) fn valid_locale(value: &str) -> Option<String> {
    match value.trim() {
        "is" => Some("is".to_string()),
        "en" => Some("en".to_string()),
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

    #[test]
    fn defaults_carry_the_current_schema_version_and_survive_a_roundtrip() {
        let (store, dir) = temp_store("version");
        let saved = store.save_user(&UserSettings::default()).unwrap();
        assert_eq!(saved.schema_version, SETTINGS_VERSION);
        // A document without a schema_version (written before the field existed)
        // still loads with the current version.
        fs::write(dir.join("settings.json"), br#"{"theme":"dark","locale":"is"}"#).unwrap();
        let loaded = store.load().unwrap();
        assert_eq!(loaded.schema_version, SETTINGS_VERSION);
        assert_eq!(loaded.theme, "dark");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn future_schema_version_is_refused_and_never_rewritten() {
        let (store, dir) = temp_store("future");
        let path = dir.join("settings.json");
        let future =
            br#"{"schema_version":2,"theme":"dark","locale":"is","future_field":{"x":1}}"#;
        fs::write(&path, future).unwrap();

        // Reading is refused (explicit diagnostic, not a silent default).
        let err = store.load().expect_err("a newer schema must be refused");
        assert!(err.to_string().contains("nýrri útgáfu"), "diagnostic: {err}");

        // A mutation (which would otherwise rewrite the store) is refused too.
        let update = store.update(|s| s.theme = "light".to_string());
        assert!(update.is_err());
        let save_user = store.save_user(&UserSettings {
            theme: "light".to_string(),
            ..UserSettings::default()
        });
        assert!(save_user.is_err());

        // The incompatible document is byte-for-byte unchanged.
        assert_eq!(fs::read(&path).unwrap(), future);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn malformed_schema_version_is_refused_and_never_rewritten() {
        let (store, dir) = temp_store("malformed");
        let path = dir.join("settings.json");
        for body in [
            br#"{"schema_version":"2","theme":"dark","future_field":1}"#.as_slice(),
            br#"{"schema_version":2.5,"theme":"dark","future_field":1}"#.as_slice(),
            br#"{"schema_version":-1,"theme":"dark","future_field":1}"#.as_slice(),
        ] {
            fs::write(&path, body).unwrap();
            assert!(store.load().is_err(), "a malformed version must be refused: {body:?}");
            assert!(store.update(|s| s.theme = "light".to_string()).is_err());
            assert_eq!(fs::read(&path).unwrap(), body, "the file must be unchanged");
        }
        let _ = fs::remove_dir_all(&dir);
    }

    // EV-15A: the interface language is "is" or "en"; anything else keeps the
    // persisted value and never corrupts the stored document.
    #[test]
    fn locale_accepts_only_is_and_en() {
        let (store, dir) = temp_store("locale");

        let saved = store
            .save_user(&UserSettings {
                locale: "en".to_string(),
                ..UserSettings::default()
            })
            .unwrap();
        assert_eq!(saved.locale, "en", "en must be accepted");

        let back = store
            .save_user(&UserSettings {
                locale: "  is ".to_string(),
                ..UserSettings::default()
            })
            .unwrap();
        assert_eq!(back.locale, "is", "is must be accepted after trimming");

        // Invalid, empty and empty-string values must keep the persisted value.
        for bad in ["xx", "", "  ", "EN", "english"] {
            let after = store
                .save_user(&UserSettings {
                    locale: bad.to_string(),
                    ..UserSettings::default()
                })
                .unwrap();
            assert_eq!(after.locale, "is", "locale {bad:?} must be ignored");
        }

        // A legacy document written before EV-15A still loads in Icelandic.
        fs::write(dir.join("settings.json"), br#"{"theme":"dark","locale":"is"}"#).unwrap();
        assert_eq!(store.load().unwrap().locale, "is");

        let _ = fs::remove_dir_all(&dir);
    }
}
