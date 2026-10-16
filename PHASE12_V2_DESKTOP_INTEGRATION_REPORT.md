# PHASE 12 — CONNECTING THE VERIFIED V2 ENGINEERING ANALYSIS TO THE REAL DESKTOP WORKFLOW

Status: **offline integration complete; the live-provider and GUI gates remain
explicitly unexecuted and require operator authorization.**

Honesty legend: **PROVEN** = observed directly from code/runtime/tests here;
**IMPLEMENTED** = a production change was made; **VERIFIED** = a specific runtime
path was exercised here; **NOT VERIFIED** = needs another environment/provider/
reviewer; **LIMITATION** = a boundary intentionally left in place.

- **Authoritative root** (`git rev-parse --show-toplevel`):
  `…/Yfirferð teikninga númera sniða` (the accented-`sníða` sibling was not used).
- **Starting revision:** `d07774791085e6b13a76bebcb52817cefee02948` ("fix(v2): make
  the Gate B synthetic requalification executable offline").
- **No live provider call was made. No installer was built or launched. V2 remains
  off by default and is not enabled in the installed 0.6.12 application. No
  installed database, SLN21/DEMO21 project or real client drawing was accessed,
  opened, resumed, migrated or copied.**

---

## 1. Focused read-only review of the preserved Gate B live evidence

**PROVEN** (read from the preserved artifacts
`%TEMP%\kilo\gate-b-synthetic\gate-b\{report-pass1.json, report-pass2.json,
report-replay.json, diagnostics-*\provider_diagnostics.json}`; no re-run, no call):

| Item | Value |
|---|---|
| Pass 1 (overview) | `provider_live=true`, `live_requests=1`, findings `[]` |
| Pass 2 (localized) | `provider_live=true`, `live_requests=4`, 4 **distinct** request fingerprints, no duplicate dispatch |
| Replay | `provider_live=false`, `live_requests=0`, same candidate re-derived |
| Total live requests | **5** (1 overview + 4 localized crops) |
| `max_authorized_requests` | 6 (a ceiling, not a target) |
| GRID A-B | `9400` (native) vs `9700` (raster), `evidence_class="interpreted"`, binding `basis="reconstructed"` from located A/B labels |
| GRID B-C control | admitted and compared (`comparison_ready_admitted`), binding `basis="declared_verified"`, **no finding** |
| GRID C-D | admitted (`3000` equal), no finding |
| local detail `2600` | `element_not_a_grid_span` (refused, never bound) |
| Coverage | `execution_status="completed"`, `engineering_complete=false`, `partial_coverage=true`, `unresolved_mandatory=10`, `unresolved_advisory=4` |

**Confirmed:** the model-dependent GRID A-B finding; the matching GRID B-C
control; correct evidence authority (`interpreted`, never `verified_fact`); an
actual five-request ledger with no duplicate provider dispatch (four distinct
localized fingerprints); and honest partial-coverage reporting. The corrected
reconstruction (`GRID 1 - B` → `GRID A-B` from located geometry alone) is visible
in the pipeline diagnostics (`binding_reconstructed=1`).

### 1a. The scope issue (recorded, not retrospectively authorized)

The authorization preparation described **three planned content identities**:
the whole-page overview, the GRID A-B discrepancy crop and the GRID B-C
matching-control crop. The live planner ultimately dispatched **five** requests,
including a GRID C-D crop and a `2600` detail crop that were **not** part of the
three-item crop plan.

The dispatch stayed within the **two synthetic source PDFs** and within the
**six-request numerical ceiling**, but it exceeded the **exact three-region plan**.
The correct description is therefore *bounded dynamic crop selection inside two
authorized source documents under a request-count ceiling* — **not** "the two
extra regions were explicitly authorized". The distinctions that must be kept
separate (and are now enforced in the product path) are:

- an **authorized source-document set** (which PDFs may be transmitted);
- an **authorized set of exact regions** (which pages/crops);
- an authorization that **expressly permits bounded dynamic crop selection**
  inside those documents; and
- a **request-count ceiling** (a bound on the number of billable requests).

The integrated mode fails closed when dispatch would exceed the *selected* scope
(§4/§H): the DEV path authorizes a data root and the explicit selection; the
existing live-pilot authorization gate continues to bind any future live dispatch
to the exact content fingerprint and its declared regime (overview vs localized
escalation), refusing an over-broad regime.

---

## 2. A. The original desktop→engine workflow and the missing V2 integration point

**PROVEN** (traced in code). A registered project is analysed through exactly one
Rust command and one bridge pipeline:

```
verkefni.ts  startAnalysis(grunn|heild)
  → commands.rs:start_analysis
  → jobs.rs:JobManager::start (steps: extract,index,detect[,visual])
  → bridge bim_bridge.py cmd_pipeline --step <s>
  → ProcessingController / IndexingController / DetectionController / VisualController
```

Before this change the shipped `visual` step only ever ran the **V1**
`VisualController`, and the corrected V2 layer was reachable solely through the
synthetic-only, `BIM_V2_DEV`-gated DEV runtime (`v2-dev-*`), which is **not** the
normal workflow. That was the missing integration point: the V2 layer had no
durable *analysis-mode* identity in the normal run and no path from its findings
into the shipped `visual_findings`/review/report contract.

---

## 3. B. Implemented opt-in V2 mode and safety boundaries

**IMPLEMENTED.** The mode is an explicit property of a run:

- `bim_engine/v2_analysis_mode.py` — `ANALYSIS_MODE_V1` (default) and
  `ANALYSIS_MODE_V2_ENGINEERING`; the mode is recorded **append-only** in
  `run_events` (`analysis_mode_selected`) with the exact V2 pipeline version set
  (`v2_dev_runtime.v2_pipeline_versions`). `select_analysis_mode` enforces:
  an unsupported mode is refused; a run may **never silently change mode**; a
  resume of a run created as V1 may **not** become V2. A run with no record is V1.
- `StartAnalysisReq.analysis_mode` → `JobOptions.analysis_mode` →
  `jobs.rs` `pipeline_args` adds `--analysis-mode` **on the visual step only**;
  `commands.rs::normalize_analysis_mode` fails closed on an unknown value.
- `desktop/bridge/bim_bridge.py`: `_run_visual` dispatches to `_run_v2_analysis`
  only when the mode is `v2_engineering`; the V1 branch validates the mode (no
  silent downgrade) and is otherwise **unchanged**.
- `_run_v2_analysis` runs the integrated V2 layer as the visual step: an overview
  pass then an evidence-driven localized escalation pass (the accepted Gate B
  workload), reusing the existing run, database, durable orchestration and
  lifecycle. `cmd_pipeline` maps the fail-closed errors to
  `analysis_mode_refused` / `v2_dev_refused`.

**Safety boundaries (all fail closed):** explicit selection **and**
`BIM_V2_DEV=1` (checked in the shell **and** independently in the bridge/engine)
**and** an authorized synthetic data root that is not a known installed/portable
production root. The shell injects **no credential** for the V2 mode; the V2 path
never builds a live provider. Existing V1 and historical runs cannot silently
become V2 jobs; no historical paused job is resumed. Unsupported older
follow-up-policy behaviour is unchanged and still fail-closed via the existing
durable plan-identity guard.

---

## 4. C. End-to-end synthetic desktop/backend integration evidence

**VERIFIED.** `bim_review_engine/tests/test_v2_desktop_integration.py` (8 tests)
drives the **exact bridge contract the Rust shell issues** as a real child process
(`python bim_bridge.py pipeline --step visual --analysis-mode v2_engineering …`)
against a synthetic project built through the production
`run_pdf_run` (discovery → extraction → indexing → reconcile) path, with a
deterministic **offline** provider fixture and **no network access**. Every stage
except the provider is integrated production code; the provider is a DEV-only
`module:attr` fixture (`tests._v2_binding_support:fixture_ab_responder` /
`…:fixture_bc_responder`).

This is not a standalone Python unit test: it exercises the bridge CLI, the
engine, the V2 runtime, the offline provider response, evidence binding,
persistence and the review contract.

---

## 5. D. Normal V1 regression evidence

**VERIFIED.** `test_default_v1_pipeline_is_unchanged`: with no `--analysis-mode`,
the shipped V1 visual step runs, no `analysis_mode` is present in its envelope, no
mode event is written and no V2 finding row is created. The full V1 suites
(`tests/test_visual_*`, `tests/test_phase5*`, `tests/test_phase6*`, …) pass
unchanged (§L).

---

## 6. E. Persisted GRID A-B interpreted finding and GRID B-C matching control

**VERIFIED.**

- `test_v2_offline_vertical_slice_ab_finding_and_modes`: the corrected GRID A-B
  reconciliation surfaces as exactly **one** `interpreted` finding with values
  `["9400","9700"]`, persisted (`persisted_findings.inserted == 1`) and visible in
  `build_review_contract` as a `visual_finding` of category `conflicting_dimension`,
  with comparison authority `ai_supported_candidate`; diagnostics report
  `binding_reconstructed == 1`.
- `test_v2_matching_control_band_produces_no_finding`: the GRID B-C control is
  genuinely admitted/compared (`comparison_ready_admitted >= 1`) and produces **no**
  finding and **no** persisted row.
- Unrelated dimensions fabricate no discrepancy (the accepted fixture's
  `GRID C-D` / detail / marker controls stay non-findings).

---

## 7. F. Source coordinates, evidence localization and human-review behaviour

**VERIFIED.** The persisted `visual_finding` carries its comparison payload
(`source`/`target` observations, `element_identifier`, `delta`,
`evidence_authority`, `model_localized_sides`) and the review contract resolves
source locations (`evidence.source_locations` non-empty). Authority is preserved:
a model-localized conflict stays `ai_supported_candidate` (never a verified fact),
and every finding retains the shipped
`machine_inference_not_human_confirmed` trust level and requires human review. No
new evidence model and no promotion.

---

## 8. G. UI/report representation of progress, partial coverage and unresolved questions

**IMPLEMENTED.** The review contract (`CONTRACT_VERSION` **1.3.0**) now carries an
`analysis_mode` projection: the mode, the recorded pipeline versions, and — for a
V2 run — `engineering_complete`, `partial_coverage`, `provider_live`,
`live_requests`, the unresolved-mandatory/advisory counts and a bounded list of
open questions. `nidurstodur.ts` renders a partial-coverage warning for a V2 run.
`jobs.rs` lifts a partial V2 envelope (`engineering_complete=false` /
`partial_coverage=true`) onto `visual_incomplete`, so the job reports
"Lokið að hluta" instead of "Lokið". A DEV-gated experimental V2 mode option
appears in the start card only when the backend reports `BIM_V2_DEV=1`; in a
normal/installed process it never appears.

---

## 9. H. Provider content-authorization and budget enforcement

**IMPLEMENTED / NOT VERIFIED (live).** The V2 mode is mock-only: the bridge never
builds a live provider, and an absent offline responder means **no region is
dispatched** (`provider_requests == 0`, `live_requests == 0`). The existing
live-pilot authorization remains the **only** way to admit a live provider
(`v2_dev_runtime._run_pass` verifies the content fingerprint and the declared
regime before any render/dispatch, and the provider boundary refuses a declared
live provider without authorization). Real provider dispatch stays disabled
(`V2_PROVIDER_INTEGRATION_ENABLED` / `V2_PROVIDER_DISPATCH_ENABLED` false).

**LIMITATION / BLOCKER (recorded):** the application's *secure credential flow is
not yet wired* to a per-run operator authorization for the integrated mode. The
offline vertical slice is delivered; connecting the existing credential flow
safely to a real per-run consent/budget boundary is the remaining provider gate
(§O). The safeguards were **not** weakened to work around it.

---

## 10. I. Cancellation, restart and replay safety

**VERIFIED (offline).** `test_v2_replay_does_not_duplicate_findings_or_dispatch`:
a replay against the same run inserts **0** new findings (idempotent by candidate
fingerprint) and performs **0** live requests (durable reuse). The DEV runtime's
cooperative cancellation (honoured before render and before dispatch, and during
rendering) and crash recovery are unchanged and covered by
`tests/test_v2_phase6_durable.py`, `test_v2_phase7_lifecycle_restart.py` and the
`v2_dev_*` lifecycle commands; the accepted 116-document rehearsal proved cancel
dispatches nothing and bounded rounds terminate. **NOT VERIFIED:** the shell-level
Stop (process kill) of a *V2* job end-to-end under the real GUI is unexercised.

---

## 11. J. 116-PDF baseline and 500-PDF capacity

- **116-PDF baseline:** the Phase 11 offline rehearsal remains the baseline
  (`snapshots/phase11-116/phase11-116-rehearsal.json`); it is unchanged by this
  task.
- **500-PDF capacity:** the design already uses bounded work scheduling,
  content-level dedup/reuse and persisted progress. The integrated V2 mode adds
  no unbounded element: the plan is finite and deduplicated, follow-up rounds are
  bounded, per-content reuse precedes any dispatch, and a repeated (identical)
  region is never re-rendered or re-billed. **No new large-scaling architecture
  was added** (per the task's instruction). A representative 500-PDF capacity run
  is **NOT VERIFIED** here: it would require generating ~500 distinct synthetic
  fixtures and a multi-minute run; that remains an available, bounded follow-up
  (§O), and any such result would be a **scale/capacity observation only** — never
  a proof of engineering accuracy.

---

## 12. K. Focused independent reviews and fixes

Two focused adversarial passes (correctness/backward-compat; safety/authority) were
performed. Findings and dispositions:

| id | finding | disposition |
|---|---|---|
| R1 | The new mode module (`v2_analysis_mode`) referenced the off-by-default V2 orchestrator/planner, tripping the Phase-3/4 read-only guards (`test_v2_specialist_planning`, `test_v2_orchestrator_reliability`) | **Fixed:** the version aggregation moved into the already-allowlisted DEV runtime (`v2_pipeline_versions`); the mode module no longer imports those layers |
| R2 | A V2 partial result could be shown as a completed review because `visual-status` (task-based) sees no V2 tasks | **Fixed:** the V2 envelope's honest completeness is lifted to `visual_incomplete`, and the contract exposes `analysis_mode.v2` |
| R3 | A V1 selection could silently change a V2-bound run's mode | **Fixed:** `select_analysis_mode` is invoked on the V1 branch too and fails closed |
| R4 | `record_analysis_mode` could persist a mode for a run that then failed | **Accepted (fail-closed):** the minimal mode+versions record is written on selection (honest: the operator selected V2); a later V1 run on that run is refused rather than silently falling back |
| R5 | Review-contract version bump not documented | **Fixed:** `CONTRACT_VERSION` 1.3.0 reflected in `ARCHITECTURE.md`, `desktop/README.md`, `CHANGELOG.md` and this report; layout contract extended to 37 checks |

A first review pass (six tracks) raised a further set, corrected in a follow-up
change and re-reviewed:

| id | finding | disposition |
|---|---|---|
| R6 | The V2 bridge loop `for escalate in (False, localized)` ran the overview pass **twice** when localization was off, misreporting `v2_passes`/metrics | **Fixed:** `escalations = (False, True) if localized else (False,)`; regression test `test_v2_non_escalating_mode_runs_exactly_one_pass` (fails pre-fix) |
| R7 | The shell set `options.analysis_mode = Some(normalize_analysis_mode(None))` = `Some("v1")`, so **every** ordinary V1 `heild` run forwarded `--analysis-mode v1`, breaking the documented/tested "absent = unchanged" invariant | **Fixed:** `forwarding_analysis_mode` maps `"v1"` → `None`; test `the_shell_default_mode_forwards_no_analysis_flag` exercises the real `normalize_analysis_mode → forwarding_analysis_mode → pipeline_args` chain and asserts the `start_analysis` call site uses the helper |
| R8 | The DEV V2 toggle was sticky and could launch a `heild` V2 run while a deterministic level was displayed | **Fixed:** `v2Mode` requires `selectedLevel === "heild"`, and choosing another level clears the toggle; layout guards added |
| R9 | The finding materializer duplicated `_ensure_visual_run` with a divergent `skills_enabled` for the same visual-run id | **Fixed:** it delegates to the evidence materializer; regression test `test_finding_materialization_creates_a_consistent_visual_run` (fails pre-fix) |
| R10 | Duplicate `run_events` scan in the projection/selection | **Fixed:** `mode_from_record` derives the mode from the already-fetched record |
| R11 | Drift risk between the Rust and Python mode parsers | **Fixed:** `test_analysis_mode_aliases_match_the_shell` (structural, non-vacuous parity guard) |
| R12 | Unused test imports | **Fixed:** removed `tempfile`, `fixture_ab_responder`, `fixture_bc_responder`, `CONTROL_BAND`; public exports and persisted/serialized fields were intentionally kept |

An independent focused re-review of the corrections confirmed the fixes and that
the new regression tests fail against the pre-fix code; it also prompted the
stronger call-site binding (R7) and the structural alias extraction (R11).

**This is an engineer's report; it is not independent certification.**

---

## 13. L. Regression-suite results

| Suite | Result |
|---|---|
| Python engine `python -m pytest tests -q` | **1549 passed, 6 skipped** (+11 new) |
| Rust shell `cargo test` (GNU, ASCII `CARGO_TARGET_DIR`) | **128 passed, 0 failed, 1 ignored** (+6 new) |
| TypeScript `npm run typecheck` | clean |
| Layout `npm run test:layout` | **39/39 passed** (+7 new) |
| Packaging `workspace_paths / release_publish / qualification / toolchain .tests.ps1` | all passed |

`cargo test` requires `CARGO_TARGET_DIR` redirected to an ASCII path (MinGW `ld`
cannot always link non-ASCII object paths) — an environment accommodation, not a
source change.

---

## 14. M. Git commit, push and clean tree

Recorded at delivery (final message): the commit SHA, the `origin/master`
synchronisation state and a clean working tree. Only sanitized code, tests and
documentation are committed; no client drawings, credentials, runtime databases,
fixtures with real content or installed data.

---

## 15. N. Remaining exact blockers to an authorized DEV GUI test and the first small real-document review

1. **No live-provider verification** of the integrated mode (proven offline only).
2. **The secure credential → per-run consent/budget boundary is not wired** for
   the integrated mode (the application's existing credential flow is not yet
   connected to a real per-run external-processing authorization). Real provider
   dispatch therefore remains disabled.
3. **GUI behaviour is unverified:** whether the DEV-gated V2 mode option renders
   and the partial-coverage note displays correctly can only be confirmed by
   launching the actual Windows application (§8; **NOT VERIFIED**).
4. **The installed 0.6.12 application is intentionally not V2-enabled**, and no
   DEV build/install was performed (not authorized).

## 16. O. The smallest next action requiring operator approval

**Authorize a DEV-only build and GUI test against synthetic state.** Build the
isolated `installed-dev` identity (`-Channel qualification`, synthetic data root
only), install it side-by-side, and launch it with `BIM_V2_DEV=1` and a disposable
synthetic root to confirm: the DEV-gated V2 mode option appears only there, a new
run with it selected persists the GRID A-B interpreted finding and the GRID B-C
non-finding, the partial-coverage state is shown honestly, and Stop/replay behave.
**This protects the existing 0.6.12 installation and its projects; no real
SLN21/DEMO21 data is accessed or migrated.** Immediately after that, the next
gate is wiring the existing secure credential flow to a per-run content-bound
authorization for one small real-document selection in a NEW project.

---

## FINAL VERDICT

**V2 DESKTOP INTEGRATION READY FOR CONTROLLED WORKSTATION TEST**

The corrected V2 engineering layer is connected to the normal `start_analysis` →
`jobs.rs` → bridge → engine workflow as an explicit, DEV-only, opt-in analysis
mode; its findings persist into the existing review/report contract; the mode and
its honest partial coverage are recorded and displayed; the fail-closed gates and
replay safety are proven offline; and the V1 default is unchanged. The remaining
gates (live provider, GUI launch, real documents) are the explicitly-authorized
operator steps above.
