//! Content-bound operator consent for a **live** V2 engineering analysis.
//!
//! The opt-in V2 engineering analysis mode is DEV-only and, by default,
//! dispatches nothing (or consumes a DEV offline fixture). To use the existing
//! live DeepSeek provider integration the operator must grant an explicit,
//! content-bound authorization for a specific project: *an available API key is
//! never implied consent*.
//!
//! The grant is bound to the project's current **content** identity (the same
//! fingerprint the V1 cloud consent uses) and to the exact source-file SHA-256
//! identities it was granted for. Changing, adding or removing a registered
//! drawing makes the record stale and requires a fresh consent. The grant is
//! stored in a small JSON document under the canonical application root; it
//! contains no secrets and no drawing content.
//!
//! The record is turned into the engine consent document
//! (`BIM_V2_LIVE_CONSENT`) by [`consent_document`] and injected into the analysis
//! child process *environment* by the bridge. The engine independently re-verifies
//! the binding at its provider boundary before anything is rendered or
//! transmitted.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::{Deserialize, Serialize};

use crate::error::{AppError, AppResult};
use crate::registry::now_iso;

/// The engine consent-document version/kind/provider/model. These are the only
/// values the engine accepts for a live V2 analysis.
pub const CONSENT_VERSION: &str = "1.0.0";
pub const CONSENT_KIND: &str = "v2_live_analysis_consent";
pub const CONSENT_PROVIDER: &str = "deepseek";
pub const CONSENT_MODEL_ID: &str = "deepseek-flash";

const CONSENT_FILE: &str = "v2_live_authorizations.json";
const CONSENT_FILE_VERSION: u32 = 1;

/// Authoritative live-V2 consent state, computed by the backend.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum V2LiveConsentState {
    /// A recorded authorization matches the project's current content identity.
    Authorized,
    /// No authorization is recorded for this project.
    Required,
    /// An authorization exists but no longer matches the current registered
    /// content (drawings changed). A one-time re-authorization is required.
    Stale,
}

/// The transmission scope the operator approved.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct V2LiveScope {
    /// Whole-page overview images may be transmitted.
    pub overview: bool,
    /// Bounded high-resolution localized crop images may be transmitted.
    pub localized_crops: bool,
    /// The bounded automatic context expansion a localized crop performs within
    /// the approved pages is allowed.
    pub crop_expansion: bool,
}

/// A recorded, content-bound consent for one project.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct V2LiveAuthorization {
    pub project_id: String,
    pub authorization_id: String,
    /// The project content identity the consent was bound to.
    pub source_fingerprint: String,
    /// The exact source-file SHA-256 identities approved for transmission.
    pub source_sha256: Vec<String>,
    pub scope: V2LiveScope,
    /// `None` = no arbitrary project spending cap (run to the natural end).
    pub max_requests: Option<u32>,
    pub authorized_at: String,
    /// The exact engine data directory this consent binds (the DEV real-project
    /// trial root). The engine independently refuses a protected release/portable
    /// production root, so this can never widen access to production data.
    /// `#[serde(default)]` keeps a legacy record readable (it is then treated as
    /// not-yet-bound and requires a fresh grant).
    #[serde(default)]
    pub data_root: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct ConsentFile {
    version: u32,
    entries: Vec<V2LiveAuthorization>,
}

impl Default for ConsentFile {
    fn default() -> Self {
        Self {
            version: CONSENT_FILE_VERSION,
            entries: Vec::new(),
        }
    }
}

/// Validate the requested scope and return it, failing closed on an impossible
/// combination (mirrors the engine's own scope validation).
pub fn validate_scope(
    overview: bool,
    localized_crops: bool,
    crop_expansion: bool,
) -> AppResult<V2LiveScope> {
    if !(overview || localized_crops) {
        return Err(AppError::Message(
            "Heimildin verður að leyfa að minnsta kosti eina lestraraðferð \
             (yfirlitsmynd eða nákvæma skurði)."
                .into(),
        ));
    }
    if localized_crops && !crop_expansion {
        return Err(AppError::Message(
            "Nákvæmur skurður felur í sér afmarkaða stækkun innan leyfðu síðnanna; \
             stækkun verður að vera heimiluð með skurðarheimild."
                .into(),
        ));
    }
    Ok(V2LiveScope {
        overview,
        localized_crops,
        crop_expansion,
    })
}

/// A stable, filesystem-safe authorization id (never a secret).
pub fn new_authorization_id() -> String {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    format!("v2live-{nanos:x}")
}

pub struct V2ConsentStore {
    path: PathBuf,
    lock: Mutex<()>,
}

impl V2ConsentStore {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        fs::create_dir_all(app_data_dir)?;
        Ok(Self {
            path: app_data_dir.join(CONSENT_FILE),
            lock: Mutex::new(()),
        })
    }

    fn load(&self) -> AppResult<ConsentFile> {
        match fs::read_to_string(&self.path) {
            Ok(text) if !text.trim().is_empty() => {
                // A store written by a newer build is refused rather than
                // silently rewritten with the unknown fields dropped.
                if let Ok(value) = serde_json::from_str::<serde_json::Value>(&text) {
                    if let Some(version) = value.get("version").and_then(|v| v.as_u64()) {
                        if version > CONSENT_FILE_VERSION as u64 {
                            return Err(AppError::Message(format!(
                                "Heimildaskráin fyrir lifandi V2-greiningu ({}) er frá \
                                 nýrri útgáfu forritsins; hún er hvorki lesin né \
                                 endurskrifuð.",
                                self.path.display()
                            )));
                        }
                    }
                }
                Ok(serde_json::from_str(&text).unwrap_or_default())
            }
            _ => Ok(ConsentFile::default()),
        }
    }

    fn save(&self, file: &ConsentFile) -> AppResult<()> {
        if file.version > CONSENT_FILE_VERSION {
            return Err(AppError::Message(
                "Neitað að skrifa heimildaskrá fyrir lifandi V2-greiningu með óstuddri \
                 útgáfu."
                    .into(),
            ));
        }
        let tmp = self.path.with_extension("json.tmp");
        fs::write(&tmp, serde_json::to_string_pretty(file)?)?;
        if self.path.exists() {
            let _ = fs::remove_file(&self.path);
        }
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    /// Record (or replace) the consent for a project.
    pub fn grant(&self, record: V2LiveAuthorization) -> AppResult<V2LiveAuthorization> {
        let _guard = self.lock.lock().unwrap();
        let mut file = self.load()?;
        file.entries.retain(|e| e.project_id != record.project_id);
        file.entries.push(record.clone());
        self.save(&file)?;
        Ok(record)
    }

    /// Revoke the consent for a project. Returns true if something was removed.
    pub fn revoke(&self, project_id: &str) -> AppResult<bool> {
        let _guard = self.lock.lock().unwrap();
        let mut file = self.load()?;
        let before = file.entries.len();
        file.entries.retain(|e| e.project_id != project_id);
        let removed = file.entries.len() != before;
        if removed {
            self.save(&file)?;
        }
        Ok(removed)
    }

    /// The recorded consent for a project, if any (read-only).
    pub fn find(&self, project_id: &str) -> Option<V2LiveAuthorization> {
        // A store that cannot be read yields no consent: fail closed.
        let Ok(file) = self.load() else {
            return None;
        };
        file.entries.into_iter().find(|e| e.project_id == project_id)
    }

    /// The authoritative consent state for a project's current content identity.
    pub fn state(&self, project_id: &str, current_fingerprint: &str) -> V2LiveConsentState {
        match self.find(project_id) {
            None => V2LiveConsentState::Required,
            Some(entry) => {
                if entry.data_root.trim().is_empty() {
                    // A record that predates the DEV trial data-root binding cannot
                    // authorize a real-project run; require a fresh one-time grant
                    // rather than pretending it is usable.
                    return V2LiveConsentState::Required;
                }
                if !current_fingerprint.trim().is_empty()
                    && entry.source_fingerprint == current_fingerprint
                {
                    V2LiveConsentState::Authorized
                } else {
                    V2LiveConsentState::Stale
                }
            }
        }
    }
}

/// Build the engine consent document (`BIM_V2_LIVE_CONSENT`) for a recorded
/// authorization. Contains only identities/scope — no secret and no drawing data.
pub fn consent_document(record: &V2LiveAuthorization) -> serde_json::Value {
    serde_json::json!({
        "consent_version": CONSENT_VERSION,
        "kind": CONSENT_KIND,
        "authorization_id": record.authorization_id,
        "provider": CONSENT_PROVIDER,
        "model": CONSENT_MODEL_ID,
        "source_sha256": record.source_sha256,
        "scope": {
            "overview": record.scope.overview,
            "localized_crops": record.scope.localized_crops,
            "crop_expansion": record.scope.crop_expansion,
        },
        "max_requests": record.max_requests,
        "authorized_at": record.authorized_at,
        "data_root": record.data_root,
    })
}

/// The environment variable the bridge forwards to the engine child process.
pub const ENV_V2_LIVE_CONSENT: &str = "BIM_V2_LIVE_CONSENT";

/// The runtime flag the installed release bridge sets on its own engine child.
/// It enables the V2 engineering layer against the canonical release data root;
/// it is never set by the frontend or an end-user mode control.
pub const ENV_V2_PRODUCTION: &str = "BIM_V2_PRODUCTION";

/// The runtime flag the isolated qualification bridge sets on its own engine
/// child. It enables the same deterministic/offline engineering layer against
/// that distribution's own configured data root. It never enables a provider.
pub const ENV_V2_QUALIFICATION: &str = "BIM_V2_QUALIFICATION";

/// The exact data root the qualification bridge authorizes for its engine child.
/// Set server-side from the compiled distribution's resolved engine root; never
/// from frontend text or a user setting.
pub const ENV_V2_QUALIFICATION_ROOT: &str = "BIM_V2_QUALIFICATION_ROOT";

/// A non-confidential view of a record for the GUI (no source bytes).
pub fn record_view(record: &V2LiveAuthorization) -> serde_json::Value {
    serde_json::json!({
        "authorization_id": record.authorization_id,
        "source_fingerprint": record.source_fingerprint,
        "scope": record.scope,
        "max_requests": record.max_requests,
        "authorized_at": record.authorized_at,
        "source_identity_count": record.source_sha256.len(),
        "data_root": record.data_root,
    })
}

/// A fresh record for `project_id` bound to `source_fingerprint`, the exact
/// source identities, and the engine data directory the trial may operate in.
pub fn new_record(
    project_id: &str,
    source_fingerprint: &str,
    source_sha256: Vec<String>,
    scope: V2LiveScope,
    max_requests: Option<u32>,
    data_root: String,
) -> V2LiveAuthorization {
    V2LiveAuthorization {
        project_id: project_id.to_string(),
        authorization_id: new_authorization_id(),
        source_fingerprint: source_fingerprint.to_string(),
        source_sha256,
        scope,
        max_requests,
        authorized_at: now_iso(),
        data_root,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "bim-v2consent-test-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn state_is_required_then_authorized_then_stale() {
        let dir = temp_dir("state");
        let store = V2ConsentStore::new(&dir).unwrap();
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Required);
        let record = new_record(
            "p1",
            "fp1",
            vec!["a".repeat(64)],
            validate_scope(true, true, true).unwrap(),
            None,
            "C:/trial/project/data".to_string(),
        );
        store.grant(record).unwrap();
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Authorized);
        // A changed content identity is stale, not silently authorized.
        assert_eq!(store.state("p1", "fp2"), V2LiveConsentState::Stale);
        // An empty current identity is never authorized.
        assert_eq!(store.state("p1", ""), V2LiveConsentState::Stale);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_record_without_a_bound_data_root_is_never_authorized() {
        // A record predating the DEV trial data-root binding cannot authorize a
        // real-project run: the state is Required so a fresh grant is demanded.
        let dir = temp_dir("noroot");
        let store = V2ConsentStore::new(&dir).unwrap();
        store
            .grant(new_record(
                "p1",
                "fp1",
                vec!["a".repeat(64)],
                validate_scope(true, true, true).unwrap(),
                None,
                String::new(),
            ))
            .unwrap();
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Required);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_legacy_record_file_without_data_root_still_parses() {
        // A store written before the trial binding (no `data_root` field) must
        // still load (serde default), and is then treated as not authorized.
        let dir = temp_dir("legacy");
        fs::write(
            dir.join(CONSENT_FILE),
            br#"{"version":1,"entries":[{"project_id":"p1","authorization_id":"x","source_fingerprint":"fp1","source_sha256":[],"scope":{"overview":true,"localized_crops":true,"crop_expansion":true},"max_requests":null,"authorized_at":"2026-01-01T00:00:00Z"}]}"#,
        )
        .unwrap();
        let store = V2ConsentStore::new(&dir).unwrap();
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Required);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn revoke_removes_and_scope_is_validated() {
        let dir = temp_dir("revoke");
        let store = V2ConsentStore::new(&dir).unwrap();
        store
            .grant(new_record(
                "p1",
                "fp1",
                vec!["a".repeat(64)],
                validate_scope(true, true, true).unwrap(),
                Some(6),
                "C:/trial/project/data".to_string(),
            ))
            .unwrap();
        assert!(store.revoke("p1").unwrap());
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Required);
        assert!(validate_scope(false, false, true).is_err());
        assert!(validate_scope(true, true, false).is_err());
        assert!(validate_scope(true, false, false).is_ok());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn future_store_version_is_refused() {
        let dir = temp_dir("future");
        fs::write(
            dir.join(CONSENT_FILE),
            br#"{"version":99,"entries":[],"x":1}"#,
        )
        .unwrap();
        let store = V2ConsentStore::new(&dir).unwrap();
        assert!(store.load().is_err());
        // A store that cannot be read yields no consent (fail closed).
        assert_eq!(store.state("p1", "fp1"), V2LiveConsentState::Required);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn consent_document_carries_no_source_bytes() {
        let record = new_record(
            "p1",
            "fp1",
            vec!["a".repeat(64)],
            validate_scope(true, true, true).unwrap(),
            None,
            "C:/trial/project/data".to_string(),
        );
        let doc = consent_document(&record);
        assert_eq!(doc["kind"], CONSENT_KIND);
        assert_eq!(doc["max_requests"], serde_json::Value::Null);
        // The bound DEV trial data root travels with the document (an identity,
        // never drawing content).
        assert_eq!(doc["data_root"], "C:/trial/project/data");
        // Only identities/scope are present, never a drawing payload.
        assert!(doc.get("pixels").is_none());
        assert_eq!(doc["source_sha256"].as_array().unwrap().len(), 1);
    }
}
