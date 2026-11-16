//! Teikningayfirferð — Tauri 2 desktop shell (Windows GNU target only).
//!
//! Thin bridge between the Icelandic frontend and the existing Python analysis
//! engine. No engineering comparison logic lives here.

mod bridge;
mod commands;
pub mod authorization;
pub mod credentials;
mod deletion;
mod envelope;
mod error;
mod job_object;
mod jobs;
mod orphans;
mod paths;
mod registry;
mod settings;
mod v2_consent;

// The lib's own unit-test binary must embed the same Common-Controls v6
// side-by-side manifest that tauri-build links into the application binary.
// Without it, a GNU test binary resolves `comctl32.dll!TaskDialogIndirect`
// (statically imported via `rfd`) against the legacy v5 common controls, which
// do not export it, and the process dies at load with
// STATUS_ENTRYPOINT_NOT_FOUND (0xC0000139) before any test runs.
//
// `+whole-archive` forces the resource objects in `libresource.a` to be pulled
// without a referenced symbol. The attribute is `cfg(test)`-only, so ordinary
// library and application builds never link a second copy (which the GNU
// linker rejects with `.rsrc merge failure`). The archive location is published
// by `build.rs` via `rustc-link-search`; integration tests are covered there by
// `rustc-link-arg-tests`.
#[cfg(all(test, windows))]
#[link(name = "resource", kind = "static", modifiers = "+whole-archive")]
extern "C" {}

use std::sync::Mutex;

use tauri::Manager;

/// WebView2 runtime detection and user-facing startup diagnostics.
///
/// The Tauri window cannot be created without the Microsoft Edge WebView2
/// Evergreen runtime. A restricted corporate Windows machine may not have it,
/// and without this guard the failure is invisible to the user (the release
/// binary has no console). We therefore detect the runtime *before* building the
/// application and, when it is missing, show an accurate Icelandic message box
/// and exit instead of failing silently.
mod runtime_guard {
    /// The three standard bases under which the Evergreen runtime places
    /// `Microsoft\EdgeWebView\Application\<version>\msedgewebview2.exe`.
    fn candidate_bases() -> Vec<std::path::PathBuf> {
        let mut bases = Vec::new();
        for key in ["ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"] {
            if let Some(v) = std::env::var_os(key) {
                let p = std::path::PathBuf::from(v);
                if p.is_absolute() {
                    bases.push(p);
                }
            }
        }
        bases
    }

    /// True when a `msedgewebview2.exe` exists under one of the standard bases.
    fn runtime_on_disk() -> bool {
        for base in candidate_bases() {
            let app = base
                .join("Microsoft")
                .join("EdgeWebView")
                .join("Application");
            let Ok(entries) = std::fs::read_dir(&app) else {
                continue;
            };
            for entry in entries.flatten() {
                if entry
                    .path()
                    .join("msedgewebview2.exe")
                    .is_file()
                {
                    return true;
                }
            }
        }
        false
    }

    #[cfg(windows)]
    mod registry {
        use std::ffi::{c_void, OsStr};
        use std::os::windows::ffi::OsStrExt;

        const HKEY_CURRENT_USER: isize = 0x8000_0001u32 as isize;
        const HKEY_LOCAL_MACHINE: isize = 0x8000_0002u32 as isize;
        const RRF_RT_REG_SZ: u32 = 0x0000_0002;
        const RRF_SUBKEY_WOW6432KEY: u32 = 0x0002_0000;
        const ERROR_SUCCESS: i32 = 0;

        #[link(name = "advapi32")]
        extern "system" {
            fn RegGetValueW(
                hkey: isize,
                lpsubkey: *const u16,
                lpvalue: *const u16,
                dwflags: u32,
                pdwtype: *mut u32,
                pvdata: *mut c_void,
                pcbdata: *mut u32,
            ) -> i32;
        }

        fn wide(s: &str) -> Vec<u16> {
            OsStr::new(s).encode_wide().chain(std::iter::once(0)).collect()
        }

        fn key_has_pv(hkey: isize, subkey: &str, extra_flags: u32) -> bool {
            let sub = wide(subkey);
            let val = wide("pv");
            let mut buf = [0u16; 260];
            let mut cb: u32 = (buf.len() * std::mem::size_of::<u16>()) as u32;
            let mut ty: u32 = 0;
            let rc = unsafe {
                RegGetValueW(
                    hkey,
                    sub.as_ptr(),
                    val.as_ptr(),
                    RRF_RT_REG_SZ | extra_flags,
                    &mut ty,
                    buf.as_mut_ptr() as *mut c_void,
                    &mut cb,
                )
            };
            rc == ERROR_SUCCESS && cb > std::mem::size_of::<u16>() as u32
        }

        /// Check the documented WebView2 client-id key in every documented
        /// location/view (per-user, per-machine 32-bit view, per-machine 64-bit
        /// view).
        pub fn present() -> bool {
            const SUBKEY: &str =
                "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
            key_has_pv(HKEY_CURRENT_USER, SUBKEY, 0)
                || key_has_pv(HKEY_LOCAL_MACHINE, SUBKEY, RRF_SUBKEY_WOW6432KEY)
                || key_has_pv(HKEY_LOCAL_MACHINE, SUBKEY, 0)
        }
    }

    #[cfg(not(windows))]
    mod registry {
        pub fn present() -> bool {
            true
        }
    }

    /// True when the WebView2 Evergreen runtime can be located.
    pub fn webview2_present() -> bool {
        registry::present() || runtime_on_disk()
    }

    #[cfg(windows)]
    fn message_box(caption: &str, text: &str) {
        use std::ffi::{c_void, OsStr};
        use std::os::windows::ffi::OsStrExt;

        const MB_OK: u32 = 0x0000_0000;
        const MB_ICONERROR: u32 = 0x0000_0010;
        const MB_SETFOREGROUND: u32 = 0x0001_0000;

        #[link(name = "user32")]
        extern "system" {
            fn MessageBoxW(
                hwnd: *mut c_void,
                text: *const u16,
                caption: *const u16,
                utype: u32,
            ) -> i32;
        }

        fn wide(s: &str) -> Vec<u16> {
            OsStr::new(s).encode_wide().chain(std::iter::once(0)).collect()
        }

        let text = wide(text);
        let caption = wide(caption);
        unsafe {
            MessageBoxW(
                std::ptr::null_mut(),
                text.as_ptr(),
                caption.as_ptr(),
                MB_OK | MB_ICONERROR | MB_SETFOREGROUND,
            );
        }
    }

    #[cfg(not(windows))]
    fn message_box(_caption: &str, _text: &str) {}

    /// The Icelandic message shown when the WebView2 runtime is unavailable.
    pub fn missing_message() -> String {
        "Forritið getur ekki birt viðmótið vegna þess að Microsoft Edge WebView2 \
         keyrsluumhverfið (WebView2 Runtime) er ekki uppsett á þessari tölvu.\n\n\
         Leystu þetta með einum af eftirfarandi hætti:\n\
         1. Sæktu og settu upp „Evergreen Standalone Installer“ frá Microsoft:\n\
            https://developer.microsoft.com/microsoft-edge/webview2/\n\
         2. Eða settu upp Microsoft Edge (Chromium) nýjustu útgáfu, sem inniheldur \
         WebView2.\n\n\
         Athugaðu að stjórnanda getur þurft að heimila uppsetninguna á þessari vél. \
         Forritið hefst aftur eftir að WebView2 hefur verið uppsett."
            .to_string()
    }

    /// Abort startup with an accurate Icelandic diagnostic when WebView2 is
    /// missing. Never fails silently.
    pub fn ensure_webview2_or_exit() {
        if webview2_present() {
            return;
        }
        message_box("Teikningayfirferð — WebView2 vantar", &missing_message());
        std::process::exit(1);
    }

    /// Report a fatal startup error (e.g. window creation failed for another
    /// reason) with an Icelandic surface and the technical detail.
    pub fn fatal(message_is: &str, detail: &str) -> ! {
        let text = if detail.trim().is_empty() {
            message_is.to_string()
        } else {
            format!("{message_is}\n\nTæknilegar upplýsingar:\n{detail}")
        };
        message_box("Teikningayfirferð — ræsing mistókst", &text);
        std::process::exit(1);
    }
}

/// Enable the WebView2 remote-debugging port **only** for an explicitly
/// initiated local test run.
///
/// The port is disabled during ordinary startup. A test harness opts in by
/// setting `BIM_DEBUG_WS_PORT=<port>` before launching the executable; the
/// value is validated and ignored unless this is a debug build. The WebView2
/// argument must be injected *before* the webview is created, so it is set here
/// at the very top of `run()`.
fn maybe_enable_remote_debugging() {
    if !cfg!(debug_assertions) {
        return;
    }
    let Ok(raw) = std::env::var("BIM_DEBUG_WS_PORT") else {
        return;
    };
    let port: u16 = match raw.trim().parse() {
        Ok(p) if p > 0 => p,
        _ => {
            eprintln!("BIM_DEBUG_WS_PORT='{raw}' is not a valid port; remote debugging stays disabled");
            return;
        }
    };
    let arg = format!("--remote-debugging-port={port}");
    // Preserve any args a test harness may already have set.
    let existing = std::env::var("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS").unwrap_or_default();
    let combined = if existing.trim().is_empty() {
        arg
    } else if existing.contains("--remote-debugging-port") {
        existing
    } else {
        format!("{existing} {arg}")
    };
    std::env::set_var("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", combined);
    eprintln!("WebView2 remote debugging enabled on port {port} (explicit test run).");
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // Distribution/identifier identity guard — deliberately at the very start of `run()`,
    // before any WebView2/WebView runtime or filesystem initialization.
    //
    // The compiled-in distribution must match the application identifier this
    // binary was actually packaged with (for example a qualification build that
    // kept the release identifier, or a release build carrying the DEV
    // identifier). A mismatched build must not start and must never risk sharing
    // a data root or a WebView2 profile with the wrong distribution.
    //
    // Why here and not in the Tauri `setup` hook: `tauri::Builder::build`/`run`
    // creates the webview runtime, then builds the configured windows/webviews
    // (which create the WebView2 environment and its user-data directory) and
    // *only then* invokes the user `setup` hook, so a setup-time check would
    // already be too late. The identifier is available before any of that from
    // the compile-time generated context, which embeds exactly the merged
    // configuration the application bundles — the same value `app.config()`
    // returns at runtime.
    let context = tauri::generate_context!();
    if let Err(err) =
        paths::check_distribution_matches_identifier(context.config().identifier.as_str())
    {
        runtime_guard::fatal(
            "Forritið er ekki rétt byggt fyrir þetta auðkenni og getur ekki haldið áfram.",
            &paths::redact(&err.to_string()),
        );
    }
    // Fail loudly and helpfully (never silently) when the WebView2 runtime is
    // absent, before any window-creation attempt.
    runtime_guard::ensure_webview2_or_exit();
    maybe_enable_remote_debugging();
    let outcome = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            // Never panic into a silent exit: with `panic = "abort"` and no
            // console, an `expect` here would abort with no user-visible
            // diagnostic. Report the failure with the same Icelandic message
            // box used for a missing WebView2 runtime.
            let tauri_data_dir = match app.path().app_data_dir() {
                Ok(dir) => dir,
                Err(err) => runtime_guard::fatal(
                    "Forritið gat ekki fundið gagnamöppu sína og getur ekki haldið áfram.",
                    &paths::redact(&err.to_string()),
                ),
            };
            // Canonical, non-virtualized root (see `paths`): the registry,
            // settings and engine databases must be identical for Rust and the
            // Store-Python engine.
            let app_data_dir = paths::app_root(&tauri_data_dir)?;
            let engine_data_root = paths::engine_data_root(&app_data_dir.join("engine"))?;

            let settings = settings::SettingsStore::new(&app_data_dir)?;
            let registry = registry::Registry::new(&app_data_dir)?;
            let authorizations = authorization::AuthorizationStore::new(&app_data_dir)?;
            let v2_consents = v2_consent::V2ConsentStore::new(&app_data_dir)?;
            // Complete any permanent deletion that was interrupted between the
            // filesystem removal and the registry update. Non-destructive: it
            // never removes a directory and never guesses at data.
            let _reconciled = deletion::reconcile_pending_deletions(&registry, &app_data_dir);
            let initial = settings.load()?;
            let bridge = bridge::Bridge::new(
                initial.python_path.as_deref(),
                initial.engine_dir.as_deref(),
            );
            // Verify the interpreter and engine at startup. The result is kept
            // so the diagnostics view can report it without re-running Python.
            let startup = commands::StartupCheck::run(bridge);

            let state = commands::AppState {
                app_data_dir,
                engine_data_root,
                registry,
                authorizations,
                v2_consents,
                settings,
                jobs: jobs::JobManager::default(),
                start_transition: Mutex::new(()),
                startup: Mutex::new(Some(startup)),
                last_report: Mutex::new(None),
            };
            app.manage(state);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::diagnostics,
            commands::get_settings,
            commands::save_settings,
            commands::get_ai_settings,
            commands::save_ai_key,
            commands::delete_ai_key,
            commands::test_ai_connection,
            commands::list_projects,
            commands::create_project,
            commands::import_project,
            commands::migrate_project,
            commands::update_project,
            commands::remove_project,
            commands::delete_project_data,
            commands::scan_orphaned_projects,
            commands::delete_orphaned_project_data,
            commands::project_verify,
            commands::relink_project,
            commands::choose_folder,
            commands::choose_pdf_files,
            commands::add_source_drawings,
            commands::inspect_folder,
            commands::draft_project,
            commands::draft_project_ai,
            commands::authorize_folder_ai,
            commands::revoke_folder_ai,
            commands::folder_ai_authorization,
            commands::list_engine_runs,
            commands::app_info,
            commands::reveal_folder,
            commands::read_review_contract,
            commands::read_drawing_evidence,
            commands::ask_review,
            commands::review_assistant_info,
            commands::read_dimension_annotations,
            commands::read_view_references,
            commands::review_finding,
            commands::review_findings_bulk,
            commands::review_history,
            commands::qualification_capability,
            commands::qualification_package,
            commands::qualification_interpretation,
            commands::qualification_save,
            commands::qualification_export,
            commands::resolve_source,
            commands::read_source_pdf,
            commands::generate_review_report,
            commands::open_last_report,
            commands::run_status,
            commands::visual_status,
            commands::ocr_status,
            commands::services_status,
            commands::set_cloud_authorization,
            commands::v2_live_authorization,
            commands::set_v2_live_authorization,
            commands::start_analysis,
            commands::analysis_job,
            commands::recover_interrupted_analysis,
            commands::reconcile_interrupted_run,
            commands::stop_analysis,
            commands::pause_analysis,
            commands::v2_available,
    commands::v2_dev_available,
            commands::v2_dev_run,
            commands::v2_dev_status,
        ])
        .run(context);
    if let Err(err) = outcome {
        runtime_guard::fatal(
            "Forritið gat ekki opnað gluggann.",
            &paths::redact(&err.to_string()),
        );
    }
}
