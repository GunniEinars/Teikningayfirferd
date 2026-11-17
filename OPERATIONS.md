# OPERATIONS

Running and operating the application: workflows, status interpretation,
recovery, diagnostics, and protecting data.

## 1. Data location and layout

```
%LOCALAPPDATA%\Teikningayfirferd\
  projects.json                     project registry
  engine\<project-id>\bim_review.sqlite3   one SQLite DB per project
```

The Installed DEV app and any SOURCE DEV app keep **separate** data roots. Treat
`%LOCALAPPDATA%\Teikningayfirferd` as production state.

## 1a. Installing, upgrading and rolling back (0.10.1, 2026-11-17)

- **Upgrade = run the new installer over the old app** (per-user, no administrator rights; the app must be
  closed). It does not touch `%LOCALAPPDATA%\Teikningayfirferd` (proved on this computer: 2,856 files unchanged).
  The installer is unsigned, so Windows shows a warning ("Frekari upplýsingar" -> "Keyra samt"). Upgrading from
  versions older than 0.10.0 was not re-tested for 0.10.1.
- **A project is migrated on its first write** (saving a decision, a new analysis, resume, `upgrade-database`);
  merely viewing it changes nothing. After that 0.10.0 cannot open the project. Before the first real use on a
  computer that holds real projects, copy `%LOCALAPPDATA%\Teikningayfirferd` (backup), as done here into
  `C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.10.1\` with a SHA-256 manifest.
- **Rollback** = reinstall the older installer and restore the data root from the pre-install backup
  (work done in 0.10.1 is lost).
- **Test on a copy, never on the real root:** a data-root copy needs `BIM_APP_ROOT` = the copy, `BIM_ENGINE_DATA_ROOT`
  = its `engine` folder and a repointed `projects.json` (it stores absolute paths; an unrepointed copy opens the
  live databases). The release exe refuses fresh analyses outside the production root by design.
- **Footer and Settings** show whether OCR and the other local services are available ("OCR tiltækt"); a page that
  needed OCR but was not fully read is reported as partly read, not as a failure of OCR.
- **Known operational limits:** OCR takes about 38 s per scanned page; scanned sheets with a title block of fewer than
  three clear labels get no sheet number (silent by design); no fresh analysis has been run in the installed build yet.

## 2. Running an analysis

In the GUI: pick a project/source folder, **authorize** the analysis (content-
bound consent), and run. Under the hood the engine performs:

`discovery → extraction → indexing → reconcile → detection → visual planning →
authorized visual run → deterministic verification → findings → human review →
export`.

From the CLI (engine), typical read-only/status commands:

```
python -m bim_engine --data-dir <dir> status            # run coverage counters
python -m bim_engine --data-dir <dir> index-status      # Phase 2 indexing
python -m bim_engine --data-dir <dir> visual-status     # tasks/budget/usage
python -m bim_engine --data-dir <dir> visual-findings   # discovered candidates
python -m bim_engine --data-dir <dir> unresolved        # unresolved/ambiguous refs
```

Planning is safe to run without calling the provider:

```
python -m bim_engine --data-dir <dir> visual-plan
python -m bim_engine --data-dir <dir> visual-dry-run
```

## 3. Progress and status interpretation

- `status`/`visual-status` are derived from the database, not from memory, so
  they are authoritative after a restart.
- A run reports `completed` only when nothing is pending or running.
- Live progress never reports 100% while work remains; `completed`/`failed`/
  `outstanding` are reported separately.
- Provider success is measured on `parsed_ok` (HTTP OK **and** parsed), so a
  transport-success-but-unparseable response is not counted as success.

## 4. DeepSeek activity

- The engine transmits content to the provider only for an **authorized** run
  (see `SECURITY.md`).
- Raw provider responses are persisted (`visual_model_responses`,
  `raw_response_store.py`) for audit; usage/tokens/cost are in `visual_usage`.
- `visual-usage` reports token/cost totals for a run.

## 5. Pause / Stop / Resume

- The GUI writes a per-run control file
  `<run_id>.visual.control.json` in the engine data directory with
  `{"action": "pause"|"stop", ...}`. The running engine polls it and stops
  **cooperatively** at a safe point; it does not kill an in-flight request mid-write.
- `pause` leaves the run resumable (`VIS_STATUS_PAUSED`); `stop` ends it.
  In-progress tasks are returned to a claimable state safely.
- Resume with `visual-resume` (or the GUI). Resume continues the **durable**
  queue; completed tasks are not repeated.
- Control-file paths reject unsafe run ids and may not escape the data dir.
- **Index/OCR step.** The cooperative Pause is a V2 task-boundary control. An
  in-progress extraction/index/OCR step completes its current page/step; Stop is
  the hard interruption path. Completed pages and OCR cache observations are
  durable and are reused on resume. No hard cancellation of an executing ONNX
  inference is claimed.
- **V2 engineering runs (Stage 4C-1/4C-1R/4C-1R2).** The same per-run control file
  is honoured by the V2 pass. A live pass persists `pausing` immediately (request
  accepted; in-flight work still settling) and `paused` only after in-flight work
  reaches its safe checkpoint. No new deterministic task, render or provider
  request starts after the effective durable pause boundary. The final provider
  dispatch gate re-reads the durable pause inside the intent transaction and again
  immediately after it; a request that won the race but was never sent is released
  as `not_dispatched`, not counted and not marked uncertain. A request whose intent
  was already durably reserved is in flight and may finish at its safe checkpoint.
  A durably **stopped** (or terminally finished) run also refuses a new provider
  attempt at that gate (`not_running`); only an explicit Resume moves it back to
  `running`. The UI shows the persisted state (poll `visual-status`), never an
  optimistic button. Completed deterministic and provider results are preserved; a
  later Resume reuses them. A finished or cancelled V2 run refuses Pause/Stop. The
  installed V2 Pause control remains hidden pending independent acceptance; the
  development shell exercises the same engine and control file. See
  `PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md`,
  `PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md` and
  `PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md`.
- **Reading V2 accounting.** Treat the cumulative attempt categories and the
  current request status as two different views. A completed request may still have
  earlier `failed`/`uncertain` attempts in its history. `measured_cost_usd` is
  confirmed-response cost only; `uncertain_cost_usd`/`tentative_uncertain_cost_usd`
  is tentative and is **not** proof of billing. A local refusal (`not_dispatched`)
  is never an external request and consumes neither the request ceiling nor the
  per-content retry budget. `history_limited=true` means a legacy/incomplete
  history was reported with `unclassified_attempts` rather than a fabricated
  category. `history_legacy_rows` counts rows carrying a synthetic
  `reclassified_legacy_unknown` marker in their attempt history; their older
  attempts remain in `unclassified_attempts` and the durable counter is reconciled,
  so a no-dispatch reclassification cannot make the totals or the retry budget
  smaller. A complete history matching the counter is not counted twice; a bounded
  (100-entry) truncated history is reconciled conservatively from the same counter.
  The accounting-envelope contract version is 1.1.1 for this correction.

## 6. Crash recovery

- On startup/`recover_interrupted`, tasks that were claimed but not completed by a
  dead process are returned to pending, and the run status is reconciled.
- Recovery **never downgrades a paused run**.
- Rust-side Windows **job objects** (`job_object.rs`) kill orphaned engine child
  processes when the shell exits, so a crash cannot leave a worker stranded.
- **V2 runs.** The shell calls `visual-recover` with the analysis mode it started
  (`--analysis-mode v2_engineering`); the engine verifies the persisted mode and
  recovers only that ledger. Deterministic `running` rows become `pending`;
  provider `running` rows become `uncertain` because the request may already have
  been transmitted and billed. An uncertain request is **never replayed
  automatically** and never counted as completed; the run stays `insufficient`.
  A cooperative pause stays `paused` through recovery. The only retry path is the
  explicit request-scoped decision: `v2-dev-control --action release-uncertain
  --request-fingerprint <fp> --reason "<operator decision>"`. The state transition
  and its `v2_uncertain_released` audit event commit atomically; an unrelated
  uncertain request is never released, and the prior uncertainty remains in the
  attempt history. Release is an authorization to retry, not evidence that the
  original request was billed: its possible cost stays tentative and its historical
  `uncertain` category stays visible after any later success. Repeated
  pause/resume or pre-send abandonment never consumes the per-content retry budget
  without an external send.
- A V2 run left `running` by a crash is presented as resumable; the operator's
  Resume performs the validated recovery. There is no automatic startup sweep, and
  recovery assumes the shell's single-owner/job-object model (do not resume a run
  that is active in another application instance).

## 7. Common failure scenarios

| Symptom | Likely cause | Action |
|---|---|---|
| `database is locked` | another writer briefly holds the WAL lock | wait; the busy timeout handles transient contention |
| Provider HTTP 429 | rate limit | the shared brake backs off and retries within budget |
| Task failed after max attempts | repeated provider/parse failure | inspect `visual_task_errors`; re-run/limit |
| Run appears stuck | a long provider call | check `visual-status`; pause if needed |
| JSON parse rejected | malformed model output | expected; the response is recorded and not accepted |

## 8. Safe diagnostics

- Prefer `status`, `visual-status`, `visual-usage`, `runs`, `findings` — they are
  read-only.
- To inspect a database, **copy it first** and open the copy read-only. Do not
  run write commands against a live or historical database.
- Never point diagnostics at `DEMO21`'s database for writes.

## 9. Reading logs

- Engine errors are recorded in `processing_errors` / `visual_task_errors` and
  surfaced by the CLI; the shell also shows a diagnostics view.
- Audit events (for example `visual_skill_candidate_suppressed`,
  `visual_json_recovered`) are appended to the run event log.

## 10. Protecting active SQLite databases

- Never copy a database while a run is mid-write without SQLite's backup API; for
  a safe snapshot, pause/stop first, then copy.
- Do not delete `-wal`/`-shm` sidecar files of an active database.
- Do not run `reindex`, migrations or `--force` against installed data without an
  explicit instruction and a validated disposable copy.

## 11. Preventing accidental duplicate analysis

- Tasks carry a stable `dedupe_key` and a unique constraint
  (`UNIQUE(visual_run_id, dedupe_key)`), so re-planning does not duplicate work.
- Per-request-fingerprint reservation prevents a duplicate **billable** call
  within a run; the duplicate-call probe requires `parsed_ok=1`.
- A historical run with `skills_enabled = 0` is never retroactively reprocessed.
- Do not resume or re-run `DEMO21` without separate, explicit authorization.

## 12. Project removal, permanent deletion and orphan cleanup

Three distinct operations exist. They are deliberately different, and they are
not interchangeable.

| Operation | Icelandic label | Registration | Engine data directory | Original PDFs |
|---|---|---|---|---|
| Remove from application | **Fjarlægja úr forriti** | removed | **kept** | kept |
| Permanent delete | **Eyða verkefni og greiningargögnum** | removed | **removed** | kept |
| Orphan cleanup | **Hreinsa gömul verkefnagögn** | none exists | **removed** | kept |

- **Remove from application** does not free disk space. It is the safe choice when
  you may want the analysis back later; re-import the engine directory with
  **Flytja inn greiningu** (Import existing analysis).
- **Permanent delete** removes an application-owned engine data directory that is
  a **direct child of the engine data root** (typically `<engine-data-root>\<project-id>`)
  and is **exclusively registered** to that project: database, WAL/SHM sidecars,
  `visual/` evidence and caches, `reports/`. It requires typing the project name.
  An imported project is deletable even though its directory name differs from its
  id. A project whose engine directory lies **outside** the application data root
  can be removed from the application but must be deleted outside the app. It
  cannot reach a report you exported elsewhere, and it makes no claim of forensic
  erasure.
- **Orphan cleanup** (**Stillingar → Hreinsa gömul verkefnagögn**) finds engine
  data directories that no registration points at — the residue of the old
  unregister-only behaviour. Each entry shows the recovered name, the candidate
  project id, its disk usage and its classification:
  - *orphaned* — the engine confirms a readable project database; selectable for
    deletion;
  - *ambiguous* — no or unreadable database, or an unexpected directory name; not
    deletable from the UI (inspect manually);
  - *unsafe* — a link/junction or an unreadable tree; not deletable.
  Registered projects are never listed, and nothing is deleted during a scan or at
  startup.

Both destructive operations are refused while an analysis for the project is
active or durably paused. To proceed, Stop the analysis first (a Stop clears the
pause).

Both destructive operations are crash-tolerant: the filesystem is removed before
the registration, with a `pending-deletions.json` journal under the application
data root. An interruption is reconciled on the next launch: if the directory is
already gone, the interrupted unregistration is completed; if it remains, the
registration is kept for a deliberate retry. Startup never removes a directory.

## 13. Clean re-import and a fresh analysis

To build a genuinely new project from the same source PDFs (for example after
permanently deleting an old analysis):

1. Permanently delete the old project (or remove it, then clean the orphan).
2. **Nýtt verkefni** → select the original drawing folder. This registers a new
   `prj-*` id and a **fresh** engine database and run; no historical tasks,
   findings, observations or skill-run records are carried over.
3. The new project starts with **no cloud consent**. Consent is content-bound and
   is re-derived from the current registrations, so the deleted project's
   authorization is not inherited. Re-authorize for the exact current drawings
   before any full (visual) analysis.
4. Run **Heildargreining**. A new analysis defaults to a new visual run (it never
   silently resumes a historical one) and enables the current Phase 9 Engineering
   Skills and cross-drawing routing.

Importing an existing saved analysis (**Flytja inn greiningu**) is a *different*
operation: it attaches to an already-existing engine run and does not create new
analysis data.

## 14. Adaptive follow-up workload control and reconciliation

Bounded higher-resolution follow-up rounds (`region_discovery` crops) are planned
only for *concretely unresolved* areas and are bounded by the eligibility policy
and a per-drawing cap (see `ARCHITECTURE.md` §14). Relevant operator controls and
events:

- **Disclosure.** Before a follow-up round is enqueued the bridge records a
  `visual_followup_estimate` event (proposed tasks by kind, estimated incremental
  cost from the run's measured per-crop cost, already-incurred cost, rounds
  remaining).
- **Approval gate.** Pass `--max-followup-tasks N` to set an approved ceiling on
  the total follow-up tasks a run may enqueue. A round that would exceed it is
  **not** enqueued; a `visual_followup_approval_required` event is recorded and
  the proposed workload/cost is returned so the operator can approve, defer or
  end the optional phase. Unset means no additional follow-up ceiling.
- **Reconciling an existing paused run** (no model call):

  ```powershell
  # Dry run — prints the keep/cancel plan, changes nothing:
  python -m bim_engine.cli --data-dir "<engine data dir>" visual-reconcile-followups `
      --run-id <run-id> [--visual-run-id <vis-id>]

  # Apply — cancels only the *pending* tasks the current policy no longer selects:
  python -m bim_engine.cli --data-dir "<engine data dir>" visual-reconcile-followups `
      --run-id <run-id> --apply
  ```

  Applying writes one `visual_followup_reconciled` audit event (policy version,
  counts, per-reason breakdown, cap). Completed/failed tasks, model responses,
  observations, comparisons and findings are **never** touched, and a task that
  has already started is never rewritten. The operation is idempotent.

- **Interpreting the events.** `visual_followup_estimate` is disclosure, not
  approval. `visual_followup_approval_required` means work stopped *before*
  expansion and an operator decision is needed. `visual_followup_reconciled`
  records a deliberate reduction of already-queued pending work.

Pause/Stop/Resume semantics are unchanged (§5): a paused run keeps its pending
tasks and is resumable. Do not resume a run that was planned under an older
follow-up policy without reconciling it first.

## 15. Full engineering review in the installed release (0.6.13+)

The installed release runs the integrated V2 engineering review automatically for
a full review. The ordinary user does not select a native/AI mode, individual
skills, drawings, worker count or analysis checks.

Preconditions:

- the project and its source PDFs are registered in the **installed release**
  (engine data under `%LOCALAPPDATA%\Teikningayfirferd`);
- the offline full review requires **no provider and no API key**; local pinned
  OCR is used only when the engine's build gate admits it. The `ocr-status`
  command reports available/disabled/unavailable and the exact local reason;
- for the separate optional DeepSeek-assisted V2 path, a **fresh, content-bound
  live-V2 consent** is recorded for that project (the start card's "Veita heimild
  fyrir lifandi V2-greiningu"), binding the project's current content identity,
  the exact source-file SHA-256 set and its engine data directory; a saved API key
  alone is never authorization;
- a DeepSeek credential is available to the application only if that optional
  cloud path is intended.

Procedure:

1. Create a **new** project and register the intended drawing collection. Confirm
   the reconciliation shows exactly those selected occurrences, including any
   unsupported, corrupt, encrypted, zero-page or duplicate-content inputs.
2. For the source full-review profile, the desktop sends the explicit
   `offline_full_review` + `ocr` profile. No developer command-line flag is
   required. A source build outside production must satisfy the existing
   `BIM_V2_DEV=1` + authorized synthetic-root gate; an installed release uses its
   own production gate.
3. Start **Hefja heildaryfirferð**. The job runs `extract → index → detect` then
   the V2 visual step. Indexing runs local OCR only where the native-first policy
   says it is needed; detection runs the accepted V1 native/OCR comparison; V2
   stays native-equivalent.
4. Monitor progress. The run may honestly finish **partial** with open mandatory
   questions, failed/limited inputs, or OCR-required pages that were not read.
   A partial result is not a completed review. A failed/corrupt/unsupported input
   never counts as a successfully analyzed drawing.
5. Inspect the findings, source/evidence, input/page reconciliation and open
   questions, then export the PDF report. The report is built from the same
   contract as the Results view. If a finding is still unreviewed, choose a
   report scope that includes unreviewed candidates — the results view states how
   many the current scope omits.

**Stage 4C-1/4C-1R activation note.** The V2 engine honours a cooperative pause at
safe checkpoints (including the final dispatch gate) and exposes truthful durable
progress through `visual-status`. The installed release deliberately keeps the V2
Pause button hidden until an independent acceptance/release decision; Stop remains
available and leads to the V2-aware recovery described in §6. A development shell
with `BIM_V2_DEV=1` shows the same Pause control and exercises the identical
engine/control path. An `uncertain` provider request (possible
transmitted-but-unpersisted call) is visible in progress but is not retryable from
the UI; it requires the explicit request-scoped `release-uncertain` decision. A
timeout or ambiguous connection failure is `uncertain`, never a silently retryable
failure. Do not edit or delete the durable ledger to force a retry.

Boundaries: changing a registered drawing (or the project scope) makes the consent
stale and requires a fresh grant; production never touches the DEV/portable roots;
the DEV offline-fixture and test-provider seams remain synthetic-only and are
refused by the installed release. A development real-project trial is still
available under the separate `BIM_V2_DEV=1` gate and DEV data root.

## 16. DEV dimension-annotation evidence inspector (Phase 18)

The general printed-dimension evidence is inspectable only in a DEV/portable
build. The production installed shell refuses the Tauri command before the
bridge starts, and the bridge also requires the explicit flag:

```powershell
python desktop\bridge\bim_bridge.py dimension-annotations `
  --data-dir <engine-data-dir> --run-id <run-id> --dev-inspection [--limit 20]
```

The command is read-only: it does not migrate the database, write a comparison or
call a provider. A pre-v12 database reports `available: false`. The Results view
shows the evidence list only when diagnostics identify a DEV/portable
distribution; the inspector groups rows by printed-note binding or
stage/status and displays the printed value, line/boundaries, declared scale,
terminations, association, alternatives, reason and a focused PDF region.

`bim_review_engine/tools/evaluate_dimension_annotations.py` is the read-only
real-run evaluator. `--overlay-dir` renders source-coordinate overlays; those
PNGs contain drawing content and must remain outside Git. See
`PHASE18_DIMENSION_ANNOTATION_REPORT_2026-10-18.md`.

## V2 canonical evidence foundation (Phases 1–2) — operational note

The V2 foundation (`evidence_envelope.py`, `drawing_model.py`,
`orchestration.py`, plus the Phase 2 `native_evidence.py` and
`semantic_corroboration.py`) is **inert in normal operation**: it is off by default
(`V2_EVIDENCE_FOUNDATION_ENABLED = False`), is not invoked by the CLI, bridge,
scheduler or any run, performs no writes, and requires **no migration**
(`SCHEMA_VERSION` stays 9). It exists only as a pure projection/verification layer
exercised by the offline test suite.

Operationally this means: running, pausing, resuming or inspecting any project —
including the paused `DEMO21` run — behaves exactly as documented elsewhere in this
file. There is no new command, flag, status field or data file to manage, and no
change to coverage/status semantics. Do not enable it by default; it must remain
inactive until the documented V2 integration/quality benchmarks pass and a
separate authorization is given.

## 21. Experimental OCR fusion diagnostics (Stage 3; source full review only)

Stage 3 native/OCR fusion remains **not active in the installed 0.7.9 shell**.
The source desktop full-review profile enables it through typed `Config` flags
(`ocr_experimental_enabled`, `ocr_fusion_enabled`,
`ocr_engineering_comparison_enabled`). A frozen build still requires the
explicit `ocr_models/QUALIFICATION_AUTHORIZED` marker. Do not enable it on
installed production projects or any project under
`%LOCALAPPDATA%\Teikningayfirferd`; use an isolated synthetic development
database.

### 21.1 Offline Core 1 source qualification mode

The normal source CLI now has one explicit qualification switch:

```powershell
python -m bim_engine --data-dir <isolated-dir> --offline-ocr index --run-id <id>
python -m bim_engine --data-dir <isolated-dir> --offline-ocr detect --run-id <id>
```

`--offline-ocr` sets the existing OCR flags and the Offline Core 1R comparison
flag. Since Offline Core 2 the source desktop full review forwards
`--offline-full-review` + `--offline-ocr` through Rust to the bridge; the
installed/frozen shell is still not wired and
`ocr_feature.ocr_feature_enabled` still requires the explicit
`ocr_models/QUALIFICATION_AUTHORIZED` marker there. Native
extraction/title-block/reference evidence is always produced first; the existing
planner decides whether OCR is required. OCR-only or explicitly conflicting
numeric observations are admitted into the existing `dimension_annotations`
table with provenance.

Use `ocr-status` for a non-inference readiness check:

```powershell
python desktop\bridge\bim_bridge.py ocr-status --data-dir <isolated-dir> --offline-full-review
```

It reports the local pinned model/backend state and `provider_required: false`.

Offline Core 1R admission:

- **Level A** (OCR text only) and **Level B** (OCR text with grounded context, or
  with corroborating geometry but no admitted element-bound chain) remain
  advisory and are never compared. A corroborated annotation without an admitted
  chain is Level B, not Level C.
- An **OCR-only supported dimension number** is also tested by the existing
  tagged-dimension detector. It becomes **Level C** only if the native explicit
  element mark, closed footprint, separate leader, dual-axis extension ticks,
  native declared scale, native printed-mm declaration and native element-class
  note all corroborate it. Only that chain is admitted to the existing
  deterministic V1 type-level comparison, as an advisory
  `ocr_corroborated_candidate`; a matching pair produces no finding and a
  contradictory pair produces one traceable advisory finding.
- OCR text containing `S2`, `5000 mm`, a class note, an identifier or a scale is
  preserved as OCR evidence but is not a dimension-number candidate. The chain
  detector does not accept OCR-derived marks, units, class notes or scale as
  native context; each chain records per-component provenance.
- A native/OCR conflict alternative is never promoted; native text remains
  authoritative. OCR confidence is never an admission signal.
- The OCR-assisted finding is reported as producer `v1_ocr_assisted`, origin
  `v1_ocr_assisted_comparison`, provenance class
  `deterministic_ocr_corroborated`; never as V2 or purely native evidence.

Coverage reports `engineering_evidence` and `ocr_engineering_evidence` (including
`comparison_admitted`); the Results UI and PDF report show OCR pages, OCR evidence,
the comparison authority and the remaining limitations. Native-only index output,
V2 native findings and `INDEX_RULE_VERSION` are unchanged. No schema or migration
was added.

Offline Core 1R-E adds current/stale OCR populations
(`annotations_current`, `annotations_stale`,
`geometry_corroborated_stale`, `comparison_admitted_stale`,
`deferred_comparison_candidates`) and a page-scoped V2 dependency projection. If a
page's derived engineering evidence is incompatible, only V2 findings/comparisons
whose source/target anchors include that page are non-current; an independent
pair stays current. Do not describe a stale OCR value as comparison-admitted and
do not expect an old V2 result to become current merely because `index` has
re-run. After revalidation, `detect` must produce a fresh V2 comparison; until
then the historical result stays in the stale bucket with its accepted review
preserved. A warm revalidation reuses the existing raw OCR cache and performs no
new inference unless the engine identity/model/source content changed.

Offline Core 1R-F adds two operator-visible failure reasons:

- `comparison_claim_not_current` — a historical V2 finding is not represented by
  any current comparison with the same actual engineering claim (pages, element,
  property, direction, normalised values, per-side unit/datum and outcome). A
  fresh comparison of the same element with different values does not reactivate
  the old finding, and a changed claim appears as a new unreviewed finding. The
  old row and its accepted review are retained in the stale bucket.
- `source_evidence_unproven:<page>` — a chain-dependent comparison (including a
  legacy row without an `evidence_dependencies` snapshot) cannot demonstrate the
  **exact** dimension chain it consumed, with its own evidence generation, on
  that page. A page-level "some chain exists" flag is not proof: deleting only the
  consumed width chain while the page's depth chain survives produces this
  reason. A coverage-pass timestamp is not chain proof and cannot substitute for
  a missing chain generation. Re-index the page, then run `detect` to produce a
  fresh comparison; the historical row remains stale until then. Analysis
  coverage reports `v2_results_stale=true` and does not claim a completed
  engineering result in this state.
- `source_evidence_incompatible:<page>` / `source_evidence_not_comparable:<page>`
  — the exact consumed chain exists but its admission/provenance is outdated, its
  comparison context is not native, it is quarantined, or its element/property/
  direction/value/unit/scale does not match the comparison's recorded evidence.
- `source_evidence_revalidated_since_result:<page>` — a legacy (snapshot-less)
  comparison's exact consumed chain was re-extracted with a later durable
  generation. A fresh comparison against the current chain is required.

Non-chain V2 results are not made stale merely because a page has no chain rows.
`CONTRACT_VERSION` is 1.14.0; no schema, provider, OCR, bridge or installer change
is involved.

For an isolated run, the deterministic comparison runs as part of `detect` when
`--offline-ocr` is set. `native_dimension_comparison` reports
`ocr_observations`, `ocr_assisted_comparisons` and `ocr_assisted_findings`.
A warm OCR run must use the exact same engine identity/version, manifest, model
hashes, render/preprocessing configuration and source content; otherwise it is a
cache miss. An engine/region failure is recorded as `ocr_failed` in
`ocr_regions`, the page remains partial/limited, and the identity evidence records
`ocr_execution_status=failed` or `limited`. A stale finding from an earlier
successful run is not evidence that the failed pass processed OCR. Do not treat
a swallowed failure or a cache miss as a successful OCR-assisted analysis.

Cancellation is honoured at safe page/region boundaries; an in-flight ONNX
inference call cannot be interrupted and there is no hard per-call timeout. A
cancelled run leaves unprocessed regions pending and is reported interrupted,
never completed. Do not run this against `%LOCALAPPDATA%\Teikningayfirferd`.

When enabled for an isolated run:

- `index status` / the index outcome expose `analysis_coverage` and
  `coverage_status`. These are separate from the legacy task `complete` field.
  `coverage_status` covers read + identity; `overall_status` additionally
  requires the applicable engineering rule set to complete. A raster page with
  no recognized text is `unread`; a mixed page with native evidence and failed
  required OCR is `partially_analyzed`; a read page with no resolved (or
  explicitly ambiguous) identity is `partially_analyzed`. An admitted competing
  title-block observation persists `identity_status=ambiguous` and
  `page_status=partially_analyzed` even though the native selection remains in
  `drawing_identities`.
- Coverage is **pass-scoped** (schema v17). `analysis_run_passes` names each
  processing pass, `analysis_run_pass_completeness` is immutable history and
  `analysis_run_completeness` is the latest-row pointer. Each pass row carries a
  compact identity/provenance snapshot of what that pass interpreted. Use the
  requested `analysis_run_id` and `pass_id` when diagnosing. An OCR-disabled or
  failed re-index of the same run writes an explicit current-pass row; it never
  reuses an earlier pass's `fully_analyzed` or identity. The legacy page-scoped
  `analysis_completeness` table is historical Stage 1 data and is not used for a
  current run.
- `ocr_runs`, `ocr_regions`, `ocr_lines`, `ocr_hypotheses` and `ocr_cache` retain
  raw OCR provenance and cache evidence. Each region has a plan/model/render
  `generation_id`; current coverage counts only the active generation. Blank OCR
  results are unread, not successful reads.
- OCR region state must be read on two axes: `status` (execution) and
  `inspection_status` (what the inspection established). A confidently blank
  region is `status=inspected_no_text` / `inspection_status=inspected_no_text`
  with its bounded pre-check metrics in `ocr_regions.inspection_json`; it skips
  all rotations and deskew. A region with visible content where OCR recognized no
  text is `status=no_text` / `inspection_status=content_no_text` and still counts
  as unread; it is **not** `inspected_no_text` and not a successful text read. A
  region never inspected is `inspection_status=not_inspected`; a failed
  inspection/inference is `status=failed` / `inspection_status=ocr_failed`.
  Faint/line-work regions are not discarded on a whitespace heuristic.
- Observation queries require an explicit `region_id`, `generation_id` or
  `analysis_run_id` scope. Normal queries exclude failed/superseded regions;
  use `include_invalidated=True` only for a deliberate audit. A page-only query
  is refused.
- `identity_applicability` and the `identity_coverage` counts distinguish
  `selected_pages` (an identifier was selected, with native authority retained)
  from `resolved_pages` (clean confirmed resolution), plus
  title-block-confirmed, native-supported, OCR-supported, filename-only,
  conflicting, competing title-block, ambiguous, unresolved, stale historical,
  not applicable and insufficient. Admitted competing title-block identifiers
  are counted in `conflicting_pages`/`competing_titleblock_pages`; the page is
  ambiguous and is not `fully_analyzed`. A failed current pass reports zero
  resolved/OCR-supported identity counts; a historical pass keeps its own
  snapshot. A cover/notes/index page is `not_applicable` and does not downgrade
  the collection just because it has no drawing number. A legacy v16 pass with
  no snapshot is credited only if its completed window contains the live
  identity's creation time, no other pass window overlaps, and the source hash
  agrees; otherwise it reports `stale_identity_pages`/`unresolved_pages` instead
  of borrowing a later identity.
- An `ocr_recovery` event means interrupted OCR work for **this analysis run** was
  reverted; no work was marked complete. Work in another run is untouched.
  Unprocessed current-generation regions stay pending and the OCR run is
  interrupted. An in-page cancel leaves the page pending, not indexed. A page is
  not marked indexed while a current-generation required region is pending.
- An `evidence_revalidation` event means pages carrying chain/OCR-annotation
  evidence from an older evidence-admission interpretation were returned to the
  pending queue. Only those pages are re-indexed; unrelated native-only pages are
  not. Raw OCR/cache observations are reused (no new inference). While any such
  evidence remains, the native comparison reports
  `deferred_evidence_incompatible`, old comparisons/findings are shown stale and
  are excluded from current counts/PDF confirmed results, and accepted reviews
  remain preserved. Resume after interruption is idempotent. See
  `PHASE52_OFFLINE_CORE1RD_2026-10-25.md`.
- A frozen production build has no OCR unless it carries the explicit
  `ocr_models/QUALIFICATION_AUTHORIZED` marker; ambient `BIM_OCR_*` variables are
  stripped by the bridge/Rust launcher.
- OCR verifies the registered source through the project-file resolver and
  re-hashes it before creating any OCR run/region, then copies the verified bytes
  into a per-runtime immutable snapshot for rendering. The original file stat is
  rechecked at the page boundary; an in-place change invalidates the current
  generation's observations (raw rows remain for audit, scoped queries exclude
  them). Warm cache hits are reused before re-rendering; the cache key includes
  the renderer version and model/runtime generation.
- Verified snapshots live under `<data_dir>\ocr_source_snapshots\run-<random>\`
  with an ownership marker (pid/host/run id). The root is removed when the
  runtime closes, including on an exception/cancel path. A process crash cannot
  run that cleanup, so the next OCR runtime start performs a bounded,
  marker-guarded sweep: same-host dead-owner roots are reclaimed; active PIDs,
  unowned paths, links/junctions, unexpected names and unrelated files are
  preserved. Cleanup never follows a link and never deletes user drawings.
  Snapshot bytes (2 GiB per runtime default) and minimum free space (256 MiB
  default) are bounded; exhaustion fails closed before an unverified read.
  Retention is therefore "for the life of the runtime, plus safe reclamation of
  crash leftovers"; immediate cleanup after an abnormal exit is not guaranteed.
- Real local OCR acceptance covers 90/180/270 rotation, 5° skew, a degraded
  fixture that validates deskew provenance when the engine selects it, a mixed
  native/rotated title block and a rotated reference on synthetic fixtures. No
  fixture was found where identity resolution *requires* deskew (a measured
  limitation); the fake-engine regression proves the weak-read fallback branch.
  The real 44-drawing collection and packaged clean-machine OCR remain
  unqualified. Stage 6 owns packaging; Stage 7 owns real-corpus acceptance.
- OCR activation never triggers a provider request. A live DeepSeek call still
  requires the existing explicit, content-bound consent path.

## 16. Stage 4C-2 bounded concurrent V2 dispatch (development-only, default OFF)

The V2 pass now supports an explicit, development-only provider-dispatch worker
count. It is **not** enabled in installed normal analysis and is **not** a user
setting.

- Default and installed behavior: `worker_pilot = 1` (sequential). The desktop
  shell never forwards the new argument.
- Authorized pilot counts: **2** and **4** via
  `pipeline --v2-worker-pilot N` or `v2-dev-run --worker-pilot N`.
- A higher count requires the explicit synthetic-only `--v2-worker-stress` (hard
  cap 8). Counts above 1 also require `BIM_V2_DEV=1` and an authorized synthetic
  data root; the production runtime refuses them.
- Each worker claims one already-planned intent through the same durable
  reservation transaction. Same-content followers reuse one leader's result.
  The live request ceiling and the per-content attempt ceiling are enforced
  atomically inside that transaction, so two workers cannot both spend the last
  unit of budget.
- Pause/Stop/Resume/crash semantics are unchanged: a reservation committed before
  Pause may finish; no new reservation starts after the durable boundary; a crash
  marks possibly-transmitted calls `uncertain` and never replays them
  automatically. Per-worker gates use the worker's own SQLite connection.
- Measured synthetic result (artificial 120 ms provider latency, median of 5):
  V2 pass 1.40×/1.36×/1.36× faster at 4 workers for 8/24/48 files, identical
  engineering content. Rendering is now the largest stage and remains sequential.
  These are not real DeepSeek throughput claims.
- **Live request-ceiling admission scan (documented limitation, not optimized).**
  When a live request ceiling is supplied, each admission scans
  `v2_requirement_results` for `provider_visual_read` rows **inside the same
  `BEGIN IMMEDIATE` admission transaction**. The synthetic worker benchmark uses
  a scripted non-live provider and does not exercise this live-only scan. The
  independent Stage 4C-2 review measured ≈0.4 ms per admission on a clean
  disposable database and ≈93.9 ms per admission on one with ≈20,003 historical
  provider rows (≈2.25 s extra for 24 requests at that rate). On a long-lived
  database this can affect throughput and SQLite contention. It is not a
  correctness blocker for the synthetic pilot, and no live-scale throughput or
  billing claim is justified by synthetic benchmarks. The global request and
  content ceilings remain authoritative; do not replace the scan with an unsafe
  cached count or weaken atomic budget enforcement. A future authorized
  performance slice may add a correctly reconciled durable summary or indexed
  identity after correctness verification; no schema or accounting change is
  made by Stage 4C-2A.

See `PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md` and
`PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`. Do not activate the pilot for a
historical/customer run, and do not start a later optimization without owner
authorization.
