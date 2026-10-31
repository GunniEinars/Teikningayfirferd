//! Orphaned project data discovery and cleanup (Phase 10 addition).
//!
//! A project that was *removed from the application* (the non-destructive
//! operation) keeps its engine data directory on disk. Earlier releases removed
//! the registration but left that directory behind, so the application data root
//! can accumulate **orphaned** project directories: real analysis data that no
//! `projects.json` entry points at any more.
//!
//! This module finds those directories and lets the user permanently remove
//! selected ones. It is deliberately conservative:
//!
//! * It scans only the **immediate children** of the canonical engine data root;
//!   it never walks arbitrary paths.
//! * It never infers ownership from a directory name. A name is used only as a
//!   display hint; a directory is eligible for deletion only when the **engine
//!   itself** confirms it holds a readable project database (a `runs` probe over
//!   the same frozen engine the app already uses).
//! * It applies the identical confinement rules as registered permanent deletion
//!   ([`crate::deletion::plan_deletion`]): the target must be exactly
//!   `<root>/<name>`, contain no reparse point at any depth, and not be shared
//!   with a registered project.
//! * It **never deletes anything during scanning or at startup**; deletion is a
//!   separate, explicit, per-directory action.
//! * Immediately before deletion it re-checks registration and filesystem
//!   identity under the registry mutation lock, so a concurrent re-registration
//!   can never make it delete live data.

use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};

use serde::Serialize;
use serde_json::{json, Value};

use crate::bridge::Bridge;
use crate::deletion::{self, PendingDeletions};
use crate::error::{AppError, AppResult};
use crate::paths;
use crate::registry::Registry;

/// Hard upper bound on a single engine `runs` probe. A slow or hung engine could
/// otherwise stall cleanly-scanned candidates; a timeout is treated as *not
/// verified* (fail closed).
const PROBE_TIMEOUT_SECS: u64 = 30;

/// Classification of one directory found directly under the engine data root.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum OrphanStatus {
    /// A readable engine project database, no longer registered, safe to delete.
    Orphaned,
    /// Not registered, but not safely identifiable (no/invalid database, a name
    /// that is not a project id, an unreadable tree). Reported, never deletable.
    Ambiguous,
    /// A symlink/junction, a non-directory, or a tree containing a link. Never
    /// deletable.
    Unsafe,
}

/// One assessed directory under the engine data root.
#[derive(Debug, Clone, Serialize)]
pub struct OrphanCandidate {
    pub directory_name: String,
    /// The candidate project id (the directory name), when it has the expected
    /// shape. `None` for an ambiguous directory.
    pub project_id: Option<String>,
    /// A human-readable hint recovered from the *engine database* (the basename
    /// of the run's recorded `source_root`), never from the directory name.
    pub recoverable_name: Option<String>,
    pub run_ids: Vec<String>,
    pub source_root: Option<String>,
    pub status: OrphanStatus,
    /// Icelandic explanation shown to the user.
    pub reason_is: String,
    pub deletable: bool,
    pub files: u64,
    pub bytes: u64,
    pub db_present: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct OrphanScan {
    pub engine_data_root: String,
    pub candidates: Vec<OrphanCandidate>,
}

/// Scan the canonical engine data root for unregistered project directories.
///
/// Read-only: it opens databases read-only (through the engine's `runs` probe)
/// and never removes or modifies anything.
pub fn scan(registry: &Registry, bridge: &Bridge, engine_root: &Path) -> AppResult<OrphanScan> {
    let root = engine_root.to_string_lossy().to_string();
    if !engine_root.is_dir() {
        return Ok(OrphanScan {
            engine_data_root: root,
            candidates: Vec::new(),
        });
    }
    let root_c = fs::canonicalize(engine_root).map_err(AppError::Io)?;
    let projects = registry.list()?;
    let registered_ids: HashSet<String> = projects.iter().map(|p| p.id.clone()).collect();
    let registered_dirs: Vec<PathBuf> = projects
        .iter()
        .map(|p| PathBuf::from(&p.engine_data_dir))
        .collect();
    // Source drawing folders of every registration, so an orphan candidate can
    // never be offered (or deleted) if it overlaps one.
    let registered_folders: Vec<PathBuf> = projects
        .iter()
        .map(|p| PathBuf::from(&p.folder))
        .collect();

    let mut candidates = Vec::new();
    let entries = fs::read_dir(&root_c)?;
    for entry in entries.flatten() {
        let path = entry.path();
        let Ok(smd) = fs::symlink_metadata(&path) else {
            continue;
        };
        // A plain file at the root is not a project directory; skip it. A
        // reparse point is *not* skipped: it is reported as unsafe.
        let is_reparse = paths::is_reparse_point(&smd);
        if !smd.is_dir() && !is_reparse {
            continue;
        }
        let name = entry.file_name().to_string_lossy().to_string();
        // Registered by id, or a registered project points at this directory:
        // not an orphan. Never reported, never touched.
        if registered_ids.contains(&name) {
            continue;
        }
        let target_c = fs::canonicalize(&path).unwrap_or_else(|_| path.clone());
        if registered_dirs
            .iter()
            .any(|d| deletion::same_dir(d, &target_c))
        {
            continue;
        }
        // A reparse point (even one Rust reports as a directory) is never safe.
        let mut candidate = assess(bridge, &path, &name, smd.is_dir() && !is_reparse);
        if candidate.deletable
            && registered_folders
                .iter()
                .any(|f| deletion::overlaps_source(&path, f))
        {
            candidate.status = OrphanStatus::Unsafe;
            candidate.deletable = false;
            candidate.reason_is =
                "Gagnamappan skarast á frumgögnum skráðs verkefnis; ekki er eytt.".into();
        }
        candidates.push(candidate);
    }
    candidates.sort_by(|a, b| a.directory_name.cmp(&b.directory_name));
    Ok(OrphanScan {
        engine_data_root: root,
        candidates,
    })
}

/// The engine's verdict on whether `dir` holds a readable project database.
struct EngineProbe {
    verified: bool,
    db_present: bool,
    run_ids: Vec<String>,
    source_root: Option<String>,
    note_is: &'static str,
}

/// Probe a directory through the engine's read-only `runs` command. This is the
/// only trustworthy confirmation that the directory is a real project database:
/// the mere presence of a file named `bim_review.sqlite3` is not enough.
///
/// The call is bounded: a slow or hung engine must not block the caller (and,
/// because this runs outside the registry lock, it can never block registry
/// mutations). A timed-out probe is treated as *not verified* (fail closed).
fn probe_engine(bridge: &Bridge, dir: &Path) -> EngineProbe {
    let db_present = dir.join("bim_review.sqlite3").is_file();
    if !db_present {
        return EngineProbe {
            verified: false,
            db_present: false,
            run_ids: Vec::new(),
            source_root: None,
            note_is: "enginn greiningagagnagrunnur fannst í möppunni",
        };
    }
    // Canonicalization (used for the containment checks) yields a `\\?\`-verbatim
    // Windows path, which the engine's SQLite read-only open rejects. Hand the
    // engine a normal Win32 path; the containment proof already ran on the
    // canonical form.
    let dir_str = plain_path(dir).to_string_lossy().to_string();
    let bridge = bridge.clone();
    let (tx, rx) = std::sync::mpsc::channel();
    // A detached worker bounds the wait; if the engine hangs, the caller returns
    // and the stale child is reaped by the shell's job object on exit.
    std::thread::spawn(move || {
        let _ = tx.send(bridge.call(&["runs", "--data-dir", &dir_str]));
    });
    let result = match rx.recv_timeout(std::time::Duration::from_secs(PROBE_TIMEOUT_SECS)) {
        Ok(inner) => inner,
        Err(_) => {
            return EngineProbe {
                verified: false,
                db_present: true,
                run_ids: Vec::new(),
                source_root: None,
                note_is: "gagnagrunnurinn svaraði ekki innan tíma",
            }
        }
    };
    match result {
        Ok(value) => {
            let db_exists = value
                .get("db_exists")
                .and_then(|v| v.as_bool())
                .unwrap_or(false);
            let runs = value
                .get("runs")
                .and_then(|v| v.as_array())
                .cloned()
                .unwrap_or_default();
            if !db_exists || runs.is_empty() {
                return EngineProbe {
                    verified: false,
                    db_present: true,
                    run_ids: Vec::new(),
                    source_root: None,
                    note_is: "gagnagrunnurinn er tómur eða ólesanlegur",
                };
            }
            let run_ids = runs
                .iter()
                .filter_map(|r| r.get("run_id").and_then(|v| v.as_str()))
                .map(String::from)
                .collect();
            let source_root = runs
                .first()
                .and_then(|r| r.get("source_root"))
                .and_then(|v| v.as_str())
                .map(String::from);
            EngineProbe {
                verified: true,
                db_present: true,
                run_ids,
                source_root,
                note_is: "í lagi",
            }
        }
        Err(_) => EngineProbe {
            verified: false,
            db_present: true,
            run_ids: Vec::new(),
            source_root: None,
            note_is: "gat ekki lesið gagnagrunninn (gæti verið skemmdur)",
        },
    }
}

fn assess(bridge: &Bridge, path: &Path, name: &str, is_dir: bool) -> OrphanCandidate {
    let name_ok = is_project_id_like(name);
    let base = OrphanCandidate {
        directory_name: name.to_string(),
        project_id: if name_ok { Some(name.to_string()) } else { None },
        recoverable_name: None,
        run_ids: Vec::new(),
        source_root: None,
        status: OrphanStatus::Ambiguous,
        reason_is: String::new(),
        deletable: false,
        files: 0,
        bytes: 0,
        db_present: false,
    };

    if !is_dir {
        return OrphanCandidate {
            status: OrphanStatus::Unsafe,
            reason_is: "Mappan er táknrænn tengill (symlink/junction); ekki er eytt.".into(),
            ..base
        };
    }

    // Refuse a tree that contains a link at any depth: a link must never redirect
    // the walk out of the project-owned tree. This also yields the size/file
    // count reported to the user.
    let (files, bytes) = match deletion::measure_dir(path) {
        Ok(counts) => counts,
        Err(_) => {
            return OrphanCandidate {
                status: OrphanStatus::Unsafe,
                reason_is: "Mappan inniheldur tengil eða er ekki læsileg; ekki er eytt.".into(),
                ..base
            }
        }
    };

    let probe = probe_engine(bridge, path);
    let recoverable_name = probe.source_root.as_deref().and_then(basename);
    let mut candidate = OrphanCandidate {
        files,
        bytes,
        db_present: probe.db_present,
        recoverable_name,
        run_ids: probe.run_ids,
        source_root: probe.source_root,
        ..base
    };

    if !probe.verified {
        candidate.status = OrphanStatus::Ambiguous;
        candidate.reason_is = format!(
            "Ekki er hægt að staðfesta greiningargögn: {}.",
            probe.note_is
        );
        return candidate;
    }
    if !name_ok {
        candidate.status = OrphanStatus::Ambiguous;
        candidate.reason_is =
            "Mappan heitir ekki eins og greining (prj-…); þarf handvirka skoðun.".into();
        return candidate;
    }
    candidate.status = OrphanStatus::Orphaned;
    candidate.deletable = true;
    candidate.reason_is =
        "Skráning fannst ekki í forritinu; hægt er að hreinsa gagnamöppuna.".into();
    candidate
}

/// A single path component that is safe to join under the engine root. Rejects
/// empty names, `.`/`..`, separators, drive colons and any other special
/// character, so a UI-supplied name can never traverse or alias.
fn is_safe_component(name: &str) -> bool {
    !name.is_empty()
        && name != "."
        && name != ".."
        && !name.contains('\0')
        && !name.contains('/')
        && !name.contains('\\')
        && !name.contains(':')
        && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_')
}

/// The expected directory-name shape for a project data directory.
fn is_project_id_like(name: &str) -> bool {
    name.starts_with("prj-") && name.len() > 4 && is_safe_component(name)
}

fn basename(path: &str) -> Option<String> {
    let trimmed = path.trim_end_matches(['\\', '/']);
    trimmed
        .rsplit(['\\', '/'])
        .next()
        .filter(|s| !s.is_empty() && *s != "?")
        .map(String::from)
}

/// Convert a Windows verbatim (`\\?\`) path to a normal Win32 path so the engine
/// (and SQLite) can open it. A UNC verbatim path becomes a UNC path; any other
/// path loses the prefix. Non-verbatim paths are returned unchanged.
fn plain_path(p: &Path) -> PathBuf {
    let s = p.to_string_lossy();
    if let Some(rest) = s.strip_prefix(r"\\?\UNC\") {
        return PathBuf::from(format!(r"\\{rest}"));
    }
    if let Some(rest) = s.strip_prefix(r"\\?\") {
        return PathBuf::from(rest);
    }
    p.to_path_buf()
}

/// Permanently delete one verified orphaned project directory.
///
/// Fails closed unless the directory is still unregistered, is exactly
/// `<engine-root>/<name>`, contains no reparse point in its tree, is not shared
/// with a registered project, does not overlap any registered source folder, and
/// is confirmed by the engine to hold a readable project database.
///
/// The engine probe runs **before** the registry lock (a slow probe must never
/// block registry mutations); the registration, ownership and confinement checks
/// plus the filesystem removal then run atomically under the lock, so an orphan
/// cannot be re-registered between the final validation and deletion.
pub fn delete_orphaned(
    registry: &Registry,
    app_data_dir: &Path,
    engine_root: &Path,
    bridge: &Bridge,
    directory_name: &str,
) -> AppResult<Value> {
    if !is_safe_component(directory_name) || !is_project_id_like(directory_name) {
        return Err(AppError::Message(
            "Ógilt heiti gagnamöppu; ekkert var eytt.".into(),
        ));
    }

    let target = engine_root.join(directory_name);
    // Confirm the engine holds a readable database BEFORE taking the lock. This
    // is the slow, external step; it is bounded and never runs under the lock.
    let probe = if target.is_dir() {
        Some(probe_engine(bridge, &target))
    } else {
        None
    };

    // Atomic section: no registry mutation (re-registration) can interleave.
    let _reg = registry.lock();

    let projects = registry.list()?;
    if projects.iter().any(|p| p.id == directory_name) {
        return Err(AppError::Message(
            "Gagnamappan tilheyrir skráðu verkefni; ekkert var eytt.".into(),
        ));
    }
    let registered_dirs: Vec<String> = projects
        .iter()
        .map(|p| p.engine_data_dir.clone())
        .collect();

    // Never delete a directory that overlaps any registered project's source
    // drawing folder (the registered-deletion path proves this for its own
    // project; the orphan path has no single owning project, so it checks them
    // all).
    if projects
        .iter()
        .any(|p| deletion::overlaps_source(&target, Path::new(&p.folder)))
    {
        return Err(AppError::Message(
            "Gagnamappan skarast á frumgögnum skráðs verkefnis; ekkert var eytt.".into(),
        ));
    }
    let plan = deletion::plan_deletion(
        &target.to_string_lossy(),
        "",
        engine_root,
        &registered_dirs,
        Some(directory_name),
    )
    .map_err(AppError::Message)?;

    if !plan.existed {
        // Already gone: nothing to remove. Report honestly; do not claim a delete.
        return Ok(json!({
            "directory_name": directory_name,
            "deleted": false,
            "files_removed": 0,
            "bytes_removed": 0,
            "warnings": ["Gagnamappan var þegar horfin; ekkert var eytt."],
        }));
    }

    // Trust the pre-lock probe (taken immediately before the atomic section).
    match probe {
        Some(p) if p.verified => {}
        Some(p) => {
            return Err(AppError::Message(format!(
                "Ekki er hægt að staðfesta að um greiningargögn sé að ræða: {}. Ekkert var eytt.",
                p.note_is
            )));
        }
        None => {
            return Err(AppError::Message(
                "Ekki er hægt að staðfesta að um greiningargögn sé að ræða. Ekkert var eytt."
                    .into(),
            ));
        }
    }

    let pending = PendingDeletions::new(app_data_dir)?;
    pending.add(directory_name, &plan.path.to_string_lossy())?;

    let (files_removed, bytes_removed) = match deletion::remove_plan(&plan) {
        Ok(counts) => counts,
        Err(err) => {
            let _ = pending.clear(directory_name);
            return Err(err);
        }
    };

    // No registration exists, but remove it as an idempotent safety net in case
    // one appeared while the filesystem was being removed (the lock prevents
    // that, but the reconciliation must be a no-op either way).
    registry.remove_locked(directory_name).ok();
    let _ = pending.clear(directory_name);

    Ok(json!({
        "directory_name": directory_name,
        "deleted": true,
        "files_removed": files_removed,
        "bytes_removed": bytes_removed,
        "source_preserved": true,
        "warnings": [],
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::registry::{now_iso, Project};
    use std::sync::atomic::{AtomicU64, Ordering};

    static SEQ: AtomicU64 = AtomicU64::new(0);

    fn temp_dir(tag: &str) -> PathBuf {
        let n = SEQ.fetch_add(1, Ordering::Relaxed);
        let dir = std::env::temp_dir().join(format!(
            "bim-orphan-{}-{}-{}-{}",
            tag,
            std::process::id(),
            n,
            now_iso().replace(':', "")
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    /// A bridge stub for the classifier tests, which never actually contact the
    /// engine (they exercise registration, confinement and link rules only).
    fn probe_bridge() -> Bridge {
        Bridge {
            python: PathBuf::from("bim-test-nonexistent-bridge.exe"),
            script: None,
            engine_dir: None,
            api_key: crate::credentials::SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        }
    }

    fn registry_at(dir: &Path) -> Registry {
        Registry::new(dir).unwrap()
    }

    fn make_project(id: &str, engine_data_dir: &str) -> Project {
        Project {
            id: id.to_string(),
            name: id.to_string(),
            description: String::new(),
            folder: format!("C:/drawings/{id}"),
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

    #[test]
    fn safe_component_rejects_traversal_and_separators() {
        assert!(is_safe_component("prj-abc123"));
        assert!(!is_safe_component(""));
        assert!(!is_safe_component("."));
        assert!(!is_safe_component(".."));
        assert!(!is_safe_component("a/b"));
        assert!(!is_safe_component("a\\b"));
        assert!(!is_safe_component("C:evil"));
        assert!(!is_safe_component("prj-a\0b"));
        assert!(!is_safe_component("prj a"));
    }

    #[test]
    fn project_id_shape_is_enforced() {
        assert!(is_project_id_like("prj-1111111111111111"));
        assert!(is_project_id_like("prj-abc_9"));
        assert!(!is_project_id_like("prj-"));
        assert!(!is_project_id_like("random-name"));
        assert!(!is_project_id_like("../evil"));
    }

    #[test]
    fn plain_path_strips_the_verbatim_prefix() {
        // Regression: a canonicalized `\\?\` path must be handed to the engine as
        // a normal Win32 path, or its read-only SQLite open fails.
        assert_eq!(plain_path(Path::new(r"\\?\C:\a\b")), PathBuf::from(r"C:\a\b"));
        assert_eq!(plain_path(Path::new(r"\\?\UNC\srv\share\x")), PathBuf::from(r"\\srv\share\x"));
        assert_eq!(plain_path(Path::new(r"C:\a\b")), PathBuf::from(r"C:\a\b"));
    }

    #[test]
    fn scan_ignores_registered_projects_and_plain_files() {
        let root = temp_dir("root");
        let appdata = temp_dir("appdata");
        // A registered project's directory.
        fs::create_dir_all(root.join("prj-registered")).unwrap();
        fs::write(root.join("prj-registered").join("bim_review.sqlite3"), b"db").unwrap();
        // A stray file at the root.
        fs::write(root.join("stray.txt"), b"x").unwrap();
        let registry = registry_at(&appdata);
        registry
            .upsert(make_project(
                "prj-registered",
                &root.join("prj-registered").display().to_string(),
            ))
            .unwrap();

        let scan = scan(&registry, &probe_bridge(), &root).unwrap();
        // The registered directory is not listed; the stray file is not listed.
        assert!(scan.candidates.iter().all(|c| c.directory_name != "prj-registered"));
        assert!(scan.candidates.iter().all(|c| c.directory_name != "stray.txt"));

        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&appdata);
    }

    #[test]
    fn scan_reports_a_reparse_point_as_unsafe() {
        let root = temp_dir("root");
        let appdata = temp_dir("appdata");
        let victim = temp_dir("victim");
        let link = root.join("prj-aaaa");
        let status = std::process::Command::new("cmd")
            .args(["/C", "mklink", "/J"])
            .arg(&link)
            .arg(&victim)
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .status();
        let created = matches!(status, Ok(s) if s.success())
            && paths::is_reparse_point(&fs::symlink_metadata(&link).unwrap());
        if !created {
            eprintln!("skipping: junction creation not permitted in this environment");
            let _ = fs::remove_dir_all(&root);
            let _ = fs::remove_dir_all(&appdata);
            let _ = fs::remove_dir_all(&victim);
            return;
        }
        let registry = registry_at(&appdata);
        let scan = scan(&registry, &probe_bridge(), &root).unwrap();
        let cand = scan
            .candidates
            .iter()
            .find(|c| c.directory_name == "prj-aaaa")
            .expect("the junction must be reported");
        assert_eq!(cand.status, OrphanStatus::Unsafe);
        assert!(!cand.deletable);
        let _ = fs::remove_dir(&link);
        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&appdata);
        let _ = fs::remove_dir_all(&victim);
    }

    #[test]
    fn delete_orphaned_refuses_unsafe_names_and_registered_projects() {
        let root = temp_dir("root");
        let appdata = temp_dir("appdata");
        let registry = registry_at(&appdata);
        let bridge = probe_bridge();

        // Traversal / invalid names are refused before any filesystem access.
        assert!(delete_orphaned(&registry, &appdata, &root, &bridge, "../evil").is_err());
        assert!(delete_orphaned(&registry, &appdata, &root, &bridge, "a/b").is_err());
        assert!(delete_orphaned(&registry, &appdata, &root, &bridge, "not-an-id").is_err());

        // A registered directory is refused.
        fs::create_dir_all(root.join("prj-registered")).unwrap();
        registry
            .upsert(make_project(
                "prj-registered",
                &root.join("prj-registered").display().to_string(),
            ))
            .unwrap();
        assert!(delete_orphaned(&registry, &appdata, &root, &bridge, "prj-registered").is_err());
        assert!(root.join("prj-registered").is_dir(), "registered data must survive");

        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&appdata);
    }

    #[test]
    fn delete_orphaned_fails_closed_when_the_engine_cannot_verify() {
        // A directory with a file named like a database but no valid engine data
        // must not be deleted: the probe is the trustworthy check.
        let root = temp_dir("root");
        let appdata = temp_dir("appdata");
        let dir = root.join("prj-aaaa");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"not a real database").unwrap();
        let registry = registry_at(&appdata);
        let bridge = probe_bridge(); // never reaches a real engine

        let result = delete_orphaned(&registry, &appdata, &root, &bridge, "prj-aaaa");
        assert!(result.is_err(), "an unverifiable directory must not be deleted");
        assert!(dir.join("bim_review.sqlite3").is_file(), "nothing may be deleted");

        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&appdata);
    }

    #[test]
    fn delete_orphaned_refuses_a_registered_source_overlap() {
        let root = temp_dir("root");
        let appdata = temp_dir("appdata");
        let dir = root.join("prj-x");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("bim_review.sqlite3"), b"db").unwrap();
        let registry = registry_at(&appdata);
        // Another registered project's source folder is this directory.
        let mut other = make_project("prj-b", &root.join("prj-elsewhere").display().to_string());
        other.folder = dir.display().to_string();
        registry.upsert(other).unwrap();

        let result = delete_orphaned(&registry, &appdata, &root, &probe_bridge(), "prj-x");
        assert!(result.is_err(), "a source overlap must be refused");
        assert!(dir.is_dir(), "nothing may be deleted");

        let _ = fs::remove_dir_all(&root);
        let _ = fs::remove_dir_all(&appdata);
    }
}
