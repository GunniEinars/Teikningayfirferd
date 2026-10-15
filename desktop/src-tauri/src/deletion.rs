//! Safe project removal and permanent analysis-data deletion (Phase 10).
//!
//! Two deliberately distinct project-lifecycle operations are supported:
//!
//! 1. **Remove from application** (`Registry::remove`) — drops only the registry
//!    entry. No file on disk is touched: the engine database, evidence, tasks,
//!    observations, findings and reports inside the project's engine data
//!    directory are preserved, and so are the original source PDFs. The project
//!    may be re-imported later; removing it does **not** free disk space.
//!
//! 2. **Permanent deletion** (this module) — drops the registry entry *and*
//!    removes the application-owned engine data directory for that project.
//!
//! ## Why this module is small and closed
//!
//! Permanent deletion is the most dangerous operation in the application, so the
//! destructive power is kept inside one auditable module and is never driven by
//! a path supplied by the UI. The frontend may only name a *registered project
//! id*; the directory that is removed is then derived from the canonical
//! application data root and proven, by canonical path resolution, to be exactly
//! that project's own directory before anything is deleted. The safety rules are
//! implemented as a pure, unit-tested classifier ([`plan_deletion`]) so a defect
//! cannot hide behind the filesystem call.
//!
//! ## Scope of a permanent deletion
//!
//! Removed: everything under `<engine-data-root>/<project-id>` (SQLite database
//! and its `-wal`/`-shm` sidecars, stored tasks/observations/findings, cached
//! model responses, rendered evidence/crops under `visual/`, temporary caches and
//! any locally generated reports under `reports/`).
//!
//! Preserved, without exception: the original source drawing folder and every
//! source PDF; all other registered projects and their data; shared application
//! resources (credentials, settings, the global folder-authorization store, the
//! WebView2 profile); application binaries; and any report the user exported to
//! a destination of their choosing outside the engine data directory (this
//! operation cannot reach externally copied/exported reports and makes no claim
//! of forensic erasure).
//!
//! ## Crash tolerance
//!
//! A permanent deletion is ordered *filesystem first, then registry*. A durable
//! journal (`pending-deletions.json` under the application data root) is written
//! before the directory is removed and cleared after the registry entry is
//! dropped, so an interruption between the two steps is reconciled on the next
//! startup ([`reconcile_pending_deletions`]) without ever guessing at data: if
//! the directory is already gone the interrupted unregistration is completed; if
//! it still exists the registration is left intact for a deliberate retry. No
//! destructive cleanup is ever performed during startup.

use std::fs;
use std::path::{Path, PathBuf};
use std::thread::sleep;
use std::time::Duration;

use serde::{Deserialize, Serialize};

use crate::error::{AppError, AppResult};
use crate::paths;
use crate::registry::{now_iso, Project, Registry};

/// Durable journal of in-progress permanent deletions.
const PENDING_DELETIONS_FILE: &str = "pending-deletions.json";
const PENDING_DELETIONS_VERSION: u32 = 1;

/// Bounded retry budget for transiently locked files (antivirus, the Windows
/// search indexer, or a short-lived engine read still holding the database).
/// Deliberately small: the operation fails closed and keeps the registration so
/// the user can retry, rather than retrying forever.
const REMOVE_ATTEMPTS: u32 = 6;
const REMOVE_RETRY_DELAY_MS: u64 = 250;

/// The proven target of a permanent deletion. Only produced by [`plan_deletion`].
#[derive(Debug, Clone)]
pub struct DeletionPlan {
    /// The canonical per-project engine data directory to remove.
    pub path: PathBuf,
    /// False when the directory was already absent (unregister only).
    pub existed: bool,
    /// Files that will be removed (measured during planning).
    pub files: u64,
    /// Bytes that will be removed (measured during planning).
    pub bytes: u64,
}

/// The reported outcome of a permanent deletion request.
#[derive(Debug, Clone, Serialize)]
pub struct DeletionOutcome {
    pub project_id: String,
    pub registration_removed: bool,
    pub data_dir: String,
    pub data_dir_existed: bool,
    pub files_removed: u64,
    pub bytes_removed: u64,
    pub warnings: Vec<String>,
}

// ---------------------------------------------------------------------------
// Safety classifier (pure, unit-testable)
// ---------------------------------------------------------------------------

/// Prove that `stored_dir` is exactly one exclusively-registered,
/// application-owned engine data directory directly inside the canonical engine
/// data root, and that removing it cannot touch a source drawing folder, another
/// project, or anything outside that root. Performs no mutation. Returns a
/// human-readable reason on refusal.
///
/// Ownership is proven, never inferred from a directory name:
/// 1. an absolute, non-empty stored path whose parent resolves, by canonical
///    path, to the canonical engine data root — a direct child, never a parent,
///    sibling, the root itself, a nested directory or anything outside the root;
/// 2. for an orphan (no registration), the directory name must additionally equal
///    the expected name (`expected_name`), because a name alone is not evidence;
///    for a registered project the registration is the ownership record, so an
///    imported directory whose name differs from its id is still deletable;
/// 3. the canonical target must be strictly inside the root, so a junction,
///    short name or alias cannot redirect it elsewhere;
/// 4. the directory is not itself a reparse point and its tree contains none at
///    any depth (a link is never followed out of the project-owned tree);
/// 5. the registered source drawing folder does not equal, contain, or lie inside
///    the directory (a source folder is never deleted);
/// 6. no other registered project resolves to the same directory.
pub fn plan_deletion(
    stored_dir: &str,
    source_dir: &str,
    engine_root: &Path,
    other_project_dirs: &[String],
    expected_name: Option<&str>,
) -> Result<DeletionPlan, String> {
    let raw = stored_dir.trim();
    if raw.is_empty() {
        return Err("gagnamappa verkefnis er ekki skráð; ekkert var eytt.".into());
    }
    let stored = Path::new(raw);
    if !stored.is_absolute() {
        return Err("gagnamappan er ekki algjör slóð; ekkert var eytt.".into());
    }
    // An orphan is proven partly by its exact name; a registered project is not.
    if let Some(name) = expected_name {
        match stored.file_name().and_then(|n| n.to_str()) {
            Some(found) if found == name.trim() => {}
            _ => {
                return Err(
                    "gagnamappan tilheyrir ekki þessu verkefni; ekkert var eytt.".into(),
                )
            }
        }
    }
    let parent = stored.parent().ok_or_else(|| {
        "gagnamappan hefur ekki gilda yfirmöppu; ekkert var eytt.".to_string()
    })?;
    // Fail closed when the application root cannot be resolved: containment can
    // never be decided against a non-canonical path (that would fail open).
    let root = fs::canonicalize(engine_root)
        .map_err(|e| format!("gat ekki staðfest gagnarót forritsins ({e}); ekkert var eytt."))?;
    let parent_c = fs::canonicalize(parent)
        .map_err(|e| format!("gat ekki staðfest gagnamöppu ({e}); ekkert var eytt."))?;
    if parent_c != root {
        return Err(
            "gagnamappan er ekki beint undir gagnarót þessa forrits; ekkert var eytt.".into(),
        );
    }

    // The directory may already be gone (an interrupted deletion): that is safe,
    // and is handled as unregister-only.
    if !stored.exists() {
        return Ok(DeletionPlan {
            path: stored.to_path_buf(),
            existed: false,
            files: 0,
            bytes: 0,
        });
    }

    // Strict canonical confinement: the resolved directory must be inside the
    // root and not the root itself, so a junction/short-name/alias that resolves
    // elsewhere is refused even before the reparse check below.
    let target_c = fs::canonicalize(stored)
        .map_err(|e| format!("gat ekki staðfest gagnamöppu ({e}); ekkert var eytt."))?;
    if target_c == root || !target_c.starts_with(&root) {
        return Err(
            "gagnamappan er ekki undir gagnarót þessa forrits; ekkert var eytt.".into(),
        );
    }

    // (6) No other registration may share, contain, or be contained by this
    // directory: an exact share is refused, a registered project nested inside the
    // target would be collateral, and a target nested inside another project's
    // directory would be a partial removal of that project.
    for other in other_project_dirs {
        if other.trim().is_empty() {
            continue;
        }
        if dirs_overlap(Path::new(other), &target_c) {
            return Err(
                "önnur skráning notar eða inniheldur sömu gagnamöppu; ekkert var eytt.".into(),
            );
        }
    }

    // (4) The directory itself must not be a link, and no link may appear deeper.
    let md = fs::symlink_metadata(stored)
        .map_err(|e| format!("gat ekki lesið gagnamöppu ({e}); ekkert var eytt."))?;
    if paths::is_reparse_point(&md) {
        return Err(
            "gagnamappan er táknrænn tengill (symlink/junction); ekkert var eytt.".into(),
        );
    }
    if !md.is_dir() {
        return Err("gagnamappan er ekki mappa; ekkert var eytt.".into());
    }
    let measure = measure_tree(stored)?;

    // (5) The source drawing folder must never overlap the data directory.
    if overlaps_source(stored, Path::new(source_dir.trim())) {
        return Err(
            "gagnamappan skarast á frumgögnum (teikningamöppunni); ekkert var eytt.".into(),
        );
    }

    Ok(DeletionPlan {
        path: stored.to_path_buf(),
        existed: true,
        files: measure.files,
        bytes: measure.bytes,
    })
}

#[derive(Debug, Clone, Copy)]
struct TreeMeasure {
    files: u64,
    bytes: u64,
}

/// Walk `dir` counting files/bytes while refusing any reparse point at any depth.
/// Uses `symlink_metadata` so a link is inspected, never followed.
fn measure_tree(dir: &Path) -> Result<TreeMeasure, String> {
    let mut measure = TreeMeasure {
        files: 0,
        bytes: 0,
    };
    let mut stack = vec![dir.to_path_buf()];
    while let Some(current) = stack.pop() {
        let entries = fs::read_dir(&current).map_err(|e| {
            format!(
                "gat ekki lesið gagnamöppu {} ({e}); ekkert var eytt.",
                current.display()
            )
        })?;
        for entry in entries {
            let entry = entry.map_err(|e| format!("gat ekki lesið skrá ({e}); ekkert var eytt."))?;
            let path = entry.path();
            let md = fs::symlink_metadata(&path)
                .map_err(|e| format!("gat ekki lesið {} ({e}); ekkert var eytt.", path.display()))?;
            if paths::is_reparse_point(&md) {
                return Err(
                    "gagnamappan inniheldur tengil (symlink/junction); ekkert var eytt.".into(),
                );
            }
            if md.is_dir() {
                stack.push(path);
            } else if md.is_file() {
                measure.files += 1;
                measure.bytes += md.len();
            }
        }
    }
    Ok(measure)
}

/// True when two paths name the same directory. Canonical resolution is used
/// when both resolve; otherwise a case-insensitive lexical comparison is used as
/// a conservative fallback (Windows paths are case-insensitive).
pub(crate) fn same_dir(a: &Path, b: &Path) -> bool {
    match (fs::canonicalize(a), fs::canonicalize(b)) {
        (Ok(x), Ok(y)) => x == y,
        _ => normalize_lexical(a).eq_ignore_ascii_case(&normalize_lexical(b)),
    }
}

/// True when two directories are equal **or one contains the other**. Removing
/// one must never destroy data registered as the other (a directory nested inside
/// the target is collateral, and a target nested inside another project's
/// directory is a partial removal of that project). Canonical comparison where
/// possible, with a conservative lexical fallback.
pub(crate) fn dirs_overlap(a: &Path, b: &Path) -> bool {
    let a_c = fs::canonicalize(a).unwrap_or_else(|_| a.to_path_buf());
    let b_c = fs::canonicalize(b).unwrap_or_else(|_| b.to_path_buf());
    a_c == b_c || a_c.starts_with(&b_c) || b_c.starts_with(&a_c)
}

/// True when a target directory equals, contains, or is contained by a source
/// drawing folder. A missing or empty source is treated as "no overlap" (there is
/// nothing registered to protect at that path). A source folder is never deleted.
pub(crate) fn overlaps_source(target: &Path, source: &Path) -> bool {
    if source.as_os_str().is_empty() {
        return false;
    }
    let t = fs::canonicalize(target).unwrap_or_else(|_| target.to_path_buf());
    let s = match fs::canonicalize(source) {
        Ok(v) => v,
        Err(_) => return false,
    };
    s == t || s.starts_with(&t) || t.starts_with(&s)
}

/// Measure a directory tree for an orphan report, refusing any reparse point.
/// Reuses the same walk (and the same fail-closed link rule) as deletion
/// planning, so a reported byte/file count can never be produced for a tree the
/// deletion planner would refuse.
pub(crate) fn measure_dir(dir: &Path) -> Result<(u64, u64), String> {
    let m = measure_tree(dir)?;
    Ok((m.files, m.bytes))
}

fn normalize_lexical(p: &Path) -> String {
    let s = p.to_string_lossy().replace('/', "\\");
    s.trim_end_matches('\\').to_ascii_lowercase()
}

// ---------------------------------------------------------------------------
// Filesystem removal (bounded, honest on failure)
// ---------------------------------------------------------------------------

/// Remove the planned directory, retrying a bounded number of times for
/// transient locks. Returns `(files_removed, bytes_removed)`. On persistent
/// failure the error is returned and the caller keeps the registration.
pub fn remove_plan(plan: &DeletionPlan) -> AppResult<(u64, u64)> {
    if !plan.existed {
        return Ok((0, 0));
    }
    let mut last_err: Option<std::io::Error> = None;
    for attempt in 0..REMOVE_ATTEMPTS {
        match fs::remove_dir_all(&plan.path) {
            Ok(()) => return Ok((plan.files, plan.bytes)),
            Err(err) => {
                last_err = Some(err);
                if attempt + 1 < REMOVE_ATTEMPTS {
                    sleep(Duration::from_millis(REMOVE_RETRY_DELAY_MS));
                }
            }
        }
    }
    Err(AppError::Detailed {
        message: format!(
            "Gat ekki eytt gagnamöppu verkefnisins að fullu (skrár gætu verið læstar). \
             Verkefnið er áfram skráð. ({})",
            plan.path.display()
        ),
        detail: last_err.map(|e| paths::redact(&e.to_string())),
    })
}

// ---------------------------------------------------------------------------
// Pending-deletion journal
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
struct PendingEntry {
    project_id: String,
    engine_data_dir: String,
    started_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct PendingFile {
    version: u32,
    #[serde(default)]
    entries: Vec<PendingEntry>,
}

impl Default for PendingFile {
    fn default() -> Self {
        Self {
            version: PENDING_DELETIONS_VERSION,
            entries: Vec::new(),
        }
    }
}

/// Durable journal of permanent deletions that have been *started*. It records
/// intent only; it never deletes anything itself.
pub struct PendingDeletions {
    path: PathBuf,
}

/// The declared `version` of `text`, when it can be read at all.
///
/// `Ok(None)` — no `version` key; `Ok(Some(v))` — a declared version; `Err(())`
/// — the key is present but is not a non-negative integer, which is refused
/// (fail closed) rather than treated as the current version.
fn declared_version(text: &str) -> Result<Option<u64>, ()> {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else {
        return Ok(None);
    };
    match value.get("version") {
        None => Ok(None),
        Some(v) => v.as_u64().map(Some).ok_or(()),
    }
}

impl PendingDeletions {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        fs::create_dir_all(app_data_dir)?;
        Ok(Self {
            path: app_data_dir.join(PENDING_DELETIONS_FILE),
        })
    }

    fn load(&self) -> AppResult<PendingFile> {
        match fs::read_to_string(&self.path) {
            Ok(text) if !text.trim().is_empty() => {
                // Refuse a journal written by a newer (or malformed-version)
                // schema rather than defaulting it (which a later write would then
                // persist with the unknown fields dropped).
                match declared_version(&text) {
                    Ok(Some(found)) if found > PENDING_DELETIONS_VERSION as u64 => {
                        return Err(AppError::Message(format!(
                            "Eyðingaskráin ({}) er frá nýrri útgáfu forritsins (útgáfa \
                             {found}, þessi útgáfa þekkir {PENDING_DELETIONS_VERSION}). \
                             Hún er hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    Err(()) => {
                        return Err(AppError::Message(format!(
                            "Eyðingaskráin ({}) tilgreinir ógilda skemaútgáfu; hún er \
                             hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    _ => {}
                }
                Ok(serde_json::from_str(&text).unwrap_or_default())
            }
            _ => Ok(PendingFile::default()),
        }
    }

    fn save(&self, file: &PendingFile) -> AppResult<()> {
        if file.version > PENDING_DELETIONS_VERSION {
            return Err(AppError::Message(format!(
                "Neitað að skrifa eyðingaskrá með óstuddri útgáfu {} (þessi útgáfa \
                 þekkir {PENDING_DELETIONS_VERSION}).",
                file.version
            )));
        }
        let tmp = self.path.with_extension("json.tmp");
        fs::write(&tmp, serde_json::to_string_pretty(file)?)?;
        // Atomic replace (see `Registry::save`): no window in which the journal
        // is absent.
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    /// Record (or refresh) the intent to delete one project's data directory.
    pub fn add(&self, project_id: &str, engine_data_dir: &str) -> AppResult<()> {
        let mut file = self.load()?;
        file.entries.retain(|e| e.project_id != project_id);
        file.entries.push(PendingEntry {
            project_id: project_id.to_string(),
            engine_data_dir: engine_data_dir.to_string(),
            started_at: now_iso(),
        });
        self.save(&file)
    }

    /// Clear the intent once the deletion (or its reconciliation) is complete.
    pub fn clear(&self, project_id: &str) -> AppResult<()> {
        let mut file = self.load()?;
        let before = file.entries.len();
        file.entries.retain(|e| e.project_id != project_id);
        if file.entries.len() != before {
            self.save(&file)?;
        }
        Ok(())
    }
}

/// Complete any permanent deletion that was interrupted between the filesystem
/// removal and the registry update. Runs once at startup.
///
/// It is intentionally non-destructive: it never removes a directory. It only
/// (a) completes an interrupted unregistration when the directory is already
/// gone, and (b) drops a stale journal entry when the directory still exists, so
/// the project stays registered and is never silently misrepresented as healthy.
/// Returns human-readable notes for diagnostics.
pub fn reconcile_pending_deletions(registry: &Registry, app_data_dir: &Path) -> Vec<String> {
    let mut notes = Vec::new();
    let Ok(store) = PendingDeletions::new(app_data_dir) else {
        return notes;
    };
    // A journal this build cannot read (including a newer, unsupported schema
    // version) is never acted on and never rewritten; report it instead.
    let file = match store.load() {
        Ok(file) => file,
        Err(err) => {
            notes.push(format!(
                "Eyðingaskrá var ekki lesin og engar aðgerðir voru endurheimtar: {err}"
            ));
            return notes;
        }
    };
    for entry in file.entries.clone() {
        if !Path::new(&entry.engine_data_dir).exists() {
            match registry.remove(&entry.project_id) {
                Ok(_) => {
                    let _ = store.clear(&entry.project_id);
                    notes.push(format!(
                        "Lokið við að afskrá {} eftir rofið eyðingu gagnamöppunnar.",
                        entry.project_id
                    ));
                }
                Err(err) => notes.push(format!(
                    "Gat ekki afskráð {} eftir rofið eyðingu: {err}",
                    entry.project_id
                )),
            }
        } else {
            // The directory still exists: the deletion did not complete. Keep the
            // registration for a deliberate retry and drop the stale intent.
            let _ = store.clear(&entry.project_id);
            notes.push(format!(
                "Eyðing gagnamöppu {} var ekki kláruð; skráning er áfram til staðar.",
                entry.project_id
            ));
        }
    }
    notes
}

// ---------------------------------------------------------------------------
// Core operation
// ---------------------------------------------------------------------------

/// Permanently delete the application-owned analysis data for one registered
/// project and drop its registration.
///
/// The caller is responsible for excluding a live analysis (the Tauri command
/// takes the job manager's exclusive guard first); this function performs the
/// proven, journalled filesystem removal and the registry update.
pub fn delete_registered_project(
    registry: &Registry,
    app_data_dir: &Path,
    engine_root: &Path,
    project_id: &str,
) -> AppResult<DeletionOutcome> {
    // Hold the registry mutation lock across the check-and-delete so a concurrent
    // re-registration cannot interleave with planning or removal.
    let _reg = registry.lock();
    // The registration is the source of truth; a forged/unknown id fails closed.
    let project: Project = registry.get(project_id)?;

    let all = registry.list()?;
    let others: Vec<String> = all
        .iter()
        .filter(|p| p.id != project.id)
        .map(|p| p.engine_data_dir.clone())
        .collect();
    // Every *other* registered project's source drawing folder must also be
    // protected, not only the target project's own folder.
    let other_sources: Vec<String> = all
        .iter()
        .filter(|p| p.id != project.id)
        .map(|p| p.folder.clone())
        .collect();

    let plan = plan_deletion(
        &project.engine_data_dir,
        &project.folder,
        engine_root,
        &others,
        None,
    )
    .map_err(AppError::Message)?;

    let target = Path::new(&project.engine_data_dir);
    for source in &other_sources {
        if overlaps_source(target, Path::new(source)) {
            return Err(AppError::Message(
                "gagnamappan skarast á frumgögnum skráðs verkefnis; ekkert var eytt.".into(),
            ));
        }
    }

    let pending = PendingDeletions::new(app_data_dir)?;
    // Journal the intent before touching the filesystem, so an interruption is
    // reconcilable on the next startup.
    pending.add(&project.id, &project.engine_data_dir)?;

    let (files_removed, bytes_removed) = match remove_plan(&plan) {
        Ok(counts) => counts,
        Err(err) => {
            // Keep both the registration and (for clarity) no pending intent:
            // the user may retry in this same session.
            let _ = pending.clear(&project.id);
            return Err(err);
        }
    };

    // The directory is gone (or was already absent): now drop the registration.
    // If this fails, the journal stays so startup reconciliation completes it.
    let registration_removed = registry.remove_locked(&project.id)?;
    let _ = pending.clear(&project.id);

    let mut warnings = Vec::new();
    if !plan.existed {
        warnings.push(
            "Gagnamappan var þegar horfin; aðeins skráningin var fjarlægð.".to_string(),
        );
    }

    Ok(DeletionOutcome {
        project_id: project.id,
        registration_removed,
        data_dir: project.engine_data_dir,
        data_dir_existed: plan.existed,
        files_removed,
        bytes_removed,
        warnings,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    static SEQ: AtomicU64 = AtomicU64::new(0);

    fn temp_dir(tag: &str) -> PathBuf {
        let n = SEQ.fetch_add(1, Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!(
            "bim-del-{}-{}-{}-{}",
            tag,
            std::process::id(),
            n,
            now_iso().replace(':', "")
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn make_project(id: &str, engine_data_dir: &str, folder: &str) -> Project {
        Project {
            id: id.to_string(),
            name: id.to_string(),
            description: String::new(),
            folder: folder.to_string(),
            engine_data_dir: engine_data_dir.to_string(),
            run_id: format!("run-{id}"),
            kind: "registered".into(),
            registered_at: "2026-01-01T00:00:00Z".into(),
            updated_at: "2026-01-01T00:00:00Z".into(),
            pdf_count: 1,
            pdf_total_bytes: 10,
            source_folder_hash: None,
            notes: String::new(),
            relink_root: None,
            project_number: String::new(),
            discipline: String::new(),
            work_package: String::new(),
            client: String::new(),
            stage: String::new(),
            metadata_sources: serde_json::Value::Null,
            cloud_authorized: false,
            cloud_authorized_run: None,
            cloud_authorized_fingerprint: None,
            ai_metadata_authorized_at: None,
            ai_metadata_scope: None,
            cloud_consent: None,
        }
    }

    fn registry_at(dir: &Path) -> Registry {
        Registry::new(dir).unwrap()
    }

    // -- plan_deletion ------------------------------------------------------

    #[test]
    fn plan_rejects_empty_relative_and_mismatched_targets() {
        let root = temp_dir("root");
        // Empty path.
        assert!(plan_deletion("", "", &root, &[], None).is_err());
        // Not absolute.
        assert!(plan_deletion("relative/path", "", &root, &[], None).is_err());
        // An orphan's name must equal its expected name.
        assert!(plan_deletion(
            &root.join("prj-b").display().to_string(),
            "",
            &root,
            &[],
            Some("prj-a")
        )
        .is_err());
        // The engine root itself (its parent is not the root).
        assert!(plan_deletion(&root.display().to_string(), "", &root, &[], None).is_err());
        // A directory not directly under the root (nested).
        let nested = root.join("a").join("b");
        fs::create_dir_all(&nested).unwrap();
        assert!(plan_deletion(&nested.display().to_string(), "", &root, &[], None).is_err());
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn plan_rejects_parent_outside_root_and_accepts_canonical_dir() {
        let root = temp_dir("root");
        let outside = temp_dir("outside");
        fs::create_dir_all(outside.join("prj-a")).unwrap();
        fs::create_dir_all(root.join("prj-a")).unwrap();
        fs::write(root.join("prj-a").join("bim_review.sqlite3"), b"db").unwrap();

        let err = plan_deletion(
            &outside.join("prj-a").display().to_string(),
            "",
            &root,
            &[],
            None,
        );
        assert!(err.is_err(), "a directory outside the root must be refused");

        let plan = plan_deletion(
            &root.join("prj-a").display().to_string(),
            "",
            &root,
            &[],
            None,
        )
        .expect("the canonical project directory must be accepted");
        assert!(plan.existed);
        assert_eq!(plan.files, 1);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&outside);
    }

    #[test]
    fn plan_treats_a_missing_directory_as_unregister_only() {
        let root = temp_dir("root");
        let plan = plan_deletion(
            &root.join("prj-a").display().to_string(),
            "",
            &root,
            &[],
            None,
        )
        .expect("a missing directory is safe (nothing to delete)");
        assert!(!plan.existed);
        assert_eq!(plan.files, 0);
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn plan_accepts_an_imported_directory_whose_name_differs_from_its_id() {
        // A registered project may point at a directory directly under the root
        // whose basename is not its id (an imported analysis); ownership comes
        // from the registration plus confinement, not the name.
        let root = temp_dir("root");
        let dir = root.join("imported-analysis");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let plan = plan_deletion(&dir.display().to_string(), "", &root, &[], None)
            .expect("a registered imported directory directly under the root is deletable");
        assert!(plan.existed);
        assert_eq!(plan.files, 1);
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn plan_rejects_source_overlap_and_shared_directory() {
        let root = temp_dir("root");
        let dir = root.join("prj-a");
        fs::create_dir_all(&dir).unwrap();
        let dir_s = dir.display().to_string();

        // The source drawing folder equals the data directory.
        assert!(
            plan_deletion(&dir_s, &dir_s, &root, &[], None).is_err(),
            "the source folder must never equal the data directory"
        );
        // The source folder is inside the data directory.
        let inner_src = dir.join("drawings");
        fs::create_dir_all(&inner_src).unwrap();
        assert!(
            plan_deletion(&dir_s, &inner_src.display().to_string(), &root, &[], None).is_err(),
            "a source folder inside the data directory must be refused"
        );
        // The data directory is inside the source folder.
        let outer_src = dir.parent().unwrap().to_path_buf();
        assert!(
            plan_deletion(&dir_s, &outer_src.display().to_string(), &root, &[], None).is_err(),
            "a data directory inside the source folder must be refused"
        );
        // Another registered project points at the same directory.
        let others = vec![dir_s.clone()];
        assert!(
            plan_deletion(&dir_s, "", &root, &others, None).is_err(),
            "a directory shared with another registration must be refused"
        );
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn plan_rejects_a_reparse_point_target() {
        let root = temp_dir("root");
        let victim = temp_dir("victim");
        fs::write(victim.join("keep.txt"), b"do not delete").unwrap();
        let link = root.join("prj-a");
        // Junction creation may be unavailable; skip honestly rather than fail.
        let status = std::process::Command::new("cmd")
            .args(["/C", "mklink", "/J"])
            .arg(&link)
            .arg(&victim)
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .status();
        let created = matches!(status, Ok(s) if s.success()) && paths::is_reparse_point(&fs::symlink_metadata(&link).unwrap());
        if !created {
            eprintln!("skipping: junction creation not permitted in this environment");
            let _ = fs::remove_dir_all(&root);
            let _ = fs::remove_dir_all(&victim);
            return;
        }
        let result = plan_deletion(&link.display().to_string(), "", &root, &[], None);
        assert!(result.is_err(), "a junction target must be refused");
        // The victim's content is untouched by planning.
        assert!(victim.join("keep.txt").is_file());
        let _ = fs::remove_dir(&link);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&victim);
    }

    // -- remove_plan & delete_registered_project ----------------------------

    #[test]
    fn plan_rejects_a_registration_nested_inside_the_target() {
        // Review fix: exact-share equality was not enough — a registered project
        // whose directory is nested inside the target must also be refused.
        let root = temp_dir("root");
        let dir = root.join("prj-a");
        let inner = dir.join("nested");
        fs::create_dir_all(&inner).unwrap();
        let others = vec![inner.display().to_string()];
        assert!(
            plan_deletion(&dir.display().to_string(), "", &root, &others, None).is_err(),
            "a registration nested inside the target must be refused"
        );
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn remove_plan_removes_the_tree_and_counts_files() {
        let root = temp_dir("root");
        let dir = root.join("prj-a");
        fs::create_dir_all(dir.join("visual")).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"database").unwrap();
        fs::write(dir.join("bim_review.sqlite3-wal"), b"wal").unwrap();
        fs::write(dir.join("visual").join("crop.png"), b"png").unwrap();

        let plan = plan_deletion(&dir.display().to_string(), "", &root, &[], None).unwrap();
        assert_eq!(plan.files, 3);
        let (files, bytes) = remove_plan(&plan).unwrap();
        assert_eq!(files, 3);
        assert!(bytes > 0);
        assert!(!dir.exists());
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn permanent_delete_removes_only_the_target_and_preserves_sources() {
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let src_a = temp_dir("src-a");
        let src_b = temp_dir("src-b");
        fs::write(src_a.join("drawing.pdf"), b"%PDF a").unwrap();
        fs::write(src_b.join("drawing.pdf"), b"%PDF b").unwrap();

        let dir_a = root.join("prj-a");
        let dir_b = root.join("prj-b");
        fs::create_dir_all(&dir_a).unwrap();
        fs::create_dir_all(&dir_b).unwrap();
        fs::write(dir_a.join("bim_review.sqlite3"), b"db-a").unwrap();
        fs::write(dir_b.join("bim_review.sqlite3"), b"db-b").unwrap();

        let registry = registry_at(&app_data);
        registry
            .upsert(make_project("prj-a", &dir_a.display().to_string(), &src_a.display().to_string()))
            .unwrap();
        registry
            .upsert(make_project("prj-b", &dir_b.display().to_string(), &src_b.display().to_string()))
            .unwrap();

        let outcome =
            delete_registered_project(&registry, &app_data, &root, "prj-a").unwrap();
        assert!(outcome.registration_removed);
        assert!(outcome.data_dir_existed);
        assert_eq!(outcome.files_removed, 1);

        // A: registration and data gone; source preserved.
        assert!(registry.get("prj-a").is_err());
        assert!(!dir_a.exists());
        assert!(src_a.join("drawing.pdf").is_file());
        // B: untouched.
        assert!(registry.get("prj-b").is_ok());
        assert!(dir_b.join("bim_review.sqlite3").is_file());
        assert!(src_b.join("drawing.pdf").is_file());
        // No dangling pending-deletion intent.
        assert!(PendingDeletions::new(&app_data).unwrap().load().unwrap().entries.is_empty());

        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&src_a);
        let _ = fs::remove_dir_all(&src_b);
    }

    #[test]
    fn permanent_delete_removes_an_imported_directory_under_the_root() {
        // Review fix (imported projects): a registered project whose engine
        // directory is a direct child of the root but not named for its id must
        // still be permanently deletable, safely.
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let src = temp_dir("src");
        fs::write(src.join("drawing.pdf"), b"%PDF").unwrap();
        let dir = root.join("analysis-imported");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let registry = registry_at(&app_data);
        registry
            .upsert(make_project("prj-imported", &dir.display().to_string(), &src.display().to_string()))
            .unwrap();

        let outcome = delete_registered_project(&registry, &app_data, &root, "prj-imported").unwrap();
        assert!(outcome.registration_removed);
        assert!(!dir.exists());
        assert!(src.join("drawing.pdf").is_file(), "the source PDF must be preserved");
        assert!(registry.get("prj-imported").is_err());

        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&src);
    }

    #[test]
    fn permanent_delete_fails_closed_for_unknown_or_external_projects() {
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let external = temp_dir("external");
        fs::create_dir_all(external.join("prj-x")).unwrap();
        let registry = registry_at(&app_data);
        registry
            .upsert(make_project(
                "prj-x",
                &external.join("prj-x").display().to_string(),
                &external.display().to_string(),
            ))
            .unwrap();

        // Unknown id.
        assert!(delete_registered_project(&registry, &app_data, &root, "prj-nope").is_err());
        // Registered, but its data directory is not under the app root.
        let err = delete_registered_project(&registry, &app_data, &root, "prj-x");
        assert!(err.is_err(), "an external engine directory must be refused");
        // Nothing was deleted and the registration remains.
        assert!(registry.get("prj-x").is_ok());
        assert!(external.join("prj-x").is_dir());

        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&external);
    }

    // -- crash reconciliation ----------------------------------------------

    #[test]
    fn permanent_delete_refuses_when_it_would_remove_another_projects_source() {
        // Review fix: registered deletion must protect *every* registered source
        // folder, not only the target project's own.
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let dir = root.join("prj-a");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let registry = registry_at(&app_data);
        registry
            .upsert(make_project("prj-a", &dir.display().to_string(), ""))
            .unwrap();
        // B's source drawing folder is A's engine directory.
        registry
            .upsert(make_project(
                "prj-b",
                &root.join("prj-b").display().to_string(),
                &dir.display().to_string(),
            ))
            .unwrap();

        let err = delete_registered_project(&registry, &app_data, &root, "prj-a");
        assert!(err.is_err(), "must not delete another project's source folder");
        assert!(dir.is_dir(), "nothing may be deleted");

        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn reconcile_completes_an_interrupted_unregistration() {
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let registry = registry_at(&app_data);
        // The registration exists but its data directory is already gone, and a
        // pending-deletion journal entry remains (a crash after removal).
        let missing = root.join("prj-a");
        registry
            .upsert(make_project("prj-a", &missing.display().to_string(), ""))
            .unwrap();
        let pending = PendingDeletions::new(&app_data).unwrap();
        pending.add("prj-a", &missing.display().to_string()).unwrap();

        let notes = reconcile_pending_deletions(&registry, &app_data);
        assert!(!notes.is_empty());
        assert!(registry.get("prj-a").is_err(), "interrupted unregistration must complete");
        assert!(pending.load().unwrap().entries.is_empty());
        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn reconcile_keeps_the_registration_when_the_directory_still_exists() {
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let dir = root.join("prj-a");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let registry = registry_at(&app_data);
        registry
            .upsert(make_project("prj-a", &dir.display().to_string(), ""))
            .unwrap();
        let pending = PendingDeletions::new(&app_data).unwrap();
        pending.add("prj-a", &dir.display().to_string()).unwrap();

        let notes = reconcile_pending_deletions(&registry, &app_data);
        assert!(!notes.is_empty());
        // The registration and data survive; only the stale intent is dropped.
        assert!(registry.get("prj-a").is_ok());
        assert!(dir.join("bim_review.sqlite3").is_file());
        assert!(pending.load().unwrap().entries.is_empty());
        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
    }

    // -- remove-only semantics ---------------------------------------------

    #[test]
    fn future_pending_deletion_journal_is_refused_and_never_rewritten() {
        let app_data = temp_dir("appdata-future");
        let pending = PendingDeletions::new(&app_data).unwrap();
        let path = app_data.join(PENDING_DELETIONS_FILE);
        let future = br#"{"version":99,"entries":[],"future_field":1}"#;
        fs::write(&path, future).unwrap();

        // Reconciliation is non-destructive: it never acts on or rewrites an
        // unreadable journal, and reports the condition.
        let registry = registry_at(&app_data);
        let notes = reconcile_pending_deletions(&registry, &app_data);
        assert!(notes.iter().any(|n| n.contains("Eyðingaskrá")), "notes: {notes:?}");

        // A new intent is refused and the file stays byte-for-byte unchanged.
        assert!(pending.add("prj-x", "C:/x").is_err());
        assert_eq!(fs::read(&path).unwrap(), future);
        let _ = fs::remove_dir_all(&app_data);
    }

    #[test]
    fn malformed_pending_deletion_version_is_refused_and_never_rewritten() {
        let app_data = temp_dir("appdata-malformed");
        let pending = PendingDeletions::new(&app_data).unwrap();
        let path = app_data.join(PENDING_DELETIONS_FILE);
        let malformed = br#"{"version":"1","entries":[]}"#;
        fs::write(&path, malformed).unwrap();

        assert!(pending.add("prj-x", "C:/x").is_err());
        assert_eq!(fs::read(&path).unwrap(), malformed);
        let registry = registry_at(&app_data);
        let notes = reconcile_pending_deletions(&registry, &app_data);
        assert!(notes.iter().any(|n| n.contains("Eyðingaskrá")), "notes: {notes:?}");
        let _ = fs::remove_dir_all(&app_data);
    }

    #[test]
    fn remove_only_drops_the_registration_and_touches_no_files() {
        let app_data = temp_dir("appdata");
        let root = temp_dir("root");
        let src = temp_dir("src");
        fs::write(src.join("drawing.pdf"), b"%PDF").unwrap();
        let dir = root.join("prj-a");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let registry = registry_at(&app_data);
        registry
            .upsert(make_project("prj-a", &dir.display().to_string(), &src.display().to_string()))
            .unwrap();

        assert!(registry.remove("prj-a").unwrap());
        assert!(registry.get("prj-a").is_err());
        // Everything on disk is preserved.
        assert!(dir.join("bim_review.sqlite3").is_file());
        assert!(src.join("drawing.pdf").is_file());
        let _ = fs::remove_dir_all(&app_data);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&src);
    }
}
