//! Durable local project registry.
//!
//! Projects are persisted as a small JSON document in the application data
//! directory so the list survives restarts and never depends on transient
//! frontend state. Writing is atomic (temp file + rename) to avoid a truncated
//! registry if the process is interrupted mid-write.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};

use serde::{Deserialize, Serialize};

use crate::error::{AppError, AppResult};

pub const REGISTRY_VERSION: u32 = 1;

/// Authoritative cloud-authorization state, computed by the backend.
///
/// The GUI renders this value instead of re-deriving consent from raw fields,
/// so the displayed state and the enforcement can never drift.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CloudConsentState {
    /// The registered collection matches a recorded authorization.
    Authorized,
    /// No authorization has been recorded for this collection.
    Required,
    /// An authorization exists but cannot be verified against the current
    /// registered content (changed/re-added drawings, or a legacy record with no
    /// content identity). A one-time re-authorization is required.
    Stale,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Project {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    /// The registered drawing folder on the local computer.
    pub folder: String,
    /// The engine data directory that holds the run's database.
    pub engine_data_dir: String,
    /// The run this project's analysis is attached to.
    pub run_id: String,
    /// "registered" (scanned by this app), "imported" (an existing engine run).
    pub kind: String,
    pub registered_at: String,
    pub updated_at: String,
    #[serde(default)]
    pub pdf_count: u64,
    #[serde(default)]
    pub pdf_total_bytes: u64,
    #[serde(default)]
    pub source_folder_hash: Option<String>,
    #[serde(default)]
    pub notes: String,
    /// User-directed override root used when the collection folder has moved.
    /// When set, source files are resolved relative to this folder after the
    /// engine verifies their bytes still match the recorded identity.
    #[serde(default)]
    pub relink_root: Option<String>,

    // -- Optional project metadata (Phase 5B). Additive + backward compatible:
    // an older registry without these keys still loads with empty defaults.
    #[serde(default)]
    pub project_number: String,
    #[serde(default)]
    pub discipline: String,
    #[serde(default)]
    pub work_package: String,
    #[serde(default)]
    pub client: String,
    #[serde(default)]
    pub stage: String,
    /// Where each suggested field came from (title-block source references).
    #[serde(default)]
    pub metadata_sources: serde_json::Value,

    /// Explicit, project-specific consent to transmit this collection to an
    /// external provider. Absent by default; never implied by an API key.
    #[serde(default)]
    pub cloud_authorized: bool,
    /// The run identity the consent was granted for. Retained for backward
    /// compatibility; the authoritative binding is now the *content* identity
    /// (`cloud_authorized_fingerprint`), so an unchanged, re-registered or
    /// re-analyzed project keeps its consent without a repeated prompt.
    #[serde(default)]
    pub cloud_authorized_run: Option<String>,
    /// The registered drawing-collection identity (content hash of the
    /// registered PDFs, or the folder fingerprint when no scan hash exists) the
    /// consent was granted for. Transmission is refused when the project's
    /// current content identity differs (for example new or changed source
    /// files), so a changed collection must be re-authorized.
    #[serde(default)]
    pub cloud_authorized_fingerprint: Option<String>,

    /// Provenance of the AI-assisted *project creation*: set when a single-use
    /// folder authorization (scope `project_metadata_visual`) was consumed for
    /// this project. This does NOT authorize the visual analysis pass, which
    /// still requires the separate `cloud_authorized` consent above.
    #[serde(default)]
    pub ai_metadata_authorized_at: Option<String>,
    #[serde(default)]
    pub ai_metadata_scope: Option<String>,

    /// Authoritative consent state for the GUI. Transient: computed on read by
    /// the backend and never persisted (`Registry::save` strips it), so it never
    /// appears in `projects.json`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cloud_consent: Option<CloudConsentState>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RegistryFile {
    pub version: u32,
    pub projects: Vec<Project>,
}

impl Default for RegistryFile {
    fn default() -> Self {
        Self {
            version: REGISTRY_VERSION,
            projects: Vec::new(),
        }
    }
}

pub struct Registry {
    path: PathBuf,
    /// Serializes the read-modify-write operations (`upsert`/`remove`) and any
    /// caller-held compound operation that must not interleave with them. Needed
    /// for Phase 10 orphan cleanup: a cleanup must re-check that a directory is
    /// still unregistered *and* remove it without a concurrent re-registration
    /// slipping in between the check and the filesystem deletion.
    lock: Mutex<()>,
}

impl Registry {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        fs::create_dir_all(app_data_dir)?;
        Ok(Self {
            path: app_data_dir.join("projects.json"),
            lock: Mutex::new(()),
        })
    }

    /// Acquire the registry mutation lock for a compound read-check-write
    /// operation. Callers that hold this must use [`Registry::remove_locked`] /
    /// [`Registry::upsert_locked`] to avoid re-entrant locking.
    pub fn lock(&self) -> MutexGuard<'_, ()> {
        self.lock.lock().unwrap()
    }

    pub fn load(&self) -> AppResult<RegistryFile> {
        if !self.path.exists() {
            return Ok(RegistryFile::default());
        }
        let text = fs::read_to_string(&self.path)?;
        if text.trim().is_empty() {
            return Ok(RegistryFile::default());
        }
        let parsed: RegistryFile = serde_json::from_str(&text)?;
        // A registry written by a *newer* application declares a higher schema
        // version. This build must not deserialize it and then rewrite it with
        // the unknown fields dropped (the older-code data-loss defect). Fail
        // closed with an explicit diagnostic and never touch the file.
        if parsed.version > REGISTRY_VERSION {
            return Err(AppError::Message(format!(
                "Verkefnaskráin ({}) er frá nýrri útgáfu forritsins (útgáfa {}, \
                 þessi útgáfa þekkir {REGISTRY_VERSION}). Hún er hvorki lesin né \
                 endurskrifuð, svo gögn glatist ekki.",
                self.path.display(),
                parsed.version
            )));
        }
        Ok(parsed)
    }

    pub fn save(&self, registry: &RegistryFile) -> AppResult<()> {
        // Defense in depth: never write a document with a schema version this
        // build does not understand (the load path already refuses to produce
        // one), so an incompatible store can never be rewritten.
        if registry.version > REGISTRY_VERSION {
            return Err(AppError::Message(format!(
                "Neitað að skrifa verkefnaskrá með óstuddri útgáfu {} (þessi útgáfa \
                 þekkir {REGISTRY_VERSION}).",
                registry.version
            )));
        }
        let tmp = self.path.with_extension("json.tmp");
        // The consent state is a transient, computed view for the GUI; strip it
        // before writing so the persisted registry never contains it.
        let mut sanitized = registry.clone();
        for project in &mut sanitized.projects {
            project.cloud_consent = None;
        }
        let text = serde_json::to_string_pretty(&sanitized)?;
        fs::write(&tmp, text)?;
        // Atomic replace: on Windows `fs::rename` uses
        // `MoveFileExW(.., MOVEFILE_REPLACE_EXISTING)` and on Unix `rename(2)`,
        // so the destination is replaced in a single step and is never briefly
        // absent. The previous remove-then-rename could leave *no* registry if
        // the process died in between — and an empty registry turns every live
        // engine data directory into a deletable "orphan", so that window must
        // not exist.
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    pub fn list(&self) -> AppResult<Vec<Project>> {
        Ok(self.load()?.projects)
    }

    pub fn get(&self, id: &str) -> AppResult<Project> {
        self.load()?
            .projects
            .into_iter()
            .find(|p| p.id == id)
            .ok_or_else(|| AppError::ProjectNotFound(id.to_string()))
    }

    pub fn upsert(&self, project: Project) -> AppResult<()> {
        let _guard = self.lock();
        self.upsert_locked(project)
    }

    /// `upsert` variant that assumes the caller already holds [`Registry::lock`].
    pub fn upsert_locked(&self, project: Project) -> AppResult<()> {
        let mut reg = self.load()?;
        if let Some(existing) = reg.projects.iter_mut().find(|p| p.id == project.id) {
            *existing = project;
        } else {
            reg.projects.insert(0, project);
        }
        self.save(&reg)
    }

    pub fn remove(&self, id: &str) -> AppResult<bool> {
        let _guard = self.lock();
        self.remove_locked(id)
    }

    /// `remove` variant that assumes the caller already holds [`Registry::lock`].
    pub fn remove_locked(&self, id: &str) -> AppResult<bool> {
        let mut reg = self.load()?;
        let before = reg.projects.len();
        reg.projects.retain(|p| p.id != id);
        let removed = reg.projects.len() != before;
        if removed {
            self.save(&reg)?;
        }
        Ok(removed)
    }
}

/// ISO-8601 UTC timestamp without pulling in a date library.
pub fn now_iso() -> String {
    // SystemTime -> RFC3339-ish string.
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default();
    let secs = now.as_secs();
    let (y, m, d, hh, mm, ss) = civil_from_unix(secs as i64);
    format!("{y:04}-{m:02}-{d:02}T{hh:02}:{mm:02}:{ss:02}Z")
}

/// Convert a Unix timestamp to a civil UTC date (Howard Hinnant's algorithm).
fn civil_from_unix(secs: i64) -> (i64, u32, u32, u32, u32, u32) {
    let days = secs.div_euclid(86_400);
    let rem = secs.rem_euclid(86_400);
    let hh = (rem / 3600) as u32;
    let mm = ((rem % 3600) / 60) as u32;
    let ss = (rem % 60) as u32;
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let m = if mp < 10 { mp + 3 } else { mp - 9 } as u32;
    let y = if m <= 2 { y + 1 } else { y };
    (y, m, d, hh, mm, ss)
}

/// Generate a stable, filesystem-safe project id.
pub fn new_project_id() -> String {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    format!("prj-{nanos:x}")
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    fn temp_dir(tag: &str) -> PathBuf {
        static SEQ: AtomicU64 = AtomicU64::new(0);
        let n = SEQ.fetch_add(1, Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!(
            "bim-reg-{}-{}-{}",
            tag,
            std::process::id(),
            n
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn one_project(name: &str) -> RegistryFile {
        serde_json::from_str(&format!(
            r#"{{"version":1,"projects":[{{"id":"prj-a","name":"{name}",
               "folder":"C:/src","engine_data_dir":"C:/engine/prj-a",
               "run_id":"run-a","kind":"registered",
               "registered_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}}]}}"#
        ))
        .unwrap()
    }

    #[test]
    fn save_replaces_atomically_and_never_removes_the_registry() {
        // Regression: the previous remove-then-rename could leave *no*
        // `projects.json` if the process died between the two steps, and an
        // empty registry turns every live engine directory into a deletable
        // "orphan". Save must therefore replace in a single rename.
        let dir = temp_dir("atomic");
        let registry = Registry::new(&dir).unwrap();

        registry.save(&one_project("fyrra")).unwrap();
        assert!(dir.join("projects.json").is_file());
        registry.save(&one_project("seinna")).unwrap();

        // The latest content survived the in-place replace...
        let loaded = registry.list().unwrap();
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0].name, "seinna");
        // ...and the temp file was consumed by the rename, not left behind.
        assert!(!dir.join("projects.json.tmp").exists());
        assert!(dir.join("projects.json").is_file());

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn future_registry_schema_version_is_refused_and_never_rewritten() {
        // Regression guard: older code must never deserialize a newer registry
        // and silently drop unknown fields on the next write.
        let dir = temp_dir("future");
        let registry = Registry::new(&dir).unwrap();
        let path = dir.join("projects.json");
        let future = br#"{"version":2,"projects":[],"future_field":{"x":1}}"#;
        fs::write(&path, future).unwrap();

        // Listing (and therefore every read-modify-write) fails closed.
        let err = registry.list().expect_err("a newer registry must be refused");
        assert!(err.to_string().contains("nýrri útgáfu"), "diagnostic: {err}");

        // A mutation is refused, and the incompatible document is byte-for-byte
        // unchanged.
        let project = one_project("x").projects.into_iter().next().unwrap();
        assert!(registry.upsert(project).is_err());
        assert_eq!(fs::read(&path).unwrap(), future);

        // Saving a document with a future version is refused too (defence in
        // depth), even though load would never produce one.
        let mut future_file = RegistryFile::default();
        future_file.version = REGISTRY_VERSION + 1;
        assert!(registry.save(&future_file).is_err());

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_supported_registry_version_loads_normally() {
        let dir = temp_dir("supported");
        let registry = Registry::new(&dir).unwrap();
        registry.save(&one_project("n")).unwrap();
        let loaded = registry.list().unwrap();
        assert_eq!(loaded.len(), 1);
        assert_eq!(loaded[0].name, "n");
        let _ = fs::remove_dir_all(&dir);
    }
}
