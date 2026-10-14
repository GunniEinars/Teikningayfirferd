//! Canonical, non-virtualized application data paths.
//!
//! ## Why this module exists
//!
//! The development interpreter is the Microsoft Store build of Python
//! (`PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0`). It runs as a UWP
//! package with *file-system virtualization*: when the process writes to a path
//! under `%APPDATA%` or `%LOCALAPPDATA%`, the write is silently redirected into
//! a private package sandbox under
//! `%LOCALAPPDATA%\Packages\PythonSoftwareFoundation.Python.*\LocalCache\...`,
//! and reads are redirected the same way. A plain Win32 process (Rust, the Tauri
//! shell, Explorer) sees the *real* path, which is a different, usually empty
//! directory.
//!
//! Consequence: if the application tells Python to create an engine database
//! under `%APPDATA%\is.bimreview.teikningar\...`, Rust believes the database is
//! missing while Python can read it, and vice-versa. The two halves of the
//! application stop agreeing about the same path.
//!
//! The fix is to place every path that *both* Rust and Python must agree on
//! outside the virtualized trees. `%USERPROFILE%` (like the drive root or the
//! repository itself) is not virtualized, so a directory under it is visible,
//! writable and identical for both processes. This was verified empirically:
//! a write to `%APPDATA%`/`%LOCALAPPDATA%` from the Store interpreter lands in
//! `LocalCache\...`, while a write to `%USERPROFILE%` lands where it was asked.

use std::path::{Path, PathBuf};

use crate::error::{AppError, AppResult};

/// Overrides the canonical engine-data root (absolute path).
pub const ENGINE_DATA_ROOT_ENV: &str = "BIM_ENGINE_DATA_ROOT";

/// Overrides the canonical application root (absolute path).
pub const APP_ROOT_ENV: &str = "BIM_APP_ROOT";

/// User-visible folder name under the user profile (portable/development).
const APP_FOLDER_NAME: &str = ".teikningayfirferd";

/// Folder name under `%LOCALAPPDATA%` used by the *installed* distribution.
///
/// Deliberately distinct from the NSIS install directory
/// (`%LOCALAPPDATA%\Teikningayfirferð`, the product name) and from the Tauri
/// bundle-id directory (`%LOCALAPPDATA%\is.bimreview.teikningar`, the WebView
/// profile). The stock Tauri uninstaller only ever removes the bundle-id
/// directory when the user explicitly ticks "delete app data", so a project
/// database placed here is never touched by an ordinary uninstall.
const INSTALLED_FOLDER_NAME: &str = "Teikningayfirferd";

/// Distribution variant embedded at build time by `build.rs`.
///
/// `"portable"` (default) is the development checkout / portable ZIP;
/// `"installed"` is the NSIS-installed desktop application.
pub const DISTRIBUTION: &str = env!("BIM_DISTRIBUTION");

/// True when this build is the installed desktop application.
pub fn is_installed() -> bool {
    DISTRIBUTION == "installed"
}

/// `%LOCALAPPDATA%`, if set and absolute.
fn local_app_data_dir() -> Option<PathBuf> {
    let raw = std::env::var_os("LOCALAPPDATA")?;
    let p = PathBuf::from(raw);
    if p.is_absolute() {
        Some(p)
    } else {
        None
    }
}

/// Per-user application-data root for the installed distribution:
/// `%LOCALAPPDATA%\Teikningayfirferd`. `None` only when `%LOCALAPPDATA%` is
/// unavailable.
pub fn installed_root() -> Option<PathBuf> {
    installed_root_from(local_app_data_dir())
}

fn installed_root_from(local_app_data: Option<PathBuf>) -> Option<PathBuf> {
    local_app_data.map(|dir| dir.join(INSTALLED_FOLDER_NAME))
}

/// The portable/development root (`%USERPROFILE%\.teikningayfirferd`), if the
/// user profile is known. Used by the installed distribution to refuse
/// registering a portable data directory *in place* (which would let the two
/// distributions share and mutate one database).
pub fn portable_root() -> Option<PathBuf> {
    user_profile_dir().map(|profile| profile.join(APP_FOLDER_NAME))
}

/// The *other* distribution's application-data root. This build must never
/// register or mutate a database inside it in place; a cross-distribution
/// transfer must go through the verified copy-based migration instead.
pub fn foreign_root() -> Option<PathBuf> {
    if is_installed() {
        portable_root()
    } else {
        installed_root()
    }
}

/// True when `candidate`, after canonicalization, lies inside or equals `root`
/// (also canonicalized). Returns false when either path cannot be resolved, so
/// an unresolvable root never blocks a legitimate operation.
///
/// Both sides are canonicalized, which resolves Windows 8.3 short names,
/// junctions and symlinks to their real targets and normalizes path case, so the
/// containment decision reflects the actual filesystem location rather than the
/// literal spelling of the path.
pub fn resolves_within(candidate: &Path, root: &Path) -> bool {
    match (std::fs::canonicalize(candidate), std::fs::canonicalize(root)) {
        (Ok(c), Ok(r)) => c == r || c.starts_with(&r),
        _ => false,
    }
}

/// True when `md` describes a Windows reparse point (junction, symlink or mount
/// point) that must not be silently traversed during a copy.
pub fn is_reparse_point(md: &std::fs::Metadata) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
        md.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
    }
    #[cfg(not(windows))]
    {
        md.file_type().is_symlink()
    }
}

/// True when the tree rooted at `dir` contains any reparse point at any depth.
/// Such trees are refused for migration so a link can never recurse or escape
/// the permitted source boundary. `DirEntry::metadata` does not traverse links,
/// so the attributes describe the link itself.
pub fn tree_has_reparse_point(dir: &Path) -> std::io::Result<bool> {
    for entry in std::fs::read_dir(dir)? {
        let entry = entry?;
        let md = entry.metadata()?;
        if is_reparse_point(&md) {
            return Ok(true);
        }
        if md.file_type().is_dir() && tree_has_reparse_point(&entry.path())? {
            return Ok(true);
        }
    }
    Ok(false)
}

/// Resolve the canonical application root (registry, settings and the engine
/// data root). Lives outside the Store-Python virtualized trees by default.
///
/// The installed distribution uses a dedicated per-user Windows application-data
/// directory (`%LOCALAPPDATA%\Teikningayfirferd`) and never imports the portable
/// root, so the two distributions are completely isolated. The portable /
/// development distribution keeps the historical `%USERPROFILE%\.teikningayfirferd`
/// root and copies (never moves) any legacy Tauri app-data files that are absent.
///
/// If the canonical root has no registry/settings yet but the legacy Tauri
/// app-data directory does, those files are *copied* (the originals are left in
/// place) so no project registration is lost. The relocation is not silent:
/// the resolved location is reported by the `diagnostics` command.
pub fn app_root(legacy_app_data_dir: &Path) -> AppResult<PathBuf> {
    if let Some(explicit) = std::env::var_os(APP_ROOT_ENV) {
        let candidate = PathBuf::from(explicit);
        if !candidate.as_os_str().is_empty() {
            if !candidate.is_absolute() {
                return Err(AppError::InvalidPath(format!(
                    "{APP_ROOT_ENV} verður að vera algjör slóð"
                )));
            }
            std::fs::create_dir_all(&candidate)?;
            return Ok(candidate);
        }
    }
    if is_installed() {
        let root = installed_root().ok_or_else(|| {
            AppError::InvalidPath(
                "LOCALAPPDATA fannst ekki; get ekki ákvarðað gagnamöppu forritsins".into(),
            )
        })?;
        std::fs::create_dir_all(&root)?;
        // Non-destructive: copy (never move/overwrite) any legacy Tauri app-data
        // registry/settings that are absent, so upgrading from an older build
        // whose projects lived in the Tauri app-data directory does not silently
        // hide existing registrations. Existing installed files are never touched.
        import_legacy_if_absent(&root, legacy_app_data_dir);
        return Ok(root);
    }
    if let Some(profile) = user_profile_dir() {
        let root = profile.join(APP_FOLDER_NAME);
        std::fs::create_dir_all(&root)?;
        import_legacy_if_absent(&root, legacy_app_data_dir);
        return Ok(root);
    }
    std::fs::create_dir_all(legacy_app_data_dir)?;
    Ok(legacy_app_data_dir.to_path_buf())
}

/// Copy legacy registry/settings into the canonical root when the canonical
/// copy is absent. Never removes or overwrites anything.
fn import_legacy_if_absent(root: &Path, legacy: &Path) {
    if root == legacy {
        return;
    }
    for name in ["projects.json", "settings.json"] {
        let dst = root.join(name);
        let src = legacy.join(name);
        if !dst.exists() && src.is_file() {
            let _ = std::fs::copy(&src, &dst);
        }
    }
}

/// The canonical root under which every project's engine data directory lives.
///
/// Resolution order:
/// 1. `BIM_ENGINE_DATA_ROOT` (explicit, must be absolute),
/// 2. installed distribution: `fallback` (which is `<app_root>\engine` under
///    `%LOCALAPPDATA%\Teikningayfirferd`),
/// 3. `%USERPROFILE%\.teikningayfirferd\engine`,
/// 4. `fallback` only if the user profile is unknown.
///
/// The returned directory is created if necessary. It never resides under the
/// Store-Python virtualized `%APPDATA%`/`%LOCALAPPDATA%` trees, and the two
/// distributions never share an engine data root.
pub fn engine_data_root(fallback: &Path) -> AppResult<PathBuf> {
    if let Some(explicit) = std::env::var_os(ENGINE_DATA_ROOT_ENV) {
        let candidate = PathBuf::from(explicit);
        if candidate.as_os_str().is_empty() {
            // ignore an empty override
        } else if !candidate.is_absolute() {
            return Err(AppError::InvalidPath(format!(
                "{ENGINE_DATA_ROOT_ENV} verður að vera algjör slóð"
            )));
        } else {
            std::fs::create_dir_all(&candidate)?;
            return Ok(candidate);
        }
    }
    if is_installed() {
        std::fs::create_dir_all(fallback)?;
        return Ok(fallback.to_path_buf());
    }
    if let Some(profile) = user_profile_dir() {
        let root = profile.join(APP_FOLDER_NAME).join("engine");
        std::fs::create_dir_all(&root)?;
        return Ok(root);
    }
    // Last resort: keep the historic behaviour rather than failing to start.
    std::fs::create_dir_all(fallback)?;
    Ok(fallback.to_path_buf())
}

/// The canonical root holding every project's engine data directory.
pub fn project_engine_dir(root: &Path, project_id: &str) -> PathBuf {
    root.join(project_id)
}

/// `%USERPROFILE%`, if set and absolute.
fn user_profile_dir() -> Option<PathBuf> {
    let raw = std::env::var_os("USERPROFILE")?;
    let p = PathBuf::from(raw);
    if p.is_absolute() {
        Some(p)
    } else {
        None
    }
}

/// The Store-Python virtual locations that may hold the "real" bytes for a path.
///
/// For a path under `%APPDATA%` (Roaming), the Store interpreter redirects
/// writes to
/// `%LOCALAPPDATA%\Packages\PythonSoftwareFoundation.Python.*\LocalCache\Roaming\<rest>`.
/// For a path under `%LOCALAPPDATA%`, the redirect target is `...\LocalCache\Local\<rest>`.
/// This returns every existing candidate copy so a caller can recover data that
/// was created before the canonical root existed.
pub fn virtualized_candidates(real: &Path) -> Vec<PathBuf> {
    let mut out = Vec::new();
    let Some(local_app_data) = std::env::var_os("LOCALAPPDATA").map(PathBuf::from) else {
        return out;
    };
    let Some(app_data) = std::env::var_os("APPDATA").map(PathBuf::from) else {
        return out;
    };
    let packages = local_app_data.join("Packages");
    let Ok(entries) = std::fs::read_dir(&packages) else {
        return out;
    };
    // The relative part of `real` under whichever base it belongs to.
    let (base, legacy_sub): (Option<&Path>, &str) =
        if let Ok(rel) = real.strip_prefix(&app_data) {
            (Some(&app_data), rel.to_str().unwrap_or(""))
        } else if let Ok(rel) = real.strip_prefix(&local_app_data) {
            (Some(&local_app_data), rel.to_str().unwrap_or(""))
        } else {
            (None, "")
        };
    let Some(base) = base else { return out };
    for entry in entries.flatten() {
        let name = entry.file_name();
        let name = name.to_string_lossy();
        if !name.starts_with("PythonSoftwareFoundation.Python.") {
            continue;
        }
        let local_cache = entry.path().join("LocalCache");
        if base == app_data.as_path() {
            out.push(local_cache.join("Roaming").join(legacy_sub));
        } else if base == local_app_data.as_path() {
            out.push(local_cache.join("Local").join(legacy_sub));
        }
    }
    out.retain(|p| p.exists());
    out
}

/// Recursively copy a directory tree, preserving files. Used only to *copy*
/// (never move) engine data out of the Store-Python sandbox.
pub fn copy_dir_all(src: &Path, dst: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(dst)?;
    for entry in std::fs::read_dir(src)? {
        let entry = entry?;
        let file_type = entry.file_type()?;
        let target = dst.join(entry.file_name());
        if file_type.is_dir() {
            copy_dir_all(&entry.path(), &target)?;
        } else {
            std::fs::copy(entry.path(), &target)?;
        }
    }
    Ok(())
}

/// Redact anything that could be a credential from a diagnostic string.
///
/// The engine never logs an API key, but a third-party transport error could
/// embed an `Authorization` header or a token in a URL. Errors surfaced to the
/// user and stored in diagnostics must never contain one.
pub fn redact(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for token in split_whitespace_keep(text) {
        if looks_secret(&token) {
            out.push_str("[redacted]");
        } else {
            out.push_str(&token);
        }
    }
    out
}

fn split_whitespace_keep(text: &str) -> Vec<&str> {
    // Keep delimiters by re-splitting on ASCII whitespace boundaries.
    let mut parts = Vec::new();
    let mut start = 0usize;
    for (i, c) in text.char_indices() {
        if c.is_whitespace() {
            if start < i {
                parts.push(&text[start..i]);
            }
            parts.push(&text[i..i + c.len_utf8()]);
            start = i + c.len_utf8();
        }
    }
    if start < text.len() {
        parts.push(&text[start..]);
    }
    parts
}

fn looks_secret(token: &str) -> bool {
    let lower = token.to_ascii_lowercase();
    if lower.starts_with("sk-") || lower.contains("api_key=") || lower.contains("apikey=") {
        return true;
    }
    if lower.contains("authorization:") || lower.contains("bearer") {
        return true;
    }
    // A long high-entropy token with no path separators is suspicious.
    if token.len() >= 32
        && token.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_')
    {
        let has_alpha = token.chars().any(|c| c.is_ascii_alphabetic());
        let has_digit = token.chars().any(|c| c.is_ascii_digit());
        if has_alpha && has_digit {
            return true;
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn redacts_keys_and_keeps_plain_text() {
        let msg = "call failed: Authorization: Bearer sk-abcdef1234567890abcdef1234567890 at /tmp/x";
        let red = redact(msg);
        assert!(!red.contains("sk-abcdef1234567890abcdef1234567890"));
        assert!(red.contains("call failed"));
    }

    #[test]
    fn project_engine_dir_is_under_root() {
        let root = PathBuf::from("C:/canonical/engine");
        let dir = project_engine_dir(&root, "prj-abc");
        assert_eq!(dir, PathBuf::from("C:/canonical/engine/prj-abc"));
    }

    #[test]
    fn redact_leaves_ordinary_diagnostics_intact() {
        let msg = "skref 'detect' mistókst: engin gögn";
        assert!(redact(msg).contains("mistókst"));
    }

    #[test]
    fn installed_root_from_local_app_data_is_dedicated() {
        let local = PathBuf::from("C:/Users/x/AppData/Local");
        let root = installed_root_from(Some(local.clone())).unwrap();
        assert_eq!(root, local.join("Teikningayfirferd"));
        // It must never be the Tauri bundle-id directory nor the install dir.
        assert_ne!(root, local.join("is.bimreview.teikningar"));
        assert_ne!(root, local.join("Teikningayfirferð"));
        assert!(installed_root_from(None).is_none());
    }

    #[test]
    fn distribution_is_a_known_variant() {
        assert!(DISTRIBUTION == "portable" || DISTRIBUTION == "installed");
        assert_eq!(is_installed(), DISTRIBUTION == "installed");
    }

    #[test]
    fn foreign_root_is_the_other_distribution_root() {
        // Each distribution treats the other's root as foreign; they never
        // coincide, so in-place cross-registration is always blocked.
        let expected_foreign = if is_installed() {
            portable_root()
        } else {
            installed_root()
        };
        assert_eq!(foreign_root(), expected_foreign);
        if let (Some(foreign), Some(installed), Some(portable)) =
            (foreign_root(), installed_root(), portable_root())
        {
            assert_ne!(installed, portable);
            if is_installed() {
                assert_eq!(foreign, portable);
            } else {
                assert_eq!(foreign, installed);
            }
        }
    }

    #[test]
    fn resolves_within_uses_canonical_containment() {
        let base = std::env::temp_dir().join(format!("bim-paths-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        std::fs::create_dir_all(base.join("inner").join("deeper")).unwrap();
        std::fs::write(base.join("inner").join("f.txt"), b"x").unwrap();

        assert!(resolves_within(&base.join("inner"), &base));
        assert!(resolves_within(&base.join("inner").join("deeper"), &base));
        assert!(resolves_within(&base, &base));
        // A parent is not contained in its child.
        assert!(!resolves_within(&base.join(".."), &base.join("inner")));
        // A non-existent candidate never counts as contained.
        assert!(!resolves_within(&base.join("does-not-exist"), &base));

        // A normal file tree has no reparse points.
        assert!(!tree_has_reparse_point(&base).unwrap());

        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn import_legacy_copies_only_absent_and_never_overwrites() {
        let base = std::env::temp_dir().join(format!("bim-legacy-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        let root = base.join("root");
        let legacy = base.join("legacy");
        std::fs::create_dir_all(&root).unwrap();
        std::fs::create_dir_all(&legacy).unwrap();

        // Legacy has a registry the canonical root lacks, and a settings file the
        // canonical root already has with different content.
        std::fs::write(legacy.join("projects.json"), b"legacy-projects").unwrap();
        std::fs::write(legacy.join("settings.json"), b"legacy-settings").unwrap();
        std::fs::write(root.join("settings.json"), b"local-settings").unwrap();

        import_legacy_if_absent(&root, &legacy);

        // The absent file was copied verbatim; the existing file was preserved.
        assert_eq!(
            std::fs::read(root.join("projects.json")).unwrap(),
            b"legacy-projects"
        );
        assert_eq!(
            std::fs::read(root.join("settings.json")).unwrap(),
            b"local-settings"
        );
        // The legacy files are copied, never moved.
        assert!(legacy.join("projects.json").is_file());
        assert!(legacy.join("settings.json").is_file());

        // Second run is a no-op and must not change anything.
        import_legacy_if_absent(&root, &legacy);
        assert_eq!(
            std::fs::read(root.join("settings.json")).unwrap(),
            b"local-settings"
        );

        let _ = std::fs::remove_dir_all(&base);
    }
}
