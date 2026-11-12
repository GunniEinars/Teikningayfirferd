//! Background analysis job runner.
//!
//! Drives the engine's supported "Grunngreining" pipeline (extract -> index ->
//! detect) as a sequence of child processes, so the UI can show genuine
//! progress from the engine's own persisted state and can stop the job. No
//! progress value is invented here: the frontend reads coverage counters from
//! the engine database via the `run_status` command.

use std::collections::{HashMap, HashSet};
use std::io::Read;
use std::process::Child;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc, Mutex};
use std::thread;
use std::time::Duration;

use serde::{Deserialize, Serialize};

use crate::bridge::Bridge;
use crate::envelope::BridgeEnvelope;
use crate::error::{AppError, AppResult};
use crate::registry::now_iso;

/// Bounded production concurrency for the visual step.
///
/// Selected from the Phase F offline benchmark (concurrency 1/2/4/8 over a
/// deterministic, latency-injected fixture): 8 was the fastest configuration
/// that was demonstrably stable and persisted equivalent analysis content
/// (measured 4.68x wall-clock speedup vs the serial baseline). The deterministic
/// baseline (`1`) remains available as an explicit override and as the safe
/// fallback. Rate limits are handled by the engine's shared 429 brake.
pub const DEFAULT_VISUAL_CONCURRENCY: u32 = 8;

/// Hard ceiling on worker threads; matches the engine's clamp.
pub const MAX_VISUAL_CONCURRENCY: u32 = 32;

#[derive(Debug, Clone, Serialize)]
pub struct JobState {
    pub project_id: String,
    pub active: bool,
    pub level: String,
    pub phase: String,
    pub step: Option<String>,
    pub steps: Vec<String>,
    pub message: String,
    pub started_at: String,
    pub finished_at: Option<String>,
    pub error: Option<String>,
    /// The bridge's machine-readable refusal kind for the failed step, when the
    /// engine emitted one (for example `analysis_mode_refused`). It lets the UI
    /// explain a fail-closed refusal without matching engine prose.
    pub failure_kind: Option<String>,
    /// Honest per-step completion facts (never invented).
    pub completed_steps: Vec<String>,
    pub failed_step: Option<String>,
    /// True when a finished `heild` run left unresolved visual-analysis work
    /// (failed/skipped/pending tasks, blocked authorization, or pages without
    /// full coverage). When set, `phase` reports completion *only in part* so a
    /// parent job never misleadingly implies the visual stage succeeded.
    pub visual_incomplete: bool,
    /// True while the current job is in a durable cooperative Pause (the engine
    /// settled in-flight work and stopped dispatching; the run stays resumable).
    pub paused: bool,
    /// The explicit analysis mode selected for this run (`None`/`"v1"` = the
    /// shipped V1 pipeline; `"v2_engineering"` = the opt-in V2 engineering
    /// review). Recorded on the engine run so it survives a restart.
    pub analysis_mode: Option<String>,
}

/// Options that shape *how* the supported analysis steps run. The cloud flags
/// are only ever set after a valid, project-specific authorization has been
/// recorded and verified.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct JobOptions {
    #[serde(default)]
    pub authorize: bool,
    #[serde(default)]
    pub collection_authorized: bool,
    /// Explicit new-run vs resume decision. Only meaningful for the visual
    /// step: when true the engine reuses the latest compatible persisted visual
    /// run (reusing completed work) instead of planning a brand-new run.
    #[serde(default)]
    pub resume: bool,
    #[serde(default)]
    pub provider: Option<String>,
    #[serde(default)]
    pub max_requests: Option<u32>,
    #[serde(default)]
    pub max_cost: Option<f64>,
    /// Explicit decision to run the visual (paid) step to its natural end
    /// without a task/cost ceiling. This is only ever set by `start_analysis`
    /// after the project's cloud-consent has been recorded and verified; it is
    /// never a disguised budget. The engine still enforces its technical loop
    /// guards (duplicate-call detection, bounded retries, finite task plan).
    #[serde(default)]
    pub allow_unbounded: bool,
    /// Bounded number of independent visual tasks executed concurrently. `None`
    /// resolves to `DEFAULT_VISUAL_CONCURRENCY`; `Some(1)` is the deterministic
    /// serial baseline. Independent tasks run in parallel within a priority
    /// band; ordering between bands is preserved by the engine.
    #[serde(default)]
    pub max_concurrency: Option<u32>,
    /// Phase 8: enable the versioned Engineering Skills stage for a **new**
    /// visual run. The engine records the choice on the visual run itself and a
    /// resumed historical run that was created without it is never retroactively
    /// reprocessed, so forwarding it on a resume is a no-op.
    #[serde(default)]
    pub skills: bool,
    /// Explicit analysis mode for a **new** run. `None` (default) is the shipped
    /// V1 pipeline; `"v2_engineering"` selects the opt-in, DEV-only integrated V2
    /// engineering review. The mode is recorded on the engine run and the engine
    /// refuses a run that would silently change mode; the shell additionally
    /// fails closed unless the DEV runtime is enabled in this process.
    #[serde(default)]
    pub analysis_mode: Option<String>,
    /// Explicit canonical full offline engineering review (Core 2). The bridge
    /// enables the accepted V1 native comparison and local OCR-assisted evidence
    /// path from this flag; it never selects a provider.
    #[serde(default)]
    pub offline_full_review: bool,
    /// Explicit typed local OCR request. Refused by `start_analysis` unless the
    /// full offline review was also selected. The engine remains build-gated.
    #[serde(default)]
    pub offline_ocr: bool,
    /// DEV-only structured offline provider-response fixture for the V2
    /// engineering mode (a JSON file inside the authorized synthetic root). It is
    /// *never* set from frontend text: `start_analysis` derives it from the
    /// process-scoped `BIM_V2_OFFLINE_RESPONSES` variable, and only for the V2
    /// mode. The engine independently re-enforces the DEV gate, the synthetic-root
    /// confinement and the run's source-identity binding. `None` means the V2 pass
    /// dispatches nothing (deterministic synthesis only).
    #[serde(default)]
    pub offline_responses: Option<String>,
}

/// Terminal outcome of a multi-step job, distinct from an error.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum JobOutcome {
    Completed,
    Cancelled,
    Paused,
}

struct JobHandle {
    state: Mutex<JobState>,
    child: Mutex<Option<Child>>,
    cancel: Arc<AtomicBool>,
}

#[derive(Default)]
pub struct JobManager {
    jobs: Mutex<HashMap<String, Arc<JobHandle>>>,
    /// Serializes start admission. Two concurrent starts must not both pass the
    /// "no active job" check, and a stale-pause clear must be ordered strictly
    /// before the moment a job becomes active.
    lifecycle: Mutex<()>,
    /// Project ids with an accepted "remove from application" or "permanent
    /// delete" in progress. A start for such a project is refused, so a
    /// destructive operation can never race a new engine process that would
    /// write into (or issue provider requests against) a directory being
    /// removed. Held for the whole operation via [`Exclusive`].
    deleting: Mutex<HashSet<String>>,
    /// Test-only: how many times an *accepted* start attempted to clear a stale
    /// pause request. Lets a regression test prove that a rejected start never
    /// touches an active job's control state.
    #[cfg(test)]
    clear_attempts: std::sync::atomic::AtomicUsize,
}

/// RAII guard proving a project is exclusively owned by a remove/delete
/// operation: no analysis may start for it while the guard is held, and the
/// duplicate-operation guard is released even if the operation fails or panics.
pub struct Exclusive<'a> {
    jobs: &'a JobManager,
    id: String,
}

impl Drop for Exclusive<'_> {
    fn drop(&mut self) {
        self.jobs.deleting.lock().unwrap().remove(&self.id);
    }
}

/// The supported analysis levels and their fixed engine steps.
///
/// `grunn` runs only deterministic stages; `heild` additionally runs the
/// authorized visual pass. A level must never claim work it did not run: the
/// completed steps are recorded explicitly.
pub fn steps_for_level(level: &str) -> Option<(Vec<&'static str>, Vec<&'static str>)> {
    // (steps, icelandic phase labels)
    match level {
        "grunn" => Some((
            vec!["extract", "index", "detect"],
            vec![
                "Lestur og greining",
                "Greining teikninga og vensla",
                "Ákvörðunarbundin greining",
            ],
        )),
        "heild" => Some((
            vec!["extract", "index", "detect", "visual"],
            vec![
                "Lestur og greining",
                "Greining teikninga og vensla",
                "Ákvörðunarbundin greining",
                "Myndgreining og samanburður teikninga",
            ],
        )),
        _ => None,
    }
}

impl JobManager {
    pub fn is_active(&self, project_id: &str) -> bool {
        self.jobs
            .lock()
            .unwrap()
            .get(project_id)
            .map(|h| h.state.lock().unwrap().active)
            .unwrap_or(false)
    }

    /// True while the project's job is in a durable cooperative Pause that is
    /// still held in this session (the engine settled in-flight work and the run
    /// is resumable). A Stop clears this.
    pub fn is_paused(&self, project_id: &str) -> bool {
        self.jobs
            .lock()
            .unwrap()
            .get(project_id)
            .map(|h| h.state.lock().unwrap().paused)
            .unwrap_or(false)
    }

    /// Admit an exclusive remove/delete for `project_id`.
    ///
    /// Fails closed when an analysis is active or durably paused in this session
    /// (the engine must be stopped before its data can be touched), and when
    /// another remove/delete for the same project is already in progress (so two
    /// concurrent submissions cannot both proceed). On success the returned
    /// guard holder is registered, and [`JobManager::start`] refuses any start
    /// for the project until the guard is dropped.
    pub fn begin_exclusive(&self, project_id: &str) -> AppResult<Exclusive<'_>> {
        let _admission = self.lifecycle.lock().unwrap();
        if self.deleting.lock().unwrap().contains(project_id) {
            return Err(AppError::Message(
                "Aðgerð er þegar í gangi fyrir þetta verkefni.".to_string(),
            ));
        }
        if self.is_active(project_id) {
            return Err(AppError::Message(
                "Stöðvaðu greiningu áður en verkefnið er fjarlægt eða eytt.".to_string(),
            ));
        }
        if self.is_paused(project_id) {
            return Err(AppError::Message(
                "Greiningin er í bið. Stöðvaðu hana áður en verkefnið er fjarlægt eða eytt."
                    .to_string(),
            ));
        }
        self.deleting
            .lock()
            .unwrap()
            .insert(project_id.to_string());
        Ok(Exclusive {
            jobs: self,
            id: project_id.to_string(),
        })
    }

    pub fn start(
        &self,
        project_id: &str,
        level: &str,
        bridge: Bridge,
        data_dir: String,
        run_id: String,
        options: JobOptions,
    ) -> AppResult<JobState> {
        let (steps, labels) = steps_for_level(level)
            .ok_or_else(|| AppError::Message(format!("Óþekkt greiningarstig: {level}")))?;

        // Admit the start under a lifecycle lock: two concurrent starts must not
        // both pass the active check, and the stale-pause clear below must be
        // ordered strictly before the job becomes active.
        let _admission = self.lifecycle.lock().unwrap();
        // A project under an accepted remove/delete is exclusively owned by that
        // operation: no analysis may start until the guard is released.
        if self.deleting.lock().unwrap().contains(project_id) {
            return Err(AppError::Message(
                "Verkefni er verið að fjarlægja eða eyða.".to_string(),
            ));
        }
        if self.is_active(project_id) {
            // A rejected start must have NO effect on the running job's control
            // state — in particular it must never clear an active job's Pause.
            return Err(AppError::Message(
                "Greining er þegar í gangi fyrir þetta verkefni.".to_string(),
            ));
        }

        // Only a genuinely accepted (new or resumed) `heild` start clears a stale
        // cooperative-pause request, and it clears it *before* the job is
        // registered active, so a Pause requested after acceptance is honoured.
        if level == "heild" {
            #[cfg(test)]
            self.clear_attempts
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            self.clear_pause(&bridge, &data_dir, &run_id);
        }

        let handle = Arc::new(JobHandle {
            state: Mutex::new(JobState {
                project_id: project_id.to_string(),
                active: true,
                level: level.to_string(),
                phase: "Undirbúningur".to_string(),
                step: None,
                steps: steps.iter().map(|s| s.to_string()).collect(),
                message: "Greining hefst…".to_string(),
                started_at: now_iso(),
                finished_at: None,
                error: None,
                failure_kind: None,
                completed_steps: Vec::new(),
                failed_step: None,
                visual_incomplete: false,
                paused: false,
                analysis_mode: options.analysis_mode.clone(),
            }),
            child: Mutex::new(None),
            cancel: Arc::new(AtomicBool::new(false)),
        });

        self.jobs
            .lock()
            .unwrap()
            .insert(project_id.to_string(), handle.clone());

        let snapshot = handle.state.lock().unwrap().clone();

        let cancel = handle.cancel.clone();
        let is_heild = level == "heild";
        thread::spawn(move || {
            let result = run_steps(
                &handle, &bridge, &data_dir, &run_id, &steps, &labels, &cancel, &options,
            );
            // A stopped or crashed visual step may have left an in-flight task
            // marked `running` with no durable response. Mark such tasks
            // recoverable (never successful) before reporting the outcome, so a
            // later resume cannot treat an abandoned task as actively running.
            // A cooperative Pause is NOT a crash: the engine already settled
            // in-flight work and persisted a `paused` status, so running
            // `visual-recover` would needlessly downgrade that honest state.
            let stopped_or_failed = matches!(&result, Ok(JobOutcome::Cancelled)) || result.is_err();
            // R1: the *core* extraction run has its own durable status. The
            // shell knows how this job ended; the engine checks the worker lease
            // before changing anything, so a live worker is never stolen. A
            // successful partial job becomes `partial`, a Stop becomes
            // `stopped`, and an unexpected termination becomes `interrupted`.
            let run_outcome = match &result {
                Ok(JobOutcome::Completed) => Some("completed"),
                Ok(JobOutcome::Cancelled) => Some("stopped"),
                Err(_) => Some("interrupted"),
                Ok(JobOutcome::Paused) => None,
            };
            if is_heild && stopped_or_failed {
                // The engine selects the recovery path from the *recorded* analysis
                // mode; the shell asserts the mode it started so a V1 run can never
                // be recovered through the V2 ledger (or vice versa). A V2
                // interrupted external request becomes explicitly `uncertain`
                // rather than being silently re-dispatched.
                //
                // Distinguish an operator Stop from an unexpected termination so the
                // durable recovered status is truthful (both remain resumable).
                let recover_reason = if matches!(&result, Ok(JobOutcome::Cancelled)) {
                    "stopped"
                } else {
                    "interrupted"
                };
                let args = recovery_args(
                    &data_dir,
                    &run_id,
                    options.analysis_mode.as_deref(),
                    recover_reason,
                );
                let refs: Vec<&str> = args.iter().map(String::as_str).collect();
                let _ = bridge.call(&refs);
            }
            // R1: reconcile the durable core run after the job has ended. This
            // is deliberately after `visual-recover`: the visual/V2 ledger and
            // the core extraction status are independent authorities. The
            // engine only changes a `running` row whose worker lease is not
            // live, so this call can never steal an active worker.
            if let Some(outcome) = run_outcome {
                let args = run_recovery_args(&data_dir, &run_id, outcome);
                let refs: Vec<&str> = args.iter().map(String::as_str).collect();
                if let Err(err) = bridge.call(&refs) {
                    eprintln!("[bim-job] run recovery ({outcome}) failed: {err}");
                }
            }
            // Even when every step's child process exited 0, the visual stage may
            // have failed, been blocked, left work pending, or covered only some
            // pages. The parent job must not then claim "Lokið". The engine's
            // persisted `visual-status` is the authority; a read failure is
            // treated as *incomplete* (never as proof of success).
            // A V2 engineering pass reports its own honest completeness in the
            // step envelope; `run_steps` lifts that onto the job state. The V1
            // path continues to consult the persisted `visual-status` authority.
            let visual_incomplete = is_heild
                && matches!(result, Ok(JobOutcome::Completed))
                && (handle.state.lock().unwrap().visual_incomplete
                    || visual_stage_incomplete(&bridge, &data_dir, &run_id));
            // Core 2: extraction/accountability is authoritative even when every
            // child process exited 0. A corrupt, unsupported, zero-page, missing
            // or still-pending input must never be presented as a completed
            // analysis.
            let processing_incomplete = matches!(result, Ok(JobOutcome::Completed))
                && run_stage_incomplete(&bridge, &data_dir, &run_id);
            let analysis_incomplete = visual_incomplete || processing_incomplete;
            let mut st = handle.state.lock().unwrap();
            st.active = false;
            st.step = None;
            st.finished_at = Some(now_iso());
            // Never drop an in-band pause request: a Stop clears it, but a plain
            // Pause leaves it for the durable `paused` state.
            match result {
                Ok(JobOutcome::Completed) if analysis_incomplete => {
                    st.visual_incomplete = true;
                    st.phase = "Lokið með takmörkunum".to_string();
                    st.message =
                        "Yfirferð lokið með takmörkunum: eftir eru óleyst atriði eða \
                         skráðar takmarkanir."
                            .to_string();
                }
                Ok(JobOutcome::Completed) => {
                    st.phase = "Lokið".to_string();
                    st.message = "Greiningu lokið.".to_string();
                }
                Ok(JobOutcome::Paused) if cancel.load(Ordering::SeqCst) => {
                    // A Stop that arrived while the visual step was settling a
                    // Pause wins: the job is stopped, not durably paused.
                    st.paused = false;
                    st.phase = "Stöðvað".to_string();
                    st.message = "Greiningu var stöðvað. Hægt er að halda áfram.".to_string();
                }
                Ok(JobOutcome::Paused) => {
                    st.paused = true;
                    st.phase = "Í bið".to_string();
                    st.message =
                        "Greiningu er í bið. Hægt er að halda áfram.".to_string();
                }
                Ok(JobOutcome::Cancelled) => {
                    st.phase = "Stöðvað".to_string();
                    st.message = "Greiningu var stöðvað. Hægt er að halda áfram.".to_string();
                }
                Err(err) => {
                    // Keep the technical detail in the process log; the job card
                    // shows only the already-Icelandic step failure message, never
                    // a raw Python traceback.
                    if let Some(detail) = err.detail() {
                        eprintln!("[bim-job] step failure detail: {detail}");
                    }
                    st.phase = "Villa".to_string();
                    st.message = err.to_string();
                    st.error = Some(err.to_string());
                }
            }
        });

        Ok(snapshot)
    }

    pub fn status(&self, project_id: &str) -> Option<JobState> {
        self.jobs
            .lock()
            .unwrap()
            .get(project_id)
            .map(|h| h.state.lock().unwrap().clone())
    }

    pub fn stop(&self, project_id: &str) -> bool {
        let handle = self.jobs.lock().unwrap().get(project_id).cloned();
        let Some(handle) = handle else { return false };
        handle.cancel.store(true, Ordering::SeqCst);
        // A Stop also ends a durable in-session Pause: the job is no longer
        // resumable in this session and must not keep blocking a subsequent
        // remove/delete, which would otherwise have no way out of the pause.
        handle.state.lock().unwrap().paused = false;
        if let Some(child) = handle.child.lock().unwrap().as_mut() {
            let _ = child.kill();
        }
        true
    }

    /// Request a durable cooperative Pause for an active job.
    ///
    /// Writes the engine's per-run pause request (via the bridge) so the running
    /// visual step stops dispatching new tasks and settles in-flight work. The
    /// request is durable: if the app closes first, the next launch still sees a
    /// `paused` run. Returns `false` when no job is active for the project.
    pub fn request_pause(
        &self,
        project_id: &str,
        bridge: &Bridge,
        data_dir: &str,
        run_id: &str,
    ) -> AppResult<bool> {
        if !self.is_active(project_id) {
            return Ok(false);
        }
        bridge.call(&[
            "visual-control",
            "--data-dir",
            data_dir,
            "--run-id",
            run_id,
            "--action",
            "pause",
        ])?;
        Ok(true)
    }

    /// Clear any pending pause request as part of an *accepted* start.
    ///
    /// Private: the only legitimate caller is [`JobManager::start`]'s accepted
    /// path, which invokes it after the active-job guard and before the job is
    /// registered active. That ordering guarantees a rejected start cannot
    /// mutate a running job's control state, and a Pause requested after
    /// acceptance is not dropped.
    fn clear_pause(&self, bridge: &Bridge, data_dir: &str, run_id: &str) {
        let _ = bridge.call(&[
            "visual-control",
            "--data-dir",
            data_dir,
            "--run-id",
            run_id,
            "--action",
            "clear",
        ]);
    }
}

/// Arguments for the post-stop/crash recovery call.
///
/// The engine owns the mode decision from its persisted record; the shell asserts
/// the mode it started so a V1 run can never be recovered through the V2 durable
/// ledger (or a V2 run through the V1 visual recovery).
pub(crate) fn recovery_args(
    data_dir: &str,
    run_id: &str,
    analysis_mode: Option<&str>,
    recover_reason: &str,
) -> Vec<String> {
    let mut args: Vec<String> = vec![
        "visual-recover".into(),
        "--data-dir".into(),
        data_dir.into(),
        "--run-id".into(),
        run_id.into(),
        "--recover-reason".into(),
        recover_reason.into(),
    ];
    if analysis_mode == Some("v2_engineering") {
        args.push("--analysis-mode".into());
        args.push("v2_engineering".into());
    }
    args
}

/// Arguments for the durable core-run reconciliation command.
///
/// `outcome` is derived only from the actual shell job result (`completed`,
/// `stopped`, `interrupted`); the engine independently checks the worker lease
/// and never changes a live run. `probe` is used only by the startup/project-open
/// command in `commands.rs`.
pub(crate) fn run_recovery_args(data_dir: &str, run_id: &str, outcome: &str) -> Vec<String> {
    vec![
        "run-recover".into(),
        "--data-dir".into(),
        data_dir.into(),
        "--run-id".into(),
        run_id.into(),
        "--outcome".into(),
        outcome.into(),
    ]
}

pub(crate) fn pipeline_args(
    data_dir: &str,
    run_id: &str,
    step: &str,
    options: &JobOptions,
) -> Vec<String> {
    let mut args: Vec<String> = vec![
        "pipeline".into(),
        "--data-dir".into(),
        data_dir.into(),
        "--run-id".into(),
        run_id.into(),
        "--step".into(),
        step.into(),
    ];
    // Core 2 typed offline-review configuration. It is forwarded to every step
    // so indexing can run local OCR and detection can run the accepted
    // deterministic V1 comparison. The engine remains the authority: a frozen
    // build without the qualification marker still refuses OCR.
    if options.offline_full_review {
        args.push("--offline-full-review".into());
        args.push("--native-dimension-comparison".into());
    } else if step == "detect"
        && options.analysis_mode.as_deref() != Some("v2_engineering")
    {
        // CONSTRUCTION REVIEW-20: an ordinary V1 full review must execute the
        // already accepted deterministic V1 comparison. Without this flag the
        // normal folder-to-review path persisted zero comparisons even though
        // the same evidence produced comparisons through the engine CLI; the
        // Results workspace then presented a successful review with no
        // engineering comparison. The flag changes no detection rule, provider,
        // OCR or V2 path; it only invokes the existing comparison pass.
        args.push("--native-dimension-comparison".into());
    }
    if options.offline_ocr {
        args.push("--offline-ocr".into());
    }
    if step == "visual" {
        // Explicit analysis mode. Absent keeps the shipped V1 pipeline exactly as
        // before; `v2_engineering` selects the opt-in, DEV-only integrated V2
        // engineering review. The mode is also the durable run identity: the
        // engine records it and refuses a run that would change mode.
        if let Some(mode) = options
            .analysis_mode
            .as_deref()
            .map(str::trim)
            .filter(|m| !m.is_empty())
        {
            args.push("--analysis-mode".into());
            args.push(mode.to_string());
            if mode == "v2_engineering" {
                // The accepted Gate B workflow reads an overview first, then an
                // evidence-driven localized crop. The engine performs both passes
                // internally; this opts the pass into the localized escalation.
                args.push("--v2-localized-escalation".into());
                // DEV-only structured offline fixture. Only ever set for the V2
                // mode (and only from a process-scoped variable), so no ordinary
                // V1 invocation gains fixture behaviour. The engine re-validates
                // the file (DEV gate, synthetic-root confinement, schema, source
                // identity binding) or fails closed.
                if let Some(path) = options
                    .offline_responses
                    .as_deref()
                    .map(str::trim)
                    .filter(|p| !p.is_empty())
                {
                    args.push("--offline-responses".into());
                    args.push(path.to_string());
                }
            }
        }
        // Cloud flags are only present when the caller verified a recorded,
        // project-specific authorization. The visual step always executes; if
        // it is not authorized the engine reports `blocked` honestly rather
        // than silently skipping or transmitting.
        args.push("--phase".into());
        args.push("full".into());
        // The new-run vs resume choice is explicit: `--resume` is only added
        // when the user genuinely continued an interrupted compatible run, so a
        // fresh analysis never silently reuses (or re-executes) prior tasks.
        if options.resume {
            args.push("--resume".into());
        }
        if let Some(provider) = options.provider.as_ref().filter(|p| !p.trim().is_empty()) {
            args.push("--provider".into());
            args.push(provider.clone());
        }
        if options.authorize {
            args.push("--authorize".into());
        }
        if options.collection_authorized {
            args.push("--authorize-collection".into());
        }
        if let Some(max) = options.max_requests {
            args.push("--max-tasks".into());
            args.push(max.to_string());
        }
        if let Some(cost) = options.max_cost {
            args.push("--max-cost".into());
            args.push(cost.to_string());
        }
        // An authorized full analysis with no explicit ceiling runs to the
        // natural end; the engine's spend gate otherwise refuses an unbounded
        // paid run. This is an explicit, consent-backed decision, not a budget.
        if options.allow_unbounded {
            args.push("--allow-unbounded".into());
        }
        // Bounded concurrency. `None` uses the benchmark-selected production
        // default; `Some(1)` is the deterministic serial baseline.
        // Clamp to a bounded ceiling (defence in depth; the engine clamps too).
        let concurrency = options
            .max_concurrency
            .unwrap_or(DEFAULT_VISUAL_CONCURRENCY)
            .clamp(1, MAX_VISUAL_CONCURRENCY);
        args.push("--max-concurrency".into());
        args.push(concurrency.to_string());
        // Phase 8: only a genuinely new run may enable the Engineering Skills
        // stage; a resume never retroactively enables it for a historical run.
        if options.skills && !options.resume {
            args.push("--skills".into());
        }
    }
    // Detection is idempotent through the bridge's explicit resume path: it
    // reuses a completed pass only when the indexed digest and rule-set version
    // match. A fresh analysis still starts a new pass.
    if step == "detect" && options.resume {
        args.push("--resume".into());
    }
    args
}

fn run_steps(
    handle: &Arc<JobHandle>,
    bridge: &Bridge,
    data_dir: &str,
    run_id: &str,
    steps: &[&str],
    labels: &[&str],
    cancel: &AtomicBool,
    options: &JobOptions,
) -> AppResult<JobOutcome> {
    for (i, step) in steps.iter().enumerate() {
        if cancel.load(Ordering::SeqCst) {
            return Ok(JobOutcome::Cancelled);
        }
        {
            let mut st = handle.state.lock().unwrap();
            st.phase = labels.get(i).copied().unwrap_or(step).to_string();
            st.step = Some((*step).to_string());
            st.message = format!("Skref {}/{}: {}", i + 1, steps.len(), st.phase);
        }

        // The explicit resume choice applies to every step, but the V1 visual
        // step can only resume a durable `phase=full` visual run. If the run has
        // none (for example a prior quick analysis that only produced the
        // deterministic `v1_native_dimension_comparison` row), forwarding
        // `--resume` would fail with VisualRunNotFoundError even though the
        // correct action is to establish a genuine new visual pass. The engine's
        // persisted visual status is the checkpoint authority; an unreadable
        // status preserves the original fail-closed resume path. V2 has its own
        // durable ledger/resume semantics and is deliberately left unchanged.
        let mut step_options = options.clone();
        if *step == "visual"
            && options.resume
            && options.analysis_mode.as_deref() != Some("v2_engineering")
        {
            step_options.resume = full_visual_resume_checkpoint(bridge, data_dir, run_id);
        }
        let args = pipeline_args(data_dir, run_id, step, &step_options);
        let arg_refs: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
        let mut child = bridge.spawn(&arg_refs)?;

        // Drain stdout/stderr on threads so a full pipe can never deadlock the
        // job while we wait, and so a stop can kill the process cleanly.
        let stdout = child.stdout.take();
        let stderr = child.stderr.take();
        let (out_tx, out_rx) = mpsc::channel();
        if let Some(mut so) = stdout {
            let tx = out_tx.clone();
            thread::spawn(move || {
                let mut buf = String::new();
                let _ = so.read_to_string(&mut buf);
                let _ = tx.send(buf);
            });
        }
        if let Some(mut se) = stderr {
            thread::spawn(move || {
                let mut buf = String::new();
                let _ = se.read_to_string(&mut buf);
                eprintln!("[bim-bridge stderr] {buf}");
            });
        }

        {
            let mut guard = handle.child.lock().unwrap();
            *guard = Some(child);
        }

        let status = loop {
            if cancel.load(Ordering::SeqCst) {
                if let Some(c) = handle.child.lock().unwrap().as_mut() {
                    let _ = c.kill();
                }
            }
            let done = {
                let mut guard = handle.child.lock().unwrap();
                match guard.as_mut() {
                    Some(c) => match c.try_wait() {
                        Ok(Some(status)) => Some(status),
                        Ok(None) => None,
                        Err(e) => return Err(AppError::Io(e)),
                    },
                    None => None,
                }
            };
            if let Some(status) = done {
                break status;
            }
            if cancel.load(Ordering::SeqCst) {
                // Give the killed process a moment to be reaped.
                thread::sleep(Duration::from_millis(200));
                let reaped = {
                    let mut guard = handle.child.lock().unwrap();
                    match guard.as_mut() {
                        Some(c) => c.try_wait().ok().flatten(),
                        None => None,
                    }
                };
                if reaped.is_some() {
                    return Ok(JobOutcome::Cancelled);
                }
            }
            thread::sleep(Duration::from_millis(150));
        };

        *handle.child.lock().unwrap() = None;
        let output = match out_rx.recv_timeout(Duration::from_secs(30)) {
            Ok(output) => output,
            Err(_) if cancel.load(Ordering::SeqCst) => return Ok(JobOutcome::Cancelled),
            Err(_) => {
                // A successful exit with an unreadable output is not a success.
                // Refuse to record the step as completed on an empty envelope.
                handle.state.lock().unwrap().failed_step = Some((*step).to_string());
                return Err(AppError::Detailed {
                    message: format!(
                        "Skrefið „{}“ skilaði engu læsilegu svari.",
                        labels.get(i).copied().unwrap_or(step)
                    ),
                    detail: Some(
                        "brúin lokaði án þess að skila JSON-svari innan 30 sekúndna".to_string(),
                    ),
                });
            }
        };

        if cancel.load(Ordering::SeqCst) {
            return Ok(JobOutcome::Cancelled);
        }
        if !status.success() {
            let reason = bridge_error_reason(&output);
            let kind = bridge_error_kind(&output);
            {
                let mut st = handle.state.lock().unwrap();
                st.failed_step = Some((*step).to_string());
                st.failure_kind = kind;
            }
            return Err(AppError::Detailed {
                message: format!(
                    "Skrefið „{}“ mistókst.",
                    labels.get(i).copied().unwrap_or(step)
                ),
                detail: Some(reason),
            });
        }
        // One envelope parser for every successful step. A multi-line reply is
        // tolerated only by taking the last complete JSON object; a missing or
        // incompatible protocol version fails closed rather than being read as
        // a quiet success.
        let envelope = BridgeEnvelope::parse_last_line(&output).ok_or_else(|| AppError::Detailed {
            message: format!(
                "Skrefið „{}“ skilaði ógiltu svari.",
                labels.get(i).copied().unwrap_or(step)
            ),
            detail: Some(crate::paths::redact(
                &output.chars().rev().take(400).collect::<String>().chars().rev().collect::<String>(),
            )),
        })?;
        envelope
            .validate_version()
            .map_err(|mismatch| AppError::Detailed {
                message: "Greiningarvélin passar ekki við þessa útgáfu forritsins.".to_string(),
                detail: Some(crate::paths::redact(&format!(
                    "{mismatch}. Skrefið „{}“ var ekki talið lokið.",
                    labels.get(i).copied().unwrap_or(step)
                ))),
            })?;
        if !envelope.ok {
            let detail = envelope
                .error
                .clone()
                .unwrap_or_else(|| "óþekkt villa í brúnni".to_string());
            {
                let mut st = handle.state.lock().unwrap();
                st.failed_step = Some((*step).to_string());
                st.failure_kind = envelope
                    .error_kind
                    .clone()
                    .filter(|kind| !kind.trim().is_empty());
            }
            return Err(AppError::Detailed {
                message: format!(
                    "Skrefið „{}“ mistókst.",
                    labels.get(i).copied().unwrap_or(step)
                ),
                detail: Some(crate::paths::redact(&detail)),
            });
        }
        {
            let mut st = handle.state.lock().unwrap();
            st.completed_steps.push((*step).to_string());
        }
        // A cooperative Pause exits the visual step cleanly (exit 0) with an
        // explicit `paused` marker in its JSON envelope. It is neither a
        // completed pass nor a failure: the run is durably resumable.
        if *step == "visual" && envelope.paused() {
            return Ok(JobOutcome::Paused);
        }
        // A V2 engineering pass reports `engineering_complete=false` /
        // `partial_coverage=true` in its envelope when mandatory questions remain
        // open. Lift that honestly onto the job so a partial V2 result is never
        // displayed as a completed engineering review.
        if *step == "visual" && envelope.partial_v2() {
            handle.state.lock().unwrap().visual_incomplete = true;
        }
    }
    Ok(JobOutcome::Completed)
}

/// Decide whether a durable V1 `phase=full` visual run exists for this run.
///
/// This is the checkpoint authority for the visual step's explicit resume
/// decision. A missing full run means a new visual pass must be established; it
/// never fabricates one. An unreadable status returns `true` so the original
/// strict resume checks still fail closed rather than silently starting over.
fn full_visual_resume_checkpoint(bridge: &Bridge, data_dir: &str, run_id: &str) -> bool {
    match bridge.call(&[
        "visual-status",
        "--data-dir",
        data_dir,
        "--run-id",
        run_id,
        "--phase",
        "full",
    ]) {
        Ok(status) => classify_full_visual_checkpoint(&status),
        Err(_) => true,
    }
}

/// Pure classification of a phase-scoped `visual-status` payload.
///
/// A payload with no visual run id (including the bridge's `not_started` reply
/// when only a `v1_native_dimension_comparison` row exists) has no checkpoint to
/// resume. A payload that names a different phase is never accepted as a
/// `full` checkpoint. A payload without a phase field is accepted only when a
/// run id is present, preserving compatibility with older status replies.
fn classify_full_visual_checkpoint(status: &serde_json::Value) -> bool {
    if status
        .get("visual_run_id")
        .map(|v| v.is_null())
        .unwrap_or(true)
    {
        return false;
    }
    if status.get("available").and_then(|v| v.as_bool()) == Some(false) {
        return false;
    }
    match status.get("phase").and_then(|v| v.as_str()) {
        Some(phase) => phase == "full",
        None => true,
    }
}

/// Decide whether a finished `heild` visual stage left unresolved work.
///
/// The engine's persisted `visual-status` is authoritative. This never invents a
/// success: a status that cannot be read, a missing visual run, a non-`completed`
/// run status, any non-zero failed/skipped/pending task, or any page without full
/// coverage is reported as incomplete.
fn visual_stage_incomplete(bridge: &Bridge, data_dir: &str, run_id: &str) -> bool {
    match bridge.call(&[
        "visual-status",
        "--data-dir",
        data_dir,
        "--run-id",
        run_id,
    ]) {
        Ok(status) => classify_visual_incomplete(&status),
        // Cannot prove completion -> never claim it.
        Err(_) => true,
    }
}

/// Decide whether the persisted occurrence/page accountability still has work.
///
/// The `run-status` reconciliation is authoritative. A missing/unreadable flag
/// is treated as incomplete; only an explicit `processing_complete: true` may
/// contribute to a clean "Lokið".
fn run_stage_incomplete(bridge: &Bridge, data_dir: &str, run_id: &str) -> bool {
    match bridge.call(&[
        "run-status",
        "--data-dir",
        data_dir,
        "--run-id",
        run_id,
    ]) {
        Ok(status) => classify_run_incomplete(&status),
        Err(_) => true,
    }
}

/// Pure classification of a `run-status` payload (unit-testable).
fn classify_run_incomplete(status: &serde_json::Value) -> bool {
    status
        .get("reconciliation")
        .and_then(|value| value.get("processing_complete"))
        .and_then(|value| value.as_bool())
        .map(|complete| !complete)
        .unwrap_or(true)
}

/// Pure classification of a `visual-status` payload (unit-testable).
fn classify_visual_incomplete(status: &serde_json::Value) -> bool {
    // No persisted visual run at all means the stage produced no usable result.
    if status
        .get("visual_run_id")
        .map(|v| v.is_null())
        .unwrap_or(true)
    {
        return true;
    }
    if status.get("available").and_then(|v| v.as_bool()) == Some(false) {
        return true;
    }
    let run_status = status.get("status").and_then(|v| v.as_str()).unwrap_or("");
    let mut incomplete = run_status != "completed";
    // Core 2: the persisted engineering-completeness flag is authoritative even
    // when every durable task is terminal. Open mandatory questions are partial.
    if status.get("engineering_complete").and_then(|v| v.as_bool()) == Some(false) {
        incomplete = true;
    }
    if status.get("partial_coverage").and_then(|v| v.as_bool()) == Some(true) {
        incomplete = true;
    }
    if status
        .get("unresolved_mandatory")
        .and_then(|v| v.as_i64())
        .unwrap_or(0)
        > 0
    {
        incomplete = true;
    }
    if let Some(counts) = status.get("task_states").and_then(|v| v.as_object()) {
        // `uncertain` is an external request that may have been transmitted without
        // a durable response; it is never proof of completion.
        for key in [
            "pending", "failed", "skipped", "running", "uncertain", "blocked",
            "deferred",
        ] {
            if counts.get(key).and_then(|v| v.as_i64()).unwrap_or(0) > 0 {
                incomplete = true;
            }
        }
    }
    if let Some(coverage) = status.get("coverage").and_then(|v| v.as_object()) {
        for key in ["partial", "not_covered", "failed", "incomplete_unreadable"] {
            if coverage.get(key).and_then(|v| v.as_i64()).unwrap_or(0) > 0 {
                incomplete = true;
            }
        }
    }
    incomplete
}

/// Extract the bridge's own error text from its JSON envelope, if present.
/// The bridge's machine-readable refusal kind, when the failed step emitted one.
fn bridge_error_kind(output: &str) -> Option<String> {
    BridgeEnvelope::parse_last_line(output)
        .and_then(|envelope| envelope.error_kind)
        .map(|kind| kind.trim().to_string())
        .filter(|kind| !kind.is_empty())
}

fn bridge_error_reason(output: &str) -> String {
    // Use the shared envelope reader rather than a fourth ad-hoc parser: a
    // multi-line failed reply yields the same `error` field the synchronous
    // bridge would report.
    if let Some(envelope) = BridgeEnvelope::parse_last_line(output) {
        if let Some(err) = envelope.error {
            return crate::paths::redact(&err);
        }
    }
    // Fall back to the last part of the raw output (redacted).
    let tail: String = output
        .trim()
        .chars()
        .rev()
        .take(400)
        .collect::<String>()
        .chars()
        .rev()
        .collect();
    format!("(engin ítarleg skýring) {}", crate::paths::redact(&tail))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn test_bridge() -> Bridge {
        Bridge {
            python: std::path::PathBuf::from("bim-test-nonexistent-bridge.exe"),
            script: None,
            engine_dir: None,
            api_key: crate::credentials::SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        }
    }

    /// An active, paused job handle (a running analysis with a Pause requested)
    /// with no child process, used to exercise the start-admission guard.
    fn active_paused_handle(project_id: &str) -> Arc<JobHandle> {
        Arc::new(JobHandle {
            state: Mutex::new(JobState {
                project_id: project_id.to_string(),
                active: true,
                level: "heild".to_string(),
                phase: "Myndgreining".to_string(),
                step: Some("visual".to_string()),
                steps: vec!["visual".to_string()],
                message: String::new(),
                started_at: now_iso(),
                finished_at: None,
                error: None,
                failure_kind: None,
                completed_steps: Vec::new(),
                failed_step: None,
                visual_incomplete: false,
                paused: true,
                analysis_mode: None,
            }),
            child: Mutex::new(None),
            cancel: Arc::new(AtomicBool::new(false)),
        })
    }

    #[test]
    fn duplicate_start_is_rejected_without_clearing_the_active_jobs_pause() {
        // An analysis is already active and the user has requested Pause.
        let manager = JobManager::default();
        manager
            .jobs
            .lock()
            .unwrap()
            .insert("prj-p".to_string(), active_paused_handle("prj-p"));
        let before = manager.clear_attempts.load(Ordering::Relaxed);

        // A duplicate Start must be rejected...
        let result = manager.start(
            "prj-p",
            "heild",
            test_bridge(),
            "D:/data".to_string(),
            "run-1".to_string(),
            JobOptions::default(),
        );
        assert!(
            result.is_err(),
            "a second start for an already-active project must be rejected"
        );

        // ...and must NOT clear the running job's pause request.
        assert_eq!(
            manager.clear_attempts.load(Ordering::Relaxed),
            before,
            "a rejected start must not touch the active job's control state"
        );
        assert!(manager.is_active("prj-p"));
        assert!(manager.status("prj-p").unwrap().paused);
    }

    #[test]
    fn accepted_heild_start_clears_a_stale_pause() {
        let manager = JobManager::default();
        let state = manager
            .start(
                "prj-q",
                "heild",
                test_bridge(),
                "D:/data".to_string(),
                "run-1".to_string(),
                JobOptions::default(),
            )
            .expect("the first start must be accepted");
        assert!(state.active);
        assert!(
            manager.clear_attempts.load(Ordering::Relaxed) >= 1,
            "an accepted heild start must clear a stale pause request"
        );
        manager.stop("prj-q");
    }

    #[test]
    fn deterministic_start_never_clears_a_pause() {
        let manager = JobManager::default();
        manager
            .start(
                "prj-r",
                "grunn",
                test_bridge(),
                "D:/data".to_string(),
                "run-1".to_string(),
                JobOptions::default(),
            )
            .expect("the first start must be accepted");
        assert_eq!(
            manager.clear_attempts.load(Ordering::Relaxed),
            0,
            "a deterministic (grunn) start has no visual pause to clear"
        );
        manager.stop("prj-r");
    }

    fn visual_args(options: &JobOptions) -> Vec<String> {
        pipeline_args("D:/data", "run-1", "visual", options)
    }

    #[test]
    fn new_visual_run_never_passes_resume() {
        let args = visual_args(&JobOptions::default());
        assert!(
            !args.iter().any(|a| a == "--resume"),
            "a fresh analysis must not reuse a persisted run: {args:?}"
        );
        // The step and phase are still present.
        assert!(args.iter().any(|a| a == "visual"));
        assert!(args.iter().any(|a| a == "full"));
    }

    #[test]
    fn resume_visual_run_passes_resume() {
        let options = JobOptions { resume: true, ..JobOptions::default() };
        let args = visual_args(&options);
        assert!(
            args.iter().any(|a| a == "--resume"),
            "an explicit resume must forward --resume: {args:?}"
        );
    }

    fn visual_options_with_checkpoint(
        base: &JobOptions,
        status: &serde_json::Value,
    ) -> JobOptions {
        let mut options = base.clone();
        if options.resume
            && options.analysis_mode.as_deref() != Some("v2_engineering")
        {
            options.resume = classify_full_visual_checkpoint(status);
        }
        options
    }

    #[test]
    fn fresh_review_with_no_full_visual_run_never_resumes() {
        let base = JobOptions::default();
        let status = serde_json::json!({
            "visual_run_id": null,
            "available": false,
            "status": "not_started"
        });
        let options = visual_options_with_checkpoint(&base, &status);
        let args = visual_args(&options);
        assert!(!args.iter().any(|a| a == "--resume"));
    }

    #[test]
    fn comparison_only_visual_run_is_not_a_full_resume_checkpoint() {
        // The exact acceptance scenario: a persisted deterministic comparison
        // run exists but no `phase=full` visual run does. The phase-scoped
        // status therefore returns no full run and the step must not resume.
        let status = serde_json::json!({
            "visual_run_id": null,
            "available": false,
            "phase": "full",
            "status": "not_started"
        });
        assert!(!classify_full_visual_checkpoint(&status));
        let base = JobOptions { resume: true, ..JobOptions::default() };
        let args = visual_args(&visual_options_with_checkpoint(&base, &status));
        assert!(
            !args.iter().any(|a| a == "--resume"),
            "a comparison-only run must not authorize a visual resume: {args:?}"
        );
    }

    #[test]
    fn paused_or_stopped_full_visual_run_is_resumed() {
        for status in [
            serde_json::json!({
                "visual_run_id": "vis-paused",
                "phase": "full",
                "status": "paused"
            }),
            serde_json::json!({
                "visual_run_id": "vis-stopped",
                "phase": "full",
                "status": "stopped"
            }),
            serde_json::json!({
                "visual_run_id": "vis-interrupted",
                "phase": "full",
                "status": "interrupted"
            }),
        ] {
            assert!(classify_full_visual_checkpoint(&status));
            let base = JobOptions { resume: true, ..JobOptions::default() };
            let args = visual_args(&visual_options_with_checkpoint(&base, &status));
            assert!(args.iter().any(|a| a == "--resume"));
        }
    }

    #[test]
    fn completed_full_visual_run_is_reused_not_rerun() {
        let status = serde_json::json!({
            "visual_run_id": "vis-completed",
            "phase": "full",
            "status": "completed"
        });
        assert!(classify_full_visual_checkpoint(&status));
        let base = JobOptions { resume: true, ..JobOptions::default() };
        let args = visual_args(&visual_options_with_checkpoint(&base, &status));
        assert!(
            args.iter().any(|a| a == "--resume"),
            "a completed full pass must be reused on resume"
        );
    }

    #[test]
    fn wrong_phase_payload_is_never_a_full_checkpoint() {
        let status = serde_json::json!({
            "visual_run_id": "vis-comparison",
            "phase": "v1_native_dimension_comparison",
            "status": "completed"
        });
        assert!(!classify_full_visual_checkpoint(&status));
    }

    #[test]
    fn v2_resume_keeps_its_own_ledger_semantics() {
        // V2 has a different durable ledger and must never be downgraded to a
        // new V1 visual run merely because no V1 `phase=full` row exists.
        let status = serde_json::json!({"visual_run_id": null, "available": false});
        let base = JobOptions {
            resume: true,
            analysis_mode: Some("v2_engineering".to_string()),
            ..JobOptions::default()
        };
        let options = visual_options_with_checkpoint(&base, &status);
        assert!(options.resume);
        let args = visual_args(&options);
        assert!(args.iter().any(|a| a == "--resume"));
    }

    #[test]
    fn deterministic_steps_only_detect_receives_resume_flag() {
        // `--resume` is understood by visual and, since Core 2, by detect. The
        // latter reuses a completed pass only when the index digest and rule-set
        // version match; extract/index are already idempotent internally.
        for step in ["extract", "index"] {
            let options = JobOptions { resume: true, ..JobOptions::default() };
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--resume"),
                "step {step} must not receive --resume: {args:?}"
            );
        }
        let options = JobOptions { resume: true, ..JobOptions::default() };
        let args = pipeline_args("D:/data", "run-1", "detect", &options);
        assert!(
            args.iter().any(|a| a == "--resume"),
            "detect must receive --resume on resume: {args:?}"
        );
    }

    #[test]
    fn heild_full_review_plans_extract_index_detect_and_v2_visual() {
        let (steps, _labels) = steps_for_level("heild").expect("heild is supported");
        assert_eq!(steps, vec!["extract", "index", "detect", "visual"]);
    }

    #[test]
    fn offline_full_review_flags_are_forwarded_to_every_pipeline_step() {
        let options = JobOptions {
            offline_full_review: true,
            offline_ocr: true,
            ..JobOptions::default()
        };
        for step in ["extract", "index", "detect", "visual"] {
            let args = pipeline_args("D:/data", "run-1", step, &options);
            for expected in [
                "--offline-full-review",
                "--native-dimension-comparison",
                "--offline-ocr",
            ] {
                assert!(
                    args.iter().any(|a| a == expected),
                    "step {step} must receive {expected}: {args:?}"
                );
            }
        }
    }

    #[test]
    fn heild_detect_requests_native_dimension_comparison_in_v1() {
        let options = JobOptions::default();
        let detect = pipeline_args("D:/data", "run-1", "detect", &options);
        assert!(
            detect
                .iter()
                .any(|a| a == "--native-dimension-comparison"),
            "an ordinary V1 full review must execute the existing comparison: {detect:?}"
        );
        for step in ["extract", "index"] {
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--native-dimension-comparison"),
                "only detect needs the comparison flag: {args:?}"
            );
        }
    }

    #[test]
    fn v2_detect_keeps_its_own_comparison_path() {
        let options = JobOptions {
            analysis_mode: Some("v2_engineering".to_string()),
            ..JobOptions::default()
        };
        let detect = pipeline_args("D:/data", "run-1", "detect", &options);
        assert!(
            !detect
                .iter()
                .any(|a| a == "--native-dimension-comparison"),
            "the V1 flag must not be injected into a V2 engineering run: {detect:?}"
        );
    }

    #[test]
    fn run_status_without_explicit_processing_completion_is_incomplete() {
        let missing = serde_json::json!({"run_id": "r"});
        assert!(classify_run_incomplete(&missing));
        let false_complete =
            serde_json::json!({"reconciliation": {"processing_complete": false}});
        assert!(classify_run_incomplete(&false_complete));
        let complete =
            serde_json::json!({"reconciliation": {"processing_complete": true}});
        assert!(!classify_run_incomplete(&complete));
    }

    #[test]
    fn resume_still_carries_authorization_and_budget() {
        let options = JobOptions {
            resume: true,
            authorize: true,
            collection_authorized: true,
            provider: Some("deepseek".into()),
            max_requests: Some(7),
            max_cost: Some(0.25),
            ..JobOptions::default()
        };
        let args = visual_args(&options);
        for expected in [
            "--resume",
            "--authorize",
            "--authorize-collection",
            "--provider",
            "--max-tasks",
            "--max-cost",
        ] {
            assert!(
                args.iter().any(|a| a == expected),
                "expected {expected} in {args:?}"
            );
        }
    }

    #[test]
    fn unbounded_visual_run_passes_allow_unbounded() {
        // An authorized full analysis with no ceiling must forward the explicit
        // unbounded decision (never a hidden task cap).
        let options = JobOptions {
            authorize: true,
            collection_authorized: true,
            provider: Some("deepseek".into()),
            allow_unbounded: true,
            ..JobOptions::default()
        };
        let args = visual_args(&options);
        assert!(
            args.iter().any(|a| a == "--allow-unbounded"),
            "expected --allow-unbounded in {args:?}"
        );
        // No financial ceiling is fabricated in its place.
        assert!(!args.iter().any(|a| a == "--max-tasks"));
        assert!(!args.iter().any(|a| a == "--max-cost"));
    }

    #[test]
    fn unbounded_flag_is_visual_only() {
        // The deterministic steps never receive the visual-only flag.
        for step in ["extract", "index", "detect"] {
            let options = JobOptions { allow_unbounded: true, ..JobOptions::default() };
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--allow-unbounded"),
                "step {step} must not receive --allow-unbounded: {args:?}"
            );
        }
    }

    #[test]
    fn parent_job_is_not_complete_when_visual_run_is_partial() {
        // completed_with_failures with a partial page must never be reported as a
        // clean completion.
        let status = serde_json::json!({
            "visual_run_id": "vis-1",
            "status": "completed_with_failures",
            "task_states": {"completed": 7, "failed": 2, "pending": 0},
            "coverage": {"full": 1, "partial": 1},
        });
        assert!(classify_visual_incomplete(&status));
    }

    #[test]
    fn parent_job_is_not_complete_when_visual_run_is_blocked() {
        let status = serde_json::json!({
            "visual_run_id": "vis-2",
            "status": "blocked",
            "task_states": {"pending": 3},
            "coverage": {},
        });
        assert!(classify_visual_incomplete(&status));
    }

    #[test]
    fn parent_job_is_not_complete_when_visual_run_is_missing() {
        let status = serde_json::json!({"visual_run_id": null, "available": false});
        assert!(classify_visual_incomplete(&status));
    }

    #[test]
    fn parent_job_is_complete_only_when_visual_run_is_clean() {
        let status = serde_json::json!({
            "visual_run_id": "vis-3",
            "status": "completed",
            "task_states": {"completed": 9, "failed": 0, "pending": 0, "skipped": 0},
            "coverage": {"full": 2},
        });
        assert!(!classify_visual_incomplete(&status));
    }

    #[test]
    fn completed_status_with_partial_coverage_is_not_a_completed_review() {
        // The Phase 6 distinction: a `completed` *execution* status is not
        // engineering completeness. A page without full coverage keeps the
        // review partial even though the run status reads `completed`.
        let status = serde_json::json!({
            "visual_run_id": "vis-4",
            "status": "completed",
            "task_states": {"completed": 9, "failed": 0, "pending": 0, "skipped": 0},
            "coverage": {"full": 1, "partial": 1},
        });
        assert!(classify_visual_incomplete(&status));
    }

    #[test]
    fn completed_ledger_with_open_mandatory_questions_is_partial() {
        let status = serde_json::json!({
            "visual_run_id": "v2:run-1",
            "status": "completed",
            "task_states": {"completed": 5, "failed": 0, "pending": 0, "skipped": 0},
            "coverage": {},
            "engineering_complete": false,
            "partial_coverage": true,
            "unresolved_mandatory": 2,
        });
        assert!(classify_visual_incomplete(&status));
    }

    #[test]
    fn visual_step_gets_bounded_concurrency_by_default() {
        let args = visual_args(&JobOptions::default());
        let idx = args
            .iter()
            .position(|a| a == "--max-concurrency")
            .expect("visual step must carry --max-concurrency");
        assert_eq!(
            args.get(idx + 1).map(String::as_str),
            Some(DEFAULT_VISUAL_CONCURRENCY.to_string().as_str())
        );
    }

    #[test]
    fn explicit_concurrency_is_forwarded() {
        let options = JobOptions { max_concurrency: Some(8), ..JobOptions::default() };
        let args = visual_args(&options);
        let idx = args.iter().position(|a| a == "--max-concurrency").unwrap();
        assert_eq!(args.get(idx + 1).map(String::as_str), Some("8"));
    }

    #[test]
    fn concurrency_flag_is_visual_only() {
        for step in ["extract", "index", "detect"] {
            let options = JobOptions { max_concurrency: Some(8), ..JobOptions::default() };
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--max-concurrency"),
                "step {step} must not receive --max-concurrency: {args:?}"
            );
        }
    }

    #[test]
    fn skills_flag_is_forwarded_only_for_new_runs() {
        // Phase 8: the Engineering Skills stage is opt-in and only ever
        // enabled for a genuinely new visual run; a resume never retroactively
        // enables it for a historical run.
        let new_run = JobOptions { skills: true, ..JobOptions::default() };
        assert!(visual_args(&new_run).iter().any(|a| a == "--skills"));
        let resume = JobOptions { skills: true, resume: true, ..JobOptions::default() };
        assert!(!visual_args(&resume).iter().any(|a| a == "--skills"));
    }

    #[test]
    fn skills_flag_is_visual_only() {
        for step in ["extract", "index", "detect"] {
            let options = JobOptions { skills: true, ..JobOptions::default() };
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--skills"),
                "step {step} must not receive --skills: {args:?}"
            );
        }
    }

    #[test]
    fn paused_envelope_is_detected() {
        let out = r#"{"ok": true, "bridge_version": "1.0.0", "data": {"step": "visual", "status": "paused", "paused": true}}"#;
        assert!(BridgeEnvelope::parse_last_line(out).unwrap().paused());
        let envelope = r#"{"ok": true, "bridge_version": "1.0.0", "paused": true, "data": {"status": "paused"}}"#;
        assert!(BridgeEnvelope::parse_last_line(envelope).unwrap().paused());
        let normal = r#"{"ok": true, "bridge_version": "1.0.0", "data": {"status": "completed", "paused": false}}"#;
        assert!(!BridgeEnvelope::parse_last_line(normal).unwrap().paused());
        assert!(BridgeEnvelope::parse_last_line("").is_none());
    }

    #[test]
    fn failed_multi_line_reply_uses_the_shared_envelope_error() {
        let output = "progress\n{\"ok\": false, \"bridge_version\": \"1.0.0\", \"error\": \"villa í skrefi\"}\n";
        assert_eq!(bridge_error_reason(output), "villa í skrefi");
        assert_eq!(bridge_error_kind(output), None);
        // A fail-closed analysis-mode refusal carries a stable machine kind the
        // UI can use to offer the fresh full review instead of engine prose.
        let refused = "progress\n{\"ok\": false, \"bridge_version\": \"1.0.0\", \"error\": \"refusing to select the V2 engineering mode on a resume of a run that was not created as a V2 run\", \"error_kind\": \"analysis_mode_refused\"}\n";
        assert_eq!(
            bridge_error_kind(refused).as_deref(),
            Some("analysis_mode_refused")
        );
        // A non-envelope failure still yields a redacted diagnostic, never a
        // silent success or an empty reason.
        let raw = bridge_error_reason("plain failure");
        assert!(raw.contains("plain failure"));
    }

    #[test]
    fn analysis_mode_is_forwarded_only_when_selected() {
        // Default (V1): no mode flag is emitted, so the shipped pipeline is
        // byte-for-byte the previous invocation.
        assert!(!visual_args(&JobOptions::default())
            .iter()
            .any(|a| a == "--analysis-mode"));
        // An explicit V2 selection forwards the mode and the localized escalation.
        let v2 = JobOptions {
            analysis_mode: Some("v2_engineering".to_string()),
            ..JobOptions::default()
        };
        let args = visual_args(&v2);
        let idx = args
            .iter()
            .position(|a| a == "--analysis-mode")
            .expect("V2 mode must be forwarded");
        assert_eq!(args.get(idx + 1).map(String::as_str), Some("v2_engineering"));
        assert!(args.iter().any(|a| a == "--v2-localized-escalation"));
    }

    #[test]
    fn the_shell_default_mode_forwards_no_analysis_flag() {
        // The real start_analysis chain: resolve the requested mode, map it to the
        // forwarded option, then build the visual-step arguments. The default V1
        // run must remain the flag-free invocation it always was.
        use crate::commands::{forwarding_analysis_mode, normalize_analysis_mode};

        // Bind the assertion to the real call site: `start_analysis` must forward
        // through `forwarding_analysis_mode`, never `Some(<resolved>)` (a revert to
        // the latter reintroduces the flag on every ordinary V1 run).
        let commands_src = include_str!("commands.rs");
        assert!(
            commands_src.contains("options.analysis_mode = forwarding_analysis_mode(&analysis_mode);"),
            "start_analysis must build the mode option through forwarding_analysis_mode"
        );
        assert!(
            !commands_src.contains("options.analysis_mode = Some("),
            "start_analysis must not forward a resolved mode with Some(...)"
        );

        for raw in [None, Some("v1"), Some("heild")] {
            let resolved = normalize_analysis_mode(raw).unwrap();
            let options = JobOptions {
                analysis_mode: forwarding_analysis_mode(&resolved),
                ..JobOptions::default()
            };
            let args = pipeline_args("D:/data", "run-1", "visual", &options);
            assert!(
                !args.iter().any(|a| a == "--analysis-mode"),
                "default mode {raw:?} must not forward --analysis-mode: {args:?}"
            );
        }

        // An explicit V2 selection still forwards the mode through the same chain.
        let resolved = normalize_analysis_mode(Some("v2_engineering")).unwrap();
        let options = JobOptions {
            analysis_mode: forwarding_analysis_mode(&resolved),
            ..JobOptions::default()
        };
        let args = pipeline_args("D:/data", "run-1", "visual", &options);
        assert!(args.iter().any(|a| a == "--analysis-mode"));
    }

    #[test]
    fn analysis_mode_flag_is_visual_only() {
        let options = JobOptions {
            analysis_mode: Some("v2_engineering".to_string()),
            ..JobOptions::default()
        };
        for step in ["extract", "index", "detect"] {
            let args = pipeline_args("D:/data", "run-1", step, &options);
            assert!(
                !args.iter().any(|a| a == "--analysis-mode"),
                "step {step} must not receive --analysis-mode: {args:?}"
            );
        }
    }

    #[test]
    fn offline_responses_flag_is_forwarded_only_for_v2_visual() {
        // A V2 run with a process-scoped fixture forwards the structured fixture
        // path to the visual step, exactly once, immediately after the mode flag.
        let v2 = JobOptions {
            analysis_mode: Some("v2_engineering".to_string()),
            offline_responses: Some("C:/synthetic/responses.json".to_string()),
            ..JobOptions::default()
        };
        let args = visual_args(&v2);
        let idx = args
            .iter()
            .position(|a| a == "--offline-responses")
            .expect("the V2 offline fixture must be forwarded");
        assert_eq!(
            args.get(idx + 1).map(String::as_str),
            Some("C:/synthetic/responses.json")
        );
        assert_eq!(args.iter().filter(|a| *a == "--offline-responses").count(), 1);

        // The shipped V1 default forwards nothing (flag-free invocation unchanged).
        assert!(!visual_args(&JobOptions::default())
            .iter()
            .any(|a| a == "--offline-responses"));
        // A V1 run with a stray fixture value still forwards nothing.
        let v1 = JobOptions {
            analysis_mode: None,
            offline_responses: Some("C:/synthetic/responses.json".to_string()),
            ..JobOptions::default()
        };
        assert!(!visual_args(&v1).iter().any(|a| a == "--offline-responses"));
        // The fixture is visual-only: deterministic steps never receive it.
        for step in ["extract", "index", "detect"] {
            let args = pipeline_args("D:/data", "run-1", step, &v2);
            assert!(
                !args.iter().any(|a| a == "--offline-responses"),
                "step {step} must not receive --offline-responses: {args:?}"
            );
        }
    }

    #[test]
    fn partial_v2_envelope_is_detected() {
        let partial = r#"{"ok": true, "bridge_version": "1.0.0", "data": {"step": "visual", "analysis_mode": "v2_engineering", "engineering_complete": false, "partial_coverage": true}}"#;
        assert!(BridgeEnvelope::parse_last_line(partial).unwrap().partial_v2());
        let complete = r#"{"ok": true, "bridge_version": "1.0.0", "data": {"analysis_mode": "v2_engineering", "engineering_complete": true, "partial_coverage": false}}"#;
        assert!(!BridgeEnvelope::parse_last_line(complete).unwrap().partial_v2());
        // The V1 path has no analysis_mode: it is never classified as a V2
        // partial (its completeness is judged by the persisted visual-status).
        let v1 = r#"{"ok": true, "bridge_version": "1.0.0", "data": {"step": "visual", "status": "completed"}}"#;
        assert!(!BridgeEnvelope::parse_last_line(v1).unwrap().partial_v2());
        assert!(BridgeEnvelope::parse_last_line("").is_none());
    }

    // -- exclusive remove/delete admission (Phase 10) -----------------------

    #[test]
    fn exclusive_operation_blocks_starts_then_releases() {
        let manager = JobManager::default();
        {
            let _guard = manager.begin_exclusive("prj-x").expect("first admission");
            // A start while the exclusive guard is held must be refused.
            let err = manager.start(
                "prj-x",
                "grunn",
                test_bridge(),
                "D:/data".to_string(),
                "run-1".to_string(),
                JobOptions::default(),
            );
            assert!(err.is_err(), "a start must be refused during remove/delete");
            // A concurrent duplicate remove/delete for the same project is refused.
            assert!(manager.begin_exclusive("prj-x").is_err());
            // A different project is unaffected.
            assert!(manager.begin_exclusive("prj-y").is_ok());
        }
        // After the guard drops, the project is admitted again.
        assert!(manager.begin_exclusive("prj-x").is_ok());
    }

    #[test]
    fn exclusive_operation_rejects_an_active_job() {
        let manager = JobManager::default();
        manager
            .jobs
            .lock()
            .unwrap()
            .insert("prj-a".to_string(), active_paused_handle("prj-a"));
        assert!(
            manager.begin_exclusive("prj-a").is_err(),
            "an active analysis must block remove/delete"
        );
    }

    #[test]
    fn stop_clears_a_durable_pause_so_removal_is_not_deadlocked() {
        let manager = JobManager::default();
        // A settled cooperative Pause: the engine stopped dispatching, the run is
        // resumable, and no child process remains (active == false).
        let handle = Arc::new(JobHandle {
            state: Mutex::new(JobState {
                project_id: "prj-p".to_string(),
                active: false,
                level: "heild".to_string(),
                phase: "Í bið".to_string(),
                step: None,
                steps: vec!["visual".to_string()],
                message: String::new(),
                started_at: now_iso(),
                finished_at: Some(now_iso()),
                error: None,
                failure_kind: None,
                completed_steps: Vec::new(),
                failed_step: None,
                visual_incomplete: false,
                paused: true,
                analysis_mode: None,
            }),
            child: Mutex::new(None),
            cancel: Arc::new(AtomicBool::new(false)),
        });
        manager
            .jobs
            .lock()
            .unwrap()
            .insert("prj-p".to_string(), handle);
        // A paused job blocks an exclusive operation...
        assert!(manager.begin_exclusive("prj-p").is_err());
        // ... but a Stop clears the pause, so the operation can then proceed.
        assert!(manager.stop("prj-p"));
        assert!(!manager.is_paused("prj-p"));
        assert!(manager.begin_exclusive("prj-p").is_ok());
    }

    #[test]
    fn v2_recovery_asserts_the_recorded_analysis_mode() {
        let v1 = recovery_args("D:/data", "run-1", None, "stopped");
        assert_eq!(v1[0], "visual-recover");
        assert!(
            !v1.iter().any(|a| a == "--analysis-mode"),
            "a V1 run must not be recovered through the V2 ledger: {v1:?}"
        );

        let v2 = recovery_args("D:/data", "run-1", Some("v2_engineering"), "interrupted");
        let idx = v2
            .iter()
            .position(|a| a == "--analysis-mode")
            .expect("V2 recovery must assert its mode");
        assert_eq!(v2.get(idx + 1).map(String::as_str), Some("v2_engineering"));
    }

    #[test]
    fn run_recovery_uses_the_shell_job_outcome() {
        for outcome in ["completed", "stopped", "interrupted"] {
            let args = run_recovery_args("D:/data", "run-1", outcome);
            assert_eq!(args[0], "run-recover");
            let idx = args
                .iter()
                .position(|a| a == "--outcome")
                .expect("run recovery must pass an explicit outcome");
            assert_eq!(args.get(idx + 1).map(String::as_str), Some(outcome));
            assert!(args.iter().any(|a| a == "--run-id"));
            assert!(args.iter().any(|a| a == "run-1"));
        }
    }

    #[test]
    fn uncertain_external_requests_are_never_classified_as_complete() {
        let status = serde_json::json!({
            "visual_run_id": "v2:run-1",
            "status": "completed_with_failures",
            "task_states": {"completed": 8, "uncertain": 1},
            "coverage": {},
        });
        assert!(classify_visual_incomplete(&status));
        let paused = serde_json::json!({
            "visual_run_id": "v2:run-1",
            "status": "paused",
            "task_states": {"completed": 3, "pending": 5, "uncertain": 0},
            "coverage": {},
        });
        assert!(classify_visual_incomplete(&paused));
    }
}
