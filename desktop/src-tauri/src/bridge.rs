//! Bridge to the existing Python analysis engine.
//!
//! Every call to the engine goes through `bridge/bim_bridge.py`, which exposes a
//! narrow JSON interface. This module only *locates* the interpreter and script
//! and marshals arguments; it never builds engine commands from arbitrary
//! frontend text. Command arguments are validated JSON values produced by the
//! Rust command layer.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc;
use std::time::{Duration, Instant};

use serde_json::Value;

use crate::envelope::BridgeEnvelope;
use crate::error::{AppError, AppResult};
use crate::credentials::SecretString;
use crate::job_object;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// Environment override naming an explicit bridge executable (packaged engine).
pub const BRIDGE_EXE_ENV: &str = "BIM_BRIDGE_EXE";

/// File name of the bundled, self-contained engine executable (PyInstaller).
const FROZEN_BRIDGE_FILENAME: &str = "bim_bridge.exe";

/// Default deadline for a synchronous engine call.
///
/// Read-only projections are expected to finish well inside this bound. A
/// genuinely hung child is killed and reported truthfully rather than leaving
/// the UI waiting forever. Long-running work (full analysis) does not use this
/// path: it is run by the job runner with its own lifecycle and cancellation.
pub const DEFAULT_ENGINE_TIMEOUT: Duration = Duration::from_secs(120);

/// A resolved bridge launcher.
///
/// Either a development interpreter plus the repository bridge script, or the
/// bundled, self-contained engine executable produced for the portable pilot.
#[derive(Debug, Clone)]
pub struct Bridge {
    /// The launcher executable: a Python interpreter (development) or the
    /// bundled frozen engine executable (packaged pilot).
    pub python: PathBuf,
    /// The bridge script. Present only for the interpreter launcher; `None`
    /// when [`Bridge::python`] is the frozen engine executable itself.
    pub script: Option<PathBuf>,
    pub engine_dir: Option<PathBuf>,
    /// Resolved AI credential, injected into the child *environment* only.
    /// [`SecretString`] redacts itself from `Debug`, so this field can never
    /// leak into a log or an error message.
    pub api_key: SecretString,
    /// The content-bound live-V2 consent document (`BIM_V2_LIVE_CONSENT`),
    /// injected into the child *environment* only and read by the engine solely
    /// in the V2 engineering mode. It contains identities/scope, never a secret
    /// or a drawing payload.
    pub v2_live_consent: Option<String>,
    /// The exact data root the isolated qualification distribution authorizes
    /// for its own engine child (`BIM_V2_QUALIFICATION_ROOT`). `None` for every
    /// other distribution.
    pub v2_qualification_root: Option<PathBuf>,
}

impl Bridge {
    /// Build a bridge using an optional Python override and engine-dir override.
    ///
    /// Precedence:
    /// 1. A bundled frozen engine executable next to this application
    ///    ([`resolve_frozen_bridge`]) — the packaged pilot path. It needs no
    ///    Python, no `pip` and no repository, and is the trusted launcher.
    /// 2. A development interpreter (explicit override or `BIM_PYTHON`/`PATH`)
    ///    plus the repository bridge script — the documented development model.
    pub fn new(python_override: Option<&str>, engine_dir: Option<&str>) -> AppResult<Self> {
        // Packaged pilot: a self-contained engine executable is authoritative.
        if let Some(frozen) = resolve_frozen_bridge() {
            return Ok(Self {
                python: frozen,
                script: None,
                // The engine is embedded in the executable; a source-tree
                // engine directory is neither required nor forwarded.
                engine_dir: None,
                api_key: SecretString::default(),
                v2_live_consent: None,
                v2_qualification_root: None,
            });
        }
        // Development layout: interpreter + repository bridge script.
        let script = resolve_script()?;
        let engine_dir = engine_dir
            .map(|s| PathBuf::from(s))
            .or_else(|| std::env::var("BIM_ENGINE_DIR").ok().map(PathBuf::from));
        let python = match python_override {
            Some(p) if !p.trim().is_empty() => {
                let candidate = PathBuf::from(p);
                if candidate.exists() {
                    candidate
                } else if is_on_path(p) {
                    PathBuf::from(p)
                } else {
                    return Err(AppError::Message(format!(
                        "Python-túlkur á stilltri slóð fannst ekki: {p}"
                    )));
                }
            }
            _ => resolve_python()?,
        };
        Ok(Self {
            python,
            script: Some(script),
            engine_dir,
            api_key: SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        })
    }

    /// Attach a resolved credential for the child environment.
    pub fn with_api_key(mut self, key: Option<String>) -> Self {
        self.api_key = SecretString::new(key);
        self
    }

    /// Attach the content-bound live-V2 consent document for the child
    /// environment. It is read by the engine only in the V2 engineering mode.
    pub fn with_v2_live_consent(mut self, consent: Option<String>) -> Self {
        self.v2_live_consent = consent.filter(|c| !c.trim().is_empty());
        self
    }

    /// Attach the qualification distribution's own authorized engine data root.
    /// Ignored by every other distribution; the child receives it only when the
    /// compiled build is the isolated qualification distribution.
    pub fn with_v2_qualification_root(mut self, root: Option<PathBuf>) -> Self {
        self.v2_qualification_root = root;
        self
    }

    fn base_command(&self) -> Command {
        let mut cmd = Command::new(&self.python);
        // Force UTF-8 for all interpreter I/O so Icelandic survives the pipe.
        // For the frozen engine executable these variables are inert, but they
        // are harmless and keep the two launch modes uniform.
        cmd.env("PYTHONUTF8", "1").env("PYTHONIOENCODING", "utf-8");
        // Only the interpreter launcher needs an entry script (`python -X utf8
        // <script>`). The frozen engine executable receives only the command and
        // its arguments.
        if let Some(script) = &self.script {
            cmd.arg("-X").arg("utf8").arg(script);
        }
        if let Some(dir) = &self.engine_dir {
            cmd.env("BIM_ENGINE_DIR", dir);
        }
        // Hand the credential to the analysis process through its environment,
        // never through argv (argv is visible in process listings and can be
        // captured in logs/crash reports). When this bridge carries no credential
        // the variable is explicitly removed, so an ambient key in the desktop
        // process environment is never inherited by a credential-free run.
        match self.api_key.expose() {
            Some(key) => {
                cmd.env(crate::credentials::DEEPSEEK_KEY_ENV, key);
            }
            None => {
                cmd.env_remove(crate::credentials::DEEPSEEK_KEY_ENV);
            }
        }
        // A live-V2 consent travels through the child environment too (never
        // argv); it carries only source identities and scope, never content. When
        // this bridge carries no consent the variable is removed, so an ambient
        // consent is never inherited by a non-live (offline/mock) run.
        match &self.v2_live_consent {
            Some(consent) => {
                cmd.env(crate::v2_consent::ENV_V2_LIVE_CONSENT, consent);
            }
            None => {
                cmd.env_remove(crate::v2_consent::ENV_V2_LIVE_CONSENT);
            }
        }
        // The runtime flag is decided by the compiled distribution, never by the
        // frontend or an inherited user variable. The installed release enables
        // the production V2 runtime for its own engine child and removes every
        // DEV-only seam; every other distribution keeps the DEV/test behaviour.
        if crate::paths::is_installed() {
            cmd.env(crate::v2_consent::ENV_V2_PRODUCTION, "1");
            cmd.env_remove(crate::v2_consent::ENV_V2_QUALIFICATION);
            cmd.env_remove(crate::v2_consent::ENV_V2_QUALIFICATION_ROOT);
            cmd.env_remove("BIM_V2_DEV");
            cmd.env_remove("BIM_V2_OFFLINE_RESPONSES");
            cmd.env_remove("BIM_V2_SYNTHETIC_ROOTS");
            // Experimental OCR is not a production capability. Never inherit an
            // ambient opt-in from the installed desktop process.
            cmd.env_remove("BIM_OCR_EXPERIMENTAL");
            cmd.env_remove("BIM_OCR_FUSION");
        } else if crate::paths::is_installed_dev() || crate::paths::is_installed_pilot() {
            // The isolated qualification and PILOT distributions exercise the
            // same local deterministic/offline engineering layer as the
            // release, confined to their own resolved data root. The engine
            // refuses a live consent and the provider seams in this runtime.
            cmd.env(crate::v2_consent::ENV_V2_QUALIFICATION, "1");
            match &self.v2_qualification_root {
                Some(root) => {
                    cmd.env(
                        crate::v2_consent::ENV_V2_QUALIFICATION_ROOT,
                        root.as_os_str(),
                    );
                }
                None => {
                    cmd.env_remove(crate::v2_consent::ENV_V2_QUALIFICATION_ROOT);
                }
            }
            cmd.env_remove(crate::v2_consent::ENV_V2_PRODUCTION);
            cmd.env_remove("BIM_V2_DEV");
            cmd.env_remove("BIM_V2_OFFLINE_RESPONSES");
            cmd.env_remove("BIM_V2_SYNTHETIC_ROOTS");
            cmd.env_remove("BIM_OCR_EXPERIMENTAL");
            cmd.env_remove("BIM_OCR_FUSION");
        } else {
            cmd.env_remove(crate::v2_consent::ENV_V2_PRODUCTION);
            cmd.env_remove(crate::v2_consent::ENV_V2_QUALIFICATION);
            cmd.env_remove(crate::v2_consent::ENV_V2_QUALIFICATION_ROOT);
        }
        cmd.stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);
        cmd
    }

    /// Run a bridge command with the default deadline.
    pub fn call(&self, args: &[&str]) -> AppResult<Value> {
        let operation = args.first().copied().unwrap_or("óþekkt aðgerð");
        self.call_with_timeout(args, DEFAULT_ENGINE_TIMEOUT, operation)
    }

    /// Run a bridge command to completion, but never wait forever.
    ///
    /// The child's stdout/stderr are drained on dedicated threads so a full pipe
    /// cannot deadlock the wait. The child is polled with `try_wait`; on deadline
    /// expiry it is killed and reaped, and a truthful error naming the operation
    /// is returned. A timed-out call can therefore never report success.
    ///
    /// This is used only for bounded synchronous calls. The analysis pipeline is
    /// spawned by `jobs.rs`, which owns its own cancellation and progress state.
    pub fn call_with_timeout(
        &self,
        args: &[&str],
        timeout: Duration,
        operation: &str,
    ) -> AppResult<Value> {
        let mut child = self
            .base_command()
            .args(args)
            .spawn()
            .map_err(|e| {
                AppError::Message(format!("gat ekki ræst Python-brúna ({e}); er Python uppsett?"))
            })?;
        // Track the child in the process-wide crash-cleanup job: if this desktop
        // process terminates unexpectedly, the job handle closes and the child is
        // terminated rather than left orphaned. A child that exited immediately
        // is reported truthfully instead of as a failed assignment.
        job_object::assign_child(&mut child);

        let stdout = child.stdout.take();
        let stderr = child.stderr.take();
        let (out_tx, out_rx) = mpsc::channel::<Vec<u8>>();
        let (err_tx, err_rx) = mpsc::channel::<Vec<u8>>();
        if let Some(mut pipe) = stdout {
            let tx = out_tx.clone();
            std::thread::spawn(move || {
                let mut buf = Vec::new();
                let _ = pipe.read_to_end(&mut buf);
                let _ = tx.send(buf);
            });
        }
        if let Some(mut pipe) = stderr {
            let tx = err_tx.clone();
            std::thread::spawn(move || {
                let mut buf = Vec::new();
                let _ = pipe.read_to_end(&mut buf);
                let _ = tx.send(buf);
            });
        }

        let started = Instant::now();
        let status = loop {
            match child.try_wait() {
                Ok(Some(status)) => break status,
                Ok(None) => {}
                Err(e) => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(AppError::Detailed {
                        message: format!("gat ekki beðið eftir greiningarvélinni ({operation})."),
                        detail: Some(crate::paths::redact(&e.to_string())),
                    });
                }
            }
            if started.elapsed() >= timeout {
                let _ = child.kill();
                let _ = child.wait();
                // The readers normally finish immediately when the child dies.
                // Do not block the caller indefinitely on a pathological pipe.
                let err_tail = stderr_tail(&err_rx, 250);
                let detail = if err_tail.is_empty() {
                    format!(
                        "aðgerðin '{operation}' svaraði ekki innan {:.0} sekúndna; ferlinu var hætt",
                        timeout.as_secs_f64()
                    )
                } else {
                    format!(
                        "aðgerðin '{operation}' svaraði ekki innan {:.0} sekúndna; ferlinu var hætt. stderr: {err_tail}",
                        timeout.as_secs_f64()
                    )
                };
                return Err(AppError::Detailed {
                    message: format!(
                        "Greiningarvélin svaraði ekki innan {:.0} sekúndna við „{operation}“; ferlinu var hætt.",
                        timeout.as_secs_f64()
                    ),
                    detail: Some(crate::paths::redact(&detail)),
                });
            }
            std::thread::sleep(Duration::from_millis(50));
        };

        let stdout = out_rx
            .recv_timeout(Duration::from_secs(5))
            .unwrap_or_default();
        let stderr = err_rx
            .recv_timeout(Duration::from_secs(5))
            .unwrap_or_default();
        let stdout = String::from_utf8_lossy(&stdout);
        let stderr = String::from_utf8_lossy(&stderr);
        parse_envelope(&stdout, &stderr, status.success())
    }

    /// Spawn a bridge command without waiting (used by the analysis job runner).
    pub fn spawn(&self, args: &[&str]) -> AppResult<Child> {
        let mut child = self
            .base_command()
            .args(args)
            .spawn()
            .map_err(|e| AppError::Message(format!("gat ekki ræst Python-brúna ({e})")))?;
        // Assign immediately, before the engine can spawn any descendant, so the
        // whole process tree is covered by the crash-cleanup job.
        job_object::assign_child(&mut child);
        Ok(child)
    }
}

fn stderr_tail(rx: &mpsc::Receiver<Vec<u8>>, wait_ms: u64) -> String {
    match rx.recv_timeout(Duration::from_millis(wait_ms)) {
        Ok(buf) => {
            let text = String::from_utf8_lossy(&buf);
            let tail: String = text
                .trim()
                .chars()
                .rev()
                .take(600)
                .collect::<String>();
            tail.chars().rev().collect()
        }
        Err(_) => String::new(),
    }
}

fn parse_envelope(stdout: &str, stderr: &str, success: bool) -> AppResult<Value> {
    let envelope = BridgeEnvelope::parse_document(stdout).map_err(|parse_error| {
        let detail = if stdout.trim().is_empty() {
            let err_tail: String = stderr.trim().chars().rev().take(600).collect::<String>()
                .chars().rev().collect();
            format!("engin svör frá brúnni (success={success}): {parse_error}. stderr: {err_tail}")
        } else {
            // Truncate by characters, never by byte index: a malformed reply may
            // contain non-ASCII text, and slicing a UTF-8 string at an arbitrary
            // byte boundary panics (the release build is panic=abort).
            let excerpt: String = stdout.trim().chars().take(400).collect();
            format!("{parse_error}: {excerpt}")
        };
        AppError::Detailed {
            message: "Óvænt svar frá greiningarvélinni.".to_string(),
            detail: Some(crate::paths::redact(&detail)),
        }
    })?;
    // The protocol version is part of the contract. A shell paired with a
    // mismatched or stale engine must say so at the boundary instead of failing
    // later with a confusing missing-key error.
    envelope.validate_version().map_err(|mismatch| AppError::Detailed {
        message: "Greiningarvélin passar ekki við þessa útgáfu forritsins.".to_string(),
        detail: Some(crate::paths::redact(&format!(
            "{mismatch}. Engin greining var keyrð."
        ))),
    })?;
    if !envelope.ok {
        let message = envelope
            .error
            .clone()
            .unwrap_or_else(|| "óþekkt villa í brúnni".to_string());
        // A review-workflow refusal carries a machine `error_kind`; it is a
        // truthful, expected outcome with an Icelandic message and must not be
        // masked as an unexpected engine exception.
        let review_kind = envelope
            .error_kind
            .as_deref()
            .map(|k| k.starts_with("review_"))
            .unwrap_or(false);
        if review_kind {
            return Err(AppError::Review(message));
        }
        return Err(crate::error::from_backend(message));
    }
    Ok(envelope.data)
}

/// Locate the bundled, self-contained engine executable, if one is present.
///
/// The packaged pilot ships a PyInstaller *onedir* engine bundle (no Python
/// interpreter, no `pip`, no repository) alongside the application executable.
/// The executable is resolved absolutely, and the shipped bundle always wins so
/// an ambient environment variable cannot redirect a packaged build:
///
/// 1. `<dir of this application executable>/engine/bim_bridge.exe` — the
///    portable-ZIP layout,
/// 2. `<dir of this application executable>/bim_bridge.exe` — a flat layout,
/// 3. `BIM_BRIDGE_EXE` — an explicit absolute override, consulted only when the
///    application carries no bundle of its own (isolated development/test runs;
///    must name an existing file).
///
/// Returns `None` when no bundle is present (development checkout), so the
/// caller falls back to the interpreter launcher. No user-selected project path
/// is ever consulted here, and the resolved file is run directly (never through
/// a shell), so user data cannot become a command.
pub fn resolve_frozen_bridge() -> Option<PathBuf> {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            for candidate in [
                dir.join("engine").join(FROZEN_BRIDGE_FILENAME),
                dir.join(FROZEN_BRIDGE_FILENAME),
            ] {
                if candidate.is_file() {
                    return Some(candidate);
                }
            }
        }
    }
    if let Some(explicit) = std::env::var_os(BRIDGE_EXE_ENV) {
        let candidate = PathBuf::from(explicit);
        if candidate.is_file() {
            return Some(candidate);
        }
    }
    None
}

/// The bridge script lives inside the repository during development.
pub fn resolve_script() -> AppResult<PathBuf> {
    if let Ok(explicit) = std::env::var("BIM_BRIDGE_SCRIPT") {
        let p = PathBuf::from(explicit);
        if p.exists() {
            return Ok(p);
        }
    }
    let candidate = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("bridge")
        .join("bim_bridge.py");
    let candidate = candidate
        .canonicalize()
        .unwrap_or_else(|_| candidate.to_path_buf());
    if candidate.exists() {
        Ok(candidate)
    } else {
        Err(AppError::Message(format!(
            "Python-brú fannst ekki á {}",
            candidate.display()
        )))
    }
}

/// Locate a usable Python interpreter.
pub fn resolve_python() -> AppResult<PathBuf> {
    if let Ok(explicit) = std::env::var("BIM_PYTHON") {
        if !explicit.trim().is_empty() {
            return Ok(PathBuf::from(explicit));
        }
    }
    let mut candidates: Vec<PathBuf> = vec![PathBuf::from("python"), PathBuf::from("python3")];
    if let Ok(local) = std::env::var("LOCALAPPDATA") {
        for ver in ["313", "312", "311", "310"] {
            candidates.push(
                Path::new(&local)
                    .join("Programs")
                    .join("Python")
                    .join(format!("Python{ver}"))
                    .join("python.exe"),
            );
        }
    }
    for candidate in &candidates {
        if probe_python(candidate) {
            return Ok(candidate.clone());
        }
    }
    Err(AppError::PythonNotFound)
}

fn probe_python(candidate: &Path) -> bool {
    let mut cmd = Command::new(candidate);
    cmd.arg("--version")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    matches!(cmd.status(), Ok(status) if status.success())
}

fn is_on_path(name: &str) -> bool {
    probe_python(Path::new(name))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bridge_with_key(key: &str) -> Bridge {
        Bridge {
            python: PathBuf::from("python"),
            script: Some(PathBuf::from("bim_bridge.py")),
            engine_dir: None,
            api_key: SecretString::new(Some(key.to_string())),
            v2_live_consent: None,
            v2_qualification_root: None,
        }
    }

    #[test]
    fn api_key_is_injected_via_env_and_never_in_argv() {
        let key = "sk-test-injection-abcdefghijklmnop";
        let bridge = bridge_with_key(key);
        let cmd = bridge.base_command();

        let env_values: Vec<String> = cmd
            .get_envs()
            .map(|(_, v)| v.map(|v| v.to_string_lossy().to_string()).unwrap_or_default())
            .collect();
        assert!(
            env_values.iter().any(|v| v == key),
            "credential was not injected into the child environment"
        );

        let args: Vec<String> = cmd
            .get_args()
            .map(|a| a.to_string_lossy().to_string())
            .collect();
        assert!(
            !args.iter().any(|a| a.contains(key)),
            "credential must never appear in command-line arguments"
        );
    }

    #[test]
    fn v2_live_consent_is_injected_via_env_and_not_argv() {
        let consent = "{\"kind\":\"v2_live_analysis_consent\"}";
        let bridge = bridge_with_key("sk-test-key-abcdefghijkl").with_v2_live_consent(Some(consent.to_string()));
        let cmd = bridge.base_command();
        let env_values: Vec<String> = cmd
            .get_envs()
            .map(|(_, v)| v.map(|v| v.to_string_lossy().to_string()).unwrap_or_default())
            .collect();
        assert!(
            env_values.iter().any(|v| v == consent),
            "live consent was not injected into the child environment"
        );
        let args: Vec<String> = cmd
            .get_args()
            .map(|a| a.to_string_lossy().to_string())
            .collect();
        assert!(
            !args.iter().any(|a| a.contains("v2_live_analysis_consent")),
            "live consent must never appear in command-line arguments"
        );
    }

    #[test]
    fn debug_output_never_reveals_the_key() {
        let key = "sk-test-debug-abcdefghijklmnop";
        let rendered = format!("{:?}", bridge_with_key(key));
        assert!(!rendered.contains(key), "Debug leaked the credential: {rendered}");
        assert!(rendered.contains("REDACTED"));
    }

    #[test]
    fn frozen_launcher_runs_the_executable_without_a_script_argument() {
        // A frozen bridge carries no interpreter `-X utf8` flag and no entry
        // script: the executable *is* the bridge.
        let bridge = Bridge {
            python: PathBuf::from("bim_bridge.exe"),
            script: None,
            engine_dir: None,
            api_key: SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        };
        let cmd = bridge.base_command();
        let args: Vec<String> = cmd
            .get_args()
            .map(|a| a.to_string_lossy().to_string())
            .collect();
        assert!(
            !args.iter().any(|a| a == "-X" || a == "utf8"),
            "frozen launcher must not pass interpreter flags: {args:?}"
        );
        assert!(args.is_empty(), "frozen launcher starts with no args: {args:?}");
    }

    #[test]
    fn frozen_bridge_env_override_requires_an_existing_file() {
        // A nonexistent explicit override must not be accepted.
        std::env::set_var(BRIDGE_EXE_ENV, "C:/does/not/exist/bim_bridge.exe");
        // The current-exe directory has no `engine/bim_bridge.exe` in a test
        // build, so resolution must yield `None` rather than a bogus path.
        let resolved = resolve_frozen_bridge();
        std::env::remove_var(BRIDGE_EXE_ENV);
        assert!(resolved.is_none(), "resolved a nonexistent bridge: {resolved:?}");
    }

    #[test]
    fn malformed_non_ascii_envelope_is_reported_without_panicking() {
        // The error excerpt must be truncated by characters, not bytes. This
        // string places a multi-byte Icelandic character across the old 400-byte
        // boundary, which used to panic the whole (panic=abort) application.
        let payload = format!("not-json {}{}", "x".repeat(397), "ð");
        let err = parse_envelope(&payload, "", false).expect_err("malformed reply");
        let message = err.user_message();
        assert!(message.contains("Óvænt svar"), "{message}");
    }

    #[test]
    #[cfg(windows)]
    fn a_hung_engine_is_killed_and_reported_as_a_timeout() {
        // `ping.exe` is a direct child: unlike `cmd /c ping`, killing it cannot
        // leave a grandchild behind, so this exercises the process that the
        // timeout owns.
        let bridge = Bridge {
            python: PathBuf::from("ping.exe"),
            script: None,
            engine_dir: None,
            api_key: SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        };
        let started = Instant::now();
        let result = bridge.call_with_timeout(
            &["-n", "10", "127.0.0.1"],
            Duration::from_millis(200),
            "stalled-test",
        );
        let elapsed = started.elapsed();
        let err = match result {
            Ok(_) => panic!("a stalled child must never report success"),
            Err(err) => err,
        };
        let message = err.user_message();
        assert!(
            message.contains("stalled-test") && message.contains("ekki"),
            "timeout message must name the operation: {message}"
        );
        assert!(
            elapsed < Duration::from_secs(8),
            "timeout took too long: {elapsed:?}"
        );
    }
}
