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
//!
//! ## Four mutually isolated distributions
//!
//! One binary is built as exactly one *distribution* (embedded at compile time
//! by `build.rs` from the Cargo feature selected by the packaging configuration;
//! it cannot be spoofed by a runtime environment variable):
//!
//! * `portable` — the development checkout / portable ZIP. Mutable state lives
//!   under `%USERPROFILE%\.teikningayfirferd`.
//! * `installed` — the production NSIS-installed application. Mutable state lives
//!   under `%LOCALAPPDATA%\Teikningayfirferd`.
//! * `installed-dev` — the **DEV qualification** side-by-side application, built
//!   only by the qualification packaging channel. Mutable state lives under
//!   `%LOCALAPPDATA%\Teikningayfirferd-DEV`, which is distinct from the release
//!   install directory, the release data root, the portable root and the WebView2
//!   profile of every other distribution.
//! * `installed-pilot` — the **PILOT** side-by-side technical-drafter
//!   application, built only by the pilot packaging channel. Mutable state lives
//!   under `%LOCALAPPDATA%\Teikningayfirferd-PILOT`, with its own install
//!   directory, WebView2 profile, application identifier, executable name and
//!   uninstall registration. It never shares state with the installed release,
//!   the DEV build or the portable root.
//!
//! No distribution ever *registers or mutates* another distribution's data root
//! in place, and an explicit `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` override
//! that resolves into another distribution's root is refused before anything is
//! created (see [`protected_roots`] and [`path_within`]). The one deliberate
//! exception is the user-selected, copies-only cross-distribution migration
//! (`commands::migrate_project`), which reads — and never modifies — the source
//! distribution's directory. The DEV build additionally refuses to start unless
//! its compiled-in distribution matches the application identifier it was
//! actually packaged with ([`check_distribution_matches_identifier`]).

use std::ffi::OsString;
use std::path::{Component, Path, PathBuf};

use crate::error::{AppError, AppResult};

/// Overrides the canonical engine-data root (absolute path).
pub const ENGINE_DATA_ROOT_ENV: &str = "BIM_ENGINE_DATA_ROOT";

/// Overrides the canonical application root (absolute path).
pub const APP_ROOT_ENV: &str = "BIM_APP_ROOT";

/// User-visible folder name under the user profile (portable/development).
const APP_FOLDER_NAME: &str = ".teikningayfirferd";

/// Folder name under `%LOCALAPPDATA%` used by the *installed* release
/// distribution.
///
/// Deliberately distinct from the NSIS install directory
/// (`%LOCALAPPDATA%\Teikningayfirferð`, the product name) and from the Tauri
/// bundle-id directory (`%LOCALAPPDATA%\is.bimreview.teikningar`, the WebView
/// profile). The stock Tauri uninstaller only ever removes the bundle-id
/// directory when the user explicitly ticks "delete app data", so a project
/// database placed here is never touched by an ordinary uninstall.
const INSTALLED_FOLDER_NAME: &str = "Teikningayfirferd";

/// Folder name under `%LOCALAPPDATA%` used by the **DEV qualification** build.
///
/// Stable between qualification builds (the build id identifies the artifact,
/// not a new application family) and distinct from every other distribution's
/// root, so a DEV install can never collide with, downgrade or read the release
/// install's projects, settings or credentials. ASCII on purpose (mirroring the
/// release data root), and deliberately different from the DEV NSIS install
/// directory (`%LOCALAPPDATA%\Teikningayfirferð DEV`).
const INSTALLED_DEV_FOLDER_NAME: &str = "Teikningayfirferd-DEV";

/// Folder name under `%LOCALAPPDATA%` used by the **PILOT** technical-drafter
/// build. Distinct from the release root (`Teikningayfirferd`), the DEV root
/// (`Teikningayfirferd-DEV`), the pilot NSIS install directory
/// (`%LOCALAPPDATA%\Teikningayfirferð PILOT`) and the pilot WebView2 profile
/// (`%LOCALAPPDATA%\is.bimreview.teikningar.pilot`).
const INSTALLED_PILOT_FOLDER_NAME: &str = "Teikningayfirferd-PILOT";

/// The Tauri application identifier of the release/portable identity.
pub const RELEASE_IDENTIFIER: &str = "is.bimreview.teikningar";

/// The Tauri application identifier of the DEV qualification identity. It must
/// be a distinct reverse-DNS identifier so the WebView2 profile
/// (`%LOCALAPPDATA%\<identifier>`) and the Tauri app-data directory are separate
/// from the release application's.
pub const DEV_QUALIFICATION_IDENTIFIER: &str = "is.bimreview.teikningar.dev";

/// The Tauri application identifier of the PILOT technical-drafter identity.
/// Distinct from both the release and DEV identifiers so the WebView2 profile,
/// Tauri app-data directory, uninstall registration and installer identity are
/// independently scoped.
pub const PILOT_IDENTIFIER: &str = "is.bimreview.teikningar.pilot";

/// Distribution variant embedded at build time by `build.rs`.
///
/// `"portable"` (default) is the development checkout / portable ZIP;
/// `"installed"` is the NSIS-installed release application; `"installed-dev"` is
/// the isolated DEV qualification application; `"installed-pilot"` is the
/// isolated technical-drafter PILOT application.
pub const DISTRIBUTION: &str = env!("BIM_DISTRIBUTION");

/// The distribution this binary was built as.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Distribution {
    Portable,
    Installed,
    InstalledDev,
    InstalledPilot,
}

impl Distribution {
    /// Parse a distribution token. An unknown token is treated as `Portable`
    /// (the least-privileged root: the user profile, never a shared
    /// `%LOCALAPPDATA%` application root), so a mistyped build-time override can
    /// never select a production data root.
    pub fn parse(value: &str) -> Self {
        match value {
            "installed" => Distribution::Installed,
            "installed-dev" => Distribution::InstalledDev,
            "installed-pilot" => Distribution::InstalledPilot,
            _ => Distribution::Portable,
        }
    }

    pub fn as_str(self) -> &'static str {
        match self {
            Distribution::Portable => "portable",
            Distribution::Installed => "installed",
            Distribution::InstalledDev => "installed-dev",
            Distribution::InstalledPilot => "installed-pilot",
        }
    }
}

/// The distribution this build was compiled as.
pub fn current_distribution() -> Distribution {
    Distribution::parse(DISTRIBUTION)
}

/// True when this build is the release installed desktop application.
pub fn is_installed() -> bool {
    current_distribution() == Distribution::Installed
}

/// True when this build is the isolated DEV qualification application.
pub fn is_installed_dev() -> bool {
    current_distribution() == Distribution::InstalledDev
}

/// True when this build is the isolated technical-drafter PILOT application.
pub fn is_installed_pilot() -> bool {
    current_distribution() == Distribution::InstalledPilot
}

/// Fail closed unless the compiled-in distribution matches the application
/// identifier the binary was actually packaged with.
///
/// This is the runtime half of the packaging isolation: a mis-packaged build
/// (for example a qualification build that accidentally kept the release
/// identifier, or a release build carrying the DEV identifier) must not start
/// and risk writing to, or sharing a WebView2 profile with, the wrong
/// distribution. The portable/development build is unconstrained because it uses
/// neither a fixed install identity nor a `%LOCALAPPDATA%` data root.
pub fn check_distribution_matches_identifier(identifier: &str) -> AppResult<()> {
    check_identifier_for(current_distribution(), identifier)
}

/// [`check_distribution_matches_identifier`] with the distribution supplied
/// explicitly, so every variant can be unit-tested regardless of which one the
/// test binary was compiled as.
pub fn check_identifier_for(dist: Distribution, identifier: &str) -> AppResult<()> {
    let identifier = identifier.trim();
    let ok = match dist {
        Distribution::Portable => true,
        Distribution::Installed => identifier == RELEASE_IDENTIFIER,
        Distribution::InstalledDev => identifier == DEV_QUALIFICATION_IDENTIFIER,
        Distribution::InstalledPilot => identifier == PILOT_IDENTIFIER,
    };
    if ok {
        Ok(())
    } else {
        Err(AppError::InvalidPath(format!(
            "Röng bygging: afbrigðið '{}' passar ekki við auðkenni forritsins \
             '{identifier}'. Forritinu er lokað áður en nokkur gögn eru opnuð, \
             svo gögn annarrar útgáfu verði ekki fyrir skaða.",
            dist.as_str()
        )))
    }
}

/// The base directories that decide every per-user path.
///
/// Captured once from the process environment for production, but injectable so
/// the security-critical root selection is fully unit-testable and hermetic
/// (tests never touch the real `%LOCALAPPDATA%` / `%USERPROFILE%`).
#[derive(Debug, Clone, Default)]
pub(crate) struct PathEnv {
    pub local_app_data: Option<PathBuf>,
    pub user_profile: Option<PathBuf>,
}

impl PathEnv {
    pub fn from_process() -> Self {
        Self {
            local_app_data: local_app_data_dir(),
            user_profile: user_profile_dir(),
        }
    }

    /// `%LOCALAPPDATA%\Teikningayfirferd` (release data root).
    pub fn installed_root(&self) -> Option<PathBuf> {
        self.local_app_data
            .as_ref()
            .map(|dir| dir.join(INSTALLED_FOLDER_NAME))
    }

    /// `%LOCALAPPDATA%\Teikningayfirferd-DEV` (DEV qualification data root).
    pub fn installed_dev_root(&self) -> Option<PathBuf> {
        self.local_app_data
            .as_ref()
            .map(|dir| dir.join(INSTALLED_DEV_FOLDER_NAME))
    }

    /// `%LOCALAPPDATA%\Teikningayfirferd-PILOT` (PILOT data root).
    pub fn installed_pilot_root(&self) -> Option<PathBuf> {
        self.local_app_data
            .as_ref()
            .map(|dir| dir.join(INSTALLED_PILOT_FOLDER_NAME))
    }

    /// `%USERPROFILE%\.teikningayfirferd` (portable/development root).
    pub fn portable_root(&self) -> Option<PathBuf> {
        self.user_profile
            .as_ref()
            .map(|profile| profile.join(APP_FOLDER_NAME))
    }

    /// The application-data root owned by `dist`.
    pub fn root_for(&self, dist: Distribution) -> Option<PathBuf> {
        match dist {
            Distribution::Installed => self.installed_root(),
            Distribution::InstalledDev => self.installed_dev_root(),
            Distribution::InstalledPilot => self.installed_pilot_root(),
            Distribution::Portable => self.portable_root(),
        }
    }

    /// The application-data roots of every *other* distribution: `dist` must
    /// never register, import or mutate a database inside one of these. Never
    /// includes `dist`'s own root.
    pub fn protected_roots(&self, dist: Distribution) -> Vec<PathBuf> {
        let own = self.root_for(dist);
        let mut roots: Vec<PathBuf> = [
            self.installed_root(),
            self.installed_dev_root(),
            self.installed_pilot_root(),
            self.portable_root(),
        ]
        .into_iter()
        .flatten()
        .filter(|r| own.as_ref() != Some(r))
        .collect();
        roots.dedup();
        roots
    }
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

/// The application-data roots of every *other* distribution for `dist`.
pub fn protected_roots_for(dist: Distribution) -> Vec<PathBuf> {
    PathEnv::from_process().protected_roots(dist)
}

/// [`protected_roots_for`] for this build.
pub fn protected_roots() -> Vec<PathBuf> {
    protected_roots_for(current_distribution())
}

/// The application-data roots of every *other* distribution, which this build
/// must never register or mutate in place.
pub fn foreign_roots() -> Vec<PathBuf> {
    protected_roots()
}

/// The roots a live V2 real-project trial may never bind: the installed release
/// (`%LOCALAPPDATA%\Teikningayfirferd`) and portable/development
/// (`%USERPROFILE%\.teikningayfirferd`) data roots. The DEV qualification root is
/// deliberately excluded — it is the one root a trial may use — mirroring the
/// engine's `v2_dev_runtime._protected_production_roots`, so the shell refuses
/// exactly what the engine refuses for every distribution.
pub fn trial_protected_roots() -> Vec<PathBuf> {
    let env = PathEnv::from_process();
    if is_installed_pilot() {
        // The pilot is an offline technical-drafter build: a live V2 trial may
        // never bind the release, DEV or portable roots (and the pilot's own
        // root stays the only permitted one).
        [
            env.installed_root(),
            env.installed_dev_root(),
            env.portable_root(),
        ]
        .into_iter()
        .flatten()
        .collect()
    } else {
        [env.installed_root(), env.portable_root()]
            .into_iter()
            .flatten()
            .collect()
    }
}

/// The canonical data root the V2 engineering runtime may operate in for this
/// build: the release root for the installed release, the DEV root for the
/// qualification/portable development build.
pub fn v2_allowed_root() -> Option<PathBuf> {
    let env = PathEnv::from_process();
    if is_installed() {
        env.installed_root()
    } else if is_installed_pilot() {
        env.installed_pilot_root()
    } else {
        env.installed_dev_root()
    }
}

/// Data roots the V2 runtime must never touch for this build (the other
/// distributions, plus the portable root).
pub fn v2_protected_roots() -> Vec<PathBuf> {
    let env = PathEnv::from_process();
    let own = v2_allowed_root();
    [
        env.installed_root(),
        env.installed_dev_root(),
        env.installed_pilot_root(),
        env.portable_root(),
    ]
    .into_iter()
    .flatten()
    .filter(|root| own.as_ref() != Some(root))
    .collect()
}

/// `%LOCALAPPDATA%\Teikningayfirferd-PILOT` (the PILOT application data root),
/// if `LOCALAPPDATA` is available.
pub fn installed_pilot_root() -> Option<PathBuf> {
    PathEnv::from_process().installed_pilot_root()
}

/// `%LOCALAPPDATA%\Teikningayfirferd-DEV` (the DEV qualification application data
/// root), if `LOCALAPPDATA` is available. This is the only non-synthetic root a
/// development live V2 analysis may operate in.
pub fn installed_dev_root() -> Option<PathBuf> {
    PathEnv::from_process().installed_dev_root()
}

/// `%LOCALAPPDATA%\Teikningayfirferd` (the installed release data root), if
/// `LOCALAPPDATA` is available.
pub fn installed_root() -> Option<PathBuf> {
    PathEnv::from_process().installed_root()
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

/// Make `path` absolute against the current directory.
fn absolutize(path: &Path) -> Option<PathBuf> {
    if path.is_absolute() {
        Some(path.to_path_buf())
    } else {
        std::env::current_dir().ok().map(|dir| dir.join(path))
    }
}

/// Resolve `.` and `..` lexically (Win32 directory-creation semantics), so a
/// not-yet-created path with a `..` component is compared against the directory
/// it would actually address rather than being treated as unresolvable.
fn lexical_normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for component in path.components() {
        match component {
            Component::Prefix(prefix) => out.push(prefix.as_os_str()),
            Component::RootDir => out.push(Component::RootDir.as_os_str()),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(name) => out.push(name),
        }
    }
    out
}

/// Resolve `path` to its real, on-disk location even when it does not exist yet.
///
/// Windows reaches one directory by many spellings (8.3 short names, junctions,
/// symlinks, `subst` drives). `std::fs::canonicalize` resolves all of them, but
/// only for a path that exists. This helper additionally handles a
/// not-yet-created candidate by resolving the deepest existing ancestor
/// (resolving any reparse point on the way) and appending the remaining
/// components, so a planned directory that would live inside a protected tree is
/// detected *before* it is created. `.`/`..` are resolved lexically first.
/// Returns `None` when no ancestor can be resolved, so containment is never
/// decided against an unresolved path.
pub fn resolve_real(path: &Path) -> Option<PathBuf> {
    let absolute = absolutize(path)?;
    let normalized = lexical_normalize(&absolute);
    if let Ok(real) = std::fs::canonicalize(&normalized) {
        return Some(real);
    }
    let mut tail: Vec<OsString> = Vec::new();
    let mut current = normalized.as_path();
    loop {
        let parent = current.parent()?;
        let name = current.file_name()?;
        tail.push(name.to_os_string());
        if let Ok(real_parent) = std::fs::canonicalize(parent) {
            let mut out = real_parent;
            for segment in tail.iter().rev() {
                out.push(segment);
            }
            return Some(out);
        }
        current = parent;
    }
}

/// A comparison key for containment: the resolved path with trailing dots and
/// spaces removed from each component (Win32 strips them) and lowercased (NTFS
/// is case-insensitive). `None` when the path cannot be resolved.
fn containment_key(path: &Path) -> Option<String> {
    let real = resolve_real(path)?;
    Some(fold_key(&real))
}

fn fold_key(path: &Path) -> String {
    let raw = path.to_string_lossy().replace('/', "\\");
    let parts: Vec<String> = raw
        .split('\\')
        .map(|seg| seg.trim_end_matches(['.', ' ']).to_lowercase())
        .collect();
    let mut folded = parts.join("\\");
    if folded.is_empty() {
        folded.push('\\');
    }
    folded
}

/// True when `candidate` resolves (through any reparse point, path alias, case
/// difference or trailing dot/space) inside or equal to `root`, even when
/// `candidate` does not exist yet. Compared component-wise so a shared prefix
/// such as `Teikningayfirferd` vs `Teikningayfirferd-DEV` is not mistaken for
/// containment. False when either path cannot be resolved.
pub fn path_within(candidate: &Path, root: &Path) -> bool {
    let (Some(c), Some(r)) = (containment_key(candidate), containment_key(root)) else {
        return false;
    };
    if c == r {
        return true;
    }
    if !c.starts_with(&r) {
        return false;
    }
    // Require a component boundary: either the character after the prefix is a
    // separator, or the root itself already ends with a separator (drive root).
    let boundary = c.as_bytes().get(r.len()) == Some(&b'\\') || r.ends_with('\\');
    boundary
}

/// The first of `dist`'s protected roots that contains `candidate`, if any.
fn protected_root_containing(
    env: &PathEnv,
    candidate: &Path,
    dist: Distribution,
) -> Option<PathBuf> {
    env.protected_roots(dist)
        .into_iter()
        .find(|root| path_within(candidate, root))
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
/// data root) for this build's distribution.
pub fn app_root(legacy_app_data_dir: &Path) -> AppResult<PathBuf> {
    app_root_for_with(
        &PathEnv::from_process(),
        current_distribution(),
        std::env::var_os(APP_ROOT_ENV),
        legacy_app_data_dir,
    )
}

/// [`app_root`] with the base directories, distribution and override supplied
/// explicitly.
///
/// The installed distribution uses a dedicated per-user Windows application-data
/// directory (`%LOCALAPPDATA%\Teikningayfirferd`) and never imports the portable
/// root, so the two distributions are completely isolated. The DEV qualification
/// distribution uses `%LOCALAPPDATA%\Teikningayfirferd-DEV`. The portable /
/// development distribution keeps the historical
/// `%USERPROFILE%\.teikningayfirferd` root. A distribution copies (never moves)
/// legacy Tauri app-data files into its own root only when they are absent *and*
/// the legacy directory does not resolve into another distribution's root.
pub(crate) fn app_root_for_with(
    env: &PathEnv,
    dist: Distribution,
    override_env: Option<OsString>,
    legacy_app_data_dir: &Path,
) -> AppResult<PathBuf> {
    if let Some(explicit) = override_env {
        let candidate = PathBuf::from(explicit);
        if !candidate.as_os_str().is_empty() {
            if !candidate.is_absolute() {
                return Err(AppError::InvalidPath(format!(
                    "{APP_ROOT_ENV} verður að vera algjör slóð"
                )));
            }
            let protected = env.protected_roots(dist);
            // Fail closed: an override must never resolve into another
            // distribution's data root, not even through a junction/symlink
            // alias, a case difference or a trailing-dot spelling.
            if let Some(root) = protected_root_containing(env, &candidate, dist) {
                return Err(AppError::InvalidPath(format!(
                    "{APP_ROOT_ENV} vísar inn í gagnarót annarrar útgáfu ({}); \
                     hafnað til að vernda gögn.",
                    root.display()
                )));
            }
            // If the override cannot be resolved at all, it cannot be proven
            // outside the protected roots: refuse rather than fail open.
            if containment_key(&candidate).is_none() && !protected.is_empty() {
                return Err(AppError::InvalidPath(format!(
                    "{APP_ROOT_ENV} gat ekki verið leyst ({}); hafnað til að vernda gögn.",
                    candidate.display()
                )));
            }
            std::fs::create_dir_all(&candidate)?;
            return Ok(candidate);
        }
    }
    let protected = env.protected_roots(dist);
    match dist {
        Distribution::Installed => {
            let root = env.installed_root().ok_or_else(|| {
                AppError::InvalidPath(
                    "LOCALAPPDATA fannst ekki; get ekki ákvarðað gagnamöppu forritsins".into(),
                )
            })?;
            std::fs::create_dir_all(&root)?;
            import_legacy_if_absent(&root, legacy_app_data_dir, &protected);
            Ok(root)
        }
        Distribution::InstalledDev => {
            let root = env.installed_dev_root().ok_or_else(|| {
                AppError::InvalidPath(
                    "LOCALAPPDATA fannst ekki; get ekki ákvarðað gagnamöppu DEV-forritsins".into(),
                )
            })?;
            std::fs::create_dir_all(&root)?;
            // Non-destructive and namespace-scoped: only the DEV distribution's
            // own legacy Tauri app-data directory (a distinct identifier) is
            // considered, and never one that resolves into a protected
            // (production/release) root.
            import_legacy_if_absent(&root, legacy_app_data_dir, &protected);
            Ok(root)
        }
        Distribution::InstalledPilot => {
            let root = env.installed_pilot_root().ok_or_else(|| {
                AppError::InvalidPath(
                    "LOCALAPPDATA fannst ekki; get ekki ákvarðað gagnamöppu PILOT-forritsins"
                        .into(),
                )
            })?;
            std::fs::create_dir_all(&root)?;
            // The pilot imports only its own namespace; it never reads the
            // release or DEV roots (all of which are protected for this build).
            import_legacy_if_absent(&root, legacy_app_data_dir, &protected);
            Ok(root)
        }
        Distribution::Portable => {
            if let Some(profile) = &env.user_profile {
                let root = profile.join(APP_FOLDER_NAME);
                std::fs::create_dir_all(&root)?;
                import_legacy_if_absent(&root, legacy_app_data_dir, &protected);
                Ok(root)
            } else {
                std::fs::create_dir_all(legacy_app_data_dir)?;
                Ok(legacy_app_data_dir.to_path_buf())
            }
        }
    }
}

/// Copy legacy registry/settings into the canonical root when the canonical
/// copy is absent. Never removes or overwrites anything.
///
/// A legacy directory that resolves into one of `protected` (another
/// distribution's root) is never read: a junction/symlink alias of the legacy
/// directory onto production data must not leak that data into this
/// distribution.
fn import_legacy_if_absent(root: &Path, legacy: &Path, protected: &[PathBuf]) {
    if root == legacy {
        return;
    }
    if protected.iter().any(|r| path_within(legacy, r)) {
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
/// 1. `BIM_ENGINE_DATA_ROOT` (explicit, must be absolute and must not resolve
///    into another distribution's data root),
/// 2. installed / DEV qualification distribution: `fallback` (which is
///    `<app_root>\engine`),
/// 3. `%USERPROFILE%\.teikningayfirferd\engine` (portable),
/// 4. `fallback` only if the user profile is unknown.
///
/// The returned directory is created if necessary. It never resides under the
/// Store-Python virtualized `%APPDATA%`/`%LOCALAPPDATA%` trees, and no two
/// distributions ever share an engine data root.
pub fn engine_data_root(fallback: &Path) -> AppResult<PathBuf> {
    engine_data_root_for_with(
        &PathEnv::from_process(),
        current_distribution(),
        std::env::var_os(ENGINE_DATA_ROOT_ENV),
        fallback,
    )
}

/// [`engine_data_root`] with the base directories, distribution and override
/// supplied explicitly (see [`app_root_for_with`]).
pub(crate) fn engine_data_root_for_with(
    env: &PathEnv,
    dist: Distribution,
    override_env: Option<OsString>,
    fallback: &Path,
) -> AppResult<PathBuf> {
    if let Some(explicit) = override_env {
        let candidate = PathBuf::from(explicit);
        if candidate.as_os_str().is_empty() {
            // ignore an empty override
        } else if !candidate.is_absolute() {
            return Err(AppError::InvalidPath(format!(
                "{ENGINE_DATA_ROOT_ENV} verður að vera algjör slóð"
            )));
        } else {
            let protected = env.protected_roots(dist);
            if let Some(root) = protected_root_containing(env, &candidate, dist) {
                return Err(AppError::InvalidPath(format!(
                    "{ENGINE_DATA_ROOT_ENV} vísar inn í gagnarót annarrar útgáfu ({}); \
                     hafnað til að vernda gögn.",
                    root.display()
                )));
            }
            if containment_key(&candidate).is_none() && !protected.is_empty() {
                return Err(AppError::InvalidPath(format!(
                    "{ENGINE_DATA_ROOT_ENV} gat ekki verið leyst ({}); hafnað til að vernda gögn.",
                    candidate.display()
                )));
            }
            std::fs::create_dir_all(&candidate)?;
            return Ok(candidate);
        }
    }
    match dist {
        Distribution::Installed | Distribution::InstalledDev | Distribution::InstalledPilot => {
            // Defense in depth: even though `fallback` is normally
            // `<validated app_root>\engine`, never create an engine root inside
            // another distribution's data root.
            if let Some(root) = protected_root_containing(env, fallback, dist) {
                return Err(AppError::InvalidPath(format!(
                    "Gagnarót greiningar er inni í gagnarót annarrar útgáfu ({}); hafnað.",
                    root.display()
                )));
            }
            std::fs::create_dir_all(fallback)?;
            Ok(fallback.to_path_buf())
        }
        Distribution::Portable => {
            if let Some(profile) = &env.user_profile {
                let root = profile.join(APP_FOLDER_NAME).join("engine");
                std::fs::create_dir_all(&root)?;
                Ok(root)
            } else {
                // Last resort: keep the historic behaviour rather than failing to
                // start, but still refuse a fallback inside another
                // distribution's root.
                if let Some(root) = protected_root_containing(env, fallback, dist) {
                    return Err(AppError::InvalidPath(format!(
                        "Gagnarót greiningar er inni í gagnarót annarrar útgáfu ({}); hafnað.",
                        root.display()
                    )));
                }
                std::fs::create_dir_all(fallback)?;
                Ok(fallback.to_path_buf())
            }
        }
    }
}

/// The canonical root holding every project's engine data directory.
pub fn project_engine_dir(root: &Path, project_id: &str) -> PathBuf {
    root.join(project_id)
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
            out.push_str(&redact_inline_api_keys(&token));
        }
    }
    out
}

/// Redact `sk-…` credentials embedded inside a token with no whitespace.
///
/// The token boundary is not enough for compact JSON such as
/// `{"api_key":"sk-abc…"}`: it neither starts with `sk-` nor contains
/// `api_key=`. This scans each token for an `sk-` marker at a word boundary and
/// replaces the following credential-shaped run. It is deliberately
/// conservative in the output (over-redaction is harmless in diagnostics).
fn redact_inline_api_keys(token: &str) -> String {
    let bytes = token.as_bytes();
    let mut out = String::with_capacity(token.len());
    let mut i = 0usize;
    while i < token.len() {
        let boundary = i == 0
            || !bytes
                .get(i.wrapping_sub(1))
                .map(|b| b.is_ascii_alphanumeric() || *b == b'_' || *b == b'-')
                .unwrap_or(false);
        if boundary
            && token.len().saturating_sub(i) >= 11
            && bytes[i].eq_ignore_ascii_case(&b's')
            && bytes[i + 1].eq_ignore_ascii_case(&b'k')
            && bytes[i + 2] == b'-'
        {
            let mut end = i + 3;
            while end < token.len() {
                let b = bytes[end];
                if b.is_ascii_alphanumeric() || b == b'-' || b == b'_' {
                    end += 1;
                } else {
                    break;
                }
            }
            // Require a credential-shaped run after the marker. A bare "sk-"
            // in ordinary prose is left alone.
            if end - (i + 3) >= 8 {
                out.push_str("[redacted]");
                i = end;
                continue;
            }
        }
        let ch = token[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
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
    // `sk-` alone is prose, not a credential: require a credential-shaped run
    // after the marker (the same minimum the inline scanner uses).
    if lower.starts_with("sk-") && lower.len() >= 11 {
        return true;
    }
    if lower.contains("api_key=") || lower.contains("apikey=") {
        return true;
    }
    // Compact JSON / query shapes such as `{"api_key":"…"}`, `api-key=…` and
    // `apikey%3D…` carry no space for the token test above to see.
    if lower.contains("api_key")
        || lower.contains("apikey")
        || lower.contains("api-key")
        || lower.contains("api%5fkey")
    {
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

    fn temp_dir(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("bim-paths-{}-{}", tag, std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    /// A synthetic base-directory environment: no test ever touches the real
    /// `%LOCALAPPDATA%` / `%USERPROFILE%`.
    fn synthetic_env(base: &Path) -> PathEnv {
        let local = base.join("LocalAppData");
        let profile = base.join("Profile");
        std::fs::create_dir_all(&local).unwrap();
        std::fs::create_dir_all(&profile).unwrap();
        PathEnv {
            local_app_data: Some(local),
            user_profile: Some(profile),
        }
    }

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
        assert!(!redact(msg).contains("redacted"));
    }

    #[test]
    fn redacts_secrets_embedded_in_punctuation_dense_text() {
        // Compact JSON with no whitespace: the token neither starts with `sk-`
        // nor contains `api_key=`, so token-level matching alone missed it.
        let key = "sk-abcdef1234567890abcdef1234567890";
        let json = format!("failed: {{\"api_key\":\"{key}\"}}");
        let red = redact(&json);
        assert!(!red.contains(key), "JSON-packed key leaked: {red}");
        assert!(red.contains("[redacted]"));

        // URL query parameter.
        let url = format!("GET https://example.invalid/v1?api_key={key}&x=1");
        let red = redact(&url);
        assert!(!red.contains(key), "URL query key leaked: {red}");

        // A bare sk- marker inside a longer token.
        let embedded = format!("payload={key};done");
        let red = redact(&embedded);
        assert!(!red.contains(key), "embedded key leaked: {red}");

        // Ordinary prose that merely mentions the marker is not mangled.
        let prose = "the sk- prefix is not a credential";
        assert_eq!(redact(prose), prose);
    }

    #[test]
    fn installed_root_is_dedicated_and_dev_root_is_distinct() {
        let base = temp_dir("roots");
        let env = synthetic_env(&base);
        let installed = env.installed_root().unwrap();
        let dev = env.installed_dev_root().unwrap();
        let pilot = env.installed_pilot_root().unwrap();
        assert_eq!(installed, base.join("LocalAppData").join("Teikningayfirferd"));
        assert_eq!(dev, base.join("LocalAppData").join("Teikningayfirferd-DEV"));
        assert_eq!(pilot, base.join("LocalAppData").join("Teikningayfirferd-PILOT"));
        // Distinct from the release data root, the NSIS install directories
        // (product name) and the WebView2 profiles (identifier).
        assert_ne!(dev, installed);
        assert_ne!(pilot, installed);
        assert_ne!(pilot, dev);
        assert_ne!(dev, base.join("LocalAppData").join("Teikningayfirferd"));
        assert_ne!(dev, base.join("LocalAppData").join("Teikningayfirferð DEV"));
        assert_ne!(pilot, base.join("LocalAppData").join("Teikningayfirferð PILOT"));
        assert_ne!(pilot, base.join("LocalAppData").join(RELEASE_IDENTIFIER));
        assert_ne!(pilot, base.join("LocalAppData").join(DEV_QUALIFICATION_IDENTIFIER));
        assert_ne!(pilot, base.join("LocalAppData").join(PILOT_IDENTIFIER));
        assert!(PathEnv::default().installed_dev_root().is_none());
        assert!(PathEnv::default().installed_pilot_root().is_none());
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn distribution_variants_are_known_and_parse_strictly() {
        assert!(matches!(
            current_distribution(),
            Distribution::Portable
                | Distribution::Installed
                | Distribution::InstalledDev
                | Distribution::InstalledPilot
        ));
        assert_eq!(is_installed(), DISTRIBUTION == "installed");
        assert_eq!(is_installed_dev(), DISTRIBUTION == "installed-dev");
        assert_eq!(is_installed_pilot(), DISTRIBUTION == "installed-pilot");
        assert_eq!(Distribution::parse("installed-dev"), Distribution::InstalledDev);
        assert_eq!(Distribution::parse("installed-pilot"), Distribution::InstalledPilot);
        assert_eq!(Distribution::parse("installed"), Distribution::Installed);
        assert_eq!(Distribution::parse("portable"), Distribution::Portable);
        // An unknown token falls back to the least-privileged root.
        assert_eq!(Distribution::parse("bogus"), Distribution::Portable);
        assert_eq!(Distribution::parse(""), Distribution::Portable);
    }

    #[test]
    fn protected_roots_exclude_own_root_and_include_the_others() {
        let base = temp_dir("protected");
        let env = synthetic_env(&base);
        let installed = env.installed_root().unwrap();
        let dev = env.installed_dev_root().unwrap();
        let pilot = env.installed_pilot_root().unwrap();
        let portable = env.portable_root().unwrap();

        let for_dev = env.protected_roots(Distribution::InstalledDev);
        assert!(for_dev.contains(&installed));
        assert!(for_dev.contains(&pilot));
        assert!(for_dev.contains(&portable));
        assert!(!for_dev.contains(&dev));

        let for_release = env.protected_roots(Distribution::Installed);
        assert!(for_release.contains(&dev));
        assert!(for_release.contains(&pilot));
        assert!(for_release.contains(&portable));
        assert!(!for_release.contains(&installed));

        let for_pilot = env.protected_roots(Distribution::InstalledPilot);
        assert!(for_pilot.contains(&installed));
        assert!(for_pilot.contains(&dev));
        assert!(for_pilot.contains(&portable));
        assert!(!for_pilot.contains(&pilot));

        let for_portable = env.protected_roots(Distribution::Portable);
        assert!(for_portable.contains(&installed));
        assert!(for_portable.contains(&dev));
        assert!(for_portable.contains(&pilot));
        assert!(!for_portable.contains(&portable));
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn release_and_dev_and_pilot_identifiers_are_distinct() {
        assert_ne!(RELEASE_IDENTIFIER, DEV_QUALIFICATION_IDENTIFIER);
        assert_ne!(RELEASE_IDENTIFIER, PILOT_IDENTIFIER);
        assert_ne!(DEV_QUALIFICATION_IDENTIFIER, PILOT_IDENTIFIER);
        assert!(DEV_QUALIFICATION_IDENTIFIER.starts_with(RELEASE_IDENTIFIER));
        assert!(PILOT_IDENTIFIER.starts_with(RELEASE_IDENTIFIER));
    }

    #[test]
    fn identifier_match_is_enforced_for_every_variant() {
        // Explicit per-variant assertions run regardless of which distribution
        // this test binary was compiled as.
        assert!(check_identifier_for(Distribution::Portable, "anything").is_ok());
        assert!(check_identifier_for(Distribution::Installed, RELEASE_IDENTIFIER).is_ok());
        assert!(check_identifier_for(Distribution::Installed, DEV_QUALIFICATION_IDENTIFIER).is_err());
        assert!(check_identifier_for(Distribution::InstalledDev, DEV_QUALIFICATION_IDENTIFIER).is_ok());
        assert!(check_identifier_for(Distribution::InstalledDev, RELEASE_IDENTIFIER).is_err());
        assert!(check_identifier_for(Distribution::InstalledDev, "is.bimreview.teikningar.dev ").is_ok());
        assert!(check_identifier_for(Distribution::InstalledPilot, PILOT_IDENTIFIER).is_ok());
        assert!(check_identifier_for(Distribution::InstalledPilot, RELEASE_IDENTIFIER).is_err());
        assert!(check_identifier_for(Distribution::InstalledPilot, DEV_QUALIFICATION_IDENTIFIER).is_err());
        assert!(check_identifier_for(Distribution::InstalledPilot, "is.bimreview.teikningar.pilot ").is_ok());
        // The current-distribution wrapper agrees with the explicit variant.
        match current_distribution() {
            Distribution::Portable => assert!(check_distribution_matches_identifier("anything").is_ok()),
            Distribution::Installed => {
                assert!(check_distribution_matches_identifier(RELEASE_IDENTIFIER).is_ok());
                assert!(check_distribution_matches_identifier(DEV_QUALIFICATION_IDENTIFIER).is_err());
                assert!(check_distribution_matches_identifier(PILOT_IDENTIFIER).is_err());
            }
            Distribution::InstalledDev => {
                assert!(check_distribution_matches_identifier(DEV_QUALIFICATION_IDENTIFIER).is_ok());
                assert!(check_distribution_matches_identifier(RELEASE_IDENTIFIER).is_err());
                assert!(check_distribution_matches_identifier(PILOT_IDENTIFIER).is_err());
            }
            Distribution::InstalledPilot => {
                assert!(check_distribution_matches_identifier(PILOT_IDENTIFIER).is_ok());
                assert!(check_distribution_matches_identifier(RELEASE_IDENTIFIER).is_err());
                assert!(check_distribution_matches_identifier(DEV_QUALIFICATION_IDENTIFIER).is_err());
            }
        }
    }

    #[test]
    fn resolves_within_uses_canonical_containment() {
        let base = temp_dir("within");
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
    fn path_within_resolves_nonexistent_tails_and_aliases() {
        let base = temp_dir("key");
        let root = base.join("Teikningayfirferd");
        // Not yet created.
        assert!(path_within(&root.join("engine").join("prj-a"), &root));
        assert!(!path_within(&root.join("..").join("other"), &root));

        // A shared string prefix is NOT containment (component boundary).
        assert!(!path_within(&base.join("Teikningayfirferd-DEV"), &root));
        assert!(!path_within(&base.join("Teikningayfirferd2"), &root));
        assert!(path_within(&base.join("Teikningayfirferd-DEV"), &base.join("Teikningayfirferd-DEV")));

        // Case difference, trailing dot and `..` all resolve to the same tree.
        let casey = base.join("TEIKNINGAYFIRFERD");
        let trailing = base.join("Teikningayfirferd.");
        let dotted = base.join("zzz").join("..").join("Teikningayfirferd").join("engine");
        assert!(path_within(&casey.join("engine"), &root), "case-insensitive containment");
        assert!(path_within(&trailing.join("engine"), &root), "trailing-dot containment");
        assert!(path_within(&dotted, &root), "lexical .. containment");

        assert!(!path_within(&base.join("Elsewhere"), &root));
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn resolve_real_resolves_a_nonexistent_descendant_of_a_real_tree() {
        let base = temp_dir("real");
        let future = base.join("not-yet").join("engine");
        let resolved = resolve_real(&future).expect("a descendant of an existing tree resolves");
        assert!(resolved.starts_with(std::fs::canonicalize(&base).unwrap()));
        assert!(resolved.ends_with(Path::new("not-yet").join("engine")));
        assert!(path_within(&future, &base));
        assert!(!path_within(&base, &future));
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn app_root_selects_the_dev_root_and_never_falls_back_to_release() {
        let base = temp_dir("approot");
        let env = synthetic_env(&base);
        let legacy = base.join("legacy-appdata-dev");

        let root = app_root_for_with(&env, Distribution::InstalledDev, None, &legacy)
            .expect("DEV app root");
        assert_eq!(root, env.installed_dev_root().unwrap());
        assert_ne!(root, env.installed_root().unwrap());
        assert!(root.is_dir(), "the DEV root is created");
        // No production file is imported into the DEV root.
        assert!(!root.join("projects.json").exists());

        let release = app_root_for_with(&env, Distribution::Installed, None, &legacy)
            .expect("release app root");
        assert_eq!(release, env.installed_root().unwrap());
        assert_ne!(release, root);

        let pilot = app_root_for_with(&env, Distribution::InstalledPilot, None, &legacy)
            .expect("PILOT app root");
        assert_eq!(pilot, env.installed_pilot_root().unwrap());
        assert_ne!(pilot, release);
        assert_ne!(pilot, root);
        assert!(pilot.is_dir(), "the PILOT root is created");
        assert!(!pilot.join("projects.json").exists());
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn engine_root_selects_the_dev_fallback_and_is_checked() {
        let base = temp_dir("enginearm");
        let env = synthetic_env(&base);
        let dev_app = env.installed_dev_root().unwrap();
        let fallback = dev_app.join("engine");
        let root = engine_data_root_for_with(&env, Distribution::InstalledDev, None, &fallback)
            .expect("DEV engine root");
        assert_eq!(root, fallback);
        assert_ne!(root, env.installed_root().unwrap().join("engine"));
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn overrides_into_a_protected_root_are_refused_and_create_nothing() {
        let base = temp_dir("override");
        let env = synthetic_env(&base);
        let installed = env.installed_root().unwrap();

        // App root override inside the release root (case/trailing-dot variants).
        for candidate in [
            installed.join("would-collide"),
            base.join("LocalAppData").join("TEIKNINGAYFIRFERD").join("would-collide"),
            base.join("LocalAppData").join("Teikningayfirferd.").join("would-collide"),
            base.join("LocalAppData").join("zzz").join("..").join("Teikningayfirferd").join("x"),
        ] {
            let err = app_root_for_with(
                &env,
                Distribution::InstalledDev,
                Some(candidate.clone().into_os_string()),
                // legacy deliberately inside the protected root so no import can
                // happen even if the override were (wrongly) accepted.
                &installed.join("legacy"),
            );
            assert!(err.is_err(), "override {candidate:?} must be refused");
            assert!(!candidate.exists(), "no directory may be created for {candidate:?}");
        }

        // Engine override inside the release root.
        assert!(engine_data_root_for_with(
            &env,
            Distribution::InstalledDev,
            Some(installed.join("engine").into_os_string()),
            &base,
        )
        .is_err());

        // An independent override is accepted and created.
        let independent = base.join("independent").join("engine");
        let ok = engine_data_root_for_with(
            &env,
            Distribution::InstalledDev,
            Some(independent.clone().into_os_string()),
            &base,
        )
        .expect("independent engine root");
        assert_eq!(ok, independent);
        assert!(independent.is_dir());
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn portable_engine_fallback_is_guarded_when_the_profile_is_unknown() {
        let base = temp_dir("portable-engine");
        let env = PathEnv {
            local_app_data: Some(base.join("LocalAppData")),
            user_profile: None,
        };
        let installed = env.installed_root().unwrap();
        // A fallback inside the release root is refused even for the portable
        // distribution's last-resort branch.
        assert!(engine_data_root_for_with(
            &env,
            Distribution::Portable,
            None,
            &installed.join("engine"),
        )
        .is_err());
        let independent = base.join("independent");
        let ok = engine_data_root_for_with(&env, Distribution::Portable, None, &independent)
            .expect("independent fallback");
        assert_eq!(ok, independent);
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn import_legacy_copies_only_absent_and_never_overwrites() {
        let base = temp_dir("legacy");
        let root = base.join("root");
        let legacy = base.join("legacy");
        std::fs::create_dir_all(&root).unwrap();
        std::fs::create_dir_all(&legacy).unwrap();

        std::fs::write(legacy.join("projects.json"), b"legacy-projects").unwrap();
        std::fs::write(legacy.join("settings.json"), b"legacy-settings").unwrap();
        std::fs::write(root.join("settings.json"), b"local-settings").unwrap();

        import_legacy_if_absent(&root, &legacy, &[]);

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
        import_legacy_if_absent(&root, &legacy, &[]);
        assert_eq!(
            std::fs::read(root.join("settings.json")).unwrap(),
            b"local-settings"
        );
        let _ = std::fs::remove_dir_all(&base);
    }

    #[test]
    fn import_legacy_refuses_a_legacy_dir_inside_a_protected_root() {
        // A legacy directory that resolves into a protected (other-distribution)
        // root must never be read, so a junction/symlink alias of the legacy
        // directory onto production data cannot leak it.
        let base = temp_dir("legacy-prot");
        let protected = base.join("production-root");
        let legacy = protected.join("legacy-alias");
        let root = base.join("dev-root");
        std::fs::create_dir_all(&legacy).unwrap();
        std::fs::create_dir_all(&root).unwrap();
        std::fs::write(legacy.join("projects.json"), b"production-projects").unwrap();

        import_legacy_if_absent(&root, &legacy, std::slice::from_ref(&protected));
        assert!(
            !root.join("projects.json").exists(),
            "a legacy dir inside a protected root must never be imported"
        );
        assert!(legacy.join("projects.json").is_file());

        // With no protected roots the same source is copied (proves the guard,
        // not a spelling accident).
        import_legacy_if_absent(&root, &legacy, &[]);
        assert_eq!(
            std::fs::read(root.join("projects.json")).unwrap(),
            b"production-projects"
        );
        let _ = std::fs::remove_dir_all(&base);
    }
}
