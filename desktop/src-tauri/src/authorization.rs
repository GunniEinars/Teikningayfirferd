//! Pre-registration cloud authorization for AI-assisted project creation.
//!
//! "Stofna með AI" may transmit a small number of rendered title-block crops to
//! DeepSeek *before* a project exists. A saved API key is not authorization, so
//! the user grants consent explicitly for a specific **source folder** and a
//! specific **processing scope**. The grant is bound to a fingerprint of the
//! folder's current contents, so it cannot silently apply to a different folder
//! (or a folder whose drawings changed after consent) and it is consumed when
//! the project is created, so it cannot be reused for another project.
//!
//! Phase 5B.3 (Checkpoint A) replaced the previous cheap FNV-1a fingerprint over
//! ``relative path + byte size`` with a **versioned, SHA-256-based collection
//! identity**. The identity is derived from:
//!
//! * the canonical authorized project root,
//! * the sorted, normalized relative paths of every selected PDF,
//! * the SHA-256 content hash of each selected PDF, and
//! * an explicit manifest-format version tag.
//!
//! Because the content hash is included, authorization cannot silently survive a
//! same-size modification of a source file. The identity is recomputed at every
//! authorization boundary (grant, pre-transmission check, consume) — it is never
//! cached across boundaries, since a cache would reintroduce exactly the TOCTOU
//! window this hardening removes. Reuse of a content hash within a single scan
//! keeps the cost bounded to one pass over the authorized set.
//!
//! The store is a small JSON document under the canonical application root. It
//! contains no secrets.

use std::collections::HashSet;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::error::{AppError, AppResult};
use crate::registry::now_iso;

/// Scope for visual title-block refinement during project creation.
pub const SCOPE_PROJECT_METADATA: &str = "project_metadata_visual";

const AUTH_FILE: &str = "folder_authorizations.json";
/// Store-file schema version (entries may carry an expiry).
const AUTH_VERSION: u32 = 2;
/// Collection-identity manifest-format version. Bump this if the byte layout of
/// the identity digest ever changes, so old and new identities never collide.
pub const COLLECTION_IDENTITY_VERSION: u32 = 2;
/// Default lifetime of a folder authorization (24 hours). Consent is not meant
/// to persist indefinitely on disk.
pub const DEFAULT_GRANT_TTL_SECS: u64 = 24 * 60 * 60;
/// Domain-separation tag mixed into every identity digest.
const IDENTITY_DOMAIN: &[u8] = b"bim-collection-identity";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FolderAuthorization {
    /// Canonical folder path the consent applies to.
    pub folder: String,
    /// Versioned collection identity (`v<version>:<hex>`) at consent time.
    pub fingerprint: String,
    pub scope: String,
    pub authorized_at: String,
    /// Unix epoch seconds at which the grant lapses. `0` (a legacy entry written
    /// before Phase 5B.3) is treated as already expired — fail closed.
    #[serde(default)]
    pub expires_at: u64,
}

impl FolderAuthorization {
    fn is_valid(&self, folder: &str, fingerprint: &str, scope: &str, now: u64) -> bool {
        self.folder == folder
            && self.fingerprint == fingerprint
            && self.scope == scope
            && self.expires_at > now
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct AuthorizationFile {
    version: u32,
    entries: Vec<FolderAuthorization>,
}

impl Default for AuthorizationFile {
    fn default() -> Self {
        Self {
            version: AUTH_VERSION,
            entries: Vec::new(),
        }
    }
}

/// The declared `version` of `text`, when it can be read at all.
///
/// `Ok(None)` — no `version` key; `Ok(Some(v))` — a declared version; `Err(())`
/// — the key is present but is not a non-negative integer, which cannot be
/// proven compatible and is therefore refused (fail closed) rather than treated
/// as the current version.
fn declared_version(text: &str) -> Result<Option<u64>, ()> {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else {
        return Ok(None);
    };
    match value.get("version") {
        None => Ok(None),
        Some(v) => v.as_u64().map(Some).ok_or(()),
    }
}

pub struct AuthorizationStore {
    path: PathBuf,
    lock: Mutex<()>,
}

impl AuthorizationStore {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        fs::create_dir_all(app_data_dir)?;
        Ok(Self {
            path: app_data_dir.join(AUTH_FILE),
            lock: Mutex::new(()),
        })
    }

    fn load(&self) -> AppResult<AuthorizationFile> {
        match fs::read_to_string(&self.path) {
            Ok(text) if !text.trim().is_empty() => {
                // Read the declared version before parsing the whole document, so
                // a newer or malformed-version file this build cannot represent is
                // refused (and never rewritten with the unknown fields dropped)
                // rather than silently defaulted.
                match declared_version(&text) {
                    Ok(Some(found)) if found > AUTH_VERSION as u64 => {
                        return Err(AppError::Message(format!(
                            "Heimildaskráin ({}) er frá nýrri útgáfu forritsins (útgáfa \
                             {found}, þessi útgáfa þekkir {AUTH_VERSION}). Hún er \
                             hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    Err(()) => {
                        return Err(AppError::Message(format!(
                            "Heimildaskráin ({}) tilgreinir ógilda skemaútgáfu; hún er \
                             hvorki lesin né endurskrifuð.",
                            self.path.display()
                        )));
                    }
                    _ => {}
                }
                Ok(serde_json::from_str(&text).unwrap_or_default())
            }
            _ => Ok(AuthorizationFile::default()),
        }
    }

    fn save(&self, file: &AuthorizationFile) -> AppResult<()> {
        if file.version > AUTH_VERSION {
            return Err(AppError::Message(format!(
                "Neitað að skrifa heimildaskrá með óstuddri útgáfu {} (þessi útgáfa \
                 þekkir {AUTH_VERSION}).",
                file.version
            )));
        }
        let tmp = self.path.with_extension("json.tmp");
        fs::write(&tmp, serde_json::to_string_pretty(file)?)?;
        if self.path.exists() {
            let _ = fs::remove_file(&self.path);
        }
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    /// Record (or replace) consent for `folder` + `scope` with the default TTL.
    pub fn grant(&self, folder: &str, fingerprint: &str, scope: &str) -> AppResult<FolderAuthorization> {
        self.grant_with_ttl(folder, fingerprint, scope, DEFAULT_GRANT_TTL_SECS)
    }

    /// Record (or replace) consent with an explicit lifetime in seconds.
    pub fn grant_with_ttl(
        &self,
        folder: &str,
        fingerprint: &str,
        scope: &str,
        ttl_secs: u64,
    ) -> AppResult<FolderAuthorization> {
        let _guard = self.lock.lock().unwrap();
        let mut file = self.load()?;
        file.entries
            .retain(|e| !(e.folder == folder && e.scope == scope));
        let entry = FolderAuthorization {
            folder: folder.to_string(),
            fingerprint: fingerprint.to_string(),
            scope: scope.to_string(),
            authorized_at: now_iso(),
            expires_at: now_epoch().saturating_add(ttl_secs),
        };
        file.entries.push(entry.clone());
        self.save(&file)?;
        Ok(entry)
    }

    pub fn revoke(&self, folder: &str, scope: &str) -> AppResult<bool> {
        let _guard = self.lock.lock().unwrap();
        let mut file = self.load()?;
        let before = file.entries.len();
        file.entries
            .retain(|e| !(e.folder == folder && e.scope == scope));
        let removed = file.entries.len() != before;
        if removed {
            self.save(&file)?;
        }
        Ok(removed)
    }

    /// A still-valid authorization for exactly this folder/fingerprint/scope.
    pub fn find_valid(&self, folder: &str, fingerprint: &str, scope: &str) -> Option<FolderAuthorization> {
        self.find_valid_at(folder, fingerprint, scope, now_epoch())
    }

    /// Like [`Self::find_valid`] with an explicit clock (deterministic tests).
    pub fn find_valid_at(
        &self,
        folder: &str,
        fingerprint: &str,
        scope: &str,
        now: u64,
    ) -> Option<FolderAuthorization> {
        let _guard = self.lock.lock().unwrap();
        // A store that cannot be read (including a newer, unsupported schema
        // version) yields no valid authorization: fail closed with no consent.
        let Ok(file) = self.load() else {
            return None;
        };
        file.entries
            .into_iter()
            .find(|e| e.is_valid(folder, fingerprint, scope, now))
    }

    /// Like [`Self::find_valid`] but removes the entry so it is single-use.
    pub fn consume(&self, folder: &str, fingerprint: &str, scope: &str) -> AppResult<Option<FolderAuthorization>> {
        self.consume_at(folder, fingerprint, scope, now_epoch())
    }

    /// Like [`Self::consume`] with an explicit clock (deterministic tests).
    pub fn consume_at(
        &self,
        folder: &str,
        fingerprint: &str,
        scope: &str,
        now: u64,
    ) -> AppResult<Option<FolderAuthorization>> {
        let _guard = self.lock.lock().unwrap();
        let mut file = self.load()?;
        let idx = file
            .entries
            .iter()
            .position(|e| e.is_valid(folder, fingerprint, scope, now));
        let Some(idx) = idx else { return Ok(None) };
        let entry = file.entries.remove(idx);
        self.save(&file)?;
        Ok(Some(entry))
    }
}

fn now_epoch() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// One PDF in the authorized collection.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct CollectionEntry {
    /// Normalized relative path (forward slashes), from the canonical root.
    pub rel_path: String,
    /// SHA-256 of the file's bytes.
    pub sha256: String,
    pub size: u64,
}

/// A deterministic, content-derived identity for an authorized folder.
#[derive(Debug, Clone)]
pub struct CollectionIdentity {
    pub version: u32,
    /// Canonical authorized project root (forward slashes).
    pub root: String,
    /// SHA-256 digest over the versioned manifest.
    pub digest: String,
    /// Sorted collection entries (the manifest body).
    pub entries: Vec<CollectionEntry>,
}

impl CollectionIdentity {
    /// The versioned, opaque identity string stored with a grant.
    pub fn fingerprint(&self) -> String {
        format!("v{}:{}", self.version, self.digest)
    }
}

/// Deterministic, content-derived identity of a folder's PDF set.
///
/// Hashes the canonical root, every (normalized, sorted) relative path, and the
/// SHA-256 of each PDF's bytes. A changed folder — including a same-size file
/// edit, an added/removed PDF, a rename, or a same-name replacement — yields a
/// different identity. Returns an error only if the folder cannot be walked or a
/// resolved PDF escapes the authorized root.
pub fn collection_identity(root: &Path) -> AppResult<CollectionIdentity> {
    let root_canon = root
        .canonicalize()
        .unwrap_or_else(|_| root.to_path_buf());
    let root_norm = normalize_path(&root_canon);
    let mut entries: Vec<CollectionEntry> = Vec::new();
    let mut visited: HashSet<PathBuf> = HashSet::new();
    collect(&root_canon, &root_canon, &mut entries, &mut visited)?;
    entries.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
    let digest = compute_digest(COLLECTION_IDENTITY_VERSION, &root_norm, &entries);
    Ok(CollectionIdentity {
        version: COLLECTION_IDENTITY_VERSION,
        root: root_norm,
        digest,
        entries,
    })
}

/// The versioned collection-identity string for a folder (backward-compatible
/// name used by the command surface).
pub fn folder_fingerprint(root: &Path) -> AppResult<String> {
    Ok(collection_identity(root)?.fingerprint())
}

fn collect(
    root: &Path,
    dir: &Path,
    out: &mut Vec<CollectionEntry>,
    visited: &mut HashSet<PathBuf>,
) -> AppResult<()> {
    // Resolve to the real location so a symlink/junction cycle cannot loop, and
    // so every visited directory is checked for containment in the authorized
    // root before it is read.
    let canon_dir = dir
        .canonicalize()
        .map_err(|e| AppError::InvalidPath(format!("gat ekki leyst slóð {}: {e}", dir.display())))?;
    if !is_contained(root, &canon_dir) {
        return Err(AppError::InvalidPath(format!(
            "slóð {} er utan heimilaðrar rótar",
            dir.display()
        )));
    }
    if !visited.insert(canon_dir) {
        // Already visited through another link: stop, do not double-count.
        return Ok(());
    }

    let entries = fs::read_dir(dir)
        .map_err(|e| AppError::InvalidPath(format!("gat ekki lesið möppu {}: {e}", dir.display())))?;
    for entry in entries.flatten() {
        let path = entry.path();
        // `fs::metadata` follows symlinks/junctions to the real target.
        let meta = match fs::metadata(&path) {
            Ok(m) => m,
            Err(_) => continue,
        };
        if meta.is_dir() {
            collect(root, &path, out, visited)?;
        } else if meta.is_file() {
            let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("");
            if !name.to_ascii_lowercase().ends_with(".pdf") {
                continue;
            }
            let canon = path
                .canonicalize()
                .map_err(|e| AppError::InvalidPath(format!("gat ekki leyst {}: {e}", path.display())))?;
            if !is_contained(root, &canon) {
                return Err(AppError::InvalidPath(format!(
                    "PDF {} vísar út fyrir heimilaða rót",
                    path.display()
                )));
            }
            // Logical relative path (what the user sees), normalized to `/`.
            let rel = path
                .strip_prefix(root)
                .map(|p| normalize_path(p))
                .unwrap_or_else(|_| normalize_path(&path));
            let size = meta.len();
            let sha256 = sha256_file(&canon)?;
            out.push(CollectionEntry {
                rel_path: rel,
                sha256,
                size,
            });
        }
    }
    Ok(())
}

fn sha256_file(path: &Path) -> AppResult<String> {
    let mut file = fs::File::open(path)
        .map_err(|e| AppError::InvalidPath(format!("gat ekki opnað {}: {e}", path.display())))?;
    let mut hasher = Sha256::new();
    let mut buf = [0u8; 1024 * 1024];
    loop {
        let n = file
            .read(&mut buf)
            .map_err(|e| AppError::Io(std::io::Error::new(e.kind(), format!("{}: {e}", path.display()))))?;
        if n == 0 {
            break;
        }
        hasher.update(&buf[..n]);
    }
    Ok(hex::encode(hasher.finalize()))
}

fn compute_digest(version: u32, root: &str, entries: &[CollectionEntry]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(IDENTITY_DOMAIN);
    hasher.update(b"\0");
    hasher.update(version.to_string().as_bytes());
    hasher.update(b"\0");
    hasher.update(root.as_bytes());
    hasher.update(b"\0");
    for e in entries {
        hasher.update(e.rel_path.as_bytes());
        hasher.update(b"\0");
        hasher.update(e.sha256.as_bytes());
        hasher.update(b"\0");
        hasher.update(e.size.to_string().as_bytes());
        hasher.update(b"\n");
    }
    hex::encode(hasher.finalize())
}

/// `candidate` must resolve inside `root` (both canonical: no `..` traversal).
fn is_contained(root: &Path, candidate: &Path) -> bool {
    candidate.starts_with(root)
}

fn normalize_path(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "/")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "bim-auth-test-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn temp_store(tag: &str) -> (AuthorizationStore, PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "bim-auth-test-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        (AuthorizationStore::new(&dir).expect("store"), dir)
    }

    #[test]
    fn grant_is_bound_to_fingerprint_and_scope() {
        let (store, dir) = temp_store("bind");
        store.grant("C:/drawings", "fp1", SCOPE_PROJECT_METADATA).unwrap();
        assert!(store
            .find_valid("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .is_some());
        // A different fingerprint (folder changed) or scope does not match.
        assert!(store
            .find_valid("C:/drawings", "fp2", SCOPE_PROJECT_METADATA)
            .is_none());
        assert!(store
            .find_valid("C:/drawings", "fp1", "some_other_scope")
            .is_none());
        assert!(store.find_valid("C:/other", "fp1", SCOPE_PROJECT_METADATA).is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn consume_is_single_use() {
        let (store, dir) = temp_store("consume");
        store.grant("C:/drawings", "fp1", SCOPE_PROJECT_METADATA).unwrap();
        let taken = store
            .consume("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .unwrap();
        assert!(taken.is_some());
        // A second project cannot reuse the same grant.
        assert!(store
            .consume("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .unwrap()
            .is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn revoke_removes_the_grant() {
        let (store, dir) = temp_store("revoke");
        store.grant("C:/drawings", "fp1", SCOPE_PROJECT_METADATA).unwrap();
        assert!(store.revoke("C:/drawings", SCOPE_PROJECT_METADATA).unwrap());
        assert!(store
            .find_valid("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn expired_grant_is_rejected() {
        let (store, dir) = temp_store("expired");
        let now = now_epoch();
        // A grant that lapses one second from "now".
        store
            .grant_with_ttl("C:/drawings", "fp1", SCOPE_PROJECT_METADATA, 1)
            .unwrap();
        // Still valid at the moment of grant; rejected after it lapses.
        assert!(store
            .find_valid_at("C:/drawings", "fp1", SCOPE_PROJECT_METADATA, now)
            .is_some());
        assert!(store
            .find_valid_at("C:/drawings", "fp1", SCOPE_PROJECT_METADATA, now + 3600)
            .is_none());
        // An expired grant cannot be consumed either (fail closed).
        assert!(store
            .consume_at("C:/drawings", "fp1", SCOPE_PROJECT_METADATA, now + 3600)
            .unwrap()
            .is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn legacy_grant_without_expiry_is_treated_as_expired() {
        let (store, dir) = temp_store("legacy");
        // Simulate a Phase 5B.2 entry on disk: no `expires_at` field.
        let legacy = r#"{"version":1,"entries":[{"folder":"C:/drawings","fingerprint":"fp1","scope":"project_metadata_visual","authorized_at":"2026-01-01T00:00:00Z"}]}"#;
        fs::write(dir.join(AUTH_FILE), legacy).unwrap();
        assert!(store
            .find_valid("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .is_none());
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn future_authorization_schema_is_refused_and_fails_closed() {
        let (store, dir) = temp_store("future");
        let path = dir.join(AUTH_FILE);
        let future = br#"{"version":99,"entries":[],"future_field":1}"#;
        fs::write(&path, future).unwrap();
        // No valid authorization can be derived from an unreadable store.
        assert!(store
            .find_valid("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .is_none());
        // A grant (a rewrite) is refused and the file is byte-for-byte unchanged.
        assert!(store
            .grant("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
            .is_err());
        assert_eq!(fs::read(&path).unwrap(), future);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn malformed_authorization_version_is_refused_and_fails_closed() {
        let (store, dir) = temp_store("malformed");
        let path = dir.join(AUTH_FILE);
        for body in [
            br#"{"version":"2","entries":[]}"#.as_slice(),
            br#"{"version":1.5,"entries":[]}"#.as_slice(),
        ] {
            fs::write(&path, body).unwrap();
            assert!(store
                .find_valid("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
                .is_none());
            assert!(store
                .grant("C:/drawings", "fp1", SCOPE_PROJECT_METADATA)
                .is_err());
            assert_eq!(fs::read(&path).unwrap(), body);
        }
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_changes_when_contents_change() {
        let dir = temp_dir("fp-add");
        fs::write(dir.join("a.pdf"), b"one").unwrap();
        let fp1 = folder_fingerprint(&dir).unwrap();
        fs::write(dir.join("b.pdf"), b"two").unwrap();
        let fp2 = folder_fingerprint(&dir).unwrap();
        assert_ne!(fp1, fp2);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_changes_on_same_size_edit() {
        let dir = temp_dir("fp-samesize");
        fs::write(dir.join("a.pdf"), b"AAAA").unwrap();
        let fp1 = folder_fingerprint(&dir).unwrap();
        // Identical byte length; only the content differs. FNV-over-size could
        // not detect this; the content hash must.
        fs::write(dir.join("a.pdf"), b"BBBB").unwrap();
        let fp2 = folder_fingerprint(&dir).unwrap();
        assert_ne!(fp1, fp2, "same-size edit must change the identity");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_changes_on_same_name_replacement() {
        let dir = temp_dir("fp-replace");
        fs::write(dir.join("sheet.pdf"), b"%PDF-1.4 original").unwrap();
        let fp1 = folder_fingerprint(&dir).unwrap();
        fs::remove_file(dir.join("sheet.pdf")).unwrap();
        fs::write(dir.join("sheet.pdf"), b"%PDF-1.4 replaced here").unwrap();
        let fp2 = folder_fingerprint(&dir).unwrap();
        assert_ne!(fp1, fp2);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_changes_on_add_and_delete() {
        let dir = temp_dir("fp-adddel");
        fs::write(dir.join("a.pdf"), b"one").unwrap();
        let base = folder_fingerprint(&dir).unwrap();
        fs::write(dir.join("b.pdf"), b"two").unwrap();
        let added = folder_fingerprint(&dir).unwrap();
        assert_ne!(base, added);
        fs::remove_file(dir.join("b.pdf")).unwrap();
        let removed = folder_fingerprint(&dir).unwrap();
        assert_ne!(added, removed);
        assert_eq!(base, removed, "removing the added file restores the identity");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_changes_on_relative_path_change() {
        let dir = temp_dir("fp-rename");
        fs::write(dir.join("a.pdf"), b"one").unwrap();
        let fp1 = folder_fingerprint(&dir).unwrap();
        fs::rename(dir.join("a.pdf"), dir.join("renamed.pdf")).unwrap();
        let fp2 = folder_fingerprint(&dir).unwrap();
        assert_ne!(fp1, fp2, "a renamed file changes the relative path");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn fingerprint_is_deterministic_and_versioned() {
        let dir = temp_dir("fp-deterministic");
        fs::write(dir.join("b.pdf"), b"two").unwrap();
        fs::write(dir.join("a.pdf"), b"one").unwrap();
        let fp1 = folder_fingerprint(&dir).unwrap();
        let fp2 = folder_fingerprint(&dir).unwrap();
        assert_eq!(fp1, fp2);
        assert!(
            fp1.starts_with(&format!("v{COLLECTION_IDENTITY_VERSION}:")),
            "identity must carry an explicit version tag: {fp1}"
        );
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn identical_files_in_different_roots_have_different_identities() {
        let a = temp_dir("fp-root-a");
        let b = temp_dir("fp-root-b");
        fs::write(a.join("x.pdf"), b"same").unwrap();
        fs::write(b.join("x.pdf"), b"same").unwrap();
        assert_ne!(folder_fingerprint(&a).unwrap(), folder_fingerprint(&b).unwrap());
        let _ = fs::remove_dir_all(&a);
        let _ = fs::remove_dir_all(&b);
    }

    #[test]
    fn identity_exposes_sorted_content_manifest() {
        let dir = temp_dir("fp-manifest");
        fs::write(dir.join("b.pdf"), b"bee").unwrap();
        fs::write(dir.join("a.pdf"), b"ay").unwrap();
        let id = collection_identity(&dir).unwrap();
        let names: Vec<&str> = id.entries.iter().map(|e| e.rel_path.as_str()).collect();
        assert_eq!(names, vec!["a.pdf", "b.pdf"]);
        // The digest is not the FNV form (16 hex chars) and is a full SHA-256.
        assert_eq!(id.digest.len(), 64);
        assert_ne!(id.entries[0].sha256, id.entries[1].sha256);
        let _ = fs::remove_dir_all(&dir);
    }

    #[cfg(windows)]
    #[test]
    fn symlinked_pdf_inside_root_is_followed_and_hashed() {
        use std::os::windows::fs::symlink_file;
        let dir = temp_dir("fp-symlink");
        let target = dir.join("real.pdf");
        fs::write(&target, b"real content").unwrap();
        let link = dir.join("link.pdf");
        // Symlink creation may require developer mode / elevation; skip honestly
        // when the OS refuses rather than failing the suite.
        if symlink_file(&target, &link).is_err() {
            eprintln!("skipping: symlink creation not permitted in this environment");
            let _ = fs::remove_dir_all(&dir);
            return;
        }
        let id = collection_identity(&dir).unwrap();
        // Both the real file and the link contribute entries, both hashing the
        // same target bytes.
        assert_eq!(id.entries.len(), 2);
        assert!(id.entries.iter().all(|e| e.sha256.len() == 64));
        let real_hash = id
            .entries
            .iter()
            .find(|e| e.rel_path == "real.pdf")
            .unwrap()
            .sha256
            .clone();
        let link_hash = id
            .entries
            .iter()
            .find(|e| e.rel_path == "link.pdf")
            .unwrap()
            .sha256
            .clone();
        assert_eq!(real_hash, link_hash);
        let _ = fs::remove_dir_all(&dir);
    }
}
