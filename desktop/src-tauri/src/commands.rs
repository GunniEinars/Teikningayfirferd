//! Tauri command surface.
//!
//! These commands are the *only* way the frontend reaches the filesystem or the
//! Python engine. Every input is validated here; the frontend cannot name an
//! arbitrary path for reading, and every PDF read goes through the engine's
//! identity-verifying resolver.

use std::collections::HashSet;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use tauri::State;

use crate::bridge::Bridge;
use crate::authorization::{self, SCOPE_PROJECT_METADATA};
use crate::credentials::{self, CredentialSource, CredentialStore};
use crate::deletion;
use crate::error::{AppError, AppResult};
use crate::jobs::JobState;
use crate::orphans;
use crate::paths;
use crate::registry::{new_project_id, now_iso, CloudConsentState, Project, Registry};
use crate::settings::{Settings, SettingsStore, UserSettings};

/// Result of verifying the Python interpreter and engine at startup.
#[derive(Debug, Clone, Serialize)]
pub struct StartupCheck {
    pub ok: bool,
    pub python_path: Option<String>,
    pub bridge_script: Option<String>,
    pub engine_dir: Option<String>,
    pub engine_importable: bool,
    pub pymupdf_version: Option<String>,
    pub spatial_engine_importable: bool,
    pub shapely_version: Option<String>,
    pub geos_version: Option<String>,
    /// User-facing Icelandic message (never contains credentials).
    pub message_is: String,
    /// Technical detail for the developer diagnostics view (redacted).
    pub detail: Option<String>,
}

impl StartupCheck {
    pub fn run(bridge: AppResult<Bridge>) -> Self {
        match bridge {
            Ok(bridge) => {
                let python = bridge.python.display().to_string();
                // The bundled frozen engine has no separate script; a `None`
                // here means the executable itself is the bridge.
                let script = bridge.script.as_ref().map(|p| p.display().to_string());
                match bridge.call_with_timeout(&["doctor"], Duration::from_secs(30), "doctor") {
                    Ok(data) => {
                        let engine_dir = data
                            .get("engine_dir")
                            .and_then(|v| v.as_str())
                            .map(String::from);
                        let importable = data
                            .get("engine_importable")
                            .and_then(|v| v.as_bool())
                            .unwrap_or(false);
                        let pymupdf = data
                            .get("pymupdf_version")
                            .and_then(|v| v.as_str())
                            .map(String::from);
                        let spatial_importable = data
                            .get("spatial_engine_importable")
                            .and_then(|v| v.as_bool())
                            .unwrap_or(false);
                        let shapely = data
                            .get("shapely_version")
                            .and_then(|v| v.as_str())
                            .map(String::from);
                        let geos = data
                            .get("geos_version")
                            .and_then(|v| v.as_str())
                            .map(String::from);
                        let err = data
                            .get("engine_import_error")
                            .and_then(|v| v.as_str())
                            .map(String::from);
                        let ok = importable && err.is_none();
                        Self {
                            ok,
                            python_path: Some(python),
                            bridge_script: script.clone(),
                            engine_dir,
                            engine_importable: importable,
                            pymupdf_version: pymupdf,
                            spatial_engine_importable: spatial_importable,
                            shapely_version: shapely,
                            geos_version: geos,
                            message_is: if ok {
                                "Greiningarvélin er tiltæk.".to_string()
                            } else {
                                "Greiningarvélin er ekki tiltæk.".to_string()
                            },
                            detail: err.map(|e| paths::redact(&e)),
                        }
                    }
                    Err(err) => Self {
                        ok: false,
                        python_path: Some(python),
                        bridge_script: script,
                        engine_dir: None,
                        engine_importable: false,
                        pymupdf_version: None,
                        spatial_engine_importable: false,
                        shapely_version: None,
                        geos_version: None,
                        message_is: "Tenging við greiningarvél mistókst.".to_string(),
                        detail: Some(paths::redact(&err.to_string())),
                    },
                }
            }
            Err(err) => Self {
                ok: false,
                python_path: None,
                bridge_script: None,
                engine_dir: None,
                engine_importable: false,
                pymupdf_version: None,
                spatial_engine_importable: false,
                shapely_version: None,
                geos_version: None,
                message_is: "Python-túlkur fannst ekki.".to_string(),
                detail: Some(paths::redact(&err.to_string())),
            },
        }
    }
}

pub struct AppState {
    pub app_data_dir: PathBuf,
    /// Canonical, non-virtualized root for every project's engine data.
    pub engine_data_root: PathBuf,
    pub registry: Registry,
    /// Pre-registration folder authorizations for AI-assisted creation.
    pub authorizations: crate::authorization::AuthorizationStore,
    /// Content-bound operator consents for a live V2 engineering analysis.
    pub v2_consents: crate::v2_consent::V2ConsentStore,
    pub settings: SettingsStore,
    pub jobs: crate::jobs::JobManager,
    /// Serializes the fresh-run transition (probe -> durable new run ->
    /// registry update -> job admission) so two Full Review clicks cannot
    /// interleave and leave the registry pointing at a run whose job lost.
    pub start_transition: Mutex<()>,
    pub startup: Mutex<Option<StartupCheck>>,
    /// Server-side path of the most recently generated PDF report, so the
    /// frontend can reopen it without ever supplying a filesystem path itself.
    pub last_report: Mutex<Option<String>>,
}

impl AppState {
    /// EV-15B: the persisted interface language (`"is"` default, `"en"`), passed to the engine so
    /// the contract, the assistant and the PDF reports are produced in the same language. A
    /// missing, unreadable or invalid value is Icelandic.
    pub fn locale(&self) -> String {
        self.settings
            .load()
            .ok()
            .and_then(|settings| crate::settings::valid_locale(&settings.locale))
            .unwrap_or_else(|| "is".to_string())
    }

    pub fn bridge(&self) -> AppResult<Bridge> {
        let settings = self.settings.load()?;
        Ok(Bridge::new(
            settings.python_path.as_deref(),
            settings.engine_dir.as_deref(),
        )?
        .with_v2_qualification_root(self.v2_qualification_root()))
    }

    /// The exact data root the isolated qualification distribution may authorize
    /// for its local engineering runtime. The release (production root) and the
    /// portable/development build never use this path.
    fn v2_qualification_root(&self) -> Option<std::path::PathBuf> {
        if crate::paths::is_installed_dev() || crate::paths::is_installed_pilot() {
            Some(self.engine_data_root.clone())
        } else {
            None
        }
    }

    /// A bridge that carries the resolved AI credential in the child
    /// environment. Precedence is stored (secure) over environment (dev
    /// fallback). A stored blob that cannot be decrypted is an error, never a
    /// silent downgrade to the environment.
    pub fn ai_bridge(&self) -> AppResult<Bridge> {
        let settings = self.settings.load()?;
        let store = CredentialStore::new(&self.app_data_dir)?;
        let resolved = store.resolve()?;
        Ok(Bridge::new(
            settings.python_path.as_deref(),
            settings.engine_dir.as_deref(),
        )?
        .with_api_key(resolved.value)
        .with_v2_qualification_root(self.v2_qualification_root()))
    }

    fn project(&self, id: &str) -> AppResult<Project> {
        self.registry.get(id)
    }
}

/// The root under which source files are resolved: the user-directed relink
/// override if one has been verified, otherwise the registered folder.
fn project_root_override(project: &Project) -> Option<String> {
    project
        .relink_root
        .clone()
        .filter(|s| !s.trim().is_empty())
}

// ---------------------------------------------------------------------------
// Diagnostics & settings
// ---------------------------------------------------------------------------

#[derive(Debug, Serialize)]
pub struct Diagnostics {
    app_version: String,
    build_target: String,
    build_host: String,
    is_windows_gnu: bool,
    /// `portable` (development / portable ZIP), `installed` (NSIS release
    /// installer) or `installed-dev` (isolated DEV qualification application).
    distribution: String,
    installed: bool,
    /// True for the isolated DEV qualification distribution (distinct data root,
    /// install identity and WebView2 profile).
    installed_dev: bool,
    /// True for the isolated PILOT technical-drafter distribution.
    installed_pilot: bool,
    webview2_loader_filename: String,
    debug_build: bool,
    remote_debug_enabled: bool,
    app_data_dir: String,
    engine_data_root: String,
    python_path: Option<String>,
    python_ok: bool,
    bridge_script: Option<String>,
    engine_dir: Option<String>,
    engine_importable: bool,
    pymupdf_version: Option<String>,
    spatial_engine_importable: bool,
    shapely_version: Option<String>,
    geos_version: Option<String>,
    engine_error: Option<String>,
    default_engine_data_dir: Option<String>,
    startup_ok: bool,
    startup_message_is: String,
}

#[tauri::command]
pub fn diagnostics(state: State<'_, AppState>) -> AppResult<Diagnostics> {
    let build_target = env!("BUILD_TARGET").to_string();
    let settings = state.settings.load()?;
    // Prefer the startup verification captured at launch; fall back to a fresh
    // check only if it was not recorded.
    let startup = {
        let guard = state.startup.lock().unwrap();
        guard
            .clone()
            .unwrap_or_else(|| StartupCheck::run(state.bridge()))
    };

    Ok(Diagnostics {
        app_version: env!("CARGO_PKG_VERSION").to_string(),
        is_windows_gnu: build_target == "x86_64-pc-windows-gnu",
        build_target,
        build_host: env!("BUILD_HOST").to_string(),
        distribution: paths::current_distribution().as_str().to_string(),
        installed: paths::is_installed(),
        installed_dev: paths::is_installed_dev(),
        installed_pilot: paths::is_installed_pilot(),
        webview2_loader_filename: "WebView2Loader.dll".to_string(),
        debug_build: cfg!(debug_assertions),
        remote_debug_enabled: cfg!(debug_assertions)
            && std::env::var("BIM_DEBUG_WS_PORT").is_ok()
            && std::env::var("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS")
                .map(|v| v.contains("--remote-debugging-port"))
                .unwrap_or(false),
        app_data_dir: state.app_data_dir.display().to_string(),
        engine_data_root: state.engine_data_root.display().to_string(),
        python_path: startup.python_path.clone(),
        python_ok: startup.ok,
        bridge_script: startup.bridge_script.clone(),
        engine_dir: startup.engine_dir.clone().or(settings.engine_dir),
        engine_importable: startup.engine_importable,
        pymupdf_version: startup.pymupdf_version.clone(),
        spatial_engine_importable: startup.spatial_engine_importable,
        shapely_version: startup.shapely_version.clone(),
        geos_version: startup.geos_version.clone(),
        engine_error: startup.detail.clone(),
        default_engine_data_dir: default_engine_data_dir(&state.engine_data_root),
        startup_ok: startup.ok,
        startup_message_is: startup.message_is.clone(),
    })
}

/// The engine data directory suggested by the import workflow.
///
/// This is the canonical, per-user root under which *this application* stores
/// every project's engine data. It is resolved at runtime — never a
/// compile-time development path — so a packaged pilot never points a colleague
/// at the developer's source tree. It is only a UI prefill; the user may type
/// any existing engine data directory.
fn default_engine_data_dir(engine_data_root: &Path) -> Option<String> {
    Some(engine_data_root.display().to_string())
}

#[tauri::command]
pub fn get_settings(state: State<'_, AppState>) -> AppResult<Settings> {
    state.settings.load()
}

#[tauri::command]
pub fn save_settings(
    state: State<'_, AppState>,
    settings: UserSettings,
) -> AppResult<Settings> {
    // Server-side merge: only the user-editable fields are applied, so a stale
    // frontend object can never overwrite a newer AI connection status that was
    // recorded by `test_ai_connection` after the frontend loaded its copy.
    state.settings.save_user(&settings)
}

// ---------------------------------------------------------------------------
// AI settings & secure credential (DeepSeek)
// ---------------------------------------------------------------------------

/// The single qualified vision provider/model for this phase.
const AI_PROVIDER: &str = "deepseek";
const AI_MODEL: &str = "deepseek-flash";
const AI_MODEL_LABEL: &str = "DeepSeek V4.1 Flash";

/// Safe, non-secret view of the AI configuration. It deliberately has no field
/// capable of carrying the credential value.
#[derive(Debug, Serialize)]
pub struct AiSettings {
    pub provider: String,
    pub model: String,
    pub model_label: String,
    pub source: CredentialSource,
    pub source_label: String,
    pub has_stored_key: bool,
    pub has_env_key: bool,
    /// Machine status code of the last connection test (`ok`, `invalid_credentials`, …).
    pub connection_status: Option<String>,
    pub last_verified_at: Option<String>,
}

fn build_ai_settings(state: &AppState) -> AppResult<AiSettings> {
    let settings = state.settings.load()?;
    let store = CredentialStore::new(&state.app_data_dir)?;
    let has_stored_key = store.has_stored();
    let has_env_key = credentials::env_api_key().is_some();
    let source = CredentialSource::resolve(has_stored_key, has_env_key);
    let provider = if settings.ai_provider.trim().is_empty() {
        AI_PROVIDER.to_string()
    } else {
        settings.ai_provider.clone()
    };
    let model = if settings.ai_model.trim().is_empty() {
        AI_MODEL.to_string()
    } else {
        settings.ai_model.clone()
    };
    Ok(AiSettings {
        provider,
        model,
        model_label: AI_MODEL_LABEL.to_string(),
        source,
        source_label: source.as_is().to_string(),
        has_stored_key,
        has_env_key,
        connection_status: settings.ai_last_status.clone(),
        last_verified_at: settings.ai_last_verified_at.clone(),
    })
}

#[tauri::command]
pub fn get_ai_settings(state: State<'_, AppState>) -> AppResult<AiSettings> {
    build_ai_settings(&state)
}

/// Save (or replace) the API key for the current Windows user. The plaintext is
/// never written to `settings.json`; only the DPAPI-protected blob is stored.
#[tauri::command]
pub fn save_ai_key(state: State<'_, AppState>, api_key: String) -> AppResult<AiSettings> {
    let store = CredentialStore::new(&state.app_data_dir)?;
    store.save(&api_key)?;
    state.settings.update(|settings| {
        if settings.ai_provider.trim().is_empty() {
            settings.ai_provider = AI_PROVIDER.to_string();
        }
        if settings.ai_model.trim().is_empty() {
            settings.ai_model = AI_MODEL.to_string();
        }
        // A replaced key invalidates any previous verification.
        settings.ai_last_status = None;
        settings.ai_last_verified_at = None;
    })?;
    build_ai_settings(&state)
}

#[tauri::command]
pub fn delete_ai_key(state: State<'_, AppState>) -> AppResult<AiSettings> {
    let store = CredentialStore::new(&state.app_data_dir)?;
    store.delete()?;
    state.settings.update(|settings| {
        settings.ai_last_status = None;
        settings.ai_last_verified_at = None;
    })?;
    build_ai_settings(&state)
}

/// Perform one bounded, non-confidential connection test through the real Python
/// provider. Returns the engine's structured verdict (Icelandic text included)
/// and records the outcome code + timestamp in the non-secret settings.
#[tauri::command]
pub fn test_ai_connection(state: State<'_, AppState>) -> AppResult<Value> {
    let settings = state.settings.load()?;
    let provider = if settings.ai_provider.trim().is_empty() {
        AI_PROVIDER.to_string()
    } else {
        settings.ai_provider.clone()
    };
    let model = if settings.ai_model.trim().is_empty() {
        AI_MODEL.to_string()
    } else {
        settings.ai_model.clone()
    };

    // Verify a credential exists before any network call (fail closed with a
    // clear message rather than contacting the provider with no key).
    let store = CredentialStore::new(&state.app_data_dir)?;
    let resolved = store.resolve()?;
    if resolved.value.is_none() {
        return Ok(json!({
            "ok": false,
            "status": "not_configured",
            "status_is": "Enginn API-lykill er stilltur. Vistaðu lykil fyrst.",
            "provider": provider,
            "model_requested": model,
        }));
    }

    let bridge = state.ai_bridge()?;
    let mut result = bridge.call_with_timeout(
        &[
            "ai-connection-test",
            "--provider",
            &provider,
            "--model",
            &model,
        ],
        Duration::from_secs(90),
        "ai-connection-test",
    )?;

    let status = result
        .get("status")
        .and_then(|v| v.as_str())
        .map(String::from);
    // Record the outcome under the store lock, so a concurrent (stale)
    // `save_settings` cannot overwrite it with the pre-test value.
    let verified_at = state.settings.update(|settings| {
        settings.ai_last_status = status;
        settings.ai_last_verified_at = Some(now_iso());
        settings.ai_last_verified_at.clone()
    })?;
    if let Some(obj) = result.as_object_mut() {
        obj.insert("verified_at".into(), json!(verified_at));
    }
    Ok(result)
}

/// Native folder picker (runs on the async runtime, never the main thread).
#[tauri::command]
pub async fn choose_folder(app: tauri::AppHandle) -> AppResult<Option<String>> {
    use tauri_plugin_dialog::DialogExt;
    let picked = tauri::async_runtime::spawn_blocking(move || {
        app.dialog().file().blocking_pick_folder()
    })
    .await
    .map_err(|e| AppError::Message(format!("val á möppu mistókst: {e}")))?;
    Ok(picked
        .and_then(|f| f.into_path().ok())
        .map(|p| p.display().to_string()))
}

// ---------------------------------------------------------------------------
// User-assisted drawing completion (add missing source drawings)
// ---------------------------------------------------------------------------

/// Native multi-file picker for the missing-drawing workflow.
///
/// Only PDF files are offered. The picker returns paths; nothing is copied or
/// modified until the user confirms the separate `add_source_drawings` step.
#[tauri::command]
pub async fn choose_pdf_files(app: tauri::AppHandle) -> AppResult<Vec<String>> {
    use tauri_plugin_dialog::DialogExt;
    let picked = tauri::async_runtime::spawn_blocking(move || {
        app.dialog()
            .file()
            .add_filter("PDF-teikningar", &["pdf"])
            .blocking_pick_files()
    })
    .await
    .map_err(|e| AppError::Message(format!("val á teikningum mistókst: {e}")))?;
    Ok(picked
        .unwrap_or_default()
        .into_iter()
        .filter_map(|f| f.into_path().ok())
        .map(|p| p.display().to_string())
        .collect())
}

#[derive(Debug, Deserialize)]
pub struct AddSourceDrawingsReq {
    pub project_id: String,
    pub files: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct AddedSourceDrawing {
    pub file_name: String,
    pub bytes: u64,
}

#[derive(Debug, Serialize)]
pub struct RefusedSourceDrawing {
    pub file: String,
    pub reason_is: String,
}

#[derive(Debug, Default)]
struct CopyDrawingsOutcome {
    added: Vec<AddedSourceDrawing>,
    skipped_existing: Vec<String>,
    refused: Vec<RefusedSourceDrawing>,
}

/// Largest single drawing the add workflow will copy. A drawing PDF is a few
/// hundred kilobytes to a few tens of megabytes; this bound rejects an obvious
/// wrong selection without imposing a practical limit.
const MAX_ADDED_DRAWING_BYTES: u64 = 512 * 1024 * 1024;
/// Upper bound on one add action, so a mistaken folder selection cannot copy an
/// unbounded number of files.
const MAX_ADDED_DRAWING_COUNT: usize = 200;

/// Monotonic suffix for the temporary copy file, so two concurrent adds (they
/// are serialized by the job guard, but tests may run in parallel) never collide.
static ADD_DRAWING_COUNTER: AtomicU64 = AtomicU64::new(0);

/// Windows path comparison key (case-insensitive, separator-normalised).
fn path_key(path: &Path) -> String {
    #[cfg(windows)]
    {
        path.to_string_lossy().replace('/', "\\").to_lowercase()
    }
    #[cfg(not(windows))]
    {
        path.to_string_lossy().to_string()
    }
}

/// True when `child` is `root` or lies inside it (Windows case-insensitive).
fn path_is_within(child: &Path, root: &Path) -> bool {
    let child_key = path_key(child);
    let root_key = path_key(root);
    if child_key == root_key {
        return true;
    }
    #[cfg(windows)]
    {
        child_key.starts_with(&format!("{root_key}\\"))
    }
    #[cfg(not(windows))]
    {
        child_key.starts_with(&format!("{root_key}/"))
    }
}

fn read_pdf_header_ok(path: &Path) -> std::io::Result<bool> {
    use std::io::Read;
    let mut file = std::fs::File::open(path)?;
    let mut head = [0u8; 1024];
    let read = file.read(&mut head)?;
    Ok(head[..read].windows(5).any(|window| window == b"%PDF-"))
}

/// True for a symbolic link, junction or other reparse point. Recursive folder
/// scans must not follow these: a junction can point back into an ancestor and
/// would otherwise make the count loop forever. The project folder itself is
/// allowed to be a junction (it is canonicalized once by the caller), but no
/// nested reparse point is traversed.
fn path_is_reparse_point(path: &Path) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
        std::fs::symlink_metadata(path)
            .map(|metadata| metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0)
            .unwrap_or(false)
    }
    #[cfg(not(windows))]
    {
        std::fs::symlink_metadata(path)
            .map(|metadata| metadata.file_type().is_symlink())
            .unwrap_or(false)
    }
}

fn count_collection_pdfs(root: &Path) -> (u64, u64) {
    fn walk(dir: &Path, count: &mut u64, bytes: &mut u64) {
        let Ok(entries) = std::fs::read_dir(dir) else {
            return;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            let Ok(file_type) = entry.file_type() else {
                continue;
            };
            if file_type.is_dir() {
                if path_is_reparse_point(&path) {
                    continue;
                }
                walk(&path, count, bytes);
            } else if file_type.is_file()
                && path
                    .extension()
                    .and_then(|ext| ext.to_str())
                    .map(|ext| ext.eq_ignore_ascii_case("pdf"))
                    .unwrap_or(false)
            {
                *count += 1;
                if let Ok(metadata) = entry.metadata() {
                    *bytes += metadata.len();
                }
            }
        }
    }
    let mut count = 0u64;
    let mut bytes = 0u64;
    walk(root, &mut count, &mut bytes);
    (count, bytes)
}

/// Copy user-selected PDFs into the project's source collection.
///
/// The original selected files are only read. A file is never overwritten: a
/// pre-existing destination name is reported as skipped. If any copy fails, every
/// file added by this call is removed again, so the collection is either fully
/// updated or unchanged.
fn copy_source_drawings(
    target: &Path,
    files: &[String],
) -> AppResult<CopyDrawingsOutcome> {
    copy_source_drawings_with(target, files, copy_drawing_bytes)
}

/// The single real copy operation: read the source, write a new temporary file
/// beside the destination, fsync it and rename it into place. Kept separate so
/// the rollback path can be exercised with an injected failure in tests without
/// changing what production does.
fn copy_drawing_bytes(source: &Path, tmp: &Path, destination: &Path) -> std::io::Result<()> {
    let mut reader = std::fs::File::open(source)?;
    let mut writer = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(tmp)?;
    std::io::copy(&mut reader, &mut writer)?;
    writer.sync_all()?;
    drop(writer);
    std::fs::rename(tmp, destination)
}

fn copy_source_drawings_with<F>(
    target: &Path,
    files: &[String],
    copy_file: F,
) -> AppResult<CopyDrawingsOutcome>
where
    F: Fn(&Path, &Path, &Path) -> std::io::Result<()>,
{
    let target = target.canonicalize().map_err(|e| {
        AppError::InvalidPath(format!(
            "teikningamappa verkefnisins fannst ekki ({}): {e}",
            target.display()
        ))
    })?;
    let mut outcome = CopyDrawingsOutcome::default();
    let mut rollback: Vec<PathBuf> = Vec::new();
    let mut selected_names: HashSet<String> = HashSet::new();

    for (index, raw) in files.iter().enumerate() {
        let candidate = PathBuf::from(raw);
        if !candidate.is_absolute() {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "slóðin er ekki algild".to_string(),
            });
            continue;
        }
        let source = match candidate.canonicalize() {
            Ok(path) => path,
            Err(_) => {
                outcome.refused.push(RefusedSourceDrawing {
                    file: raw.clone(),
                    reason_is: "skráin er ekki til eða er ekki aðgengileg".to_string(),
                });
                continue;
            }
        };
        let metadata = match std::fs::metadata(&source) {
            Ok(metadata) if metadata.is_file() => metadata,
            _ => {
                outcome.refused.push(RefusedSourceDrawing {
                    file: raw.clone(),
                    reason_is: "slóðin er ekki venjuleg skrá".to_string(),
                });
                continue;
            }
        };
        let is_pdf = source
            .extension()
            .and_then(|ext| ext.to_str())
            .map(|ext| ext.eq_ignore_ascii_case("pdf"))
            .unwrap_or(false);
        if !is_pdf {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "aðeins er hægt að bæta við PDF-teikningum".to_string(),
            });
            continue;
        }
        if metadata.len() == 0 {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "skráin er tóm".to_string(),
            });
            continue;
        }
        if metadata.len() > MAX_ADDED_DRAWING_BYTES {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "skráin er of stór".to_string(),
            });
            continue;
        }
        match read_pdf_header_ok(&source) {
            Ok(true) => {}
            Ok(false) => {
                outcome.refused.push(RefusedSourceDrawing {
                    file: raw.clone(),
                    reason_is: "skráin er ekki PDF-teikning".to_string(),
                });
                continue;
            }
            Err(err) => {
                outcome.refused.push(RefusedSourceDrawing {
                    file: raw.clone(),
                    reason_is: format!("ekki tókst að lesa skrána: {err}"),
                });
                continue;
            }
        }
        if path_is_within(&source, &target) {
            outcome.skipped_existing.push(
                source
                    .file_name()
                    .map(|name| name.to_string_lossy().to_string())
                    .unwrap_or_else(|| raw.clone()),
            );
            continue;
        }
        let Some(file_name) = source.file_name().map(|name| name.to_os_string()) else {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "skráarnafn fannst ekki".to_string(),
            });
            continue;
        };
        let file_name = file_name.to_string_lossy().to_string();
        let name_key = file_name.to_lowercase();
        if !selected_names.insert(name_key) {
            outcome.refused.push(RefusedSourceDrawing {
                file: raw.clone(),
                reason_is: "sama skrá var valin oftar en einu sinni".to_string(),
            });
            continue;
        }
        let destination = target.join(&file_name);
        if destination.exists() {
            outcome.skipped_existing.push(file_name);
            continue;
        }
        let tmp = target.join(format!(
            ".bim-add-{}-{}-{}.tmp",
            std::process::id(),
            index,
            ADD_DRAWING_COUNTER.fetch_add(1, Ordering::Relaxed)
        ));
        if let Err(err) = copy_file(&source, &tmp, &destination) {
            let _ = std::fs::remove_file(&tmp);
            for added in rollback.iter() {
                let _ = std::fs::remove_file(added);
            }
            return Err(AppError::Message(format!(
                "ekki tókst að afrita „{file_name}“ í teikningamöppuna: {err}. \
                 Engin skrá var bætt við."
            )));
        }
        rollback.push(destination);
        outcome.added.push(AddedSourceDrawing {
            file_name,
            bytes: metadata.len(),
        });
    }
    Ok(outcome)
}

/// Add user-selected drawings to an existing project's source collection.
///
/// This is the concrete, in-application completion of the CR32 missing-drawing
/// card: the user picks the drawing(s) they already have, the shell validates and
/// copies them into the project's registered source folder (or its verified
/// relink root), and the ordinary full review then reads the completed
/// collection. Originals are never moved, modified or deleted, and no file is
/// overwritten. A new analysis is still a separate, explicit user action.
#[tauri::command]
pub fn add_source_drawings(
    state: State<'_, AppState>,
    req: AddSourceDrawingsReq,
) -> AppResult<Value> {
    if req.files.is_empty() {
        return Err(AppError::Message("Engin teikning var valin.".to_string()));
    }
    if req.files.len() > MAX_ADDED_DRAWING_COUNT {
        return Err(AppError::Message(format!(
            "Of margar skrár valdar í einu (hámark {MAX_ADDED_DRAWING_COUNT})."
        )));
    }
    // An active or paused analysis owns the collection. Adding a file underneath
    // it could change the verified source snapshot mid-run, so refuse instead of
    // racing the engine. The exclusive guard also blocks a concurrent remove and
    // prevents a new analysis from starting during the copy.
    let _exclusive = state.jobs.begin_exclusive(&req.project_id).map_err(|_| {
        AppError::Message(
            "Stöðvaðu greininguna áður en teikningum er bætt við safnið.".to_string(),
        )
    })?;
    let project = state.project(&req.project_id)?;
    let root = project_root_override(&project).unwrap_or_else(|| project.folder.clone());
    let target = validate_folder(&root)?;

    let outcome = copy_source_drawings(&target, &req.files)?;
    let (pdf_count, total_bytes) = count_collection_pdfs(&target);
    if !outcome.added.is_empty() {
        let mut updated = state.project(&req.project_id)?;
        updated.pdf_count = pdf_count;
        updated.pdf_total_bytes = total_bytes;
        updated.updated_at = now_iso();
        // The previous run's `source_folder_hash` deliberately stays untouched:
        // it records what was analyzed, and the review contract's source
        // freshness check reports the added file as a change until a new run.
        state.registry.upsert(updated)?;
    }
    Ok(json!({
        "target_folder": target.display().to_string(),
        "added": outcome.added,
        "skipped_existing": outcome.skipped_existing,
        "refused": outcome.refused,
        "collection_changed": !outcome.added.is_empty(),
        "pdf_count": pdf_count,
        "total_bytes": total_bytes,
    }))
}

// ---------------------------------------------------------------------------
// Folder inspection & AI-assisted project drafting
// ---------------------------------------------------------------------------

/// Inspect a candidate drawing folder without modifying anything.
///
/// Returns the number of PDFs, total size, unsupported/inaccessible files and
/// any *existing* project registrations for the same folder, so the UI can warn
/// about duplicates before a new project is created.
#[tauri::command]
pub fn inspect_folder(state: State<'_, AppState>, folder: String) -> AppResult<Value> {
    let canonical = validate_folder(&folder)?;
    let canonical_str = canonical.display().to_string();
    let data = state
        .bridge()?
        .call(&["inspect-folder", "--path", &canonical_str])?;

    let existing: Vec<Value> = state
        .registry
        .list()?
        .into_iter()
        .filter(|p| {
            p.folder == canonical_str
                || p.folder == folder
                || p.relink_root.as_deref() == Some(canonical_str.as_str())
        })
        .map(|p| json!({ "id": p.id, "name": p.name, "run_id": p.run_id }))
        .collect();

    let mut out = data;
    if let Some(obj) = out.as_object_mut() {
        obj.insert("existing_registrations".into(), json!(existing));
    }
    Ok(out)
}

#[derive(Debug, Deserialize)]
pub struct DraftProjectReq {
    pub folder: String,
    #[serde(default)]
    pub limit: Option<u32>,
}

/// Build a local, evidence-backed project-metadata draft (no model calls).
///
/// `--ocr` enables only the pinned local OCR engine for missing title-block
/// fields. It transmits nothing; a frozen build without the qualification marker
/// still refuses OCR and returns the native draft with `ocr_available=false`.
#[tauri::command]
pub fn draft_project(state: State<'_, AppState>, req: DraftProjectReq) -> AppResult<Value> {
    let canonical = validate_folder(&req.folder)?;
    let limit = req.limit.unwrap_or(8).clamp(1, 24).to_string();
    let locale = state.locale();
    state.bridge()?.call(&[
        "project-metadata",
        "--source",
        &canonical.display().to_string(),
        "--limit",
        &limit,
        "--ocr",
        "--locale",
        &locale,
    ])
}

fn normalize_scope(scope: Option<String>) -> AppResult<String> {
    let scope = scope
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| SCOPE_PROJECT_METADATA.to_string());
    if scope != SCOPE_PROJECT_METADATA {
        return Err(AppError::Message(format!(
            "óstudd heimildarsvið: {scope}"
        )));
    }
    Ok(scope)
}

/// Grant (or refresh) explicit consent to transmit title-block crops from this
/// folder to the AI provider during project creation. The grant is bound to the
/// folder's current contents and is single-use (consumed by `create_project`).
#[tauri::command]
pub fn authorize_folder_ai(
    state: State<'_, AppState>,
    folder: String,
    scope: Option<String>,
) -> AppResult<Value> {
    let canonical = validate_folder(&folder)?;
    let scope = normalize_scope(scope)?;
    let fingerprint = authorization::folder_fingerprint(&canonical)?;
    let entry =
        state
            .authorizations
            .grant(&canonical.display().to_string(), &fingerprint, &scope)?;
    Ok(json!({
        "authorized": true,
        "folder": entry.folder,
        "fingerprint": entry.fingerprint,
        "scope": entry.scope,
        "authorized_at": entry.authorized_at,
    }))
}

#[tauri::command]
pub fn revoke_folder_ai(
    state: State<'_, AppState>,
    folder: String,
    scope: Option<String>,
) -> AppResult<bool> {
    let canonical = validate_folder(&folder)?;
    let scope = normalize_scope(scope)?;
    state
        .authorizations
        .revoke(&canonical.display().to_string(), &scope)
}

/// Report whether a still-valid creation authorization exists for this folder
/// *right now* (same contents), without consuming it.
#[tauri::command]
pub fn folder_ai_authorization(
    state: State<'_, AppState>,
    folder: String,
) -> AppResult<Value> {
    let canonical = validate_folder(&folder)?;
    let fingerprint = authorization::folder_fingerprint(&canonical)?;
    let found = state.authorizations.find_valid(
        &canonical.display().to_string(),
        &fingerprint,
        SCOPE_PROJECT_METADATA,
    );
    Ok(json!({
        "authorized": found.is_some(),
        "folder": canonical.display().to_string(),
        "fingerprint": fingerprint,
        "scope": SCOPE_PROJECT_METADATA,
        "authorized_at": found.map(|a| a.authorized_at),
    }))
}

/// Local draft plus optional, *authorized* DeepSeek visual refinement.
///
/// A live provider is only invoked when a valid, folder-scoped creation
/// authorization exists; otherwise the engine produces the local-only draft and
/// transmits nothing.
#[tauri::command]
pub fn draft_project_ai(state: State<'_, AppState>, req: DraftProjectReq) -> AppResult<Value> {
    let canonical = validate_folder(&req.folder)?;
    let folder_str = canonical.display().to_string();
    let fingerprint = authorization::folder_fingerprint(&canonical)?;
    let authorized = state
        .authorizations
        .find_valid(&folder_str, &fingerprint, SCOPE_PROJECT_METADATA)
        .is_some();
    let limit = req.limit.unwrap_or(8).clamp(1, 24).to_string();
    let locale = state.locale();

    let mut args: Vec<String> = vec![
        "project-metadata-ai".into(),
        "--source".into(),
        folder_str.clone(),
        "--limit".into(),
        limit,
        // Same local title-block OCR as the non-AI draft; optional provider
        // refinement runs only after this local, evidence-backed result.
        "--ocr".into(),
        "--locale".into(),
        locale,
    ];
    if authorized {
        args.push("--authorize".into());
        args.push("--authorize-collection".into());
        args.push("--provider".into());
        args.push("deepseek".into());
    }
    // Only an authorized call receives the resolved credential; an unauthorized
    // call runs through the credential-free bridge and cannot transmit.
    let bridge = if authorized {
        state.ai_bridge()?
    } else {
        state.bridge()?
    };
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    let mut out = bridge.call_with_timeout(&refs, Duration::from_secs(300), "project-metadata-ai")?;
    if let Some(obj) = out.as_object_mut() {
        obj.insert("ai_authorized".into(), json!(authorized));
        obj.insert("folder_fingerprint".into(), json!(fingerprint));
        obj.insert("ai_scope".into(), json!(SCOPE_PROJECT_METADATA));
    }
    Ok(out)
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct CreateProjectReq {
    pub name: String,
    #[serde(default)]
    pub description: String,
    pub folder: String,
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
    #[serde(default)]
    pub metadata_sources: serde_json::Value,
}

#[derive(Debug, Deserialize)]
pub struct ImportProjectReq {
    pub name: String,
    #[serde(default)]
    pub description: String,
    pub engine_data_dir: String,
    pub run_id: String,
}

#[derive(Debug, Deserialize)]
pub struct UpdateProjectReq {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub project_number: Option<String>,
    #[serde(default)]
    pub discipline: Option<String>,
    #[serde(default)]
    pub work_package: Option<String>,
    #[serde(default)]
    pub client: Option<String>,
    #[serde(default)]
    pub stage: Option<String>,
}

#[tauri::command]
pub fn list_projects(state: State<'_, AppState>) -> AppResult<Vec<Project>> {
    Ok(state
        .registry
        .list()?
        .into_iter()
        .map(with_recorded_consent)
        .collect())
}

fn validate_folder(folder: &str) -> AppResult<PathBuf> {
    let path = Path::new(folder);
    if !path.exists() {
        return Err(AppError::InvalidPath(format!("mappan er ekki til: {folder}")));
    }
    if !path.is_dir() {
        return Err(AppError::InvalidPath(format!(
            "slóðin er ekki mappa: {folder}"
        )));
    }
    path.canonicalize()
        .map_err(|e| AppError::InvalidPath(format!("{folder}: {e}")))
}

#[tauri::command]
pub fn create_project(state: State<'_, AppState>, req: CreateProjectReq) -> AppResult<Project> {
    if req.name.trim().is_empty() {
        return Err(AppError::InvalidProject(
            "nafn verkefnis má ekki vera tómt".into(),
        ));
    }
    let folder = validate_folder(&req.folder)?;
    let id = new_project_id();
    // Engine data lives in the canonical, non-virtualized root so Rust and the
    // Store-Python engine always agree on the same directory.
    let engine_data_dir = paths::project_engine_dir(&state.engine_data_root, &id);
    let bridge = state.bridge()?;

    let listing = bridge.call(&["list-folder", "--path", &folder.display().to_string()])?;
    let pdf_count = listing
        .get("pdf_count")
        .and_then(|v| v.as_u64())
        .unwrap_or(0);
    let total_bytes = listing
        .get("total_bytes")
        .and_then(|v| v.as_u64())
        .unwrap_or(0);
    if pdf_count == 0 {
        return Err(AppError::InvalidProject(
            "engin PDF-teikning fannst í völdu möppunni".into(),
        ));
    }

    let scan = bridge.call_with_timeout(
        &[
            "scan",
            "--data-dir",
            &engine_data_dir.display().to_string(),
            "--source",
            &folder.display().to_string(),
            "--notes",
            &req.description,
        ],
        Duration::from_secs(600),
        "scan",
    )?;
    let run_id = scan
        .get("run_id")
        .and_then(|v| v.as_str())
        .ok_or_else(|| AppError::Message("skráning teikningasafns skilaði engu auðkenni".into()))?
        .to_string();
    let source_hash = scan
        .get("source_root_hash")
        .and_then(|v| v.as_str())
        .map(String::from);

    // Consume a single-use, folder-scoped AI-creation authorization if one was
    // granted for this exact folder identity. It is recorded on the project as
    // *creation provenance only* and never grants the visual-analysis consent,
    // which still requires an explicit `set_cloud_authorization`.
    let canonical_folder = folder.display().to_string();
    let fingerprint = authorization::folder_fingerprint(&folder).unwrap_or_default();
    let ai_auth = state
        .authorizations
        .consume(&canonical_folder, &fingerprint, SCOPE_PROJECT_METADATA)?;

    let now = now_iso();
    // Content-bound consent inheritance: if this exact drawing collection was
    // already authorized in another project (an unchanged re-registration), the
    // consent carries forward. It is keyed strictly on the content fingerprint,
    // so a changed collection does not inherit anything.
    let inherit_fingerprint = source_hash.clone().filter(|h| !h.trim().is_empty());
    let inherit_authorized = inherit_fingerprint
        .as_deref()
        .map(|fp| content_already_authorized(&state.registry.list().unwrap_or_default(), fp))
        .unwrap_or(false);
    let project = Project {
        id,
        name: req.name.trim().to_string(),
        description: req.description,
        folder: folder.display().to_string(),
        engine_data_dir: engine_data_dir.display().to_string(),
        run_id: run_id.clone(),
        kind: "registered".to_string(),
        registered_at: now.clone(),
        updated_at: now,
        pdf_count,
        pdf_total_bytes: total_bytes,
        source_folder_hash: source_hash,
        notes: String::new(),
        relink_root: None,
        project_number: req.project_number.trim().to_string(),
        discipline: req.discipline.trim().to_string(),
        work_package: req.work_package.trim().to_string(),
        client: req.client.trim().to_string(),
        stage: req.stage.trim().to_string(),
        metadata_sources: req.metadata_sources,
        cloud_authorized: inherit_authorized,
        cloud_authorized_run: if inherit_authorized {
            Some(run_id)
        } else {
            None
        },
        cloud_authorized_fingerprint: if inherit_authorized {
            inherit_fingerprint
        } else {
            None
        },
        ai_metadata_authorized_at: ai_auth.as_ref().map(|a| a.authorized_at.clone()),
        ai_metadata_scope: ai_auth.as_ref().map(|a| a.scope.clone()),
        cloud_consent: None,
    };
    state.registry.upsert(project.clone())?;
    Ok(with_consent(project))
}

#[tauri::command]
pub fn import_project(state: State<'_, AppState>, req: ImportProjectReq) -> AppResult<Project> {
    if req.name.trim().is_empty() {
        return Err(AppError::InvalidProject(
            "nafn verkefnis má ekki vera tómt".into(),
        ));
    }
    let data_dir = Path::new(&req.engine_data_dir);
    if !data_dir.is_dir() {
        return Err(AppError::InvalidPath(format!(
            "gagnamappa fannst ekki: {}",
            req.engine_data_dir
        )));
    }
    // Distribution isolation (symmetric): this build may not register a project
    // that lives inside *any other* distribution's application-data root in
    // place — that would let two distributions share and mutate one database.
    // Containment is decided on canonicalized paths so Windows path case, 8.3
    // short names, junctions and symlinks cannot bypass it. A cross-distribution
    // move must use the verified copy-based `migrate_project`.
    for foreign in paths::foreign_roots() {
        if paths::resolves_within(data_dir, &foreign) {
            return Err(AppError::InvalidPath(
                "Gagnamappan er í gagnarót hinnar útgáfunnar (flytjandi eða \
                 uppsett). Notaðu aðgerðina til að flytja verkefni inn (afrit) \
                 svo gögnin blandist ekki og frumgögnum sé ekki breytt."
                    .into(),
            ));
        }
    }
    // Do not register a directory that is, contains, or is contained by another
    // project's engine data directory. Two registrations sharing (or nesting)
    // directories make permanent deletion impossible or destructive (the deletion
    // classifier refuses an overlapping target) and blur ownership; fail closed at
    // registration instead.
    for existing in state.registry.list()? {
        if crate::deletion::dirs_overlap(data_dir, Path::new(&existing.engine_data_dir)) {
            return Err(AppError::InvalidProject(
                "gagnamappan er þegar skráð fyrir annað verkefni (eða skarast á það)".into(),
            ));
        }
    }
    let bridge = state.bridge()?;
    let runs = bridge.call(&["runs", "--data-dir", &req.engine_data_dir])?;
    let run = runs
        .get("runs")
        .and_then(|v| v.as_array())
        .and_then(|arr| {
            arr.iter()
                .find(|r| r.get("run_id").and_then(|v| v.as_str()) == Some(req.run_id.as_str()))
        })
        .ok_or_else(|| {
            AppError::InvalidProject(format!(
                "greining '{}' fannst ekki í gagnamöppunni",
                req.run_id
            ))
        })?;
    let folder = run
        .get("source_root")
        .and_then(|v| v.as_str())
        .unwrap_or_default()
        .to_string();
    let total_files = run.get("total_files").and_then(|v| v.as_u64()).unwrap_or(0);
    let now = now_iso();
    let project = Project {
        id: new_project_id(),
        name: req.name.trim().to_string(),
        description: req.description,
        folder,
        engine_data_dir: data_dir.display().to_string(),
        run_id: req.run_id,
        kind: "imported".to_string(),
        registered_at: now.clone(),
        updated_at: now,
        pdf_count: total_files,
        pdf_total_bytes: 0,
        source_folder_hash: None,
        notes: String::new(),
        relink_root: None,
        project_number: String::new(),
        discipline: String::new(),
        work_package: String::new(),
        client: String::new(),
        stage: String::new(),
        metadata_sources: Value::Null,
        cloud_authorized: false,
        cloud_authorized_run: None,
        cloud_authorized_fingerprint: None,
        ai_metadata_authorized_at: None,
        ai_metadata_scope: None,
        cloud_consent: None,
    };
    state.registry.upsert(project.clone())?;
    Ok(with_consent(project))
}

// ---------------------------------------------------------------------------
// Controlled migration of an existing (portable/development) project
//
// The installed distribution keeps its data in a dedicated per-user directory
// that is deliberately independent of the portable/development root. Migrating
// an existing project therefore *copies* its engine data directory into the
// installed root and registers it; the original is never modified or removed.
// The copy is verified byte-for-byte before a project is registered, and the
// engine is asked to confirm the database is readable and the run is present.
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct MigrateProjectReq {
    pub name: String,
    #[serde(default)]
    pub description: String,
    /// The existing project's engine data directory (portable/development root).
    pub source_engine_data_dir: String,
    /// Optional explicit run to attach; the most recent run is used otherwise.
    #[serde(default)]
    pub run_id: Option<String>,
}

fn sha256_file(path: &Path) -> AppResult<String> {
    use sha2::{Digest, Sha256};
    use std::io::Read;
    // Stream the file in bounded chunks rather than reading it wholly into
    // memory: migration data can contain a large SQLite database and rendered
    // evidence, and verification hashes several files.
    let mut file = std::fs::File::open(path)?;
    let mut hasher = Sha256::new();
    let mut buf = [0u8; 1024 * 1024];
    loop {
        let n = file.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hasher.update(&buf[..n]);
    }
    Ok(hex::encode(hasher.finalize()))
}

fn list_relative_files(base: &Path) -> AppResult<Vec<PathBuf>> {
    fn walk(dir: &Path, base: &Path, out: &mut Vec<PathBuf>) -> std::io::Result<()> {
        for entry in std::fs::read_dir(dir)? {
            let entry = entry?;
            let path = entry.path();
            if entry.file_type()?.is_dir() {
                walk(&path, base, out)?;
            } else if let Ok(rel) = path.strip_prefix(base) {
                out.push(rel.to_path_buf());
            }
        }
        Ok(())
    }
    let mut out = Vec::new();
    walk(base, base, &mut out)?;
    out.sort();
    Ok(out)
}

/// Confirm `dest` is a faithful, byte-for-byte copy of `source`. A faithful
/// copy preserves the review history and source-file identity stored in the
/// project database and its evidence files.
pub fn verify_copy(source: &Path, dest: &Path) -> AppResult<usize> {
    let files = list_relative_files(source)?;
    for rel in &files {
        let target = dest.join(rel);
        if !target.is_file() {
            return Err(AppError::Message(format!(
                "afrit vantar skrá: {}",
                rel.display()
            )));
        }
        if sha256_file(&source.join(rel))? != sha256_file(&target)? {
            return Err(AppError::Message(format!(
                "afrit passar ekki við frumgögn: {}",
                rel.display()
            )));
        }
    }
    // The destination must contain exactly the source's files — no extras.
    if list_relative_files(dest)?.len() != files.len() {
        return Err(AppError::Message(
            "afrit inniheldur óvæntar skrár".into(),
        ));
    }
    Ok(files.len())
}

/// Decide whether a migration source is safe to *copy* (read-only) into this
/// app's own data root. All paths are expected to be canonicalized. The other
/// distribution's root is intentionally permitted as a source: copying from it is
/// exactly the supported cross-distribution transfer (never in-place mutation,
/// which `import_project` refuses). Returns `Err(reason)` when refused.
fn classify_migration_source(source: &Path, our_root: &Path, dest: &Path) -> Result<(), String> {
    if source == our_root || source.starts_with(our_root) {
        return Err(
            "gagnamappan er þegar inni í gagnarót þessa forrits; ekkert var gert.".into(),
        );
    }
    if our_root.starts_with(source) {
        return Err(
            "gagnamappan er yfirmappa gagnarótar þessa forrits; ekki er flutt (myndi \
             valda endurkvæmri afritun)."
                .into(),
        );
    }
    if source == dest || dest.starts_with(source) || source.starts_with(dest) {
        return Err("gagnamappan skarast á áfangastað; ekki er flutt.".into());
    }
    Ok(())
}

/// True when `dir` looks like an engine project data directory (it contains the
/// engine database). Guards against copying an arbitrary user directory.
fn looks_like_engine_project(dir: &Path) -> bool {
    dir.join("bim_review.sqlite3").is_file()
}

/// Confirm the copied database is readable, select the run, and register the
/// project. Split out so the caller can remove the fresh copy if *any* step
/// here fails (never leaving an orphaned, unregistered data directory).
fn finish_migration(
    state: &AppState,
    req: &MigrateProjectReq,
    id: &str,
    dest: &Path,
    source: &Path,
    files_copied: usize,
) -> AppResult<Value> {
    let bridge = state.bridge()?;
    let data_dir_str = dest.display().to_string();
    let runs = bridge.call(&["runs", "--data-dir", &data_dir_str])?;
    let run_list = runs
        .get("runs")
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_default();
    let selected = match req.run_id.as_deref() {
        Some(wanted) => run_list
            .iter()
            .find(|r| r.get("run_id").and_then(|v| v.as_str()) == Some(wanted))
            .cloned(),
        None => run_list.first().cloned(),
    };
    let run = selected.ok_or_else(|| {
        AppError::InvalidProject("engin greining fannst í gagnamöppunni sem var flutt inn".into())
    })?;
    let run_id = run
        .get("run_id")
        .and_then(|v| v.as_str())
        .unwrap_or_default()
        .to_string();
    let folder = run
        .get("source_root")
        .and_then(|v| v.as_str())
        .unwrap_or_default()
        .to_string();
    let total_files = run.get("total_files").and_then(|v| v.as_u64()).unwrap_or(0);

    let now = now_iso();
    let project = Project {
        id: id.to_string(),
        name: req.name.trim().to_string(),
        description: req.description.clone(),
        folder,
        engine_data_dir: data_dir_str,
        run_id: run_id.clone(),
        kind: "imported".to_string(),
        registered_at: now.clone(),
        updated_at: now,
        pdf_count: total_files,
        pdf_total_bytes: 0,
        source_folder_hash: None,
        notes: String::new(),
        relink_root: None,
        project_number: String::new(),
        discipline: String::new(),
        work_package: String::new(),
        client: String::new(),
        stage: String::new(),
        metadata_sources: Value::Null,
        cloud_authorized: false,
        cloud_authorized_run: None,
        cloud_authorized_fingerprint: None,
        ai_metadata_authorized_at: None,
        ai_metadata_scope: None,
        cloud_consent: None,
    };
    state.registry.upsert(project.clone())?;
    Ok(json!({
        "project": with_consent(project),
        "run_id": run_id,
        "files_copied": files_copied,
        "source": source.display().to_string(),
        "source_preserved": true,
    }))
}

/// Copy an existing project's engine data into the installed root, verify it,
/// and register it. Never modifies or removes the source. Any failure after the
/// copy removes only the incomplete copy created here.
#[tauri::command]
pub fn migrate_project(state: State<'_, AppState>, req: MigrateProjectReq) -> AppResult<Value> {
    if req.name.trim().is_empty() {
        return Err(AppError::InvalidProject(
            "nafn verkefnis má ekki vera tómt".into(),
        ));
    }
    let source_raw = Path::new(&req.source_engine_data_dir);
    if !source_raw.is_dir() {
        return Err(AppError::InvalidPath(format!(
            "gagnamappa fannst ekki: {}",
            req.source_engine_data_dir
        )));
    }
    let source = source_raw.canonicalize()?;
    // Fail closed if our own root cannot be resolved: containment must never be
    // decided against a non-canonical path (that would let the guards fail open).
    let our_root = std::fs::canonicalize(&state.engine_data_root).map_err(AppError::Io)?;

    let id = new_project_id();
    let dest = paths::project_engine_dir(&state.engine_data_root, &id);

    // Reject unsafe sources: inside our own root, an ancestor of our root, the
    // destination itself, or any overlap after canonicalization. This prevents a
    // recursive self-copy (for example a source of `%LOCALAPPDATA%`). The other
    // distribution's root is allowed here — copying from it is the supported
    // cross-distribution transfer; `import_project` refuses in-place registration.
    classify_migration_source(&source, &our_root, &dest).map_err(AppError::InvalidPath)?;

    if dest.exists() {
        return Err(AppError::InvalidPath(
            "áfangastaður er þegar til; ekkert var gert.".into(),
        ));
    }

    // The source must look like an engine project data directory (so an arbitrary
    // user directory is never copied) and must not contain junctions/symlinks
    // that could recurse or escape the permitted source boundary.
    if !looks_like_engine_project(&source) {
        return Err(AppError::InvalidProject(
            "valin mappa virðist ekki vera greiningargagnmappa (enginn \
             greiningargagnagrunnur fannst)."
                .into(),
        ));
    }
    if paths::tree_has_reparse_point(&source).unwrap_or(true) {
        return Err(AppError::InvalidPath(
            "gagnamappan inniheldur tengla (junction/symlink); ekki er flutt úr \
             slíkri möppu."
                .into(),
        ));
    }

    // Copy only; the source is never modified or removed.
    if let Err(err) = paths::copy_dir_all(&source, &dest) {
        let _ = std::fs::remove_dir_all(&dest);
        return Err(AppError::Io(err));
    }
    let files_copied = match verify_copy(&source, &dest) {
        Ok(n) => n,
        Err(err) => {
            let _ = std::fs::remove_dir_all(&dest);
            return Err(err);
        }
    };

    // Any failure after the copy must not leave an orphaned, unregistered copy.
    match finish_migration(&*state, &req, &id, &dest, &source, files_copied) {
        Ok(value) => Ok(value),
        Err(err) => {
            let _ = std::fs::remove_dir_all(&dest);
            Err(err)
        }
    }
}

#[tauri::command]
pub fn update_project(state: State<'_, AppState>, req: UpdateProjectReq) -> AppResult<Project> {
    let mut project = state.project(&req.id)?;
    if req.name.trim().is_empty() {
        return Err(AppError::InvalidProject(
            "nafn verkefnis má ekki vera tómt".into(),
        ));
    }
    project.name = req.name.trim().to_string();
    project.description = req.description;
    if let Some(v) = req.project_number {
        project.project_number = v.trim().to_string();
    }
    if let Some(v) = req.discipline {
        project.discipline = v.trim().to_string();
    }
    if let Some(v) = req.work_package {
        project.work_package = v.trim().to_string();
    }
    if let Some(v) = req.client {
        project.client = v.trim().to_string();
    }
    if let Some(v) = req.stage {
        project.stage = v.trim().to_string();
    }
    project.updated_at = now_iso();
    state.registry.upsert(project.clone())?;
    Ok(with_consent(project))
}

/// Remove a project from the application *without* touching any data on disk.
///
/// This is the non-destructive project-removal operation. It drops the registry
/// entry only: the engine database, its WAL/SHM sidecars, stored analysis tasks,
/// observations, findings, evidence images, caches and locally generated reports
/// are all preserved, and so are the original source PDFs. The project may be
/// re-imported later. It does **not** free disk space.
///
/// Removal is refused while an analysis for the project is active or durably
/// paused in this session (the engine must be stopped first), and while another
/// remove/delete for the same project is already in progress.
#[tauri::command]
pub fn remove_project(state: State<'_, AppState>, id: String) -> AppResult<bool> {
    // A forged/unknown id fails closed (the registration is the source of truth).
    state.project(&id)?;
    // Exclude a live/paused analysis and a concurrent remove/delete.
    let _guard = state.jobs.begin_exclusive(&id)?;
    state.registry.remove(&id)
}

/// Permanently delete a registered project's analysis data and registration.
///
/// This is the destructive operation. It removes the application-owned engine
/// data directory for the project (database, WAL/SHM sidecars, stored analysis,
/// evidence and caches) and then drops the registration. The original source
/// PDFs and every other registered project are preserved. The operation is
/// irreversible; see [`crate::deletion`] for the exact scope and safeguards.
#[tauri::command]
pub fn delete_project_data(state: State<'_, AppState>, id: String) -> AppResult<Value> {
    // Must be registered (never accept a path or an unregistered id).
    state.project(&id)?;
    // Exclude a live/paused analysis and a concurrent remove/delete, and make it
    // impossible for a new analysis to start while the directory is removed.
    let _guard = state.jobs.begin_exclusive(&id)?;
    let outcome = deletion::delete_registered_project(
        &state.registry,
        &state.app_data_dir,
        &state.engine_data_root,
        &id,
    )?;
    Ok(serde_json::to_value(outcome)?)
}

// ---------------------------------------------------------------------------
// Orphaned project data cleanup (Phase 10 addition)
//
// A project removed from the application keeps its engine data directory. This
// read-only scan lists the directories under the canonical engine data root that
// no registration points at, with engine-verified metadata; deletion is a
// separate, explicit, per-directory action. Nothing is ever deleted by scanning
// or at startup, and a registered project is never reported or selected.
// ---------------------------------------------------------------------------

/// Read-only scan for orphaned engine data directories.
///
/// Offloaded off the command thread (`spawn_blocking`): the scan probes the
/// engine once per candidate and must not block the UI while it runs. It opens
/// its own read-only [`Registry`] view so it needs no shared state across the
/// thread boundary; the authoritative mutation lock is only taken later, by
/// `delete_orphaned_project_data`.
#[tauri::command]
pub async fn scan_orphaned_projects(state: State<'_, AppState>) -> AppResult<Value> {
    let app_data_dir = state.app_data_dir.clone();
    let engine_root = state.engine_data_root.clone();
    let bridge = state.bridge()?;
    let scan = tauri::async_runtime::spawn_blocking(move || {
        let registry = Registry::new(&app_data_dir)?;
        orphans::scan(&registry, &bridge, &engine_root)
    })
    .await
    .map_err(|e| AppError::Message(format!("Leit að gömlum gögnum mistókst: {e}")))??;
    Ok(serde_json::to_value(scan)?)
}

#[tauri::command]
pub fn delete_orphaned_project_data(
    state: State<'_, AppState>,
    directory_name: String,
) -> AppResult<Value> {
    // Serialize duplicate cleanup of the same directory (and any start).
    let _guard = state.jobs.begin_exclusive(&directory_name)?;
    orphans::delete_orphaned(
        &state.registry,
        &state.app_data_dir,
        &state.engine_data_root,
        &state.bridge()?,
        &directory_name,
    )
}

#[tauri::command]
pub fn project_verify(state: State<'_, AppState>, id: String) -> AppResult<Value> {
    let mut project = state.project(&id)?;
    let folder = Path::new(&project.folder);
    let folder_exists = folder.is_dir();

    // Recovery: if Rust cannot see the engine data directory but a Store-Python
    // virtualized copy of it exists, copy that data into the canonical root and
    // re-point the project. The sandbox copy is left untouched (copy, never
    // move), so nothing is lost and the relocation is reported to the user.
    let mut recovered = false;
    let mut recovery_note: Option<String> = None;
    let engine_dir = PathBuf::from(&project.engine_data_dir);
    if !engine_dir.is_dir() {
        if let Some(sandbox) = paths::virtualized_candidates(&engine_dir).into_iter().next() {
            let target = paths::project_engine_dir(&state.engine_data_root, &project.id);
            if !target.exists() && paths::copy_dir_all(&sandbox, &target).is_ok() {
                project.engine_data_dir = target.display().to_string();
                project.updated_at = now_iso();
                state.registry.upsert(project.clone())?;
                recovered = true;
                recovery_note = Some(
                    "Gagnamöppu greiningarinnar fannst í sandkassa Python-túlkunnar og var \
                     afrituð yfir á staðlaða slóð. Frumgögnum var ekki breytt."
                        .to_string(),
                );
            }
        }
    }

    let bridge = state.bridge()?;
    let run = bridge.call(&[
        "run-status",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
    ]);
    Ok(json!({
        "project_id": project.id,
        "folder": project.folder,
        "folder_exists": folder_exists,
        "relink_root": project.relink_root,
        "engine_data_dir": project.engine_data_dir,
        "engine_data_dir_exists": Path::new(&project.engine_data_dir).is_dir(),
        "recovered": recovered,
        "recovery_note": recovery_note,
        "run": run.ok(),
    }))
}

/// Verify that a candidate folder still holds the registered drawings (by
/// content hash), then store it as the resolution root. Nothing is accepted
/// unless the engine confirms the bytes match.
#[tauri::command]
pub fn relink_project(
    state: State<'_, AppState>,
    project_id: String,
    folder: String,
) -> AppResult<Value> {
    let mut project = state.project(&project_id)?;
    let candidate = validate_folder(&folder)?;
    let bridge = state.bridge()?;
    let result = bridge.call(&[
        "verify-root",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--project-root",
        &candidate.display().to_string(),
    ])?;
    let ok_all = result
        .get("ok_all")
        .and_then(|v| v.as_bool())
        .unwrap_or(false);
    if !ok_all {
        return Err(AppError::InvalidPath(
            "mappan passar ekki við skráð auðkenni teikninganna. Ekkert var endurtengt."
                .into(),
        ));
    }
    project.relink_root = Some(candidate.display().to_string());
    project.updated_at = now_iso();
    state.registry.upsert(project)?;
    Ok(result)
}

#[tauri::command]
pub fn list_engine_runs(state: State<'_, AppState>, engine_data_dir: String) -> AppResult<Value> {
    let data_dir = Path::new(&engine_data_dir);
    if !data_dir.is_dir() {
        return Err(AppError::InvalidPath(format!(
            "gagnamappa fannst ekki: {engine_data_dir}"
        )));
    }
    // Distribution isolation: a frontend-supplied path is not a trust boundary.
    // The engine's `runs` command is currently read-only (it opens the database
    // in `mode=ro` and never migrates it), but this guard is defense in depth:
    // it keeps the import preview from reading (or, if the engine ever becomes
    // write-capable here, from creating) another distribution's data, matching
    // the invariant that a build never touches another distribution's root.
    for foreign in paths::foreign_roots() {
        if paths::resolves_within(data_dir, &foreign) {
            return Err(AppError::InvalidPath(
                "Gagnamappan er í gagnarót hinnar útgáfunnar og er ekki opnuð hér.".into(),
            ));
        }
    }
    state
        .bridge()?
        .call(&["runs", "--data-dir", &engine_data_dir])
}

#[tauri::command]
pub fn app_info(state: State<'_, AppState>) -> AppResult<Value> {
    let settings = state.settings.load()?;
    Ok(json!({
        "app_data_dir": state.app_data_dir.display().to_string(),
        "engine_data_root": state.engine_data_root.display().to_string(),
        "default_engine_data_dir": default_engine_data_dir(&state.engine_data_root),
        "settings": settings,
    }))
}

#[tauri::command]
pub fn reveal_folder(path: String) -> AppResult<()> {
    let p = Path::new(&path);
    if !p.is_dir() {
        return Err(AppError::InvalidPath(format!("mappa fannst ekki: {path}")));
    }
    #[cfg(windows)]
    {
        std::process::Command::new("explorer")
            .arg(p.as_os_str())
            .spawn()
            .map_err(|e| AppError::Message(format!("gat ekki opnað möppu: {e}")))?;
    }
    #[cfg(not(windows))]
    {
        let _ = p;
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// Contracts & evidence
// ---------------------------------------------------------------------------

#[tauri::command]
pub fn read_review_contract(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    let locale = state.locale();
    state.bridge()?.call(&[
        "review-contract",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--locale",
        &locale,
    ])
}

#[tauri::command]
pub fn read_drawing_evidence(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    state.bridge()?.call(&[
        "drawing-evidence",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
    ])
}

/// Grounded, read-only Icelandic question over the selected project's review.
///
/// The question is interpreted by the engine's explicit intent contract and
/// answered from the persisted `review_contract` projection. No model, provider,
/// network or write is involved. The caller cannot choose a run or database.
#[tauri::command]
pub async fn ask_review(
    state: State<'_, AppState>,
    project_id: String,
    question: String,
    context: Option<Value>,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    let bridge = state.bridge()?;
    let locale = state.locale();
    let data_dir = project.engine_data_dir.clone();
    let run_id = project.run_id.clone();
    let project_id = project.id.clone();
    // The optional selected-record reference may name a finding or comparison,
    // but it can never select another project or analysis run. The engine
    // revalidates the same identity against the contract it actually reads.
    let context_json = match context {
        Some(value) => {
            let object = value
                .as_object()
                .ok_or_else(|| AppError::Message("ógilt samhengisgagn".into()))?;
            let context_project = object
                .get("project_id")
                .and_then(Value::as_str)
                .unwrap_or_default();
            let context_run = object
                .get("run_id")
                .and_then(Value::as_str)
                .unwrap_or_default();
            if context_project != project_id {
                return Err(AppError::Message(
                    "samhengið tilheyrir ekki opnu verkefni".into(),
                ));
            }
            if context_run != run_id {
                return Err(AppError::Message(
                    "samhengið tilheyrir ekki gildandi greiningarkeyrslu".into(),
                ));
            }
            Some(serde_json::to_string(&value).map_err(|e| {
                AppError::Message(format!("ógilt samhengisgagn: {e}"))
            })?)
        }
        None => None,
    };
    let result = tauri::async_runtime::spawn_blocking(move || {
        let mut args: Vec<String> = vec![
            "review-assistant".to_string(),
            "--data-dir".to_string(),
            data_dir,
            "--run-id".to_string(),
            run_id,
            "--question".to_string(),
            question,
            "--project-id".to_string(),
            project_id,
            "--locale".to_string(),
            locale,
        ];
        if let Some(context_json) = context_json {
            args.push("--context-json".to_string());
            args.push(context_json);
        }
        let refs: Vec<&str> = args.iter().map(String::as_str).collect();
        bridge.call(&refs)
    })
    .await
    .map_err(|e| AppError::Message(format!("spjall við greiningarvél mistókst: {e}")))??;
    Ok(result)
}

/// The explicit supported-question contract (no project data is read).
#[tauri::command]
pub async fn review_assistant_info(state: State<'_, AppState>) -> AppResult<Value> {
    let bridge = state.bridge()?;
    let locale = state.locale();
    tauri::async_runtime::spawn_blocking(move || {
        bridge.call(&["review-assistant-info", "--locale", &locale])
    })
    .await
    .map_err(|e| AppError::Message(format!("spjallviðmót mistókst: {e}")))?
}

/// DEV-only general dimension-annotation evidence.
///
/// The production installed distribution refuses this command before the
/// bridge is spawned. The DEV qualification and portable builds pass the
/// explicit bridge gate; the bridge itself also refuses without it. This is a
/// read-only inspection surface: it never writes, migrates or calls a provider.
#[tauri::command]
pub fn read_dimension_annotations(
    state: State<'_, AppState>,
    project_id: String,
) -> AppResult<Value> {
    if paths::is_installed() || paths::is_installed_pilot() {
        return Err(AppError::Message(
            "Greining á víddarmerkingu er aðeins í DEV-útgáfu.".into(),
        ));
    }
    let project = state.project(&project_id)?;
    state.bridge()?.call(&[
        "dimension-annotations",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--dev-inspection",
    ])
}

/// DEV-only printed view-to-view reference evidence (Phase 20).
///
/// Read-only: admitted printed callout -> unique target view links, plus the
/// grouped drawing-set reference review and a bounded refusal summary.
///
/// Phase 23 promotes this accepted read-only projection to the installed MAIN
/// release. It never writes a comparison, never changes Findings and never calls
/// a provider; the bridge independently enforces the read-only contract.
#[tauri::command]
pub fn read_view_references(
    state: State<'_, AppState>,
    project_id: String,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    state.bridge()?.call(&[
        "view-references",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
    ])
}

// ---------------------------------------------------------------------------
// Human review (Phase 5C)
//
// The frontend may name a project, a finding kind, a finding id, a status, an
// explanation and an expected revision. It may NOT name a path, a run id, an
// SQL statement or a reviewer identity: the run and data directory come from the
// registered project, and the reviewer identity is derived server-side by the
// engine. Every write is validated here *and* revalidated in the engine.
// ---------------------------------------------------------------------------

/// The only finding kinds the review workflow accepts.
const REVIEW_KINDS: [&str; 2] = ["phase3_finding", "visual_finding"];

/// The only review statuses the workflow accepts (engine vocabulary).
const REVIEW_STATUSES: [&str; 6] = [
    "unreviewed", "open", "accepted", "rejected", "resolved", "deferred",
];

/// Maximum length of a human explanation (matches the engine bound).
const REVIEW_NOTE_MAX_CHARS: usize = 4000;

/// Maximum number of findings in one bulk reviewer action (matches the engine).
const MAX_BULK_REVIEW_ITEMS: usize = 1000;

/// One explicitly identified finding in a bulk reviewer action.
#[derive(Debug, Clone, Deserialize)]
pub struct BulkReviewItem {
    pub kind: String,
    pub finding_id: i64,
    #[serde(default)]
    pub expected_revision: Option<i64>,
}

/// Validate a human review request before any process is spawned.
///
/// This is a pure function so it can be unit-tested without a running app.
pub fn validate_review_request(
    kind: &str,
    finding_id: i64,
    status: &str,
    note: Option<&str>,
    expected_revision: Option<i64>,
) -> AppResult<()> {
    if !REVIEW_KINDS.contains(&kind) {
        return Err(AppError::Message(format!(
            "óþekkt tegund athugasemdar: {kind}"
        )));
    }
    if finding_id <= 0 {
        return Err(AppError::Message(
            "auðkenni athugasemdar verður að vera jákvæð heiltala".into(),
        ));
    }
    if !REVIEW_STATUSES.contains(&status) {
        return Err(AppError::Message(format!(
            "óþekkt yfirferðarstaða: {status}"
        )));
    }
    if let Some(note) = note {
        if note.chars().count() > REVIEW_NOTE_MAX_CHARS {
            return Err(AppError::Message(format!(
                "skýring er of löng (hámark {REVIEW_NOTE_MAX_CHARS} stafir)"
            )));
        }
    }
    if let Some(revision) = expected_revision {
        if revision < 0 {
            return Err(AppError::Message(
                "endurskoðunarnúmer má ekki vera neikvætt".into(),
            ));
        }
    }
    Ok(())
}

/// Validate a bulk reviewer request before any process or file is created.
///
/// Every item is checked with the same single-review validator, duplicate
/// `(kind, id)` pairs are refused, and the batch is bounded. The authoritative
/// run id and reviewer identity still come from the registered project and the
/// engine, never from the frontend.
pub fn validate_bulk_review_request(
    status: &str,
    note: Option<&str>,
    items: &[BulkReviewItem],
) -> AppResult<()> {
    if items.is_empty() {
        return Err(AppError::Message("engin athugasemd valin".into()));
    }
    if items.len() > MAX_BULK_REVIEW_ITEMS {
        return Err(AppError::Message(format!(
            "of margar athugasemdir í einni aðgerð (hámark {MAX_BULK_REVIEW_ITEMS})"
        )));
    }
    if let Some(note) = note {
        if note.chars().count() > REVIEW_NOTE_MAX_CHARS {
            return Err(AppError::Message(format!(
                "skýring er of löng (hámark {REVIEW_NOTE_MAX_CHARS} stafir)"
            )));
        }
    }
    let mut seen: HashSet<(String, i64)> = HashSet::new();
    for item in items {
        validate_review_request(
            &item.kind,
            item.finding_id,
            status,
            None,
            item.expected_revision,
        )?;
        if !seen.insert((item.kind.clone(), item.finding_id)) {
            return Err(AppError::Message(format!(
                "athugasemd er tvítekin í lotunni: {} {}",
                item.kind, item.finding_id
            )));
        }
    }
    Ok(())
}

/// A unique request file owned by this process. Dropping it removes the file.
struct BulkReviewRequestFile {
    path: PathBuf,
}

impl Drop for BulkReviewRequestFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

static BULK_REQUEST_SEQ: AtomicU64 = AtomicU64::new(0);

fn write_bulk_review_request(
    items: &[BulkReviewItem],
) -> AppResult<BulkReviewRequestFile> {
    let seq = BULK_REQUEST_SEQ.fetch_add(1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!(
        "bim-bulk-review-{}-{}.json",
        std::process::id(),
        seq
    ));
    let payload = json!({
        "items": items
            .iter()
            .map(|item| json!({
                "kind": item.kind,
                "finding_id": item.finding_id,
                "expected_revision": item.expected_revision,
            }))
            .collect::<Vec<_>>()
    });
    let text = serde_json::to_string(&payload)
        .map_err(|e| AppError::Message(format!("gat ekki útbúið lotubeiðni: {e}")))?;
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|e| AppError::Message(format!("gat ekki búið til beiðniskrá: {e}")))?;
    file.write_all(text.as_bytes())
        .map_err(|e| AppError::Message(format!("gat ekki skrifað beiðniskrá: {e}")))?;
    file.flush()
        .map_err(|e| AppError::Message(format!("gat ekki skrifað beiðniskrá: {e}")))?;
    drop(file);
    Ok(BulkReviewRequestFile { path })
}

/// Persist one validated, audited human review decision for a finding.
#[tauri::command]
pub fn review_finding(
    state: State<'_, AppState>,
    project_id: String,
    kind: String,
    finding_id: i64,
    status: String,
    note: Option<String>,
    expected_revision: Option<i64>,
) -> AppResult<Value> {
    validate_review_request(&kind, finding_id, &status, note.as_deref(), expected_revision)?;
    // The project must be registered; its run id and data directory are the
    // authoritative scope, never a frontend-supplied value.
    let project = state.project(&project_id)?;

    let visual = kind == "visual_finding";
    let mut args: Vec<String> = vec![
        if visual { "review-visual-finding" } else { "review-finding" }.to_string(),
        "--data-dir".to_string(),
        project.engine_data_dir.clone(),
        "--run-id".to_string(),
        project.run_id.clone(),
        if visual { "--visual-finding-id" } else { "--finding-id" }.to_string(),
        finding_id.to_string(),
        "--status".to_string(),
        status.clone(),
    ];
    if let Some(raw) = note {
        let trimmed = raw.trim();
        if !trimmed.is_empty() {
            args.push("--note".to_string());
            args.push(trimmed.to_string());
        }
    }
    if let Some(revision) = expected_revision {
        args.push("--expected-revision".to_string());
        args.push(revision.to_string());
    }
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    state.bridge()?.call(&refs)
}

/// Apply one validated reviewer decision to explicitly identified findings.
///
/// This remains the Phase 5C review service: each finding is revalidated
/// against the project's authoritative run, its own expected revision and the
/// allowed transition table. The engine applies the batch in one SQLite
/// transaction and appends an independent audit event per changed finding.
#[tauri::command]
pub fn review_findings_bulk(
    state: State<'_, AppState>,
    project_id: String,
    status: String,
    note: Option<String>,
    items: Vec<BulkReviewItem>,
) -> AppResult<Value> {
    validate_bulk_review_request(&status, note.as_deref(), &items)?;
    let project = state.project(&project_id)?;
    let request = write_bulk_review_request(&items)?;
    let request_path = request.path.to_string_lossy().into_owned();
    let note_value = note
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty());

    let mut args: Vec<String> = vec![
        "review-findings-bulk".to_string(),
        "--data-dir".to_string(),
        project.engine_data_dir.clone(),
        "--run-id".to_string(),
        project.run_id.clone(),
        "--status".to_string(),
        status.clone(),
        "--request-file".to_string(),
        request_path,
    ];
    if let Some(value) = note_value {
        args.push("--note".to_string());
        args.push(value.to_string());
    }
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    state.bridge()?.call(&refs)
}

/// Read the complete, append-only human review history for one finding.
#[tauri::command]
pub fn review_history(
    state: State<'_, AppState>,
    project_id: String,
    kind: String,
    finding_id: i64,
) -> AppResult<Value> {
    if !REVIEW_KINDS.contains(&kind.as_str()) {
        return Err(AppError::Message(format!(
            "óþekkt tegund athugasemdar: {kind}"
        )));
    }
    if finding_id <= 0 {
        return Err(AppError::Message(
            "auðkenni athugasemdar verður að vera jákvæð heiltala".into(),
        ));
    }
    let project = state.project(&project_id)?;
    let bridge_kind = if kind == "visual_finding" { "visual" } else { "phase3" };
    let finding = finding_id.to_string();
    state.bridge()?.call(&[
        "review-history",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--kind",
        bridge_kind,
        "--finding-id",
        &finding,
    ])
}

// ---------------------------------------------------------------------------
// G5A in-app technical-drafter qualification
//
// This is deliberately separate from Phase 5C finding review. The frontend can
// name a registered project, a G5 task and a record kind; it cannot name a run
// id, a reviewer identity, a decision path or a database. The sidecar is an
// append-only JSONL file owned by this application, never the review database.
// ---------------------------------------------------------------------------

const QUALIFICATION_SYNTHETIC_ENV: &str = "BIM_QUALIFICATION_SYNTHETIC";
const MAX_QUALIFICATION_REQUEST_BYTES: usize = 64 * 1024;

/// The pilot workflow is a development/qualification capability. The installed
/// release build must refuse it even if a caller reaches the IPC command
/// directly, not merely hide the nav item.
fn qualification_available() -> AppResult<()> {
    if paths::is_installed() {
        return Err(AppError::Message(
            "Þátttökumat er ekki virkt í uppsettu útgáfunni; notaðu einangraða þróunarútgáfu."
                .into(),
        ));
    }
    Ok(())
}

fn qualification_synthetic_test() -> bool {
    std::env::var(QUALIFICATION_SYNTHETIC_ENV)
        .map(|value| {
            matches!(
                value.trim().to_ascii_lowercase().as_str(),
                "1" | "true" | "yes" | "on"
            )
        })
        .unwrap_or(false)
}

fn qualification_dir(state: &AppState) -> PathBuf {
    state.app_data_dir.join("qualification")
}

fn qualification_project_token(project: &Project) -> String {
    project
        .id
        .chars()
        .map(|ch| {
            if ch.is_ascii_alphanumeric() || ch == '-' || ch == '_' {
                ch
            } else {
                '_'
            }
        })
        .collect()
}

fn qualification_decisions_path(state: &AppState, project: &Project) -> PathBuf {
    qualification_dir(state).join(format!("{}.jsonl", qualification_project_token(project)))
}

/// Validate one G5 task id (`G5-Q1`..`G5-Q6` or `G5-T1`..`G5-T6`).
pub fn validate_qualification_task(task_id: &str) -> AppResult<()> {
    let Some(suffix) = task_id.strip_prefix("G5-") else {
        return Err(AppError::Message(format!(
            "óþekkt þátttökuverkefni: {task_id}"
        )));
    };
    let bytes = suffix.as_bytes();
    if bytes.len() != 2
        || !matches!(bytes[0], b'Q' | b'T')
        || !(b'1'..=b'6').contains(&bytes[1])
    {
        return Err(AppError::Message(format!(
            "óþekkt þátttökuverkefni: {task_id}"
        )));
    }
    Ok(())
}

fn qualification_command(record_kind: &str) -> AppResult<&'static str> {
    match record_kind {
        "draft" => Ok("qualification-draft"),
        "decision" => Ok("qualification-record"),
        "trial" => Ok("qualification-trial"),
        other => Err(AppError::Message(format!(
            "óþekkt tegund þátttökuskráningar: {other}"
        ))),
    }
}

fn qualification_task_kind_matches(task_id: &str, record_kind: &str) -> AppResult<()> {
    let is_trial = task_id.as_bytes().get(3) == Some(&b'T');
    match (record_kind, is_trial) {
        ("trial", true) => Ok(()),
        ("trial", false) => Err(AppError::Message(
            "mæling verður að nota G5-T verkefni".into(),
        )),
        ("decision", true) => Err(AppError::Message(
            "ákvörðun verður að nota G5-Q verkefni".into(),
        )),
        // A draft may describe either a pending decision (G5-Q) or a pending
        // manual/assisted measurement (G5-T).
        _ => Ok(()),
    }
}

/// A unique qualification request file owned by this process.
struct QualificationRequestFile {
    path: PathBuf,
}

impl Drop for QualificationRequestFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

static QUALIFICATION_REQUEST_SEQ: AtomicU64 = AtomicU64::new(0);

fn write_qualification_request(payload: &Value) -> AppResult<QualificationRequestFile> {
    let text = serde_json::to_string(payload)
        .map_err(|e| AppError::Message(format!("gat ekki útbúið þátttökubeiðni: {e}")))?;
    if text.len() > MAX_QUALIFICATION_REQUEST_BYTES {
        return Err(AppError::Message(format!(
            "þátttökubeiðni er of stór (hámark {MAX_QUALIFICATION_REQUEST_BYTES} bæti)"
        )));
    }
    let seq = QUALIFICATION_REQUEST_SEQ.fetch_add(1, Ordering::Relaxed);
    let path = std::env::temp_dir().join(format!(
        "bim-qualification-{}-{}.json",
        std::process::id(),
        seq
    ));
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|e| AppError::Message(format!("gat ekki búið til beiðniskrá: {e}")))?;
    file.write_all(text.as_bytes())
        .map_err(|e| AppError::Message(format!("gat ekki skrifað beiðniskrá: {e}")))?;
    file.flush()
        .map_err(|e| AppError::Message(format!("gat ekki skrifað beiðniskrá: {e}")))?;
    drop(file);
    Ok(QualificationRequestFile { path })
}

/// Whether the in-app qualification workflow is available in this build.
///
/// The release installed distribution deliberately hides it. The portable
/// source application, the isolated DEV qualification distribution and the
/// separately identified PILOT technical-drafter distribution expose it; the
/// pilot identity is what a real drafter runs without development tools.
#[tauri::command]
pub fn qualification_capability() -> AppResult<Value> {
    let available = !paths::is_installed();
    Ok(json!({
        "available": available,
        "distribution": paths::current_distribution().as_str(),
        "pilot": paths::is_installed_pilot(),
        "synthetic_test": qualification_synthetic_test(),
        "attribution": "self_declared",
        "reason_is": if available {
            Value::Null
        } else {
            Value::String(
                "Þátttökumat er ekki virkt í uppsettu útgáfunni; notaðu einangraða þróunarútgáfu.".into()
            )
        },
        "note_is": (
            "Þátttökumat er aðskilið frá venjulegri yfirferð athugasemda. \
             Ákvarðanir eru vistaðar í viðbótarskrá, ekki í gagnagrunninum."
        ),
    }))
}

#[tauri::command]
pub fn qualification_package(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    qualification_available()?;
    let project = state.project(&project_id)?;
    if project.run_id.trim().is_empty() {
        return Err(AppError::Message(
            "verkefnið hefur enga greiningu; keyrðu yfirferð fyrst".into(),
        ));
    }
    let decisions = qualification_decisions_path(&state, &project);
    let decisions = decisions.to_string_lossy().into_owned();
    state.bridge()?.call(&[
        "qualification-package",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--decisions",
        &decisions,
    ])
}

#[tauri::command]
pub fn qualification_interpretation(
    state: State<'_, AppState>,
    project_id: String,
    task_id: String,
) -> AppResult<Value> {
    qualification_available()?;
    validate_qualification_task(&task_id)?;
    if task_id.as_bytes().get(3) != Some(&b'Q') {
        return Err(AppError::Message(
            "túlkun á aðeins við G5-Q verkefni".into(),
        ));
    }
    let project = state.project(&project_id)?;
    state.bridge()?.call(&[
        "qualification-interpretation",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--task",
        &task_id,
    ])
}

#[tauri::command]
pub fn qualification_save(
    state: State<'_, AppState>,
    project_id: String,
    task_id: String,
    record_kind: String,
    payload: Value,
) -> AppResult<Value> {
    qualification_available()?;
    validate_qualification_task(&task_id)?;
    qualification_task_kind_matches(&task_id, &record_kind)?;
    let command = qualification_command(&record_kind)?;
    let project = state.project(&project_id)?;
    if project.run_id.trim().is_empty() {
        return Err(AppError::Message(
            "verkefnið hefur enga greiningu; keyrðið yfirferð fyrst".into(),
        ));
    }

    // The frontend can only describe a record for the project's authoritative
    // run. A stale Results page cannot write into a newly started run.
    let mut object = payload
        .as_object()
        .cloned()
        .ok_or_else(|| AppError::Message("ógild þátttökubeiðni".into()))?;
    if let Some(claimed_run) = object.get("run_id").and_then(Value::as_str) {
        if claimed_run != project.run_id {
            return Err(AppError::Message(
                "beiðnin tilheyrir annarri greiningu en þeirri sem er opnuð".into(),
            ));
        }
    }
    object.insert("run_id".into(), Value::String(project.run_id.clone()));
    let request = write_qualification_request(&Value::Object(object))?;
    let request_path = request.path.to_string_lossy().into_owned();
    let decisions = qualification_decisions_path(&state, &project);
    let decisions = decisions.to_string_lossy().into_owned();

    let mut args: Vec<String> = vec![
        command.to_string(),
        "--data-dir".to_string(),
        project.engine_data_dir.clone(),
        "--run-id".to_string(),
        project.run_id.clone(),
        "--task".to_string(),
        task_id,
        "--decisions".to_string(),
        decisions,
        "--input-file".to_string(),
        request_path,
    ];
    if qualification_synthetic_test() {
        args.push("--synthetic-test".to_string());
    }
    let refs: Vec<&str> = args.iter().map(String::as_str).collect();
    state.bridge()?.call(&refs)
}

#[tauri::command]
pub fn qualification_export(
    state: State<'_, AppState>,
    project_id: String,
) -> AppResult<Value> {
    qualification_available()?;
    let project = state.project(&project_id)?;
    let decisions = qualification_decisions_path(&state, &project);
    let decisions = decisions.to_string_lossy().into_owned();
    let out = qualification_dir(&state)
        .join(format!("{}-summary.json", qualification_project_token(&project)));
    let out = out.to_string_lossy().into_owned();
    let mut result = state.bridge()?.call(&[
        "qualification-export",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--decisions",
        &decisions,
        "--out",
        &out,
    ])?;
    if let Some(object) = result.as_object_mut() {
        object.insert("out_dir".into(), Value::String(
            qualification_dir(&state).to_string_lossy().into_owned(),
        ));
    }
    Ok(result)
}

fn resolve_file_args(project: &Project, rel_path: &str) -> Vec<String> {
    let mut args: Vec<String> = vec![
        "resolve-file".into(),
        "--data-dir".into(),
        project.engine_data_dir.clone(),
        "--run-id".into(),
        project.run_id.clone(),
        "--rel-path".into(),
        rel_path.to_string(),
    ];
    if let Some(root) = project_root_override(project) {
        args.push("--project-root".into());
        args.push(root);
    }
    args
}

#[tauri::command]
pub fn resolve_source(
    state: State<'_, AppState>,
    project_id: String,
    rel_path: String,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    let args = resolve_file_args(&project, &rel_path);
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    state.bridge()?.call(&refs)
}

fn resolve_error_icelandic(status: &str, detail: &str) -> String {
    match status {
        "missing" => format!(
            "Teikningin fannst ekki á skráðri slóð. Hún gæti hafa verið flutt. ({detail})"
        ),
        "mismatch" => format!(
            "Innihald teikningarinnar passar ekki við skráð auðkenni; hún hefur breyst. ({detail})"
        ),
        "rejected" => format!("Slóð var hafnað af öryggisástæðum. ({detail})"),
        _ => format!("Teikning er ekki aðgengileg. ({detail})"),
    }
}

/// Read the raw bytes of an identity-verified source PDF.
///
/// The path is resolved (and the content hash re-verified) by the engine's safe
/// resolver before any bytes are read. The frontend never supplies a path that
/// is opened directly.
#[tauri::command]
pub fn read_source_pdf(
    state: State<'_, AppState>,
    project_id: String,
    rel_path: String,
) -> AppResult<tauri::ipc::Response> {
    let project = state.project(&project_id)?;
    let args = resolve_file_args(&project, &rel_path);
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    let resolved = state.bridge()?.call(&refs)?;
    let status = resolved
        .get("status")
        .and_then(|v| v.as_str())
        .unwrap_or("");
    if status != "resolved" && status != "relinked" {
        let detail = resolved.get("detail").and_then(|v| v.as_str()).unwrap_or("");
        return Err(AppError::FileUnavailable(resolve_error_icelandic(
            status, detail,
        )));
    }
    let abs = resolved
        .get("abs_path")
        .and_then(|v| v.as_str())
        .ok_or_else(|| AppError::FileUnavailable("engin slóð skilaðist".into()))?;
    let bytes = std::fs::read(abs)
        .map_err(|e| AppError::FileUnavailable(format!("gat ekki lesið teikningu: {e}")))?;
    Ok(tauri::ipc::Response::new(bytes))
}

// ---------------------------------------------------------------------------
// Analysis
// ---------------------------------------------------------------------------

#[tauri::command]
pub fn run_status(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    state.bridge()?.call_with_timeout(
        &[
            "run-status",
            "--data-dir",
            &project.engine_data_dir,
            "--run-id",
            &project.run_id,
        ],
        Duration::from_secs(60),
        "run-status",
    )
}

/// Report local pinned OCR readiness for a project (no inference, no provider,
/// no database write). The installed/frozen build reports its build gate
/// honestly; the UI must show the limitation instead of pretending OCR ran.
#[tauri::command]
pub fn ocr_status(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    state.bridge()?.call_with_timeout(
        &[
            "ocr-status",
            "--data-dir",
            &project.engine_data_dir,
            "--offline-full-review",
        ],
        Duration::from_secs(60),
        "ocr-status",
    )
}

/// Readiness of every local analysis service (PDF reader, geometry, raster stack,
/// OCR, raster dimension apparatus, local VLM) from real probes: no inference, no
/// provider, no database write. The external AI provider is not part of this report.
#[tauri::command]
pub fn services_status(state: State<'_, AppState>, project_id: Option<String>) -> AppResult<Value> {
    let data_dir = match project_id {
        Some(id) => state.project(&id)?.engine_data_dir.clone(),
        None => state.engine_data_root.display().to_string(),
    };
    state.bridge()?.call_with_timeout(
        &[
            "services-status",
            "--data-dir",
            &data_dir,
            "--offline-full-review",
        ],
        Duration::from_secs(60),
        "services-status",
    )
}

#[derive(Debug, Deserialize)]
pub struct StartAnalysisReq {
    pub project_id: String,
    pub level: String,
    /// Whether the user explicitly requested external (cloud) processing for
    /// this run. Ignored unless a matching project authorization is recorded.
    #[serde(default)]
    pub cloud: bool,
    /// Explicit new-run vs resume decision. When true the visual step reuses
    /// the latest compatible persisted visual run instead of planning a new
    /// one. Defaults to false so a normal start never silently reuses prior
    /// work.
    #[serde(default)]
    pub resume: bool,
    #[serde(default)]
    pub provider: Option<String>,
    #[serde(default)]
    pub max_requests: Option<u32>,
    #[serde(default)]
    pub max_cost: Option<f64>,
    /// Bounded visual concurrency. Omitted = the benchmark-selected production
    /// default; `1` = the deterministic serial baseline / safe fallback.
    #[serde(default)]
    pub concurrency: Option<u32>,
    /// Explicit analysis mode for a **new** run. Omitted/`"v1"` = the shipped V1
    /// pipeline (default). `"v2_engineering"` selects the opt-in, DEV-only
    /// integrated V2 engineering review; it is refused unless the DEV runtime is
    /// enabled in this process (`BIM_V2_DEV=1`) and the level is `heild`.
    #[serde(default)]
    pub analysis_mode: Option<String>,
    /// Explicit canonical full offline engineering review. Only valid for the
    /// `heild` level with `analysis_mode = "v2_engineering"`. Enables the
    /// accepted V1 native comparison and local OCR-assisted evidence path; it
    /// never selects or implies a cloud provider.
    #[serde(default)]
    pub offline_full_review: Option<bool>,
    /// Explicit typed local-OCR request. Only valid together with
    /// `offline_full_review`; the engine still refuses OCR in a frozen build
    /// without the qualification marker.
    #[serde(default)]
    pub ocr: Option<bool>,
}

/// Validate the explicit Core 2 offline-review request before any child process
/// starts. The Python bridge remains authoritative for build/OCR gates; this
/// only prevents a caller from smuggling OCR or an offline profile into a level
/// that cannot honour it.
fn validate_offline_review_request(
    level: &str,
    is_v2: bool,
    offline_full_review: bool,
    offline_ocr: bool,
) -> Result<(), String> {
    if offline_full_review && (!is_v2 || level != "heild") {
        return Err(
            "Ótengd heildaryfirferð krefst heildarstigs og innbyggðs \
             verkfræðihams."
                .into(),
        );
    }
    if offline_ocr && !offline_full_review {
        return Err(
            "Staðbundin OCR er aðeins í boði innan ótengdrar heildaryfirferðar."
                .into(),
        );
    }
    Ok(())
}

/// Resolve the source collection a deliberate fresh review must scan.
///
/// `relink_root` is the operator-confirmed location of a moved collection; it
/// is already the authority for content-bound consent. Otherwise the registered
/// folder is used. The engine still owns discovery and hashing.
fn fresh_review_source_root(project: &Project) -> String {
    project
        .relink_root
        .as_deref()
        .filter(|root| !root.trim().is_empty())
        .unwrap_or(&project.folder)
        .to_string()
}

/// Transition a project to a *fresh* run when the registered source bytes have
/// deliberately changed.
///
/// Resume must keep failing closed on a changed manifest. A fresh Full Review,
/// in contrast, is allowed to start a new immutable run under the same project
/// identity: the old run, its findings, comparisons, evidence and human review
/// remain untouched history. The registry is updated only after discovery has
/// durably registered the new manifest and computed its fingerprint.
fn prepare_fresh_review_run(
    state: &AppState,
    project: &Project,
) -> AppResult<Project> {
    if project.run_id.trim().is_empty() {
        return Err(AppError::Message(
            "Verkefnið hefur enga skráða greiningu; endurskráðu teikningasafnið."
                .into(),
        ));
    }
    let probe = state.bridge()?.call_with_timeout(
        &[
            "run-source-status",
            "--data-dir",
            &project.engine_data_dir,
            "--run-id",
            &project.run_id,
        ],
        Duration::from_secs(600),
        "run-source-status",
    )?;
    let status = probe
        .get("status")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    match status.as_str() {
        "current" => Ok(project.clone()),
        "changed" => {
            let source_root = fresh_review_source_root(project);
            let notes = format!(
                "Fresh review after verified source change; previous_run={}",
                project.run_id
            );
            let scan = state.bridge()?.call_with_timeout(
                &[
                    "scan",
                    "--data-dir",
                    &project.engine_data_dir,
                    "--source",
                    &source_root,
                    "--notes",
                    &notes,
                ],
                Duration::from_secs(900),
                "fresh-review-scan",
            )?;
            let new_run_id = scan
                .get("run_id")
                .and_then(Value::as_str)
                .filter(|value| !value.trim().is_empty())
                .ok_or_else(|| {
                    AppError::Message(
                        "Ný endurgreining var ekki skráð með auðkenni; verkefninu \
                         var ekki breytt."
                            .into(),
                    )
                })?
                .to_string();
            let mut updated = project.clone();
            updated.run_id = new_run_id;
            updated.source_folder_hash = scan
                .get("source_root_hash")
                .and_then(Value::as_str)
                .map(String::from)
                .or_else(|| project.source_folder_hash.clone());
            if let Some(total) = scan.get("total_files").and_then(Value::as_u64) {
                updated.pdf_count = total;
            }
            if let Some(total) = scan.get("total_bytes").and_then(Value::as_u64) {
                updated.pdf_total_bytes = total;
            }
            updated.updated_at = now_iso();
            state.registry.upsert(updated.clone())?;
            Ok(updated)
        }
        "missing" => Err(AppError::Message(
            "Upprunateikning sem greiningin byggir á er horfin. Settu hana aftur \
             á sinn stað áður en ný heildaryfirferð er keyrð."
                .into(),
        )),
        "unreadable" => Err(AppError::Message(
            "Ekki er hægt að lesa allar upprunateikningar í núverandi stöðu. \
             Lagfærðu aðganginn áður en ný heildaryfirferð er keyrð."
                .into(),
        )),
        "unavailable" => Err(AppError::Message(
            "Upprunamappa greiningarinnar er ekki aðgengileg. Endurheimtu aðgang \
             áður en ný heildaryfirferð er keyrð."
                .into(),
        )),
        other => Err(AppError::Message(format!(
            "Óvænt staða upprunaskrár ({other}); verkefninu var ekki breytt."
        ))),
    }
}

#[tauri::command]
pub fn start_analysis(
    state: State<'_, AppState>,
    req: StartAnalysisReq,
) -> AppResult<JobState> {
    // Serialize admission of a fresh run so the registry can never be pointed
    // at a new run whose job was rejected by a concurrent start.
    let _transition = state
        .start_transition
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner());
    let mut project = state.project(&req.project_id)?;
    if state.jobs.is_active(&req.project_id) {
        return Err(AppError::Message(
            "Greining er þegar í gangi fyrir þetta verkefni.".into(),
        ));
    }
    // Resolve the explicit analysis mode up front and fail closed when it is not
    // usable in this process. Only the V2 engineering mode is a non-default
    // selection; everything else stays the shipped V1 pipeline.
    let analysis_mode = normalize_analysis_mode(req.analysis_mode.as_deref())?;
    let is_v2 = analysis_mode == "v2_engineering";
    // The V2 engineering mode runs a live external analysis only when the caller
    // requested cloud processing *and* the operator granted an explicit,
    // content-bound consent for this project.
    let live_v2 = is_v2 && req.level == "heild" && req.cloud;
    // Core 2: the canonical full offline review is an explicit typed decision.
    // It enables local deterministic V1 comparison and local OCR, and must never
    // be smuggled in by a bare level name or inherited environment variable.
    let offline_full_review = req.offline_full_review.unwrap_or(false);
    let offline_ocr = req.ocr.unwrap_or(offline_full_review);
    validate_offline_review_request(
        req.level.as_str(),
        is_v2,
        offline_full_review,
        offline_ocr,
    )
    .map_err(AppError::Message)?;
    if is_v2 {
        if req.level != "heild" {
            return Err(AppError::Message(
                "V2-stilltur greiningarhamur er aðeins í boði fyrir heildargreiningu."
                    .into(),
            ));
        }
        // The installed release enables the production runtime for its own
        // engine child; a development process must opt in explicitly. The engine
        // independently enforces the same gate and confines the data root.
        if !v2_runtime_available() {
            return Err(AppError::Message(
                "V2-stilltur greiningarhamur er ekki virkur í þessari uppsetningu."
                    .into(),
            ));
        }
        // The installed release is confined to the canonical production data
        // root; the isolated qualification distribution is confined to its own
        // resolved engine root (which may be an explicit disposable override).
        // Refuse before the job starts, so extract/index/detect cannot write into
        // an imported/relinked project outside that root before the engine's V2
        // authorization would run.
        if crate::paths::is_installed() || crate::paths::is_installed_pilot() {
            let within = crate::paths::v2_allowed_root()
                .map(|root| {
                    crate::paths::path_within(
                        Path::new(&project.engine_data_dir),
                        &root,
                    )
                })
                .unwrap_or(false);
            if !within {
                return Err(AppError::Message(
                    "V2-greining má aðeins keyra í gagnarót þeirrar uppsetningar \
                     sem er í notkun. Flytja þarf verkefnið inn í hana áður en \
                     heildaryfirferð er keyrð."
                        .into(),
                ));
            }
        } else if crate::paths::is_installed_dev() {
            if !crate::paths::path_within(
                Path::new(&project.engine_data_dir),
                &state.engine_data_root,
            ) {
                return Err(AppError::Message(
                    "V2-greining í prófunarútgáfunni má aðeins keyra í gagnarót \
                     hennar sjálfrar. Flytja þarf verkefnið inn í hana áður en \
                     heildaryfirferð er keyrð."
                        .into(),
                ));
            }
        }
    }
    if live_v2 {
        // Fail closed: a live V2 analysis requires a recorded, content-bound
        // consent for the *current registered content* — never merely the
        // presence of an API key. A changed collection is stale and must be
        // re-authorized; the engine independently re-verifies the source bytes
        // before any transmission.
        let current = cloud_content_fingerprint(&project);
        match state.v2_consents.state(&project.id, &current) {
            crate::v2_consent::V2LiveConsentState::Authorized => {}
            crate::v2_consent::V2LiveConsentState::Stale => {
                return Err(AppError::Message(
                    "Skráðar teikningar hafa breyst frá því heimild fyrir lifandi V2-\
                     greiningu var veitt. Staðfestu heimild að nýju áður en keyrt er."
                        .into(),
                ));
            }
            crate::v2_consent::V2LiveConsentState::Required => {
                return Err(AppError::Message(
                    "Heimild fyrir lifandi V2-greiningu (utanaðkomandi DeepSeek-vinnslu) \
                     hefur ekki verið staðfest fyrir þetta teikningasafn. Staðfestu \
                     heimild áður en keyrt er; API-lykill einn og sér er ekki heimild."
                        .into(),
                ));
            }
        }
        // A credential must exist; the engine fails closed without one, but a
        // clear early message is friendlier than a late engine refusal.
        let store = CredentialStore::new(&state.app_data_dir)?;
        if store.resolve()?.value.is_none() {
            return Err(AppError::Message(
                "Enginn DeepSeek-lykill er tiltækur. Vistaðu lykil í Stillingum áður en \
                 lifandi V2-greining er keyrð."
                    .into(),
            ));
        }
    }
    // Only a *live* visual pass (V1 cloud that passes the consent check below, or
    // the authorized live V2 mode) carries the resolved credential. EV-15B-7: a
    // "heild" request that is not a cloud request (the local full review, a V1 run
    // without cloud) never receives the key, so a saved key cannot influence a
    // local analysis in any way; deterministic levels and the mock/offline V2
    // path never receive it either.
    let bridge = if live_v2 || (req.level == "heild" && !is_v2 && req.cloud) {
        state.ai_bridge()?
    } else {
        state.bridge()?
    };
    // The content-bound live consent document travels in the child environment.
    let live_consent_json = if live_v2 {
        let record = state.v2_consents.find(&project.id).ok_or_else(|| {
            AppError::Message(
                "Heimild fyrir lifandi V2-greiningu fannst ekki; hún var ekki endurlesin."
                    .into(),
            )
        })?;
        Some(
            serde_json::to_string(&crate::v2_consent::consent_document(&record))
                .map_err(|e| AppError::Message(format!("gat ekki byggt heimildarskjal: {e}")))?,
        )
    } else {
        None
    };
    let bridge = bridge.with_v2_live_consent(live_consent_json);

    let mut options = crate::jobs::JobOptions::default();
    options.analysis_mode = forwarding_analysis_mode(&analysis_mode);
    // DEV-only structured offline fixture (process-scoped; never frontend text).
    // Only the V2 engineering mode can carry it; a V1 run forwards nothing.
    options.offline_responses =
        offline_responses_for_mode(&analysis_mode, v2_offline_fixture_env().as_deref());
    // The resume choice is explicit and independent of authorization: a new
    // analysis must never reuse a persisted visual run by accident.
    options.resume = req.resume;
    options.offline_full_review = offline_full_review;
    options.offline_ocr = offline_ocr;
    options.max_concurrency = req.concurrency;
    // A stale cooperative-pause request is cleared by `JobManager::start` only
    // once the start has been accepted (after its active-job guard), so a
    // rejected start can never cancel the Pause of an already-running job.
    if req.level == "heild" && req.cloud && !is_v2 {
        // Fail closed: cloud execution requires a recorded authorization that is
        // bound to the *current registered content*, never merely the presence
        // of a key or a matching run id. A changed or re-added collection, or a
        // legacy authorization with no content identity, is not authorized and
        // must be re-confirmed once. The engine independently verifies source
        // bytes before transmission.
        match consent_state(&project) {
            CloudConsentState::Authorized => {}
            CloudConsentState::Stale => {
                return Err(AppError::Message(
                    "Skráðar teikningar hafa breyst frá því heimild var veitt. \
                     Staðfestu heimild að nýju fyrir þetta teikningasafn áður en \
                     heildargreining með myndgreiningu er keyrð."
                        .into(),
                ));
            }
            CloudConsentState::Required => {
                return Err(AppError::Message(
                    "Heimild fyrir utanaðkomandi (DeepSeek) vinnslu hefur ekki verið \
                     staðfest fyrir þetta teikningasafn. Staðfestu heimild áður en \
                     heildargreining með myndgreiningu er keyrð."
                        .into(),
                ));
            }
        }
        options.authorize = true;
        options.collection_authorized = true;
        options.provider = Some(
            req.provider
                .clone()
                .filter(|p| !p.trim().is_empty())
                .unwrap_or_else(|| "deepseek".to_string()),
        );
        // The authorized full analysis runs to its natural end: no mandatory
        // per-run dollar budget and no arbitrary task-count ceiling. The engine
        // still enforces technical loop guards (duplicate-call detection,
        // bounded provider retries, a finite task plan derived from the drawing
        // inventory and necessary follow-ups). A caller may still supply an
        // explicit ceiling, but it is never required and the GUI does not.
        options.allow_unbounded = true;
        options.max_requests = req.max_requests;
        options.max_cost = req.max_cost;
        // Phase 8: a new authorized full analysis also enables the versioned
        // Engineering Skills stage (dimension consistency + evidence validation).
        // The choice is persisted per visual run; a resumed historical run that
        // was created without it is never retroactively reprocessed.
        options.skills = true;
    }

    // A deliberate Full Review (not a genuine resume) may transition the
    // project to a new immutable run when the verified source bytes changed.
    // All refusals above (consent, credentials, mode, active job) happen before
    // this point, so a refused start can never leave the project pointing at a
    // newly created run. A genuine resume keeps the existing run id and still
    // fails closed inside the engine on a changed manifest.
    if !req.resume {
        project = prepare_fresh_review_run(state.inner(), &project)?;
    }

    state.jobs.start(
        &req.project_id,
        &req.level,
        bridge,
        project.engine_data_dir.clone(),
        project.run_id.clone(),
        options,
    )
}

/// The content identity a cloud authorization is bound to.
///
/// Prefers the engine's manifest fingerprint (`source_folder_hash`): a hash over
/// the registered PDF relative paths *and* their content hashes. Falls back to
/// the content-derived folder fingerprint for imported projects that carry no
/// scan hash. The result changes when the registered drawings change, which is
/// exactly what an unchanged re-registration must *not* do.
fn cloud_content_fingerprint(project: &Project) -> String {
    if let Some(hash) = project
        .source_folder_hash
        .as_deref()
        .filter(|h| !h.trim().is_empty())
    {
        return hash.to_string();
    }
    let root = project.relink_root.as_deref().unwrap_or(&project.folder);
    authorization::folder_fingerprint(Path::new(root)).unwrap_or_default()
}

/// The authoritative consent state for a project's registered collection.
///
/// A recorded authorization is honored only when it is bound to the *content*
/// identity of the current registered collection. A matching persistent
/// `run_id` can never override a mismatching fingerprint. A record that carries
/// no content identity (a legacy authorization written before content binding)
/// is treated as stale and requires a one-time explicit re-authorization rather
/// than silently granting indefinite consent.
pub fn consent_state(project: &Project) -> CloudConsentState {
    if !project.cloud_authorized {
        return CloudConsentState::Required;
    }
    match project.cloud_authorized_fingerprint.as_deref() {
        Some(stored) => {
            let current = cloud_content_fingerprint(project);
            if !current.is_empty() && current == stored {
                CloudConsentState::Authorized
            } else {
                CloudConsentState::Stale
            }
        }
        None => CloudConsentState::Stale,
    }
}

/// Attach the computed consent state to a project before it is returned to the
/// GUI. The field is transient and stripped again before persistence.
fn with_consent(mut project: Project) -> Project {
    project.cloud_consent = Some(consent_state(&project));
    project
}

/// A cheap, filesystem-free consent verdict for read-heavy paths such as
/// `list_projects`.
///
/// For registered projects (`source_folder_hash` present) it is identical to the
/// authoritative [`consent_state`] and still detects drift when the recorded
/// fingerprint no longer matches the authorization. For imported/migrated
/// projects — which carry no scan hash and would otherwise force a full-folder
/// content hash on *every* project-list call — it trusts the recorded
/// authorization. That is safe because consent enforcement happens before
/// transmission: `start_analysis` calls the authoritative [`consent_state`], and
/// the engine independently re-hashes each source file before rendering it
/// (`visual_controller._verify_source_unchanged`), so a changed collection can
/// never be transmitted under a stale authorization.
fn recorded_consent_state(project: &Project) -> CloudConsentState {
    if !project.cloud_authorized {
        return CloudConsentState::Required;
    }
    match project.cloud_authorized_fingerprint.as_deref() {
        None => CloudConsentState::Stale,
        Some(stored) => match project
            .source_folder_hash
            .as_deref()
            .filter(|h| !h.trim().is_empty())
        {
            Some(recorded) => {
                if recorded == stored {
                    CloudConsentState::Authorized
                } else {
                    CloudConsentState::Stale
                }
            }
            None => CloudConsentState::Authorized,
        },
    }
}

/// [`with_consent`], but using the cheap [`recorded_consent_state`] so listing
/// projects never hashes drawing folders.
fn with_recorded_consent(mut project: Project) -> Project {
    project.cloud_consent = Some(recorded_consent_state(&project));
    project
}

/// True when the exact drawing collection (by content fingerprint) has already
/// been explicitly authorized on some project. Used to carry consent forward for
/// an unchanged re-registration; an empty fingerprint never matches.
pub(crate) fn content_already_authorized(projects: &[Project], fingerprint: &str) -> bool {
    !fingerprint.trim().is_empty()
        && projects.iter().any(|p| {
            p.cloud_authorized && p.cloud_authorized_fingerprint.as_deref() == Some(fingerprint)
        })
}

/// Record (or revoke) explicit, project-specific consent to transmit this
/// collection to an external provider.
///
/// The consent is bound to the project's *content* identity, not to a single
/// analysis run, so repeated analyses (and re-registration of an unchanged
/// collection) never re-prompt. Revoking clears it; changing the registered
/// drawings makes the recorded fingerprint stale and requires a fresh consent.
#[tauri::command]
pub fn set_cloud_authorization(
    state: State<'_, AppState>,
    project_id: String,
    authorized: bool,
) -> AppResult<Project> {
    let mut project = state.project(&project_id)?;
    project.cloud_authorized = authorized;
    if authorized {
        let fingerprint = cloud_content_fingerprint(&project);
        if fingerprint.trim().is_empty() {
            // Never record an authorization that cannot be bound to a content
            // identity: it could not be verified later and would be misleading.
            return Err(AppError::Message(
                "Ekki tókst að ákvarða auðkenni skráðra teikninga; heimild var ekki \
                 skráð. Athugaðu að teikningamappan sé aðgengileg."
                    .into(),
            ));
        }
        project.cloud_authorized_run = Some(project.run_id.clone());
        project.cloud_authorized_fingerprint = Some(fingerprint);
    } else {
        project.cloud_authorized_run = None;
        project.cloud_authorized_fingerprint = None;
    }
    project.updated_at = now_iso();
    state.registry.upsert(project.clone())?;
    Ok(with_consent(project))
}

/// The current live-V2 consent state for a project (read-only, DEV-only).
///
/// Returns the authoritative state (`required`/`authorized`/`stale`) and a
/// non-confidential view of the recorded authorization (scope, ceiling, ids) —
/// never the source bytes.
#[tauri::command]
pub fn v2_live_authorization(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    require_v2_runtime()?;
    let project = state.project(&project_id)?;
    let current = cloud_content_fingerprint(&project);
    let consent_state = state.v2_consents.state(&project.id, &current);
    let record = state.v2_consents.find(&project.id);
    Ok(json!({
        "state": consent_state,
        "authorization": record.as_ref().map(crate::v2_consent::record_view),
    }))
}

/// Grant or revoke the explicit, content-bound consent for a **live** V2
/// engineering analysis of this project (DEV-only).
///
/// The consent is bound to the project's current content identity and the exact
/// source-file SHA-256 identities it was granted for; it is not implied by an API
/// key. Changing the registered drawings makes it stale and requires a fresh
/// grant. `max_requests = None` (default) means no arbitrary project spending cap.
#[tauri::command]
pub fn set_v2_live_authorization(
    state: State<'_, AppState>,
    project_id: String,
    authorized: bool,
    overview: Option<bool>,
    localized_crops: Option<bool>,
    crop_expansion: Option<bool>,
    max_requests: Option<u32>,
) -> AppResult<Value> {
    require_v2_runtime()?;
    let project = state.project(&project_id)?;
    if !authorized {
        state.v2_consents.revoke(&project.id)?;
    } else {
        if crate::paths::is_installed_dev() || crate::paths::is_installed_pilot() {
            return Err(AppError::Message(
                "Lifandi V2-greining er ekki í boði í prófunarútgáfunni; \
                 heildaryfirferðin þar er aðeins staðbundin og ótengd."
                    .into(),
            ));
        }
        let scope = crate::v2_consent::validate_scope(
            overview.unwrap_or(true),
            localized_crops.unwrap_or(true),
            crop_expansion.unwrap_or(true),
        )?;
        let fingerprint = cloud_content_fingerprint(&project);
        if fingerprint.trim().is_empty() {
            return Err(AppError::Message(
                "Ekki tókst að ákvarða auðkenni skráðra teikninga; heimild fyrir \
                 lifandi V2-greiningu var ekki skráð."
                    .into(),
            ));
        }
        let root = project.relink_root.as_deref().unwrap_or(&project.folder);
        let identity = authorization::collection_identity(Path::new(root))?;
        let mut sources: Vec<String> = identity
            .entries
            .into_iter()
            .map(|e| e.sha256)
            .collect();
        sources.sort();
        sources.dedup();
        if sources.is_empty() {
            return Err(AppError::Message(
                "Engar PDF-teikningar fundust í teikningamöppunni; heimild var ekki skráð."
                    .into(),
            ));
        }
        // The engine data directory this consent binds. The installed release may
        // bind only the canonical release root; a development/qualification build
        // may bind only the DEV root. The engine independently enforces the same
        // confinement; refusing here gives a clear early error.
        let data_root = project.engine_data_dir.clone();
        let within_allowed = crate::paths::v2_allowed_root()
            .map(|root| crate::paths::path_within(Path::new(&data_root), &root))
            .unwrap_or(false);
        if !within_allowed {
            return Err(AppError::Message(
                "Lifandi V2-greining má aðeins keyra í gagnarót þeirrar uppsetningar \
                 sem er í notkun; greiningargögn þessa verkefnis eru annars staðar."
                    .into(),
            ));
        }
        if let Some(foreign) = crate::paths::v2_protected_roots()
            .into_iter()
            .find(|root| crate::paths::path_within(Path::new(&data_root), root))
        {
            return Err(AppError::Message(format!(
                "Greiningargögn þessa verkefnis eru inni í gagnarót annarrar útgáfu \
                 ({}); lifandi V2-greining má ekki keyra þar.",
                foreign.display()
            )));
        }
        // A ceiling of 0 is not a meaningful bound; treat it as "no cap".
        let ceiling = max_requests.filter(|m| *m > 0);
        let record = crate::v2_consent::new_record(
            &project.id,
            &fingerprint,
            sources,
            scope,
            ceiling,
            data_root,
        );
        state.v2_consents.grant(record)?;
    }
    let current = cloud_content_fingerprint(&project);
    let consent_state = state.v2_consents.state(&project.id, &current);
    let record = state.v2_consents.find(&project.id);
    Ok(json!({
        "state": consent_state,
        "authorization": record.as_ref().map(crate::v2_consent::record_view),
    }))
}

#[tauri::command]
pub fn visual_status(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    state.bridge()?.call_with_timeout(
        &[
            "visual-status",
            "--data-dir",
            &project.engine_data_dir,
            "--run-id",
            &project.run_id,
        ],
        Duration::from_secs(60),
        "visual-status",
    )
}

/// Reconcile an abandoned `running` visual/V2 record after an app restart.
///
/// This is deliberately narrow: it is allowed only when this shell has no active
/// job for the project. It calls the existing, read-only-then-requeue
/// `visual-recover` path, which reverts in-flight tasks to a resumable state and
/// never marks them successful. Paused/stopped/completed runs are not touched;
/// the caller only invokes it for an observed `running` status with claimed
/// (running) tasks and no owning job.
#[tauri::command]
pub fn recover_interrupted_analysis(
    state: State<'_, AppState>,
    project_id: String,
    analysis_mode: Option<String>,
    reason: Option<String>,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    if state.jobs.status(&project_id).map(|job| job.active).unwrap_or(false) {
        return Err(crate::error::AppError::Message(
            "greining er enn virk í þessu forriti; ekki er hægt að endurheimta hana".into(),
        ));
    }
    let recover_reason = match reason.as_deref() {
        Some("stopped") => "stopped",
        _ => "interrupted",
    };
    let mut args: Vec<&str> = vec![
        "visual-recover",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
        "--recover-reason",
        recover_reason,
    ];
    if analysis_mode.as_deref() == Some("v2_engineering") {
        args.push("--analysis-mode");
        args.push("v2_engineering");
    }
    state.bridge()?.call_with_timeout(
        &args,
        Duration::from_secs(60),
        "visual-recover",
    )
}

#[tauri::command]
pub fn analysis_job(state: State<'_, AppState>, project_id: String) -> Option<JobState> {
    state.jobs.status(&project_id)
}

/// Reconcile a core extraction run left `running` by a terminated worker.
///
/// This is the R1 startup/project-open path. It is allowed only when this shell
/// has no active (or durably paused) job for the project. The engine
/// independently checks the durable worker lease, so a live worker in this or
/// another process is never marked interrupted. Only the run status and one
/// append-only event are written; findings, comparisons, pages and human review
/// are untouched.
#[tauri::command]
pub fn reconcile_interrupted_run(
    state: State<'_, AppState>,
    project_id: String,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;
    if state.jobs.status(&project_id).map(|job| job.active).unwrap_or(false) {
        return Err(crate::error::AppError::Message(
            "greining er enn virk í þessu forriti; ekki er hægt að endurheimta hana".into(),
        ));
    }
    if state.jobs.is_paused(&project_id) {
        return Err(crate::error::AppError::Message(
            "greiningin er í bið; ekki er hægt að merkja hana rofna".into(),
        ));
    }
    state.bridge()?.call_with_timeout(
        &[
            "run-recover",
            "--data-dir",
            &project.engine_data_dir,
            "--run-id",
            &project.run_id,
            "--outcome",
            "probe",
        ],
        Duration::from_secs(60),
        "run-recover",
    )
}

#[tauri::command]
pub fn stop_analysis(state: State<'_, AppState>, project_id: String) -> bool {
    // Record a durable cooperative Stop *before* terminating the child. For an
    // in-progress V2 run this persists `stopped` (resumable) rather than leaving
    // the last observed state to be inferred after the process is gone. A V1 run
    // has no V2 ledger, so the call is ignored and `visual-recover` below records
    // its stopped/interrupted state instead. A terminal V2 run refuses the stop;
    // that is truthful (the work already finished) and must not be relabelled.
    if let Ok(project) = state.project(&project_id) {
        if let Ok(bridge) = state.bridge() {
            let _ = bridge.call(&[
                "v2-dev-control",
                "--data-dir",
                &project.engine_data_dir,
                "--run-id",
                &project.run_id,
                "--action",
                "stop",
            ]);
        }
    }
    state.jobs.stop(&project_id)
}

/// Request a durable cooperative Pause of the active analysis.
///
/// Unlike Stop (which terminates the engine process), Pause asks the running
/// visual step to stop dispatching new tasks and settle in-flight work, then
/// persists an honest, resumable `paused` state. The request is written next to
/// the engine data, so it survives an application/OS restart. Returns `false`
/// when no job is active for the project.
#[tauri::command]
pub fn pause_analysis(state: State<'_, AppState>, project_id: String) -> AppResult<bool> {
    let project = state.project(&project_id)?;
    let bridge = state.bridge()?;
    state.jobs.request_pause(
        &project_id,
        &bridge,
        &project.engine_data_dir,
        &project.run_id,
    )
}

// ---------------------------------------------------------------------------
// Engineering review report (Phase 5D)
//
// The report is generated entirely locally by the Python engine from persisted
// project data. The frontend may choose a *scope* and which groups to include,
// but it never supplies a read path: the data directory and run id come from the
// registered project, and the only path forwarded to the engine is the
// user-chosen *output* destination from the native save dialog.
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct ReportRequest {
    #[serde(default)]
    pub scope: Option<String>,
    #[serde(default)]
    pub include_confirmed: Option<bool>,
    #[serde(default)]
    pub include_investigation: Option<bool>,
    #[serde(default)]
    pub include_unreviewed: Option<bool>,
    #[serde(default)]
    pub include_rejected: Option<bool>,
    #[serde(default)]
    pub include_stale: Option<bool>,
    #[serde(default)]
    pub include_history: bool,
    #[serde(default = "report_default_true")]
    pub include_evidence: bool,
    #[serde(default = "report_default_true")]
    pub include_approximate_evidence: bool,
    #[serde(default)]
    pub report_revision: Option<String>,
    #[serde(default)]
    pub generated_by: Option<String>,
    #[serde(default)]
    pub company: Option<String>,
    /// Presentation template: "default" (neutral) or "verkis" (branded).
    /// Affects only header/footer/cover chrome, never the report's content.
    #[serde(default)]
    pub template: Option<String>,
    /// Reporting experience: "management" (concise overview) or "detailed".
    #[serde(default)]
    pub report_kind: Option<String>,
}

fn report_default_true() -> bool {
    true
}

/// Reduce a project name to a safe default file stem (Icelandic letters kept).
fn sanitize_filename(name: &str) -> String {
    let cleaned: String = name
        .chars()
        .map(|c| {
            if c.is_alphanumeric() || c == ' ' || c == '-' || c == '_' {
                c
            } else {
                '_'
            }
        })
        .collect();
    let cleaned = cleaned.trim().trim_matches('_').to_string();
    cleaned.chars().take(80).collect()
}

/// Generate the professional Icelandic PDF review report and save it.
#[tauri::command]
pub async fn generate_review_report(
    app: tauri::AppHandle,
    state: State<'_, AppState>,
    project_id: String,
    options: ReportRequest,
) -> AppResult<Value> {
    let project = state.project(&project_id)?;

    let mut base = sanitize_filename(&project.name);
    if base.is_empty() {
        base = project.id.clone();
    }
    let report_kind = match options.report_kind.as_deref() {
        Some("management") => "management",
        _ => "detailed",
    };
    let kind_stem = if report_kind == "management" {
        "Yfirlit-greiningar"
    } else {
        "Itarleg-greinargerd"
    };
    let default_name = format!("{kind_stem}-{base}.pdf");

    let dialog_app = app.clone();
    let picked = tauri::async_runtime::spawn_blocking(move || {
        use tauri_plugin_dialog::DialogExt;
        dialog_app
            .dialog()
            .file()
            .set_file_name(default_name)
            .add_filter("PDF-skýrsla", &["pdf"])
            .blocking_save_file()
    })
    .await
    .map_err(|e| AppError::Message(format!("val á skrá mistókst: {e}")))?;

    let Some(file_path) = picked else {
        // The user cancelled the save dialog: not an error, nothing written.
        return Ok(json!({ "saved": false }));
    };
    let out = file_path
        .into_path()
        .map_err(|e| AppError::Message(format!("ógild skráarstaðsetning: {e}")))?;

    let mut args: Vec<String> = vec![
        "review-report".to_string(),
        "--data-dir".to_string(),
        project.engine_data_dir.clone(),
        "--run-id".to_string(),
        project.run_id.clone(),
        "--out".to_string(),
        out.display().to_string(),
        "--locale".to_string(),
        state.locale(),
    ];
    let scope = match options.scope.as_deref().unwrap_or("confirmed") {
        "reviewed" => "reviewed",
        "reviewed_incl_stale" => "reviewed_incl_stale",
        "all" => "all",
        _ => "confirmed",
    };
    args.push("--scope".to_string());
    args.push(scope.to_string());
    for (name, value) in [
        ("confirmed", options.include_confirmed),
        ("investigation", options.include_investigation),
        ("unreviewed", options.include_unreviewed),
        ("rejected", options.include_rejected),
        ("stale", options.include_stale),
    ] {
        match value {
            Some(true) => args.push(format!("--include-{name}")),
            Some(false) => args.push(format!("--exclude-{name}")),
            None => {}
        }
    }
    if options.include_history {
        args.push("--include-history".to_string());
    }
    if !options.include_evidence {
        args.push("--no-evidence".to_string());
    }
    if !options.include_approximate_evidence {
        args.push("--no-approximate-evidence".to_string());
    }
    let mut push_opt = |flag: &str, value: Option<String>| {
        if let Some(v) = value.filter(|s| !s.trim().is_empty()) {
            args.push(flag.to_string());
            args.push(v);
        }
    };
    push_opt("--project-name", Some(project.name.clone()));
    push_opt("--project-number", Some(project.project_number.clone()));
    push_opt("--discipline", Some(project.discipline.clone()));
    push_opt("--client", Some(project.client.clone()));
    push_opt("--stage", Some(project.stage.clone()));
    push_opt("--work-package", Some(project.work_package.clone()));
    push_opt("--report-revision", options.report_revision.clone());
    push_opt("--generated-by", options.generated_by.clone());
    push_opt("--company", options.company.clone());
    // Only forward a template the engine supports; anything else stays default.
    let template = match options.template.as_deref() {
        Some("verkis") => "verkis",
        _ => "default",
    };
    args.push("--template".to_string());
    args.push(template.to_string());
    args.push("--report-kind".to_string());
    args.push(report_kind.to_string());
    if let Some(root) = project_root_override(&project) {
        args.push("--project-root".to_string());
        args.push(root);
    }

    let bridge = state.bridge()?;
    let result = tauri::async_runtime::spawn_blocking(move || {
        let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
        bridge.call_with_timeout(&refs, Duration::from_secs(600), "review-report")
    })
    .await
    .map_err(|e| AppError::Message(format!("skýrslugerð mistókst: {e}")))??;

    if let Some(path) = result.get("output_path").and_then(|v| v.as_str()) {
        *state.last_report.lock().unwrap() = Some(path.to_string());
    }
    Ok(result)
}

/// Open the most recently generated report (the path is server-side state, not a
/// frontend-supplied argument).
#[tauri::command]
pub fn open_last_report(state: State<'_, AppState>) -> AppResult<bool> {
    let stored = state.last_report.lock().unwrap().clone();
    let Some(path) = stored else {
        return Err(AppError::Message(
            "Engin skýrsla hefur verið búin til í þessari lotu.".into(),
        ));
    };
    let path = PathBuf::from(path);
    let is_pdf = path
        .extension()
        .and_then(|e| e.to_str())
        .map(|e| e.eq_ignore_ascii_case("pdf"))
        == Some(true);
    if !path.is_file() || !is_pdf {
        return Err(AppError::FileUnavailable(
            "Skýrsluskráin fannst ekki eða er ekki PDF.".into(),
        ));
    }
    #[cfg(windows)]
    {
        std::process::Command::new("explorer")
            .arg(path.as_os_str())
            .spawn()
            .map_err(|e| AppError::Message(format!("gat ekki opnað skýrsluna: {e}")))?;
    }
    #[cfg(not(windows))]
    {
        let _ = path;
    }
    Ok(true)
}

// ---------------------------------------------------------------------------
// V2 development runtime (Phase 7)
//
// One explicitly DEV-only entry point that runs the integrated V2 analysis
// through the real bridge. It is inert unless the process sets BIM_V2_DEV=1,
// uses only the offline mock provider, and returns the engine's honest
// execution-vs-coverage report. It never transmits content and is never a
// production option.
// ---------------------------------------------------------------------------

/// Pure gate: only the exact value `1` enables the DEV path (fails closed).
fn v2_dev_flag(value: Option<&str>) -> bool {
    value == Some("1")
}

/// Whether this process has explicitly opted into the V2 development runtime.
fn v2_dev_enabled() -> bool {
    v2_dev_flag(std::env::var("BIM_V2_DEV").ok().as_deref())
}

/// Resolve a caller-supplied analysis mode to its canonical value (fail closed).
///
/// Absent/empty/known V1 spellings resolve to `"v1"`; `"v2_engineering"` (and its
/// narrow aliases) resolve to the V2 engineering mode; anything else is refused.
pub(crate) fn normalize_analysis_mode(raw: Option<&str>) -> AppResult<String> {
    let value = raw.unwrap_or("").trim().to_ascii_lowercase();
    match value.as_str() {
        "" | "v1" | "default" | "heild" | "grunn" => Ok("v1".to_string()),
        "v2" | "v2_engineering" | "v2-engineering" | "v2engineering" => {
            Ok("v2_engineering".to_string())
        }
        other => Err(AppError::Message(format!(
            "Óþekktur greiningarhamur: {other}"
        ))),
    }
}

/// The `JobOptions.analysis_mode` value the shell forwards for a resolved mode.
///
/// The shipped V1 default must produce the **flag-free** visual invocation it
/// always produced, so a resolved `"v1"` forwards `None` (no `--analysis-mode`).
/// Only a genuinely selected non-default mode is forwarded.
pub(crate) fn forwarding_analysis_mode(resolved: &str) -> Option<String> {
    if resolved == "v1" {
        None
    } else {
        Some(resolved.to_string())
    }
}

/// Process-scoped DEV offline-fixture variable (a structured response file path).
pub(crate) const ENV_V2_OFFLINE_RESPONSES: &str = "BIM_V2_OFFLINE_RESPONSES";

/// The `JobOptions.offline_responses` value for a resolved analysis mode.
///
/// The DEV offline fixture is a **process-scoped test configuration**: it is read
/// only from `BIM_V2_OFFLINE_RESPONSES`, only when the V2 engineering mode was
/// explicitly selected, and it is never supplied from the frontend. A V1 run
/// therefore never forwards it (the shipped invocation stays byte-for-byte
/// unchanged), and an ordinary/installed process cannot reach it at all. The
/// engine independently re-enforces the DEV gate, the synthetic-root confinement
/// and the source-identity binding, so forwarding a path here never dispatches
/// anything by itself.
pub(crate) fn offline_responses_for_mode(
    resolved: &str,
    fixture: Option<&str>,
) -> Option<String> {
    if resolved != "v2_engineering" {
        return None;
    }
    fixture
        .map(str::trim)
        .filter(|p| !p.is_empty())
        .map(str::to_string)
}

fn v2_offline_fixture_env() -> Option<String> {
    std::env::var(ENV_V2_OFFLINE_RESPONSES).ok()
}

fn require_v2_dev() -> AppResult<()> {
    if v2_dev_enabled() {
        Ok(())
    } else {
        Err(AppError::Message(
            "V2 development runtime is disabled (set BIM_V2_DEV=1).".into(),
        ))
    }
}

/// Pure gate: the local engineering runtime is compiled in for the installed
/// release and for the isolated qualification distribution. A portable/DEV
/// process still requires the explicit `BIM_V2_DEV=1` opt-in.
pub(crate) fn v2_runtime_available_for(
    is_installed: bool,
    is_installed_dev: bool,
    dev_flag: bool,
) -> bool {
    is_installed || is_installed_dev || dev_flag
}

/// Whether the V2 engineering runtime is available in this distribution.
///
/// The installed release always enables the production runtime for its own
/// engine child (the Rust bridge sets `BIM_V2_PRODUCTION=1`). The isolated
/// qualification distribution enables the same local deterministic/offline
/// runtime for its own bounded data root (`BIM_V2_QUALIFICATION=1`); a
/// portable/development process keeps the explicit `BIM_V2_DEV=1` opt-in.
fn v2_runtime_available() -> bool {
    v2_runtime_available_for(
        crate::paths::is_installed() || crate::paths::is_installed_pilot(),
        crate::paths::is_installed_dev(),
        v2_dev_enabled(),
    )
}

fn require_v2_runtime() -> AppResult<()> {
    if v2_runtime_available() {
        Ok(())
    } else {
        Err(AppError::Message(
            "V2 engineering runtime is disabled (installed/qualification builds \
             enable it; portable development requires BIM_V2_DEV=1)."
                .into(),
        ))
    }
}

/// Whether the V2 engineering analysis layer is available to the normal workflow.
#[tauri::command]
pub fn v2_available() -> bool {
    v2_runtime_available()
}

/// DEV-only panel availability (the separate development runtime view).
///
/// The installed release and the isolated qualification distribution never
/// present the DEV controls, even if a parent environment defines `BIM_V2_DEV`.
#[tauri::command]
pub fn v2_dev_available() -> bool {
    !crate::paths::is_installed()
        && !crate::paths::is_installed_dev()
        && !crate::paths::is_installed_pilot()
        && v2_dev_enabled()
}

/// DEV-only: run one integrated V2 analysis pass for a registered project.
#[tauri::command]
pub fn v2_dev_run(
    state: State<'_, AppState>,
    project_id: String,
    rounds: Option<u32>,
    mock: Option<bool>,
    responses: Option<String>,
) -> AppResult<Value> {
    require_v2_dev()?;
    let project = state.project(&project_id)?;
    let bridge = state.bridge()?;
    let mut args: Vec<String> = vec![
        "v2-dev-run".into(),
        "--data-dir".into(),
        project.engine_data_dir.clone(),
        "--run-id".into(),
        project.run_id.clone(),
    ];
    if let Some(r) = rounds.filter(|r| *r > 1) {
        args.push("--rounds".into());
        args.push(r.to_string());
    }
    if mock == Some(false) {
        args.push("--no-provider".into());
    }
    if let Some(path) = responses.filter(|p| !p.trim().is_empty()) {
        args.push("--responses".into());
        args.push(path);
    }
    let refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    bridge.call(&refs)
}

/// DEV-only: durable V2 lifecycle status for a registered project.
#[tauri::command]
pub fn v2_dev_status(state: State<'_, AppState>, project_id: String) -> AppResult<Value> {
    require_v2_dev()?;
    let project = state.project(&project_id)?;
    state.bridge()?.call(&[
        "v2-dev-status",
        "--data-dir",
        &project.engine_data_dir,
        "--run-id",
        &project.run_id,
    ])
}

#[cfg(test)]
mod cloud_authorization_tests {
    use super::{
        cloud_content_fingerprint, consent_state, content_already_authorized,
        recorded_consent_state,
    };
    use crate::registry::{CloudConsentState, Project};

    fn project(id: &str, authorized: bool, fingerprint: Option<&str>) -> Project {
        project_with(id, authorized, fingerprint, fingerprint)
    }

    fn project_with(
        id: &str,
        authorized: bool,
        content_hash: Option<&str>,
        stored_fingerprint: Option<&str>,
    ) -> Project {
        Project {
            id: id.to_string(),
            name: id.to_string(),
            description: String::new(),
            folder: format!("C:/drawings/{id}"),
            engine_data_dir: format!("C:/data/{id}"),
            run_id: format!("run-{id}"),
            kind: "registered".into(),
            registered_at: "2026-01-01T00:00:00Z".into(),
            updated_at: "2026-01-01T00:00:00Z".into(),
            pdf_count: 1,
            pdf_total_bytes: 100,
            source_folder_hash: content_hash.map(str::to_string),
            notes: String::new(),
            relink_root: None,
            project_number: String::new(),
            discipline: String::new(),
            work_package: String::new(),
            client: String::new(),
            stage: String::new(),
            metadata_sources: serde_json::Value::Null,
            cloud_authorized: authorized,
            cloud_authorized_run: if authorized {
                Some(format!("run-{id}"))
            } else {
                None
            },
            cloud_authorized_fingerprint: stored_fingerprint.map(str::to_string),
            ai_metadata_authorized_at: None,
            ai_metadata_scope: None,
            cloud_consent: None,
        }
    }

    #[test]
    fn fingerprint_prefers_the_registered_content_hash() {
        let p = project("a", true, Some("sha-abc"));
        assert_eq!(cloud_content_fingerprint(&p), "sha-abc");
    }

    #[test]
    fn unchanged_registration_inherits_consent() {
        let existing = project("a", true, Some("sha-abc"));
        assert!(content_already_authorized(&[existing], "sha-abc"));
    }

    #[test]
    fn changed_collection_does_not_inherit_consent() {
        let existing = project("a", true, Some("sha-abc"));
        assert!(!content_already_authorized(&[existing], "sha-CHANGED"));
    }

    #[test]
    fn unauthorized_or_empty_fingerprint_never_inherits() {
        let unauthorized = project("a", false, Some("sha-abc"));
        assert!(!content_already_authorized(&[unauthorized], "sha-abc"));
        let authorized = project("a", true, Some("sha-abc"));
        assert!(!content_already_authorized(&[authorized], ""));
        assert!(!content_already_authorized(&[], "sha-abc"));
    }

    // -- authoritative consent state ---------------------------------------

    #[test]
    fn unchanged_content_is_authorized() {
        let p = project("a", true, Some("sha-abc"));
        assert_eq!(consent_state(&p), CloudConsentState::Authorized);
    }

    #[test]
    fn revoked_consent_requires_authorization() {
        let mut p = project("a", true, Some("sha-abc"));
        p.cloud_authorized = false;
        assert_eq!(consent_state(&p), CloudConsentState::Required);
    }

    #[test]
    fn changed_or_added_drawings_make_consent_stale() {
        // The registered collection now hashes to sha-NEW but the stored
        // authorization was bound to sha-OLD (changed, re-added, or re-scanned).
        let changed = project_with("a", true, Some("sha-NEW"), Some("sha-OLD"));
        assert_eq!(consent_state(&changed), CloudConsentState::Stale);
        // A matching run id must never override the mismatching fingerprint.
        assert_eq!(
            changed.cloud_authorized_run.as_deref(),
            Some(changed.run_id.as_str())
        );
    }

    #[test]
    fn legacy_authorization_without_content_identity_is_stale() {
        // A record written before content binding: authorized + run id, no
        // fingerprint. It must not be silently honored.
        let legacy = project_with("a", true, Some("sha-abc"), None);
        assert_eq!(consent_state(&legacy), CloudConsentState::Stale);
    }

    #[test]
    fn empty_current_identity_is_never_authorized() {
        let p = project_with("a", true, None, Some("sha-abc"));
        assert_eq!(consent_state(&p), CloudConsentState::Stale);
    }

    #[test]
    fn restart_persistence_preserves_authorization() {
        // Serializing (as the registry does) then reloading must keep the
        // consent decision identical.
        let p = project("a", true, Some("sha-abc"));
        let text = serde_json::to_string(&p).unwrap();
        let reloaded: Project = serde_json::from_str(&text).unwrap();
        assert_eq!(consent_state(&reloaded), CloudConsentState::Authorized);
        // The transient consent view is not serialized into the registry.
        assert!(!text.contains("cloud_consent"));
    }

    // -- recorded (list-path) consent state --------------------------------

    #[test]
    fn recorded_state_matches_authoritative_for_registered_projects() {
        let ok = project("a", true, Some("sha-abc"));
        assert_eq!(recorded_consent_state(&ok), CloudConsentState::Authorized);
        let changed = project_with("a", true, Some("sha-NEW"), Some("sha-OLD"));
        assert_eq!(recorded_consent_state(&changed), CloudConsentState::Stale);
        let revoked = project("a", false, Some("sha-abc"));
        assert_eq!(recorded_consent_state(&revoked), CloudConsentState::Required);
        let legacy = project_with("a", true, Some("sha-abc"), None);
        assert_eq!(recorded_consent_state(&legacy), CloudConsentState::Stale);
    }

    #[test]
    fn recorded_state_does_not_hash_imported_project_folders() {
        // An authorized imported project carries no scan hash and its source
        // folder does not exist. The list path must resolve this without touching
        // the filesystem (Authorized), whereas the authoritative pre-transmission
        // check re-derives a content identity and fails closed (Stale).
        let imported = project_with("imp", true, None, Some("sha-abc"));
        assert!(!std::path::Path::new(&imported.folder).exists());
        assert_eq!(
            recorded_consent_state(&imported),
            CloudConsentState::Authorized,
            "list path must trust the recorded authorization without hashing"
        );
        assert_eq!(
            consent_state(&imported),
            CloudConsentState::Stale,
            "authoritative path must fail closed when no content identity can be derived"
        );
    }
}

#[cfg(test)]
mod review_tests {
    use super::{
        validate_bulk_review_request, validate_review_request, BulkReviewItem,
        MAX_BULK_REVIEW_ITEMS, REVIEW_NOTE_MAX_CHARS,
    };

    fn item(kind: &str, id: i64) -> BulkReviewItem {
        BulkReviewItem {
            kind: kind.to_string(),
            finding_id: id,
            expected_revision: Some(0),
        }
    }

    #[test]
    fn accepts_a_valid_phase3_and_visual_request() {
        assert!(validate_review_request("phase3_finding", 1, "accepted", Some("x"), Some(0)).is_ok());
        assert!(validate_review_request("visual_finding", 42, "deferred", None, None).is_ok());
        assert!(validate_review_request("phase3_finding", 1, "unreviewed", None, Some(3)).is_ok());
    }

    #[test]
    fn rejects_unknown_kind_status_and_bad_ids() {
        assert!(validate_review_request("bogus", 1, "accepted", None, None).is_err());
        assert!(validate_review_request("phase3_finding", 1, "godkend", None, None).is_err());
        assert!(validate_review_request("phase3_finding", 0, "accepted", None, None).is_err());
        assert!(validate_review_request("phase3_finding", -5, "accepted", None, None).is_err());
    }

    #[test]
    fn rejects_negative_revision_and_overlong_note() {
        assert!(validate_review_request("phase3_finding", 1, "accepted", None, Some(-1)).is_err());
        let long = "x".repeat(REVIEW_NOTE_MAX_CHARS + 1);
        assert!(validate_review_request("phase3_finding", 1, "accepted", Some(&long), None).is_err());
        let at_limit = "x".repeat(REVIEW_NOTE_MAX_CHARS);
        assert!(validate_review_request("phase3_finding", 1, "accepted", Some(&at_limit), None).is_ok());
    }

    #[test]
    fn accepts_a_valid_mixed_bulk_request() {
        let items = vec![
            item("phase3_finding", 1),
            item("visual_finding", 2),
        ];
        assert!(validate_bulk_review_request("rejected", Some("x"), &items).is_ok());
    }

    #[test]
    fn rejects_empty_oversized_duplicate_and_invalid_bulk_items() {
        assert!(validate_bulk_review_request("rejected", None, &[]).is_err());
        assert!(validate_bulk_review_request(
            "rejected",
            None,
            &[item("phase3_finding", 1), item("phase3_finding", 1)]
        )
        .is_err());
        assert!(validate_bulk_review_request(
            "rejected",
            None,
            &[item("bogus", 1)]
        )
        .is_err());
        assert!(validate_bulk_review_request(
            "rejected",
            None,
            &[item("phase3_finding", 0)]
        )
        .is_err());
        assert!(validate_bulk_review_request("bogus", None, &[item("phase3_finding", 1)]).is_err());
        let mut too_many: Vec<BulkReviewItem> = Vec::new();
        for id in 1..=(MAX_BULK_REVIEW_ITEMS as i64 + 1) {
            too_many.push(item("phase3_finding", id));
        }
        assert!(validate_bulk_review_request("rejected", None, &too_many).is_err());
    }

    #[test]
    fn bulk_request_file_is_unique_and_removed_on_drop() {
        let first = super::write_bulk_review_request(&[item("phase3_finding", 7)]).unwrap();
        let second = super::write_bulk_review_request(&[item("phase3_finding", 8)]).unwrap();
        assert_ne!(first.path, second.path);
        let first_path = first.path.clone();
        drop(first);
        assert!(!first_path.exists());
        drop(second);
    }
}

#[cfg(test)]
mod add_drawings_tests {
    use super::{
        copy_drawing_bytes, copy_source_drawings, copy_source_drawings_with, count_collection_pdfs,
        path_is_within,
    };
    use std::fs;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicUsize, Ordering};

    fn temp(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "bim-add-drawings-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn valid_pdf(path: &std::path::Path) {
        fs::write(path, b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n").unwrap();
    }

    #[test]
    fn a_valid_pdf_is_copied_and_the_original_is_left_untouched() {
        let source_dir = temp("source-valid");
        let target = temp("target-valid");
        let source = source_dir.join("21031-sheet-116.pdf");
        valid_pdf(&source);
        let before = fs::read(&source).unwrap();

        let outcome = copy_source_drawings(
            &target,
            &[source.display().to_string()],
        )
        .expect("copy succeeds");

        assert_eq!(outcome.added.len(), 1);
        assert_eq!(outcome.added[0].file_name, "21031-sheet-116.pdf");
        assert_eq!(
            fs::read(target.join("21031-sheet-116.pdf")).unwrap(),
            before
        );
        assert_eq!(fs::read(&source).unwrap(), before, "original was modified");
        assert!(outcome.refused.is_empty());
        assert!(outcome.skipped_existing.is_empty());
        assert!(fs::read_dir(&target)
            .unwrap()
            .flatten()
            .all(|entry| !entry.file_name().to_string_lossy().ends_with(".tmp")));
        assert_eq!(count_collection_pdfs(&target), (1, before.len() as u64));

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn invalid_selections_are_refused_or_skipped_and_never_overwritten() {
        let source_dir = temp("source-invalid");
        let target = temp("target-invalid");
        let good = source_dir.join("good.pdf");
        valid_pdf(&good);
        let text = source_dir.join("notes.txt");
        fs::write(&text, b"not a drawing").unwrap();
        let fake = source_dir.join("fake.pdf");
        fs::write(&fake, b"not really a pdf").unwrap();
        let already_there = source_dir.join("existing.pdf");
        valid_pdf(&already_there);
        let inside = target.join("already-in-collection.pdf");
        valid_pdf(&inside);
        // Pre-existing destination with different content must not be overwritten.
        fs::write(target.join("existing.pdf"), b"KEEP").unwrap();

        let outcome = copy_source_drawings(
            &target,
            &[
                good.display().to_string(),
                text.display().to_string(),
                fake.display().to_string(),
                already_there.display().to_string(),
                inside.display().to_string(),
                good.display().to_string(),
            ],
        )
        .expect("selection is processed");

        let added: Vec<&str> = outcome
            .added
            .iter()
            .map(|item| item.file_name.as_str())
            .collect();
        assert_eq!(added, vec!["good.pdf"]);
        assert_eq!(
            fs::read(target.join("existing.pdf")).unwrap(),
            b"KEEP",
            "a pre-existing drawing was overwritten"
        );
        assert!(outcome
            .skipped_existing
            .iter()
            .any(|name| name == "existing.pdf"));
        assert!(outcome
            .skipped_existing
            .iter()
            .any(|name| name == "already-in-collection.pdf"));
        assert_eq!(outcome.refused.len(), 3, "txt, fake, duplicate selection");
        assert_eq!(
            outcome.refused[0].file,
            text.display().to_string()
        );

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn a_source_inside_the_project_folder_is_recognised() {
        let target = temp("within-target");
        let inside = target.join("nested").join("a.pdf");
        fs::create_dir_all(inside.parent().unwrap()).unwrap();
        valid_pdf(&inside);
        assert!(path_is_within(&inside, &target));
        assert!(!path_is_within(
            &PathBuf::from(r"C:\Users\someone\elsewhere\a.pdf"),
            &PathBuf::from(r"C:\Users\someone\project")
        ));
        // A sibling with a shared name prefix is not inside.
        assert!(!path_is_within(
            &PathBuf::from(r"C:\projects\project-other\a.pdf"),
            &PathBuf::from(r"C:\projects\project")
        ));
        let _ = fs::remove_dir_all(&target);
    }

    fn assert_no_new_temp_files(target: &std::path::Path, allowed_existing: usize) {
        let temps = fs::read_dir(target)
            .unwrap()
            .flatten()
            .filter(|entry| entry.file_name().to_string_lossy().ends_with(".tmp"))
            .count();
        assert_eq!(temps, allowed_existing, "unexpected temporary file left");
    }

    #[test]
    fn a_failed_copy_rolls_back_every_file_added_by_the_same_call() {
        let source_dir = temp("rollback-source");
        let target = temp("rollback-target");
        let first = source_dir.join("first.pdf");
        let second = source_dir.join("second.pdf");
        valid_pdf(&first);
        valid_pdf(&second);

        let calls = AtomicUsize::new(0);
        let result = copy_source_drawings_with(
            &target,
            &[first.display().to_string(), second.display().to_string()],
            |source, tmp, destination| {
                if calls.fetch_add(1, Ordering::SeqCst) == 0 {
                    copy_drawing_bytes(source, tmp, destination)
                } else {
                    Err(std::io::Error::other("injected copy failure"))
                }
            },
        );

        assert!(result.is_err(), "the failing call must report an error");
        let message = format!("{:?}", result.unwrap_err());
        assert!(
            message.contains("Engin skrá var bætt við"),
            "the failure must state that nothing was added: {message}"
        );
        assert!(
            !target.join("first.pdf").exists(),
            "the file added before the failure must be rolled back"
        );
        assert!(!target.join("second.pdf").exists());
        assert_no_new_temp_files(&target, 0);
        assert_eq!(count_collection_pdfs(&target), (0, 0));

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn a_case_insensitive_existing_name_is_never_overwritten() {
        let source_dir = temp("case-source");
        let target = temp("case-target");
        let source = source_dir.join("sheet.pdf");
        valid_pdf(&source);
        fs::write(target.join("SHEET.PDF"), b"KEEP-EXISTING").unwrap();

        let outcome =
            copy_source_drawings(&target, &[source.display().to_string()]).expect("processed");

        assert!(outcome.added.is_empty());
        assert!(outcome
            .skipped_existing
            .iter()
            .any(|name| name == "sheet.pdf"));
        assert_eq!(fs::read(target.join("SHEET.PDF")).unwrap(), b"KEEP-EXISTING");
        assert!(fs::read(&source).unwrap().starts_with(b"%PDF-"));

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn uppercase_pdf_extension_and_zero_byte_inputs_are_handled() {
        let source_dir = temp("extension-source");
        let target = temp("extension-target");
        let uppercase = source_dir.join("PLAN.PDF");
        valid_pdf(&uppercase);
        let empty = source_dir.join("empty.pdf");
        fs::write(&empty, b"").unwrap();

        let outcome = copy_source_drawings(
            &target,
            &[uppercase.display().to_string(), empty.display().to_string()],
        )
        .expect("processed");

        assert_eq!(outcome.added.len(), 1);
        assert_eq!(outcome.added[0].file_name, "PLAN.PDF");
        assert!(target.join("PLAN.PDF").exists());
        assert!(outcome
            .refused
            .iter()
            .any(|item| item.reason_is == "skráin er tóm"));

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn duplicate_names_with_different_content_keep_the_first_selection_only() {
        let first_dir = temp("same-name-first");
        let second_dir = temp("same-name-second");
        let target = temp("same-name-target");
        let first = first_dir.join("same.pdf");
        let second = second_dir.join("same.pdf");
        valid_pdf(&first);
        fs::write(
            &second,
            b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n% different submission\n%%EOF\n",
        )
        .unwrap();

        let outcome = copy_source_drawings(
            &target,
            &[first.display().to_string(), second.display().to_string()],
        )
        .expect("processed");

        assert_eq!(outcome.added.len(), 1);
        assert!(outcome
            .refused
            .iter()
            .any(|item| item.reason_is == "sama skrá var valin oftar en einu sinni"));
        assert_eq!(fs::read(target.join("same.pdf")).unwrap(), fs::read(&first).unwrap());

        let _ = fs::remove_dir_all(&first_dir);
        let _ = fs::remove_dir_all(&second_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn an_existing_directory_at_the_destination_name_is_skipped_intact() {
        let source_dir = temp("dir-collision-source");
        let target = temp("dir-collision-target");
        let source = source_dir.join("drawing.pdf");
        valid_pdf(&source);
        let occupied = target.join("drawing.pdf");
        fs::create_dir(&occupied).unwrap();
        fs::write(occupied.join("keep.txt"), b"keep").unwrap();

        let outcome =
            copy_source_drawings(&target, &[source.display().to_string()]).expect("processed");

        assert!(outcome.added.is_empty());
        assert!(outcome
            .skipped_existing
            .iter()
            .any(|name| name == "drawing.pdf"));
        assert!(occupied.is_dir());
        assert_eq!(fs::read(occupied.join("keep.txt")).unwrap(), b"keep");

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[test]
    fn an_interrupted_copy_temp_is_not_counted_or_reused() {
        let source_dir = temp("leftover-source");
        let target = temp("leftover-target");
        let source = source_dir.join("fresh.pdf");
        valid_pdf(&source);
        let leftover = target.join(".bim-add-1-0-0.tmp");
        fs::write(&leftover, b"partial earlier crash").unwrap();

        let outcome =
            copy_source_drawings(&target, &[source.display().to_string()]).expect("processed");

        assert_eq!(outcome.added.len(), 1);
        assert_eq!(fs::read(&leftover).unwrap(), b"partial earlier crash");
        assert_no_new_temp_files(&target, 1);
        assert_eq!(count_collection_pdfs(&target).0, 1);

        let _ = fs::remove_dir_all(&source_dir);
        let _ = fs::remove_dir_all(&target);
    }

    #[cfg(windows)]
    fn make_junction(link: &std::path::Path, target: &std::path::Path) {
        let status = std::process::Command::new("cmd")
            .arg("/C")
            .arg("mklink")
            .arg("/J")
            .arg(link)
            .arg(target)
            .status()
            .expect("run mklink");
        assert!(status.success(), "mklink /J failed for {}", link.display());
    }

    #[cfg(windows)]
    #[test]
    fn a_junction_source_is_resolved_and_a_junction_cycle_is_not_followed() {
        let target = temp("junction-target");
        let external = temp("junction-external");
        let incoming = target.join("incoming");
        make_junction(&incoming, &external);
        valid_pdf(&external.join("through-junction.pdf"));

        let selected = incoming.join("through-junction.pdf");
        let outcome =
            copy_source_drawings(&target, &[selected.display().to_string()]).expect("processed");
        assert_eq!(outcome.added.len(), 1);
        assert!(target.join("through-junction.pdf").exists());

        // A junction that points back at the collection must not make the
        // recursive count loop (or recurse into the same tree repeatedly).
        let loop_link = target.join("loop");
        make_junction(&loop_link, &target);
        let (count, bytes) = count_collection_pdfs(&target);
        assert_eq!(count, 1, "the cycle must not multiply the counted PDFs");
        assert_eq!(bytes, fs::metadata(target.join("through-junction.pdf")).unwrap().len());

        fs::remove_dir(&loop_link).unwrap();
        fs::remove_dir(&incoming).unwrap();
        let _ = fs::remove_dir_all(&external);
        let _ = fs::remove_dir_all(&target);
    }

    #[cfg(windows)]
    #[test]
    fn a_source_reached_through_a_junction_into_the_collection_is_skipped() {
        let target = temp("junction-self-target");
        let sub = target.join("sub");
        fs::create_dir_all(&sub).unwrap();
        valid_pdf(&sub.join("inside.pdf"));
        let self_link = target.join("self");
        make_junction(&self_link, &target);

        let selected = self_link.join("sub").join("inside.pdf");
        let outcome =
            copy_source_drawings(&target, &[selected.display().to_string()]).expect("processed");

        assert!(outcome.added.is_empty());
        assert!(outcome.skipped_existing.iter().any(|name| name == "inside.pdf"));
        assert_eq!(fs::read_dir(&target).unwrap().flatten().filter(|e| {
            e.file_name().to_string_lossy() == "inside.pdf"
        }).count(), 0, "the file must not be duplicated at the root");

        fs::remove_dir(&self_link).unwrap();
        let _ = fs::remove_dir_all(&target);
    }
}

#[cfg(test)]
mod migration_tests {
    use super::{classify_migration_source, looks_like_engine_project, verify_copy, MigrateProjectReq};
    use std::fs;
    use std::path::PathBuf;

    fn temp(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("bim-migrate-{}-{}", tag, std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn faithful_copy_verifies_and_tampering_is_detected() {
        let src = temp("src");
        let dst = temp("dst");
        fs::write(src.join("a.txt"), b"hello").unwrap();
        fs::create_dir_all(src.join("sub")).unwrap();
        fs::write(src.join("sub").join("b.bin"), [0u8, 1, 2, 3]).unwrap();

        fs::create_dir_all(dst.join("sub")).unwrap();
        fs::write(dst.join("a.txt"), b"hello").unwrap();
        fs::write(dst.join("sub").join("b.bin"), [0u8, 1, 2, 3]).unwrap();
        assert_eq!(verify_copy(&src, &dst).unwrap(), 2);

        // A single changed byte must be rejected.
        fs::write(dst.join("sub").join("b.bin"), [0u8, 1, 2, 9]).unwrap();
        assert!(verify_copy(&src, &dst).is_err());

        // A missing file must be rejected.
        fs::write(dst.join("sub").join("b.bin"), [0u8, 1, 2, 3]).unwrap();
        fs::remove_file(dst.join("a.txt")).unwrap();
        assert!(verify_copy(&src, &dst).is_err());

        let _ = fs::remove_dir_all(&src);
        let _ = fs::remove_dir_all(&dst);
    }

    #[test]
    fn migration_source_classification_rejects_unsafe_paths() {
        let our_root = PathBuf::from(r"C:\Users\x\AppData\Local\Teikningayfirferd\engine");
        let dest = our_root.join("prj-new");
        let foreign = PathBuf::from(r"C:\Users\x\.teikningayfirferd");

        // inside our own root
        assert!(classify_migration_source(&our_root.join("prj-1"), &our_root, &dest).is_err());
        // equal to our own root
        assert!(classify_migration_source(&our_root, &our_root, &dest).is_err());
        // an ancestor of our root (e.g. %LOCALAPPDATA%) -> would recurse
        assert!(classify_migration_source(
            &PathBuf::from(r"C:\Users\x\AppData\Local"),
            &our_root,
            &dest
        )
        .is_err());
        // the destination itself / overlap
        assert!(classify_migration_source(&dest, &our_root, &dest).is_err());
        // the OTHER distribution's root IS an allowed source for the copy-based
        // migration (that is the supported cross-distribution transfer).
        assert!(classify_migration_source(
            &foreign.join("engine").join("prj-2"),
            &our_root,
            &dest
        )
        .is_ok());
        // a normal external project directory is accepted
        assert!(classify_migration_source(&PathBuf::from(r"D:\exports\prj-9"), &our_root, &dest).is_ok());
    }

    #[test]
    fn migrate_request_accepts_documented_wire_shape() {
        let full: MigrateProjectReq = serde_json::from_value(serde_json::json!({
            "name": "x",
            "description": "d",
            "source_engine_data_dir": "C:/src",
            "run_id": "run-1"
        }))
        .unwrap();
        assert_eq!(full.name, "x");
        assert_eq!(full.source_engine_data_dir, "C:/src");
        assert_eq!(full.run_id.as_deref(), Some("run-1"));

        // `run_id` and `description` are optional on the wire.
        let minimal: MigrateProjectReq = serde_json::from_value(serde_json::json!({
            "name": "y",
            "source_engine_data_dir": "C:/src2"
        }))
        .unwrap();
        assert!(minimal.run_id.is_none());
        assert_eq!(minimal.description, "");
    }

    #[test]
    fn engine_project_detection_requires_database() {
        let dir = temp("proj");
        assert!(!looks_like_engine_project(&dir));
        fs::write(dir.join("bim_review.sqlite3"), b"x").unwrap();
        assert!(looks_like_engine_project(&dir));
        let _ = fs::remove_dir_all(&dir);
    }
}

#[cfg(test)]
mod analysis_mode_tests {
    use super::{
        normalize_analysis_mode, offline_responses_for_mode, v2_runtime_available_for,
    };

    #[test]
    fn analysis_mode_defaults_to_v1_and_accepts_the_v2_spelling() {
        assert_eq!(normalize_analysis_mode(None).unwrap(), "v1");
        assert_eq!(normalize_analysis_mode(Some("")).unwrap(), "v1");
        assert_eq!(normalize_analysis_mode(Some(" V1 ")).unwrap(), "v1");
        assert_eq!(normalize_analysis_mode(Some("heild")).unwrap(), "v1");
        assert_eq!(
            normalize_analysis_mode(Some("V2_Engineering")).unwrap(),
            "v2_engineering"
        );
        assert_eq!(normalize_analysis_mode(Some("v2")).unwrap(), "v2_engineering");
    }

    #[test]
    fn analysis_mode_rejects_unknown_values() {
        assert!(normalize_analysis_mode(Some("v3")).is_err());
        assert!(normalize_analysis_mode(Some("turbo")).is_err());
    }

    #[test]
    fn offline_fixture_is_forwarded_only_for_the_v2_mode() {
        // The structured offline fixture is process-scoped test configuration: it
        // is forwarded for the V2 mode and for nothing else.
        assert_eq!(
            offline_responses_for_mode("v2_engineering", Some(" C:/synthetic/r.json ")),
            Some("C:/synthetic/r.json".to_string())
        );
        assert_eq!(offline_responses_for_mode("v1", Some("C:/synthetic/r.json")), None);
        assert_eq!(offline_responses_for_mode("v2_engineering", None), None);
        assert_eq!(offline_responses_for_mode("v2_engineering", Some("  ")), None);
    }

    #[test]
    fn start_analysis_builds_the_fixture_option_through_the_helper() {
        // Bind the assertion to the real call site: `start_analysis` must derive
        // `options.offline_responses` through `offline_responses_for_mode` (and
        // the process-scoped env), never from the frontend request. A revert to a
        // request-sourced path would reintroduce an arbitrary user-controlled file.
        let src = include_str!("commands.rs").replace("\r\n", "\n");
        assert!(
            src.contains(
                "options.offline_responses =\n        offline_responses_for_mode(&analysis_mode, v2_offline_fixture_env().as_deref());"
            ),
            "start_analysis must derive offline_responses via offline_responses_for_mode"
        );
        // The frontend request type must not carry a fixture path.
        let req_struct = src
            .split("pub struct StartAnalysisReq")
            .nth(1)
            .and_then(|s| s.split('}').next())
            .unwrap_or("");
        assert!(
            !req_struct.contains("offline_responses"),
            "StartAnalysisReq must not accept a fixture path from the frontend"
        );
    }

    #[test]
    fn a_saved_key_reaches_only_a_cloud_analysis() {
        // EV-15B-7: the credential-carrying bridge is chosen only for the live V2
        // route or a V1 cloud request; a local "heild" run gets the plain bridge.
        let src = include_str!("commands.rs");
        assert!(
            src.contains("let bridge = if live_v2 || (req.level == \"heild\" && !is_v2 && req.cloud) {"),
            "the key must only travel with an explicit cloud request"
        );
        assert!(
            !src.contains("let bridge = if live_v2 || (req.level == \"heild\" && !is_v2) {"),
            "the key must never travel with a non-cloud heild request"
        );
    }

    #[test]
    fn start_analysis_binds_live_v2_to_a_recorded_content_bound_consent() {
        // The live V2 route must derive its authorization from the *recorded*
        // project consent (content-bound), never from frontend text or the mere
        // presence of an API key, and must inject it via the bridge environment.
        let src = include_str!("commands.rs");
        assert!(
            src.contains("let live_v2 = is_v2 && req.level == \"heild\" && req.cloud;"),
            "live V2 must require the explicit cloud request"
        );
        assert!(
            src.contains("state.v2_consents.state(&project.id, &current)"),
            "start_analysis must check the recorded live-V2 consent state"
        );
        assert!(
            src.contains("bridge.with_v2_live_consent(live_consent_json)"),
            "the live consent must be injected through the bridge"
        );
        // The frontend request must never carry consent scope/ceiling.
        let req_struct = src
            .split("pub struct StartAnalysisReq")
            .nth(1)
            .and_then(|s| s.split('}').next())
            .unwrap_or("");
        assert!(
            !req_struct.contains("consent") && !req_struct.contains("scope"),
            "StartAnalysisReq must not accept consent scope from the frontend"
        );
    }

    #[test]
    fn set_v2_live_authorization_requires_an_available_runtime() {
        let src = include_str!("commands.rs");
        let body = src
            .split("pub fn set_v2_live_authorization")
            .nth(1)
            .and_then(|s| s.split("\n}").next())
            .unwrap_or("");
        assert!(
            body.contains("require_v2_runtime()?"),
            "granting a live-V2 consent must require an enabled V2 runtime"
        );
    }

    #[test]
    fn installed_distributions_never_report_a_dev_runtime() {
        let src = include_str!("commands.rs");
        assert!(
            src.contains("!crate::paths::is_installed()")
                && src.contains("&& !crate::paths::is_installed_dev()")
                && src.contains("&& !crate::paths::is_installed_pilot()")
                && src.contains("&& v2_dev_enabled()"),
            "the installed release, the isolated qualification build and the PILOT \
             build must never expose the DEV runtime controls"
        );
    }

    #[test]
    fn local_engineering_runtime_is_enabled_for_both_installed_distributions() {
        assert!(v2_runtime_available_for(true, false, false));
        assert!(v2_runtime_available_for(false, true, false));
        assert!(v2_runtime_available_for(false, false, true));
        assert!(!v2_runtime_available_for(false, false, false));
    }

    #[test]
    fn start_analysis_refuses_v2_outside_the_installed_root() {
        let src = include_str!("commands.rs");
        let body = src
            .split("pub fn start_analysis")
            .nth(1)
            .and_then(|s| s.split("\n}").next())
            .unwrap_or("");
        assert!(
            body.contains("crate::paths::v2_allowed_root()"),
            "V2 start must be confined to the runtime's allowed data root"
        );
        assert!(
            body.contains("V2-greining má aðeins keyra"),
            "an off-root V2 start must fail closed with a clear message"
        );
    }

    #[test]
    fn set_v2_live_authorization_binds_the_project_data_root() {
        // The consent must bind the exact engine data directory of the project
        // (the DEV real-project trial root) and refuse a foreign distribution
        // root, so the engine can authorize the normal DEV data root for a live
        // trial without a disposable app-root override.
        let src = include_str!("commands.rs").replace("\r\n", "\n");
        assert!(
            src.contains("let data_root = project.engine_data_dir.clone();"),
            "the consent must bind the project's engine data directory"
        );
        assert!(
            src.contains("crate::paths::path_within(Path::new(&data_root), root)"),
            "the grant must refuse a foreign distribution data root"
        );
        assert!(
            src.contains("ceiling,\n            data_root,"),
            "the bound data root must be passed into the recorded consent"
        );
    }
}

#[cfg(test)]
mod v2_dev_tests {
    use super::v2_dev_flag;

    #[test]
    fn v2_dev_flag_fails_closed() {
        assert!(v2_dev_flag(Some("1")));
        assert!(!v2_dev_flag(None));
        assert!(!v2_dev_flag(Some("0")));
        assert!(!v2_dev_flag(Some("true")));
        assert!(!v2_dev_flag(Some("")));
    }
}

#[cfg(test)]
mod offline_review_request_tests {
    use super::validate_offline_review_request;

    #[test]
    fn full_offline_review_requires_heild_v2() {
        assert!(validate_offline_review_request("heild", true, true, true).is_ok());
        assert!(validate_offline_review_request("grunn", true, true, true).is_err());
        assert!(validate_offline_review_request("heild", false, true, true).is_err());
    }

    #[test]
    fn ocr_requires_the_explicit_full_review() {
        assert!(validate_offline_review_request("heild", true, false, true).is_err());
        assert!(validate_offline_review_request("heild", true, true, false).is_ok());
    }
}
#[cfg(test)]
mod qualification_tests {
    use super::{
        qualification_available, qualification_command, qualification_task_kind_matches,
        validate_qualification_task,
    };

    #[test]
    fn qualification_is_available_in_the_portable_test_distribution() {
        // The test build is the portable distribution. The installed release
        // branch is compile-time and refuses the capability.
        assert!(qualification_available().is_ok());
    }

    #[test]
    fn g5_task_ids_are_strictly_bounded() {
        for task in ["G5-Q1", "G5-Q6", "G5-T1", "G5-T6"] {
            assert!(validate_qualification_task(task).is_ok(), "{task}");
        }
        for task in [
            "G5-Q0",
            "G5-Q7",
            "G5-X1",
            "G5-Q",
            "G5-Q10",
            "Q1",
            "G5-Q1 ",
            "../G5-Q1",
        ] {
            assert!(validate_qualification_task(task).is_err(), "{task}");
        }
    }

    #[test]
    fn record_kind_selects_an_explicit_bridge_command() {
        assert_eq!(qualification_command("draft").unwrap(), "qualification-draft");
        assert_eq!(
            qualification_command("decision").unwrap(),
            "qualification-record"
        );
        assert_eq!(qualification_command("trial").unwrap(), "qualification-trial");
        assert!(qualification_command("record").is_err());
        assert!(qualification_command("").is_err());
    }

    #[test]
    fn decision_and_trial_task_families_do_not_mix() {
        assert!(qualification_task_kind_matches("G5-Q1", "decision").is_ok());
        assert!(qualification_task_kind_matches("G5-Q1", "draft").is_ok());
        assert!(qualification_task_kind_matches("G5-T1", "trial").is_ok());
        assert!(qualification_task_kind_matches("G5-T1", "draft").is_ok());
        assert!(qualification_task_kind_matches("G5-Q1", "trial").is_err());
        assert!(qualification_task_kind_matches("G5-T1", "decision").is_err());
    }
}
