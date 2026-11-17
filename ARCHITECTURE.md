# ARCHITECTURE

This document describes the actual architecture of Teikningayfirferð as
implemented. Names and paths refer to real modules; if they diverge, fix the
document.

## 1. Top-level shape

```
┌───────────────────────────────────────────────────────────────┐
│ Tauri 2 desktop shell (Rust, x86_64-pc-windows-gnu)            │
│  src-tauri/src/{lib,commands,bridge,jobs,registry,paths,...}.rs│
│  TypeScript UI (desktop/src)  ──  IPC commands                 │
└───────────────▲───────────────────────────────────────────────┘
                │ stdio JSON protocol (bim_bridge)
┌───────────────┴───────────────────────────────────────────────┐
│ Frozen Python engine  (bim_bridge.exe, PyInstaller)            │
│  bim_engine: discovery → extraction → indexing → reconcile →   │
│  rules/detection → visual planning → visual execution →        │
│  verification → findings → reporting                           │
└───────────────▲───────────────────────────────────────────────┘
                │ SQLite (WAL), one file per project data root
        %LOCALAPPDATA%\Teikningayfirferd\engine\<project>\bim_review.sqlite3
```

The Rust shell never does engineering analysis. It launches the frozen engine,
streams progress, stores credentials in the Windows credential store, and
renders the UI. All analysis logic lives in Python.

### Runtime distributions and data roots

One binary is built as exactly one *distribution*, embedded at compile time by
`build.rs` from the Cargo feature the packaging configuration enables (it cannot
be changed by a runtime environment variable):

- `portable` - the development checkout / portable ZIP, data root
  `%USERPROFILE%\.teikningayfirferd`;
- `installed` - the release NSIS application, data root
  `%LOCALAPPDATA%\Teikningayfirferd`;
- `installed-dev` - the isolated DEV qualification application, data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV` and its own executable/process identity
  (`TeikningayfirferdDEV.exe`), so the DEV installer/uninstaller never matches
  the release process by name.

Each distribution owns a distinct root; none reads, registers, imports or
mutates another's root in place, and an explicit `BIM_APP_ROOT` /
`BIM_ENGINE_DATA_ROOT` override that resolves into another distribution's root is
refused. The DEV build additionally refuses to start unless its compiled-in
distribution matches the application identifier it was packaged with
(`desktop/src-tauri/src/paths.rs`); that guard runs at the very start of the
application's `run()`, before any WebView2/WebView or filesystem initialization.
Registry, settings, credential, authorization
and pending-deletion stores live under the same per-distribution app root, so the
runtime data namespace is isolated as a whole. See `BUILD.md` - "Side-by-side DEV
qualification installation".

### Desktop view navigation and viewport restoration

The shell has no router. Each view root (`verkefni`, `nidurstodur`,
`teikningayfirferd`, optional `v2dev`) is mounted once by
`desktop/src/main.ts`; `applyRoute` only toggles `display` and the sidebar
state. The actual scroll container is the active view's `.content` element (the
window itself never scrolls), so restoring `window.scrollY` would be wrong.

`desktop/src/navigation.ts` owns route-scoped viewport memory. A snapshot stores
the view, the selected project id, the `.content.scrollTop` and (for Results) the
stable finding key. `applyRoute` captures the outgoing view *before* hiding it.
Entering Results from a Drawing Review that was itself opened from Results
restores the snapshot after layout (two animation frames, then a
`ResizeObserver` only while delayed data is still changing the page height).
The saved offset is authoritative; the finding anchor is used only when that row
was visible when the operator left and a clamped/reflowed layout would hide it.
A row the operator had already scrolled past is never pulled back into view. A different project, a
direct entry into Drawing Review, or an ordinary sidebar visit starts at the top.
There are no sleeps or polling timers in this path.

The Results findings table carries `data-finding-key` on each row and a
`selected` class. Selection changes update those classes in place; the page is
not rebuilt, so filters, search text, comparison paging, expanded `<details>` and
the scroll position survive the round trip. See
`PHASE24_RELEASE_AUDIT_AND_NAVIGATION_FIX_2026-10-19.md`.

### 1a. State of the architecture in the installed 0.10.1 (2026-11-17)

Installed production is **0.10.1** (commit `cf350ae`). Facts that apply to every section below:

- **Schema v19** (additive `message_index`). The read paths (`bim_bridge._open_readonly`, `mode=ro`, `query_only`)
  never migrate a project; migration happens only on a write-capable open (review decision, new analysis,
  resume) or the explicit `upgrade-database` command, proved on all 18 databases of a data copy with the
  installed engine (2026-11-17). A migrated project cannot be opened by 0.10.0.
- **Bilingual engine text:** `bim_engine/messages/` catalogues (`define(key, is_=, en=)`, `.render(locale)`,
  frozen catalogue snapshot `tests/golden/ev15b_catalogue_snapshot.json`, 1,889 keys) feed findings, coverage,
  contract `*_en` fields, assistant answers and both PDFs; stored text is never rewritten, and an analysis made
  before 0.10.1 has no stored English and honestly stays Icelandic. The desktop only selects (`engine_text.ts`).
- **Identity:** OCR sheet numbers pass one gate (at least three distinct non-revision title-block labels near the
  drawing-number label, `identity_guard` 1.2.0); every reader of a sheet number uses the guard's **effective view**
  (`effective_identity`, `effective_identity_rows`, `effective_identifier_by_page`), enforced by the tripwire
  `tests/test_ev15b8j_identity_readers.py`; stored identifier columns are never rewritten
  (`INDEX_RULE_VERSION` 2.9.23). Declared gaps: `docs/RELEASE_0.10.1_READINESS.md`.
- **Local-first:** the review needs no AI key; `services_status` (probed with `--offline-full-review`) is shown in
  Settings and the sidebar footer; the key reaches the bridge child only for a cloud request (Rust-pinned). The
  local vision model is not packaged.
- **Release-root guard:** the release exe confines V2/full reviews to the canonical production data root
  (`paths::v2_allowed_root`); isolated end-to-end tests use the source app or a qualification build.
- Versions: `COVERAGE_VERSION` 1.32.0, `CONTRACT_VERSION` 1.69.2, `REPORT_VERSION` 1.5.44, `RULE_SET_VERSION` 3.19.3,
  `ASSISTANT_VERSION` 1.4.0.

## 2. Frozen engine integration

- At release the Python engine is frozen with PyInstaller (onedir) into
  `desktop/src-tauri/engine/` (see `desktop/packaging/bim_bridge.spec` and
  `build_release.ps1`).
- The Rust side talks to `bim_bridge.exe` over a line-delimited JSON protocol
  (`desktop/src-tauri/src/bridge.rs`, `desktop/bridge/bim_bridge.py`).
- The staged engine tree is verified byte-identical to the fresh freeze before
  packaging; the `bim_bridge.exe` SHA-256 is recorded in the build manifest.

### 2a. Offline Core 2 full-review orchestration (source-qualified)

The normal desktop `heild` action is the single full-review path:

1. `commands::start_analysis` validates the explicit typed request
   (`offline_full_review`, `ocr`, `analysis_mode = v2_engineering`) and refuses
   OCR outside the full-review profile.
2. `jobs.rs` plans `extract → index → detect → visual` and forwards
   `--offline-full-review`, `--offline-ocr` and
   `--native-dimension-comparison` to every step.
3. `bim_bridge.py` builds the engine configuration from those flags through
   `bim_engine.offline_review.build_full_review_config` — not from an inherited
   environment variable.
4. `index` runs the existing native-first extraction/OCR policy; `detect` runs
   the accepted deterministic V1 rules and V1 native/OCR-assisted type-level
   comparison; `visual` runs the existing V2 engineering orchestration.

Title-block identity is documentary evidence, not engineering geometry
authority. `textgroups.text_reliability` marks a decoded native identifier region
unreliable when it contains replacement/control characters, an unexpected script
or a low lexical ratio; such a region requires local OCR. A title-block region is
read at four quarter turns and its identity value is selected by cross-rotation
consensus (support, prefix completeness, rotation 0, explicit separator,
confidence), not by a single confident but wrong turn. Field/value association
has `below`, `below_overlap`, `above`, `inline_right`, `inline_left` and an
upside-down page-frame row fallback for the drawing-number field. Persisted
`identifier_authority` distinguishes `native_printed`, `ocr_supported`,
`filename_suggestion`, `ambiguous` and `unresolved`: OCR-only identity is
`ocr_supported` only after the labelled-slot, uniqueness, ambiguity, confidence,
field-context and label-reliability checks; otherwise `full_identifier` is
withheld. Unqualified OCR is never exposed to reference matching, R-A1 or
CORE 3B revision admission. `set_identity_reconciliation` records series/repeat
context read-only and never overrides printed evidence.

The raster OCR plan is cost-aware (GENERALIZATION-3F). A tiled raster page is
planned with two bounded right-edge title-block priors (right/top and
right/bottom at 65 % width); both are `TITLE_BLOCK` authority and are read at
four quarter turns. Body tiles are read with a two-stage quarter-turn plan
ordered by the page's recorded `/Rotate`; the page rotation and its opposite are
evaluated first, and the two fallback turns are paid for only when that stage is
weak. Native region plans keep their existing bounded candidate contract.
Identity construction consumes native text plus title-block-role OCR only
(`PageOcrOutcome.identity_runs`); body-tile OCR remains engineering evidence and
cannot establish or compete for the printed drawing identity.

GENERALIZATION-3R adds two invariants to that path. First,
`visual_rendering.open_page_frame` reads the unrotated frame through a temporary
rotation-neutralised page and restores the source `/Rotate` before returning;
`render_clip` suspends rotation only for the single `get_pixmap` call. The shared
in-memory page is therefore never left mutated, every render reports the true
source rotation, and stored PDF, page-space, rendered-pixel and evidence-marker
coordinates remain consistent for 0/90/180/270. Second, engineering OCR span
direction is derived from the stored polygon
(`ocr_fusion.stored_text_direction`), not from the quarter-turn applied before
inference; identity/title-block fusion deliberately keeps the established
applied-rotation projection. Title-block/reference OCR roles are refused for
engineering admission, a suppressed body duplicate inherits the overlapping
OCR-only status, and the bounded engineering span budget is 80.
`INDEX_RULE_VERSION` 2.9.7 re-queues existing indexes for the corrected
projection.
5. The job reports a clean completion only when the persisted occurrence/page
   reconciliation says `processing_complete` and the V2 projection says
   engineering work is complete. A completed task ledger with unresolved
   mandatory questions is partial.

OCR remains build-gated: the frozen installed shell refuses it without the
explicit qualification marker. The source `--offline-full-review` path is a
development/qualification profile, not an installed-release activation.

### 2a-4b. Hard-bounded OCR inference worker (CONSTRUCTION REVIEW-29, 2026-11-10; containment corrected by CR29-R3, 2026-11-11)

The page/region budgets in `ocr_integration` are checked between inference calls.
A single native ONNX inference cannot be interrupted from Python, so CR29 moves
the production OCR engine (`OcrEngine`, RapidOCR/ONNX Runtime) into one
persistent child process owned by `bim_engine/ocr_worker.py`
(`OCR_INFERENCE_WORKER_VERSION` 1.1.0, `OCR_INTEGRATION_VERSION` 1.5.0).

CR29-R3 corrects the original containment claim. The venv/Store `python.exe` is
a redirector: assigning only the launcher left the real interpreter outside the
Windows Job. The worker now launches `sys.base_prefix\python.exe` directly (with
CPython's `__PYVENV_LAUNCHER__` venv contract in a venv), so the Popen process is
the actual interpreter. The child is created with `CREATE_SUSPENDED`, assigned to
the owned Job **before it can run or spawn**, and only then resumed. Job
creation, assignment, membership or resume failure is fail-closed: inference is
not started and the public `backend_unavailable` contract is returned.

- The parent sends a small request line and a staged rendered image; the child
  returns one validated `OcrResult`. The parent checks the interpreter's PID,
  Windows creation FILETIME, actual image path, protocol version, manifest/model
  identity and the result's region/page/source/render identity before accepting
  anything. A PID alone is never terminate authority.
- `Config.ocr_inference_timeout_s` (default 90 s) is a hard per-inference wall
  clock. On expiry the parent terminates the owned Windows Job object containing
  the actual interpreter (`TerminateJobObject`, plus `KILL_ON_JOB_CLOSE`), reaps
  the tree, and raises `OcrErrorCode.INFERENCE_TIMEOUT`. A verified
  creation-time process handle is only a final fallback. A terminated inference
  is **never** accepted as completed or empty; the region is `failed` and the
  page is forced `partially_analyzed`.
- Runtime facts are reported separately: `launcher_in_job`,
  `interpreter_in_job`, `interpreter_pid`, `termination_authority` and the
  actual termination outcome. `job_object` is true only when the actual
  interpreter was verified inside the Job.
- The next region may start a fresh child, so one bad region does not block the
  rest of the page. Every start **attempt** (spawn failure, containment failure,
  startup timeout, protocol/identity refusal) consumes the page/run budget;
  `ocr_inference_max_timeouts_per_page` (2) and
  `ocr_inference_max_timeouts_per_run` (4), plus a run-level worker-start cap,
  bound restart loops. After a cap, remaining regions fail explicitly with
  `backend_unavailable` rather than retrying without limit. A timeout stops all
  further rotation/deskew attempts for the region; a retained earlier read is
  distinguished from a withheld region.
- The child has no database handle, no provider credential and no network
  transport. Its environment is a strict allowlist rather than a scrub: only
  OS/Python runtime values (and the explicit venv launcher variable) are
  inherited, so dynamically configured credentials such as
  `MY_PROVIDER_CREDENTIAL`, `GOOGLE_APPLICATION_CREDENTIALS`,
  `MY_PROVIDER_AUTH` or `AWS_ACCESS_KEY_ID`, V2/visual consent flags and
  app/data-root values cannot reach it. The child additionally watches the
  parent process; the Job is the primary lifetime and termination authority.
- A frozen PyInstaller build re-enters `bim_bridge.py --ocr-inference-worker`
  from the same executable; the existing spec's `collect_submodules("bim_engine")`
  includes the worker, and the approved OCR models are the already-bundled
  verified payload. No second interpreter or model copy is added. The frozen path
  uses the same suspended Job assignment. CR34-R1 (2026-11-11) verified the
  frozen path: the frozen parent created its own Job, the
  `bim_bridge.exe --ocr-inference-worker` process (and its conhost) were inside
  that Job and the parent was not, and the worker was terminated on the 90 s
  deadline, on `KILL_ON_JOB_CLOSE` and on parent death with no orphan. See
  `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`.
- A native-only page never starts the child: the wrapper is created lazily and
  the worker only on the first `recognize` call. Warm-cache hits also bypass it.
- Measured on the controlled clean raster page: 14.5 s isolated vs 12.9 s direct
  (12.3 % overhead; 1.53 s child startup; earlier 8.3 % run noted), peak combined
  working set ~687 MiB.
  The page budget remains the outer bound; the maximum overrun is now one
  bounded inference, not an unbounded native call.
- `REPORT_VERSION` 1.5.33 carries the exact inference-timeout limitation into
  the final limitations section of both PDF kinds. The concise coverage section
  alone truncated the list, so a timeout page could be partial in Results but
  omit the boundary reason from the report.
- Limitation: a naturally occurring ONNX hang was not reproduced. The CR29-R3
  failure injection holds the Python GIL inside a native `Sleep`, so the child's
  Python watcher cannot run; the parent still terminates the actual interpreter
  through the Job. Rendering and PyMuPDF native calls are not isolated by this
  change.

No schema, `INDEX_RULE_VERSION`, comparator, provider, OCR model, scheduler,
installer or installed-data change is involved. The inference child is not a
second scheduling pipeline: it is a single-process execution boundary for one
existing engine call.

### 2a-5. Advisory OCR drawing-body documentary evidence (CONSTRUCTION REVIEW-5, 2026-11-09)

`bim_engine/ocr_documentary_evidence.py` is a **read-only projection**, not an
OCR pass and not an evidence store. It reads OCR observations from the current
coverage-pass generation only (`OcrStore.get_observations` scoped by page and
generation), selects documentary body roles (`body`, `notes`, `references`,
`callouts`, `unknown`), and applies the CR4 conservative sheet-code shapes plus
a cue (strict, or a bounded one-edit OCR-tolerant Icelandic stem). Candidates at
confidence ≥ 0.80 are classified against the run's independently persisted
printed identities. Every candidate is advisory
(`authority=ocr_advisory_documentary_candidate`, `admission=not_admitted`) and
creates no reference, relationship, identity, finding, comparison or
missing-drawing claim.

The projection is consumed additively by `analysis_coverage` (counts and
limitations), the review contract (`ocr_documentary_evidence`), both PDFs,
Results and the deterministic assistant. It does not change coverage status,
the native reference/reconcile/R-D1 path, identity authority, view references,
the comparator or the schema. `CONTRACT_VERSION` 1.43.0, `COVERAGE_VERSION`
1.12.0, `REPORT_VERSION` 1.5.17, `ASSISTANT_VERSION` 1.3.5; `INDEX_RULE_VERSION`
2.9.12, `RULE_SET_VERSION` 3.4.0 and schema v18 are unchanged.

Raster engineering geometry was a **DEFER** decision in CR5: the packaged OpenCV
Hough probe produced many raw segments on a real sheet (929) with no independent
scale/termination authority. CR26 confirmed no raster engineering subject and
CR27 (below) replaces the Hough approach with a bounded tick-segmentation
advisory class. OCR body evidence remains documentary only.

### 2a-5b. Narrow raster-qualified R-J1 evidence (CONSTRUCTION REVIEW-28, 2026-11-10)

CONSTRUCTION REVIEW-28 connects the CR27 advisory apparatus to the existing R-J1
rule through one **read-side** authority, not a new comparator or evidence store.

- `raster_dimensions.qualify_raster_reading()` (`RASTER_QUALIFIED_READING_VERSION`
  1.0.0) re-checks the persisted apparatus: corroborated status, real line and
  both terminations, one agreeing declared scale, explicit/resolved view scale,
  established mm unit, positive value, no competing segment, and
  `value_independence=printed_value_not_used_to_select_segment`.
- `dimension_chain` (`DIMENSION_CHAIN_VERSION` 1.1.0) loads raster-qualified
  readings as `evidence_authority=raster_qualified`; the grouping key includes
  the authority, so native and raster readings never form one chain.
- `candidate_pages()` selects pages whose only chain evidence is a raster chain,
  so the adaptive plan and the rule both reach them.
- The persisted annotation is never mutated: it remains `status=observed`,
  `comparison_eligible=0`, and no subject/comparison is written by the raster
  pass. A discrepancy is an advisory `inquiry` with explicit raster provenance
  (render hash, clip, DPI, ticks, scale checks, seed bbox), never a confirmed
  defect.
- `ocr_engineering_evidence.unit_declaration_spans()` (evidence version 1.3.0)
  adds a printed OCR mm declaration to the view/unit detection spans; it carries
  no length and cannot create an annotation.

`INDEX_RULE_VERSION` 2.9.19 re-queues existing indexed runs for the OCR unit
context; `RULE_SET_VERSION` 3.12.0 reflects the new reading authority.
`COVERAGE_VERSION` 1.23.0 and `CONTRACT_VERSION` 1.58.0 expose
`raster_qualified_chains/segments`. Schema v18 and the comparator are unchanged.
See `CONSTRUCTION_REVIEW_28_RASTER_VERTICAL_SLICE.md`.

### 2a-5a. Advisory raster dimension apparatus (CONSTRUCTION REVIEW-27, 2026-11-10)

`bim_engine/raster_dimensions.py` (`RASTER_APPARATUS_VERSION` 1.0.0, method
`segment_ticks_v1`) is a bounded advisory evidence pass inside an OCR-required
page. It takes admitted numeric OCR text, renders a band around that text from
the already-verified source snapshot, detects the dimension line and segments it
at real perpendicular tick/extension crossings, and associates the text bbox to
one segment by projection. The printed value never selects the line or segment.

`PageOcrOutcome.raster_apparatus` carries the candidates to `indexing`, where
`attach_raster_apparatus` writes `evidence_json["raster_apparatus"]` on OCR-only
`observed` annotations that have no native geometry. A candidate is
`corroborated_advisory` only when exactly one declared scale is within the
existing 2% tolerance; otherwise it is `withheld` (no scale, value mismatch,
competing segments) or `ambiguous`. The pass never sets `dimension_line`,
`boundaries` or `span_pt`, never changes `status`, `comparison_eligible` or
subject fields, and creates no subject, comparison, finding or request. It is
disabled for native-only runs and for rotated pages.

The additive coverage counters are
`annotations_raster_apparatus_corroborated/withheld/ambiguous`
(`COVERAGE_VERSION` 1.22.0, `CONTRACT_VERSION` 1.57.0). `INDEX_RULE_VERSION`
2.9.18 and schema v18 are unchanged: a new analysis is required to record the
new evidence, and existing indexes are not silently reinterpreted. See
`CONSTRUCTION_REVIEW_27_RASTER_ORACLE_AND_SOURCE_QUALITY.md`.

### 2a-6. OCR documentary qualification and scalable acquisition (CONSTRUCTION REVIEW-6, 2026-11-09)

CR6 has two bounded parts and no new engine, provider, OCR model, planner,
scheduler, comparator, evidence store, schema or migration.

**Scalable acquisition.** `ocr_integration.py` (`OCR_INTEGRATION_VERSION` 1.4.0)
elides duplicate quarter-turn inference without skipping a region or candidate:

- a raster body tile tries the page-oriented pair first and a strong first-stage
  read stops the search (the recogniser's line classifier already reads
  quarter-turn text);
- identity consensus is required only where the region has more than one plausible
  orientation; a native title-block region uses its supported native direction;
- a scanned title-block prior still gets the full page-oriented pair, but once a
  first identity region has established the page orientation a later prior is
  limited to that pair; the other-axis fallback is retained while orientation is
  unsettled;
- a sparse/line-work tile's cheap upright pass is followed by every remaining
  quarter turn (only the duplicate upright pass is removed; removing the other
  axis was rejected after a real Stage 3 coverage regression);
- the page time budget, partial coverage, resume and retry behaviour are
  unchanged.

Measured on the 20-page mixed collection: cold index 696.51 s → 518.43 s
(−25.6%; 29.2% against CR5's published 732.75 s), 291 → 201 inferences, warm
re-index 3.77 s with zero inference. Title-block lines (918), printed identities
(19), native references (15) and both OCR documentary candidates are preserved.

**Qualification and action.** `ocr_documentary_qualification.py`
(`OCR_DOCUMENTARY_QUALIFICATION_VERSION` 1.0.0) consumes the CR5 advisory
projection. A normalized code becomes a qualified documentary reference only
when explicit observations at confidence ≥ 0.90 on at least two distinct source
pages agree on exactly one imported target whose printed identity authority is
native or OCR-supported; the target is not a source page. A filename-only target
and a not-present code are refused (a missing target is never turned into a
confirmed missing drawing). The authority ladder is unchanged: qualified
reference (`qualified_for_reviewer_confirmation`) is not a reference row, graph
relationship, view relationship, engineering subject, comparison or defect, and
an OCR-supported target is never labelled native.

The new deterministic rule `R-D2`
(`OcrDocumentaryReferenceConfirmation`, rule set 3.5.0) emits one advisory
`inquiry` per qualified reference through the existing findings lifecycle. Its
evidence carries exact source page/bbox/confidence for every observation and the
candidate target. The review contract (`CONTRACT_VERSION` 1.44.0) exposes
`ocr_documentary_qualification` and labels OCR evidence locations `approximate`
with `evidence_origin="ocr"`; coverage (`COVERAGE_VERSION` 1.13.0), Results, both
PDFs (`REPORT_VERSION` 1.5.18) and the assistant (`ASSISTANT_VERSION` 1.3.6)
show the qualification. The adaptive plan selects `R-D2` only on pages with
completed OCR body/documentary text and otherwise records `not_applicable`.
`INDEX_RULE_VERSION` 2.9.12 and schema v18 are unchanged.

### 2a-7. Consecutive dimension-chain arithmetic integrity (CONSTRUCTION REVIEW-7, 2026-11-09)

CR7 adds one non-grid deterministic rule, `R-J1`
(`bim_engine/dimension_chain.py`, `DIMENSION_CHAIN_VERSION` 1.0.0). It reuses
the persisted `dimension_annotations` evidence (`supported` native
`linear_dimension` rows) and the existing rule/finding lifecycle. It does not
parse a PDF, call a model, write index rows or create a comparison pipeline.

```
supported native linear dimensions
  -> group by page, grounded view, displayed orientation and explicit scale
  -> cluster by dimension-line coordinate (0.5 pt)
  -> require consecutive segments to share a termination (0.15 pt) with no gap/overlap
  -> find exactly one distinct overall value on a parallel line whose endpoints
     match the chain union (0.25 pt)
  -> refuse a second distinct partition or a second overall value
  -> THEN sum the printed segments and compare with the printed overall
       exact -> consistent_exact
       inside integer-mm rounding allowance -> consistent_within_rounding
       beyond allowance -> one advisory inquiry (R-J1)
```

**Scale convention (CONSTRUCTION REVIEW-15).** `bim_engine/scale_convention.py`
is the single shared scale recogniser. It converts the metric ratio `1:N` and the
imperial architectural label `N/D" = F'-0"` (for example `1/8" = 1'-0"` → 96,
`1/4" = 1'-0"` → 48, `1" = 30'-0"` → 360) to the same unitless denominator. The
existing measurement code then computes model length as
`span_pt * 25.4 / 72 * denominator` unchanged. It is consumed by
`drawing_views._scale_tokens`, `dimension_annotations` scale reads,
`tagged_dimensions`, `cross_view_comparison`, `duplicate_submission` and
`printed_callouts`. The metric path is unchanged; a complete scale label is
required (a ratio embedded in a note is not a standalone label); non-agreeing
spans stay ambiguous/observed.
`INDEX_RULE_VERSION` 2.9.13 re-queues existing indexes for the rebuilt scale
evidence.

**Scale cue prefix (CONSTRUCTION REVIEW-21).** A real producer commonly prints
the cue and the value as one run: `SCALE: 1/4" =1'-0"`, `MÁLSTIKA: 1:50`,
`MÆLIKVARÐI@A1: 1:50`. The shared parser now accepts one explicit leading cue
(English/Icelandic, with ASCII variants and an optional `@A1` qualifier) before
a **complete** metric/imperial label, and the common hyphenated mixed inch
`1-1/2"`. A ratio embedded in prose (`see scale 1:50 for details`,
`SCALE NOTE 1:50`) is still refused. `SCALE_CONVENTION_VERSION` 1.1.0,
`VIEW_DETECTION_VERSION` 1.6.0, `DIMENSION_ANNOTATION_VERSION` 2.21.0 and
`INDEX_RULE_VERSION` 2.9.18; no comparison, subject, finding, schema or policy
rule changed.

**Unified engineering quantity model (CONSTRUCTION REVIEW-16).**
`bim_engine/engineering_quantity.py` (`ENGINEERING_QUANTITY_VERSION` 1.0.0) is
the single shared parser for a printed measurement. It is metric-first — bare
millimetres, `2400 mm`, `240 cm`, `2,40 m` (Icelandic decimal comma), `2.40 m`
and space-grouped thousands — and also parses imperial architectural
feet-and-inches exactly (`5'-6"`, `3 1/2"`, `2'-10 1/2"`, `20' - 2 3/8"`,
`0'-8"`). Every accepted linear quantity is normalised to an exact millimetre
value (`Fraction`; 1 in = 25.4 mm, 1 ft = 304.8 mm) while the original printed
text, original unit, parsed number, precision and unit authority are preserved
in `evidence_json.quantity`. Non-length quantities (nominal pipe designation
`DN100`, diameter `Ø110`, slope `8"/12"`, scale ratio, angle, area, component
designation `2x6`, elevation datum, drawing identifier) are refused with an
explicit kind, never laundered into a length.

`dimension_annotations` (`DIMENSION_ANNOTATION_VERSION` 2.17.0) now calls this
parser at the candidate gate instead of the historical `^\d{2,5}$` bare-integer
test, and `_candidate_lines` normalises through it too. Bare 2-5 digit integers
parse byte-identically to before (same value, same inferred-mm/unresolved unit
status). Metric values carrying their own unit and imperial feet-and-inches
values are admitted and then validated by the unchanged
`span_pt * 25.4 / 72 * denominator` millimetre check. This correction is a
prerequisite: it produces qualified linear dimensions (stage C/D), not a new
comparison rule, and it never uses the printed value to establish a subject.
`INDEX_RULE_VERSION` 2.9.14 re-queues existing indexes for the rebuilt
annotation evidence.

The chain identity is value-independent: no printed value is used to establish
the relationship. A different overall value therefore reaches the arithmetic
check instead of being discarded by an equality admission rule.

The rounding allowance is `max(p, 0.5·(n+1)·p)`, where `p` is 1 mm for integer
printed text and 0.1 mm for one decimal. Refusals are explicit
(`no_parallel_overall_dimension`, `competing_chain_candidates`,
`same_extent_conflicting_values`, `ambiguous_overall_value`,
`overlapping_or_zero_length_segment`); OCR-origin, non-mm, unresolved-view and
non-explicit-scale readings are excluded. A 3 mm geometric endpoint mismatch at
1:10 is a refusal, not an arithmetic disagreement.

The adaptive plan selects R-J1 only on pages with at least two supported
dimensions on one line; the rule re-qualifies every chain. Coverage
(`COVERAGE_VERSION` 1.14.0) exposes `dimension_chain_coverage`; the contract
(`CONTRACT_VERSION` 1.45.0), both PDFs (`REPORT_VERSION` 1.5.19) and the
assistant (`ASSISTANT_VERSION` 1.3.7) report the completed checks, refusals and
the advisory authority. `RULE_SET_VERSION` is 3.6.0. `INDEX_RULE_VERSION`
2.9.12 and schema v18 are unchanged.

Fresh real runs: 114 qualified chains/25 sheets/85 views on the 116-sheet
structural collection (113 exact, 1 within rounding, 0 disagreements) and 20
chains/6 sheets/four scales on the 17184 archive folder (20 exact, 0
disagreements). No real arithmetic disagreement was found; a production-path
synthetic 800 vs 810 chain proves the discrepancy path. The native
Tauri/WebView2 Results screen was not exercised for the new rows. See
`CONSTRUCTION_REVIEW_7_*.md`.

### 2a-7a. Inert chain-member contradiction shadow (EV-3A, 2026-11-13)

EV-3A proves the EV-2A..EV-2D-F signature in production code without wiring it.
`bim_engine/dimension_chain_member.py` (`DIMENSION_CHAIN_MEMBER_VERSION` 1.0.0)
reads persisted `dimension_annotations` rows through the production
`dimension_chain._eligible_reading` and grouping helpers, with two value-coupled
reading conditions released so a contradicted member is visible (`status` is not
restricted to `supported`; `scale_agreement` is not required). Each reading's
extent is the persisted `termination_json.ends` extension-line pair, tested in
`coordinate_orientation` (row column only as fallback), and the selected
boundaries only when no usable ends pair exists; the printed value never selects
the extent. A signature is one reconstructed chain with exactly one contradicted
member, every other member and the overall corroborated, the overall equal to the
geometric sum, the contradicted member's geometric length restoring the printed
sum, and `candidate_selection.plausible_geometry_count = 1` with
`geometry_stable = true`. The module writes nothing and creates no finding,
comparison, subject, review, contract or report row; `tools/chain_member_shadow.py`
is DEV-only and no bridge, desktop, Rust or pipeline code imports either file.
Parity: production R-J1 output digests and 18 disposable databases byte-identical;
planted 10 of 12; untouched 497 pages 2 signatures without the gate, 0 with it.

### 2a-7b. R-J7 chain-member contradiction rule (EV-3C, 2026-11-13)

EV-3C wires the frozen EV-3A definition into the ordinary rule/finding lifecycle
as `R-J7` (`dimension_chain_member_contradiction`, severity `inquiry`). The same
`bim_engine/dimension_chain_member.py` module now owns the rule; it is registered
in `rules.ALL_RULES` and selected by the adaptive plan on the same pages as R-J1
(with an evidence-based re-add when the plan under-selects). Detection is
unchanged: one reconstructed chain, exactly one `contradicted` member, every
other member and the overall `corroborated`, the overall equal to the geometric
sum, the contradicted member's geometry restoring the printed overall, and the
member's `plausible_geometry_count = 1` / `geometry_stable = true` gate. The
printed value never selects the extent; the extent is the persisted
`termination_json.ends` pair in the stored frame, with selected boundaries as a
fallback.

Each gated signature becomes one advisory candidate through the existing
`FindingCandidate`/`EvidenceRef` structure: the contradicted member's text box,
the overall's text box and the sibling members' text boxes are locatable on the
cited page; the comparison payload records the member's printed and geometric
lengths, the overall and geometric sum, the stored-frame orientation, the scale,
the anchor source (`ends`/`selected_boundaries`) and the extension-line boxes.
The finding explicitly records `confirmed_defect=false`,
`states_which_value_is_correct=false` and `physical_instance_identity=false`.
R-J1's own detection and output are untouched; on the 18 disposable EV roots its
result digest is identical before and after. `DIMENSION_CHAIN_MEMBER_VERSION`
1.1.0, `RULE_SET_VERSION` 3.15.0, `COVERAGE_VERSION` 1.26.0,
`CONTRACT_VERSION` 1.62.0; schema v18 and `INDEX_RULE_VERSION` 2.9.19 are
unchanged. Coverage adds `dimension_chain_member_coverage` and explicit
limitation text for members skipped by the gate, members without a usable
extension-line pair and members that lost millimetre qualification, so zero
findings with a non-empty skipped block is not a clean chain review.

### 2a-7c. R-J7 surface projection (EV-3D, 2026-11-13 — source-only, native-verified)

EV-3D exposes the persisted R-J7 candidate through the ordinary review surfaces
without changing the rule or the frozen definition. `review_contract` adds an
additive `chain_member` block for R-J7 findings only (member/overall printed
text and mm, value-free geometric length and sum, text boxes, persisted
extension-line boxes, anchor source and the explicit non-claim flags);
`CONTRACT_VERSION` is 1.63.0. Results adds the `dimension_chain_member_coverage`
rows, the count of readings withheld because the view's printed scale was not
explicit, and a plain scope sentence; Review reuses the existing evidence overlay
for the member/overall text boxes and the two persisted extension-line boxes,
shows a bounded numeric evidence block, and lets the evidence navigator reach
both appended extension-line items; both PDF kinds render the same advisory
block and the category label; the deterministic assistant adds
`findings.chain_member` (`ASSISTANT_VERSION` 1.3.19). `report_pdf` is 1.5.36 and
`DIMENSION_CHAIN_MEMBER_VERSION` is 1.1.1 (whole-millimetre message text only).
No schema, `INDEX_RULE_VERSION`, comparator, provider, OCR/VLM or scheduler
change is included. The entry is native-verified but not independently reviewed:
the isolated source app produced the planted finding (44-sheet), no finding on
its identity control, persisted a deferred review across restart, answered the
assistant, wrote both reports through native Save As, and showed the explicit
scale-unverifiable statement on the 49-page set. See
`docs/deepseek/reports/EV-3D.md`.

### 2a-7d. Rule-layer precision corrections (EV-9A, 2026-11-13 — source-only)

EV-9A corrects four rule-layer decisions at their owning stages and leaves the
rest of the pipeline unchanged. Reference extraction (`references.py`) rejects a
candidate whose immediate printed left context ends with a documented Icelandic
or English non-drawing field label (review ID, submittal, permit, contract, job,
phone, fax, kt., VAT, address), and rejects a candidate that precedes a drawing
cue whose printed target slot is an explicit placeholder (`--`, `-`, `XX`,
`TBD`, empty). The checks are shape- and position-based; they add no OCR,
vision, model or text-content authority. `R-D1` is 3.3.0 and `R-E2` is 3.1.0.
`R-I1` (`duplicate_dimension.py`, 1.1.0) adds a `nested_extent_relation`
outcome: when a group's selected boundaries are one extent but a reading's
persisted plausible alternative extent is a strict sub-interval whose drawn
length at the declared scale equals the other reading's value, the group is an
overall/member relation, not a duplicate-extent conflict. The group is recorded
and counts as examined, produces no finding, and states no correct value. `R-D2`
(`rules.py`, 1.1.0) evaluates to `insufficient_evidence` when OCR evidence was
evaluated but no documentary candidate was examined; `analysis_coverage`
(`COVERAGE_VERSION` 1.27.0) carries `state="could_not_check"` on the nested
qualification block and one limitation line that Results and both PDF kinds
render, so an empty check is never shown as clean. `CONTRACT_VERSION` is 1.64.0,
`RULE_SET_VERSION` 3.16.0 and the PDF report is 1.5.37. No schema,
`INDEX_RULE_VERSION`, comparator, provider, OCR/VLM or scheduler change is
included. The real R-J6 finding was investigated and needs no change: its four
persisted boxes are the two claimed-rank markers and two corroborating-rank
markers that its own detail text lists. See `docs/deepseek/reports/EV-9A.md`.

**EV-9A-F successor note (2026-11-13).** The EV-9A review fixes change the
versions and one premise above. `INDEX_RULE_VERSION` is **2.9.20** because
references and anchors are built during indexing, so an existing index is
re-queued and rebuilt (proved on a preserved 2.9.19 root). The non-drawing label
list has a word boundary before every label word and no longer includes
`staður`; the trailing-cue guard is cue-scoped, an empty tail is not a
placeholder, and a short token whose only cue is after it is not that cue's
target. `R-D1` 3.4.0, `R-E2` 3.2.0, `R-D2` 1.2.0, `DUPLICATE_DIMENSION_VERSION`
1.2.0, `RULE_SET_VERSION` 3.17.0, `COVERAGE_VERSION` 1.28.0,
`CONTRACT_VERSION` 1.65.0, PDF 1.5.38. The R-I1 nested exclusion now also
requires an exactly-agreeing overall value, the other value, and a conservative
3 % floor, so a one-point trim stays a conflict. R-D2 is `not_applicable` on a
run with no raster pages; only a raster run with no OCR evidence is `could not
check`, and the PDF line is keyed on the contract state. See
`docs/deepseek/reports/EV-9A-F.md`.

**EV-11A identity and reference honesty (2026-11-14, uncommitted, not
independently reviewed).** `INDEX_RULE_VERSION` **2.9.21** re-queues existing
indexes because a printed date/time stamp and a series mention are no longer
extracted as single-sheet references. `R-D1` 3.5.0 requires both compared
prefixes to be at least five characters and one edit apart (including one
adjacent transposition) before reporting a possible `foreign_typo`, and reports
`insufficient_evidence` instead of a vacuous clean when the run has no collection
identity. `analysis_coverage` 1.29.0 owns the cross-sheet identity state:
`drawing_pages`, `drawing_pages_with_identifier`, `pages_without_drawing_number`,
and `state = identity_low` with one limitation when at least five drawing pages
exist and fewer than half carry an extracted sheet number. "Drawing page" is the
existing production page-role classifier on the persisted drawing title, not a
new classifier. Results shows the limitation, both PDF kinds carry it keyed on
the contract state, and the deterministic assistant states it.
`RULE_SET_VERSION` 3.18.0, `COVERAGE_VERSION` 1.29.0, `CONTRACT_VERSION` 1.66.0,
PDF 1.5.39 and `ASSISTANT_VERSION` 1.3.20; schema v18, the comparator, the
bridge and Rust are unchanged. The phase's "all 15 earlier false" premise is
contradicted by the EV-7A-adjudicated SET-A real typo (`31031` for `21031`),
which the five-character gate correctly retains. See
`docs/deepseek/reports/EV-11A.md`.

### 2a-7e. Inert shadow title-block reader (EV-9C, 2026-11-14 - source-only)

`bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.0.0) is a
deliberately inert **read-side** measurement shadow, in the EV-3A mould. It takes
the persisted native `text_spans` of a page plus its `pages` row, reads text in
the visual (`/Rotate`-applied) frame through the canonical
`extraction.PageCoordinateFrame`, reconstructs rows and cells with the existing
`textgroups` grouping, finds a title block from recognised label cells and
structural proximity (no corner or template assumption), and reads four fields:
sheet number, drawing title, revision and project number. Values are admitted
only through the `profiles` identifier grammar and label lexicon; without a
drawing-number label, purely numeric tokens are refused as sheet numbers. A
per-file constant guard (a value in the candidate set of at least three pages and
at least 60 % of the file's block-bearing pages) keeps a repeated job number out
of the sheet number and reports it as the project instead. Every ambiguity stays
silent. A page with no sheet number and no drawing-number cell in its block is
treated as a register, cover or specification page and emits nothing. The module
imports nothing from the rule, bridge, scheduler or persistence layers, writes
nothing, and is imported by no production path; the DEV wrapper
`tools/titleblock_shadow.py` opens databases `mode=ro`, accepts only data
directories named in the map it is given, writes one predictions TSV and prints
counts only. `snapshots/ev11/results_9c.json` holds DEV counts only. It is not a
frozen engine artefact, changes no version, and creates no finding, comparison,
review, contract, report, assistant or database row. See
`docs/deepseek/reports/EV-9C.md`. EV-9C-F supersedes this version and behaviour;
see 2a-7f.

### 2a-7f. Shadow title-block reader fix pass and composed mode (EV-9C-F, 2026-11-14 - source-only)

`bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.1.0) stays a
deliberately inert read-side measurement shadow. It adds a **composed** mode
(`read_document(..., mode="composed")`, DEV tool `--mode composed`) that keeps
the unchanged engine's own persisted value for each field - the latest run's
`drawing_identities` row and the `titleblock_fields` project rows, read-only,
with ambiguous values failing closed - unless a structural guard rejects it,
then falls back to the shadow value. Guards: a per-file sheet-number constant
(the engine's own repeated number on the file's number-bearing pages, plus the
shadow's constant set and a digit-subsequence match), a value that is the page's
project number, a prose or non-number project, or a project equal to the sheet
number; a page with no sheet-number evidence emits nothing even if the engine
persisted a stray title/project cell. The shadow reading itself now searches
slots from the label's own cell, reads a multi-cell slot as cells whose admitted
values must agree, refuses a caption trailing a label as a value, stays silent
when the declared number cell is unreadable (a date-shaped stamp or
placeholder), admits a labelled dotted number but never a printed chain, refuses
numbers shorter than four characters, refuses title bands that join two columns,
and reads a title only in the block's label column. The short `Útg.`/`Br.`
revision cues and the labelled title path were re-measured and kept off. It
still imports only `extraction`/`profiles`/`textgroups`, writes nothing, creates
no row and changes no production version; DEV counts are in
`snapshots/ev11/results_9c.json`. See `docs/deepseek/reports/EV-9C-F.md`.

**Holdout verdict (2026-11-14):** the composed reader, frozen at commit 0b79298, FAILED the one-shot holdout (46 pages): number 32 correct (needed 33) with one silent->wrong, title 17 correct / 3 wrong (needed 20 / at most 2); project 22 / 0 and revision passed. It is not promoted, the holdout is spent, and the sheet-number and title shadow fallbacks were cut (see 2a-7g). Counts: `snapshots/ev11/results_9c_holdout.json`.

### 2a-7g. Guard reader: engine value kept, shadow fallbacks cut (EV-9C-G, 2026-11-14 - source-only)

`bim_engine/titleblock_shadow.py` (`TITLEBLOCK_SHADOW_VERSION` 1.2.0) stays a
deliberately inert read-side measurement shadow. Its **guard** mode
(`read_document(..., mode="guard")`, DEV tool `--mode guard`) keeps the
unchanged engine's persisted sheet number unless one of two structural guards
rejects it, in which case the number is silent: the value is a per-file constant
(measured over all number-bearing pages of the file) or it is (or contains) the
page's project number. There is no shadow number fallback and no shadow title
fallback; title and revision are the engine's values verbatim, and number and
project emit only on a page with a drawing-number/drawing-label cell or an
engine number. The project is the engine's when project-shaped and not the sheet
number, otherwise the shadow reader's project. The whole-file denominator is
supplied by the DEV tool, which loads every persisted page of each mapped file
(same database, same `sha256`, page-index order, deterministic 300-page cap) as
context and emits only mapped rows. A frozen `GuardOptions` and `--guard-variant`
expose the ablation. The reader still imports only
`extraction`/`profiles`/`textgroups`, writes nothing, creates no row, is
imported by no production path and changes no production version. DEV counts,
ablation, census and context counts are in `snapshots/ev11/results_9c.json`; see
`docs/deepseek/reports/EV-9C-G.md`.

### 2a-7h. Guard reader fix pass: project gate and one frozen default (EV-9C-G-F, 2026-11-14 - source-only)

`TITLEBLOCK_SHADOW_VERSION` is **1.2.1**. The guard's drawing gate now also
counts a **shadow-read sheet number** as sheet-number evidence, so a correct
engine project is no longer silenced when the page has neither an engine number
nor a print-readable number label; the number field is still the engine's value
or silent (no shadow number fallback) and title/revision are still the engine's
verbatim. `GuardOptions()` is now the same frozen variant the DEV tool uses
(`engine_constants_only`); `engine_plus_shadow_constants` and `full` require
explicit options. `shadow` and `composed` outputs are byte-identical to EV-9C-F.
DEV project 40 -> 45 correct with 0 wrong and nothing else changed; the reader
remains inert (no production import, row or version). See
`docs/deepseek/reports/EV-9C-G-F.md`.

### 2a-7i. Guard reader narrowed before the sealed test (EV-9C-G-G, 2026-11-14 - source-only)

`TITLEBLOCK_SHADOW_VERSION` is **1.2.2**. The default guard rejects a strict
subset of what 1.2.1 rejected. The project-role rule matches exact shapes only
(`_is_the_project_number_exact`: the digits equal the project digits, or the
project number followed by stray single-digit tokens), `digit_overlap` is off
by default, and an engine number confirmed by the page's own labelled
sheet-number cell is kept even when it repeats through the file
(`label_agreement_keeps`; it overrides the constant rule only and never
applies when the value is also one of the page's project readings, so the
project field is decided exactly as in 1.2.1). The 1.2.1 behaviour stays reachable as the
`legacy_1_2_1` tool variant for measurement. Dev guard output is byte-identical
to 1.2.1; `shadow` and `composed` are untouched; the reader remains inert. The
sealed promotion protocol is `docs/EV-9C-H_SEALED_PROTOCOL.md`.

The following status paragraph is historical (it describes the state before 1.2.2):

**Status (2026-11-14):** the guard reader is dev-measured only and has never seen unseen data. Its freeze was withdrawn before any sealed page was opened: the project-role rule rejects any numeric sheet number whose digits contain the project digits, and `digit_overlap` rejects numbers containing a per-file constant; dev cannot protect against a legitimate `job-sequence` number being silenced, so EV-9C-G-G narrows both (exact shapes only; `digit_overlap` off by default). After it, the reviewer re-freezes, commits the sealed protocol and runs the one-shot sealed test (EV-9C-H); production wiring (EV-9F) follows only a pass. A file-level guard needs an index post-pass or a derive-on-read layer: `drawing_identity.build_identity` is per page.

### 2a-7j. File-level sheet-number guard wired into the index (EV-9F, 2026-11-14 - production, unreleased)

The sealed-tested number guard of the 1.2.2 reader now runs at the whole-set
index hook. `bim_engine/identity_guard.py` (`IDENTITY_GUARD_VERSION` 1.0.0)
rebuilds exactly the reader's inputs from persisted evidence (`pages.sha256`,
`drawing_identities`, `titleblock_fields.project_number`, native `text_spans`),
calls `titleblock_shadow.read_document(..., mode="guard", options=GuardOptions())`
unchanged, and stores **only its number decision** as
`evidence_json["identity_guard"]` (`rejected`, `reason` =
`per_file_constant` | `project_number`, `version`, `reader_version`,
`authority`). The identifier columns are never rewritten; the reader's project,
title and revision readings are never persisted (project recovery failed its
sealed test).

```
per-page native index (unchanged drawing_identities columns)
  -> whole-set hook (remaining == 0, not cancelled)
     identity_guard.annotate: rebuild file context -> guard number decision
     -> evidence_json.identity_guard on the rejected page's identity row
  -> effective view: IndexStore.iter_effective_identities / effective_identity
     (a rejected number is blank and identifier_source/agreement are "none")
  -> reconcile, detection context, bulk-review roles, duplicate submission,
     drawing-set review and coverage read the effective view
  -> R-D1/R-E1/R-E2/R-H1 etc. never resolve, group or label a page by it
```

Only a number the extractor took from the native title block can be rejected
(not filename-derived, not OCR/fused); the constant rule is per source file
(one-PDF-per-sheet deliveries are outside it) and the project-number rule is per
page. A page whose own labelled sheet-number cell confirms the repeated value is
kept. `analysis_coverage` 1.30.0 does not count a rejected number as an extracted
number, reports `guard_rejected_pages` and adds one truthful limitation;
`CONTRACT_VERSION` 1.67.0, `INDEX_RULE_VERSION` 2.9.22 (existing indexes
re-queue; 49/49 proved). Schema v18 unchanged.

Pairing and display limits: `native_dimension_comparison` (revision pairs),
`grid_correspondence` (cross-page correspondence) and `view_references`
(printed-identity/revision authority, view naming) also read the effective view,
so a rejected number cannot pair or name. `project_property_consistency`
deliberately keeps the printed identifier as its project/series grouping key:
that check makes a project-number claim, not a sheet-number claim, and a
per-file job constant is a legitimate file/project grouping there. Printed
labels in the review contract, both PDFs and cross-drawing node labels still
show the persisted value as extracted. A partial index pass (pending or failed
pages) withdraws the guard decision until the set is complete; the complete pass
recomputes it. The same completeness condition gates the existing set-identity
scope annotation, so an incomplete set keeps neither whole-set projection.

Documented raw-identity limits: a rejected number can still be a *filename*
token if the source filename carries it, so reference resolution by
`filename_identifier` is not suppressed (the guard tests only the persisted
native title-block number). Three secondary helpers still read the persisted
columns rather than the effective view: `ocr_documentary_evidence._identity_index`
(OCR documentary corroboration), `level_consistency._identity_row_map` and
`opening_property_consistency._identity_by_page` (their local level/opening
series scopes). They are not used for the guarded sheet-number pairing and are
left unchanged in this slice.

The guard can only silence a number, never add one. Its sealed one-shot test
(number PASS, project FAIL) removed 8 of 10 wrong engine numbers on 58 scored
sealed drawing pages without losing a correct number, and the findings census on
disposable copies removed 7 named-root findings (R-E1 2, R-H1 5) plus 1 sealed
finding, adding none. The dev R-E1/R-H1 findings had been examined as
false-accusation/cross-file artefacts in EV-8A; that was not a formal
adjudication. The
unchanged engine's own sheet number is still right on only 23 of those 58 pages,
so sheet-number recall, not only the constant defect, limits cross-sheet
reasoning on unfamiliar title blocks. Gates and the re-queue proof are recorded
in the EV-9F entry of `CHANGELOG.md`; counts are in
`snapshots/ev11/results_9f_finish.json`.

### 2a-7k. Project/discipline scoping of set-wide identity rules (EV-9E, 2026-11-14 - production, unreleased)

`R-E1` (duplicate drawing number) and `R-H1` (set identity convention) are
set-wide rules. A delivery folder can hold unrelated projects, and the same
sheet-style number or numbering structure in two projects is not an
inconsistency. The detection context now carries the printed project number and
project name per page from `titleblock_fields` (`project_number`, `project`),
normalized once; rules read them through `RuleContext.project_key` /
`project_name_key`, never through the sheet identity.

The scope is chosen by the rule, not by a global filter:

- the project number is preferred;
- the project name is used only when the numeric field is absent or constant
  across the group **and** the normalized name is a short (<=32 characters)
  stable label. A whole printed title-block line ("Verkhluti | street | postal
  code | phase | discipline | ...") is a composite label and never separates
  projects;
- `R-H1` splits by discipline inside a project only when at least two
  disciplines each carry two or more identified pages; otherwise the project
  group stays together;
- missing project/discipline evidence never splits a group, so a data gap does
  not silently remove recall. EV-9E-R1 (2026-11-14) corrected the first EV-9E
  implementation, which gave a page with no project reading a group of its own
  (it was then compared only with other unread pages). Such a page is now a
  wildcard: `R-E1` 3.3.1 adds it to every project group of its number (the finding
  records `comparison.unknown_project_pages` and says the project was unread);
  `R-H1` is unchanged (3.2.0): pages with no project/discipline reading are judged
  among themselves, not dropped. A wildcard variant (judge them in every known
  group) was built and rejected on the census: on 26 real roots it added 10
  inquiries, because unread pages are usually a coherent set of their own. A
  convention is a group property; a duplicate is pairwise. `RULE_SET_VERSION`
  3.19.1 (contract/report/assistant versions unchanged: only an optional
  `comparison` field was added). Census, EV-9E vs R1, 26 roots: finding sets
  identical (R-E1 16, R-H1 6, total 54).

`R-E1` records the chosen scope in `comparison.project_scope` and in the
fingerprint/group key only when it actually split; `R-H1` records
`comparison.identity_scope`. In a single-project set every evaluation and
fingerprint is unchanged. `RULE_SET_VERSION` 3.19.0, `CONTRACT_VERSION` 1.68.0,
`REPORT_VERSION` 1.5.40, `ASSISTANT_VERSION` 1.3.21; `INDEX_RULE_VERSION`
2.9.22 and schema v18 unchanged.

Census on the same 30 named roots: EV-9F-only 71 -> 64; EV-9E 60 -> 56 (the
scoping removes 11 findings before the guard, the guard 4 more), 0 added, 28
silent roots identical; i1-f07 21 -> 14 (EV-9F) and 9 -> 5 (EV-9E). Planted C1
stays 11/11 with one side effect; C2 5/12 and C7 0/6 are unchanged. A known
limit: a mixed-project family whose pages carry a clean short project name but
no printed project number is handled by the name fallback only; the 32-character
rule keeps composite title-block lines from splitting real sets. Counts:
`snapshots/ev11/results_9e_scope.json`.

### 2a-7k3. Scan identity and the all-services status (EV-15B-7, 2026-11-16 - production, unreleased, for 0.10.1)

OCR identity for scanned sheets: the right-hand title-block priors start at 0.50 of the page width; among rotation candidates the score prefers the reading in which the drawing number follows its label (`_label_geometry_score`) and the vertical turns are read when 0/180 give tall boxes (`ORIENTATION_CONSISTENT_MIN`); `ocr_fusion.observation_to_span` takes the stored axis only for a claimed-horizontal line on a strongly vertical box (sign by `_fuse_identity_observations`, short tokens inherit per region); `IndexingController` retries identity once from all OCR text only when the title-block-role reading gave no qualified identity and at least two distinct field labels lie near the drawing-number label (`fallback_block_is_title_block`; a lone "Drawing no." notes line is refused). `INDEX_RULE_VERSION` 2.9.23, `OCR_INTEGRATION_VERSION` 1.5.0. `services_status.py` probes every local service (bridge `services-status`, Rust `services_status`, Settings); the external AI is not probed and is never needed by any of them.

### 2a-7k4. Every identity reader uses the guard's effective view (EV-15B-8J, 2026-11-17 - production, unreleased, for 0.10.1)

The identity guard's decision was applied to the cross-sheet rules and comparisons but not to
every reader of `drawing_identities`, so a rejected sheet number still reached evidence labels,
the PDF drawing set, the page model, the coverage provenance counts, two rule families and the
assistant contexts. `identity_guard.effective_identity_rows(conn, run_id)` and
`effective_identifier_by_page(conn, run_id)` are now the shared loaders: they select the whole
row (so the guard evidence is visible) and blank the sheet-number columns of a rejected page
exactly like a page the extractor found no number for. Converted readers: `drawing_evidence`
(map and visual finding ids), `report_pdf._drawing_set`, `opening_schedule`, `opening_property_consistency`,
`grid_subject_comparison`, `ocr_documentary_evidence`, `review_contract` (comparison sides and
input accountability), `drawing_model` (and therefore the planner/skill contexts), `native_evidence`,
`cross_drawing`, `visual_controller`, `visual_planning`, `semantic_corroboration`, `reporting` and
`analysis_coverage` (provenance counts, including the pass snapshot). A page whose number is
rejected is shown with each reader's existing no-number wording; nothing else about it changes.
This **reverses the EV-9F documented limit** that report and contract labels keep the printed
value. The stored columns and `INDEX_RULE_VERSION` (2.9.23) are untouched; the guard rules are
unchanged (`IDENTITY_GUARD_VERSION` 1.2.0). `project_property_consistency` stays raw (the
identifier is the project/series grouping key of a project-identity check), as do the producers
and the dev/evaluation tools, each named with its reason in
`tests/test_ev15b8j_identity_readers.py`, whose tripwire scan fails for an unclassified new raw
reader. Versions: `OPENING_SCHEDULE_VERSION` 1.1.0, `OPENING_PROPERTY_VERSION` 1.1.0,
`RULE_SET_VERSION` 3.19.3, `COVERAGE_VERSION` 1.31.0, `CONTRACT_VERSION` 1.69.1,
`REPORT_VERSION` 1.5.43, `DRAWING_MODEL_VERSION` 1.5.0, `NATIVE_EVIDENCE_ADAPTER_VERSION` 1.2.0,
`GRID_SUBJECT_COMPARISON_VERSION` 1.2.0, `OCR_DOCUMENTARY_EVIDENCE_VERSION` 1.1.0,
`SEMANTIC_VERIFICATION_VERSION` 1.1.0, drawing-evidence contract 1.3.0. Census on disposable
copies of 41 distinct families (pinned base HEAD `c265a9e` vs the new tree): 40 silent roots
identical in findings, references, edges, drawing-set labels and the normalised contract; the one
firing root (16 per-file-constant pages) lost and gained no finding, and only its labels and
coverage counts changed. Counts: `snapshots/ev11/results_8j_census.json`.

### 2a-7k2. Bilingual engine text (EV-15B-0, 2026-11-15 - production, unreleased, for 0.10.1)

`bim_engine/messages/` holds the catalogue: a message is `Msg(key, params)` (params are neutral scalars or nested messages), rendered by `render(locale)` for "is" (authority) or "en". Persisted finding text keeps its `*_is` columns unchanged; the message behind each Icelandic text is stored in the additive schema v19 table `message_index`, keyed by the SHA-256 of the exact Icelandic text, flushed inside `FindingsStore.upsert_finding` and `VisualStore.upsert_visual_finding`. The review contract resolves English siblings (`*_en`) through `EnglishResolver`, which returns English only if the stored message still renders exactly the stored Icelandic text; findings without a row stay Icelandic and are counted in `english_text`. Computed-on-read text (coverage, notes, assistant, PDF) takes `locale`, carried from the persisted interface language by the Rust shell and the bridge `--locale` flag. Every `cat_*` module is imported statically by `messages/__init__.py` so any process that renders a stored message has the keys. See `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md`.

EV-15B-8B converts the remaining coverage limitation sentences of `analysis_coverage.build_coverage_summary` to `messages/cat_coverage.py` (32 keys): the Icelandic coverage panel, both PDFs and the assistant's limitation data now show Icelandic instead of English, while the English bytes are unchanged and no count or status moved. Stored `reasons_json`, limitations added by `detection.py`/`adaptive_analysis.py` and the R-D2 `could_not_check` sentence remain as they were.

### 2a-7l. Release fix 1/2 (EV-14F, 2026-11-15)

The Python half of the EV-14A/EV-14B release-review fixes, in one change.

**R-E1 two-unread rule.** `R-E1` 3.3.2 keeps the EV-9E/EV-9E-R1 project scope
but stops a repeated report of the same page pair: when one printed number has
**two or more** unread-project pages, that number is not split by project. It is
reported once, unscoped, with `comparison.unknown_project_pages` set to the
unread count. Zero or one unread page keeps the EV-9E-R1 behaviour (a single
unread page joins every project group). The cost, accepted because recall is the
stated EV-9E-R1 priority and the finding is an inquiry-level warning: when two
or more unread pages share a number, two read-project pages of that number are
now reported in the same finding instead of one finding per project scope.
Unsplit groups, split groups with at most one wildcard and numbers with no
unread page keep their fingerprints byte-identically (rule version is not part
of the fingerprint; pinned in the EV-14A probe file).
`RULE_SET_VERSION` 3.19.2.

**Non-finite R-J7 values.** The chain-member projection reports a non-finite
persisted `comparison_json` number or box as `null`, and `_mm_display` renders
`—`; the contract is therefore strict JSON (`allow_nan=False`) and both report
kinds render instead of failing. Fields that can now be `null` in
`chain_member`: `declared_scale_denominator`, `segment_count`,
`member.printed_mm`, `member.geometric_mm`, `member.text_bbox`,
`overall.printed_mm`, `overall.geometric_sum_mm` and `overall.text_bbox`;
`member.extension_line_boxes` stays a list and an invalid box is dropped from it.
`CONTRACT_VERSION` 1.68.1.

**Report lines.** The detailed report prints only the source folder NAME in
`Heimildamappa` (never a parent, drive letter or user directory; a drive root or
UNC root prints `â€”`), and the final limitations section repeats every
`analysis_coverage` limitation, so a limitation beyond the concise section's
first five is no longer dropped. `REPORT_VERSION` 1.5.41.

**Report language.** `ReportOptions.locale` selects the report language. From
EV-15B-3a the finding text is resolved through the stored message index (the same
rule as the contract: English only when the stored message still renders the exact
Icelandic text), and the limitation and execution-status sentences come from
`messages/cat_report_limitations.py` and `cat_report_status.py`; a finding with no
stored English text stays Icelandic and the detailed report counts such findings
once before the finding groups. From EV-15B-3b the comparison helpers and the
technical body rendered by `render_report` also take the locale: shared labels
(state, outcome, authority, value basis, property, direction, comparison type and
notes) render English from `cat_report_comparison.py`, which mirrors the values of
`desktop/src/presentation_is.json`/`presentation_en.json`, and the body sentences
come from `cat_report_body.py`; the Icelandic path still reads `presentation_is`
and the `*_IS` constants unchanged. From EV-15B-3c the cover, the finding-summary
helpers, category rows, the occurrence index, the issue-group section, the
drawing-set/reference section and the finding/evidence blocks also render English
from `cat_report_cover.py`, `cat_report_findings.py` and
`cat_report_presentation.py`; the last mirrors the interface vocabulary
(`desktop/src/i18n_en.ts` for category/severity/confidence/review status/issue
class) and the drawing-set labels of the presentation contracts, while the
Icelandic path keeps the `*_IS` constants and `presentation_is`. From EV-15B-3d
the AI/provider-origin section and the input-accountability section render from
`cat_report_ai.py` and `cat_report_management.py`, and the whole management report
(overview table, V2 execution line, the coverage paragraph and blocks, the
comparison summary, the grid/project-property sentences, package and finding
counts, subject/category tables, the R-J7 and cross-view sections, the package
table, example captions and the limitations section) plus the report chrome
(titles, Verkís meta labels, banners, footers and the `Bls.`/`Page` marker) render
from `cat_report_management.py`; the drawing-set failure reason and the file-level
report warnings are localised, and every management claim keeps the Icelandic
strength. The only remaining Icelandic in an English report is text produced by
unconverted modules (`detection.py`/`adaptive_analysis.py` coverage limitations,
provider/VLM finding text) and stored finding text without an English message.
The module sets no PDF metadata, so no `/Lang` entry is added.
`REPORT_VERSION` 1.5.42.

**Source lookup.** A drive-relative component (`sub/C:plan.pdf`) is rejected
instead of normalising to `C:plan.pdf`, and a directory junction that resolves
outside the registered source root is refused (containment is checked on the
resolved path).

`INDEX_RULE_VERSION` 2.9.22 and schema v18 are unchanged; no desktop file is
touched (EV-14G is the desktop half).

### 2a-8. Foundation/footing type vs foundation-plan consistency (CONSTRUCTION REVIEW-8, 2026-11-09)

CR8 adds the first non-grid, non-documentary construction-element capability and
one cross-drawing, type-level check: `R-J2`
(`bim_engine/foundation_pads.py`, `FOUNDATION_PAD_VERSION` 1.0.0). It reuses
persisted native text, view, dimension-association, project and geometry
evidence and the existing rule/finding lifecycle; it adds no parser, model,
schema, comparator, scheduler or evidence store.

```
persisted drawing views + native title-block project number
  -> dedicated "Undirstaða Ux" / "Foundation Fx" plan view at one explicit scale
  -> one closed solid native footprint, pad-like (300–15 000 mm, aspect 0.4–2.5)
  -> corroborated by a supported native mm dimension on at least one axis
     (both axes if several pad-like candidates exist)
  -> type identity = (native project number, printed type mark)
     type extents = closed footprint measured at the view scale

single-scale page-scope foundation plan
  -> standalone printed Ux mark
  -> exactly one adjacent (<= 45 pt, outside) pad-like closed solid footprint
  -> nearest candidate >= 1.6x closer than the next; no competing mark
  -> occurrence extents = closed footprint measured at the page scale

compare rotation-invariantly with 1 % / 15 mm tolerance
  -> equal -> completed check, no finding
  -> different -> one advisory foundation_type_consistency inquiry
```

The type mark and geometry select the pair; printed values are never used to
find or pair it. The claim is `scope=type_level`; the payload explicitly records
`physical_instance_identity=false` and
`printed_value_used_for_identity=false`, and the authority is
`advisory_type_level_foundation_drawing_coordination`. Competing footprints,
competing marks, a mark inside the footprint, non-pad strip/area types, missing
or mismatched project authority, ambiguous type definitions and rotated sheets
all fail closed.

Coverage `COVERAGE_VERSION` 1.15.0 exposes `foundation_pad_coverage`; the
contract `1.46.0`, both PDFs `1.5.20`, Results and the assistant `1.3.8`
report the completed checks, consistent/inconsistent counts, refusals and the
advisory authority. `RULE_SET_VERSION` 3.7.0; `INDEX_RULE_VERSION` 2.9.12 and
schema v18 are unchanged.

Real 116-sheet run: 6 type definitions (U2, U3, U6, U7, U8, U9), 34 plan
occurrences on 12 pages, 34 completed comparisons, 34 consistent, 0 different,
0 findings; U1/U4/U5/U10 and ambiguous/competing cases refuse. R-J2 direct cost
1.76 s and full 116-page detection 4.70 s. The 44-sheet archive and the
plumbing/electrical and structural/plumbing corpus cases have no foundation type
evidence and are explicitly not applicable. Breadth is PARTIAL; rotated sheets
are refused and the native Results screen was not exercised. See
`CONSTRUCTION_REVIEW_8_*.md`.

### 2a-9. Distinct issues, occurrence evidence and source roles (CONSTRUCTION REVIEW-9, 2026-11-09)

CR9 adds a **read-only presentation projection**, not a new rule or store:
`bim_engine/bulk_review.py` (`FINDING_ISSUE_GROUPING_VERSION` 1.0.0,
`SOURCE_DOCUMENT_ROLE_VERSION` 1.0.0). It turns the persisted findings into two
clearly separated products:

```
finding occurrence
  = one findings row + its finding_drawings/finding_evidence + review state

distinct issue
  = stable_hash(version, rule_id, category, project_or_source_scope,
                structured_subject)
  R-E2: identifier + sorted exact target page set
  R-E1: identifier + sorted page set
  R-J2: project number + foundation type mark
  other: stored deterministic group_key + source/target identifiers
  no structured subject: singleton
```

Message text is never an identity. Different rules, categories, projects,
target sets or revisions never merge. A single finding whose linked pages span
projects is a **mixed-scope singleton** and is never merged with a pure-project
group. The fixed 1,020 R-E2 rows in the real archive are 11 groups; R-E1 is 12
groups; the archive is 25 issues / 1,034 occurrences.

`build_document_roles` classifies every source file as individual drawing,
compiled/repeated candidate, multi-page document, unidentified or uncertain from
persisted page/identity overlap. It never excludes a file; the 47-page combined
report is a candidate because all 12 of its identities also occur in individual
PDFs.

`build_review_contract` carries `finding_issue_groups`, `issue_grouping`,
`counts.distinct_issue_groups`/`finding_occurrences`, per-finding `issue_key` and
`inventory.document_roles`; `CONTRACT_VERSION` **1.47.0**. `counts.total` remains
the raw finding count. Results renders issue cards with lazy bounded member
expansion and a separate flat toggle; management (`REPORT_VERSION` 1.5.21) and
detailed PDFs state both counts and the detailed report keeps a complete
occurrence index while showing one narrative per issue. The deterministic
assistant (`ASSISTANT_VERSION` 1.3.9) answers distinct/occurrences and names the
compiled-source caveat. No schema, rule set, comparator, OCR/VLM, provider,
scheduler or installer change is included. The apparent CR7 checkpoint mismatch
was a BOM artifact, not corruption.

### 2a-10. Architectural opening type-schedule coverage (CONSTRUCTION REVIEW-10, 2026-11-09)

CR10 adds one bounded architectural element-correspondence capability:
`bim_engine/opening_schedule.py` (`OPENING_SCHEDULE_VERSION` 1.0.0, rule `R-J3`,
category `opening_schedule_consistency`). It is **type-level, value-independent
documentary coordination**, not a measured-value comparison and not a
physical-instance claim.

```
schedule page
  printed door/window schedule title (title or drawing_type)
  + >= 2 distinct native H/G type marks
  + printed drawing number, non-filename identity

defined type
  identical printed mark (H = hurð/door, G = gluggi/window)
  in the schedule's drawing-number series (13-16 -> 13)

occurrence
  architectural plan/elevation/section (GRUNNMYND, ÚTLIT, GATMÁL, SNEIÐING,
  DEILI, plan/elevation/section/detail)
  + printed drawing number in the schedule's series
  + not a plumbing/electrical/ventilation/heating sheet

check
  referenced mark in defined set  -> completed, consistent
  referenced mark not defined     -> one advisory inquiry per occurrence,
                                     grouped by (series, mark)
```

The printed value is never used to select, pair or define a subject. The schedule
states fabricated/clear sizes while plans/elevations may state rough openings (CR11
verified a consistent +20 mm **observed difference**, not a documented
allowance), so dimensions are recorded
as reviewer evidence only and **never compared**. `D`/`V`/`W` type prefixes are
refused because CR8 established those marks as detail/view identifiers in the
available material. A plumbing legend that reuses `G1..G8` is excluded by the
view/discipline/series gates and recorded as a coverage limitation, never a
finding.

The rule reads only already-persisted native `text_spans` and
`drawing_identities`; it is registered in `ALL_RULES`, selected by the adaptive
plan on pages with H/G marks, and projected through
`analysis_coverage.opening_schedule_coverage` into the review contract, both PDFs,
Results coverage rows and the assistant. It adds no schema, comparator, provider,
OCR/VLM, scheduler, installer or evidence store. `RULE_SET_VERSION` 3.8.0,
`CONTRACT_VERSION` 1.48.0, `COVERAGE_VERSION` 1.16.0, `REPORT_VERSION` 1.5.22,
`ASSISTANT_VERSION` 1.3.10; `INDEX_RULE_VERSION` 2.9.12 and schema v18 are
unchanged (no re-index is required). CR11 later bumps
`OPENING_SCHEDULE_VERSION` to 1.0.1 and the other CR10 version numbers are
historical. The real 19-family case `USK23070155`
(schedule `13-16`, plans/elevations `13-01..13-13`) yields 1 schedule page, 11
defined types, 10 occurrence pages (11 pages including the schedule), 128
referenced marks, 128 defined, 0 undefined, and 2 plumbing pages correctly
excluded.

CR11 adds one bounded architectural property check:
`bim_engine/opening_property_consistency.py` (`OPENING_PROPERTY_VERSION` 1.0.0,
rule `R-J4`, category `opening_property_consistency`). It is **type-level
same-basis measured coordination**, not a documentary membership check and not a
physical-instance identity.

```
schedule page
  printed door/window schedule title + explicit fabrication-basis note
  (ÖLL MÁL ERU SMÍÐAMÁL / FABRICATION DIMENSION)

hole page
  printed GATMÁL / HOLE DIMENSION title

observation
  printed H/G type mark
  + closed native opening rectangle (outer overall frame, not a panel)
  + native width and height dimension texts
  + value / drawn edge agrees with a scale declared on the same page
  + native text + native vector + declared scale provenance

comparison
  same project + same series + same type mark + same property kind
  + SAME measurement basis (fabrication↔fabrication or hole↔hole)
  -> completed comparison (equal = no finding; different = one advisory inquiry)
  fabrication↔hole -> explicit incompatible-measurement-basis refusal
```

The schedule's own fabrication note and the elevation's `GATMÁL` title are
different engineering bases. The real 20 mm difference is recorded as a refused
basis pair, never as a tolerance, transformation, comparison or finding. No
documented conversion exists, so no transformation is applied. The source PDF is
read only for schedule/`GATMÁL` pages after SHA-256 verification because the
normal index does not persist zero-width hair outlines; no geometry/index row is
written. A missing registered SHA-256 now refuses the read
(`source_hash_unavailable`) before `fitz.open`.

**CR12 correction (2026-11-09).** A page is not two independent views merely
because it prints two scale cohorts. Readings of one type/property on one page
collapse to one representative; a value disagreement refuses the claim
(`same_page_disagreement`); the same-page comparison exception is removed. The
projection reports `distinct_claims`, `collapsed_duplicates`,
`incompatible_basis_pairs` and `incompatible_basis_claims` separately. The
preserved real 75-page run gives **2 completed checks / 2 distinct claims**
(2 consistent, 0 different), 12 collapsed duplicates, 8 raw basis refusal pairs
and 4 distinct incompatible-basis claims. The two families are selected by
printed native project origin (never OCR/fused scope) and, when absent, by the
drawing series. The existing `skill_dimension.compare_dimension_pairs` and
findings lifecycle are reused. `analysis_coverage.opening_property_coverage` is
projected into the review contract, both PDFs and the assistant.
`RULE_SET_VERSION` **3.10.0**, `CONTRACT_VERSION` **1.50.0**,
`COVERAGE_VERSION` **1.18.0**, `REPORT_VERSION` **1.5.24**,
`ASSISTANT_VERSION` **1.3.12**, `OPENING_PROPERTY_VERSION` **1.0.1**;
`INDEX_RULE_VERSION` 2.9.12 and schema v18 unchanged.

### 2b. Offline Core 2R concurrency and truthfulness (2026-10-26)

- The V2 deterministic orchestrator may run independent requirements
  concurrently (`--max-concurrency`, desktop default 8). Each worker opens its
  own short-lived `Database.open_worker` connection; the main connection never
  crosses a thread boundary. Pause/Stop is observed on the main thread at
  dependency-wave boundaries. A worker cancellation check never reads the
  durable ledger. No `check_same_thread=False` workaround is used.
- The review contract reconciles the analysis-mode outcome with the durable V2
  ledger. A failed/stopped pass cannot decay into "not started"; a terminal
  ledger state overrides a stale paused/running event. Execution status,
  engineering coverage and work disposition are separate projections.
  Page-labelled limitations count unique page identities; individual limitation
  events are reported separately.
- The contract re-hashes every registered source file against the run's recorded
  SHA-256. A changed, missing, replaced or unreadable source marks affected
  comparisons/findings stale, preserves the human review as historical, blocks
  current-confirmed PDF export, and surfaces an Icelandic warning in Results and
  the PDF. The run's own page/file index supplies the targeted dependency set;
  an unprovable dependency is conservatively invalidated.
- A V1 visual exception is durably persisted as failed; an operator stop and an
  unexpected disappearance are distinct resumable statuses (`stopped`,
  `interrupted`). A background startup hook reconciles an observed running record
  only when it has claimed running tasks, no owning shell job, and a durable
  activity timestamp older than two minutes.

### 2c. CORE 3A same-sheet cross-view comparison (2026-10-26)

`cross_view_comparison.py` is a bounded adapter over the existing persisted
evidence. It does not add a comparator, evidence store or finding lifecycle.
When one sheet has two **closed-frame views** with printed headings and explicit,
compatible scale declarations, and each view contains a validated, admitted
S-mark chain for the **same explicit mark, element class, property and
direction**, the two view-scoped readings are projected through
`skill_dimension.native_tagged_dimension_observations` and compared by the same
`skill_dimension.compare_dimension_pairs` comparator. The comparator accepts a
same-page pair only when the exact `(page_uid, view_key)` pair is independently
admitted; its default behaviour still refuses every same-page pair.

Admission is fail-closed: the chain's tag bbox and footprint must both be fully
inside the same closed frame; the view must have a printed heading and an
explicit applicable scale; the chain's own printed scale must be one of them;
both views' applicable scales must agree; exactly one reading per view and
subject is required; and the subject must remain type-level. Missing or
ambiguous view membership, a boundary-crossing footprint, differing scales, a
same-view disagreement or more than one reading per view is a persisted refusal,
not a finding. A view reference is deliberately **not** used as subject identity:
a navigation callout does not prove that two dimensions describe the same
engineering type.

The pass runs inside the ordinary V1 native comparison container
(`v1_cross_view`, `same_sheet_distinct_views`), writes the existing
`visual_comparisons` rows and materialises advisory findings through the existing
`visual_findings`/fingerprint lifecycle. The contract exposes the cross-view
counts under `native_dimension_comparison`; a cross-view refusal makes
`engineering_complete` false. The view-reference property gate remains closed:
the note-based cross-view route still lacks a value-independent source-view
subject binding. V2 remains native-equivalent and does not independently
materialise tagged-chain claims (see
`CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`).

**CORE 3A-R correction (2026-10-26).** Pair evidence is persisted in anchor
order for a stable fingerprint, but the read path now orients it to the actual
comparator `(source, target)` pair before building the comparison, finding,
contract item or PDF block. View identity, chain key, coordinates and applied
scale move together; a view-key or chain-key mismatch yields no claim. Rejected
same-mark chains are not silently absent: `chain_view_membership` resolves the
closed-frame view of a quarantined candidate without admitting it, and
`_note_quarantined_candidates` records one
`quarantined_cross_view_candidate` limitation per `(mark, property,
validation_status)`. Those limitations make the stored and projected coverage
partial and add explicit limitation text; they never produce a comparison or
finding. A rejected duplicate of an admitted reading and an annotation present in
only one view do not limit coverage. The contract exposes distinct views, view
pairs and property comparisons separately (see
`CORE3AR_CORRECTION_AND_VALIDATION.md`).

**CORE 3A-F failure propagation (2026-10-26).** A completed page-level pass is
not sufficient evidence that the same-sheet cross-view pass completed. The
persisted `cross_view_status` is authoritative through one helper
(`cross_view_engineering_gap`): `completed` and `not_applicable` are neutral,
a missing key is a neutral legacy report, and any explicit
`failed`/`stopped`/`interrupted`/other lifecycle value is an engineering gap.
The native report's `engineering_complete`/`cross_view_limited`, the detection
rule-completeness calculation and `review_contract._engineering_coverage` all
consume it, so `analysis_coverage.overall_status` becomes
`partially_analyzed`, `engineering_rules` becomes `partial`, and explicit
limitation/note text is emitted. Results keeps the comparison stage visible
(`Mistókst`, or partial stopped/interrupted copy) and never shows the overall
done stage as `Lokið` while that stage is failed/partial. The management
coverage label and the detailed `V1 gerðarstigur — þekja` row also fail closed.
Existing comparisons, findings and accepted reviews are preserved; the failure
does not fabricate a finding or downgrade the run's execution status. A
completed V2 pass does not repair the gap. See
`CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`.

### 2d. GENERALIZATION-4B native view segmentation (2026-11-07)

The view layer historically derived views only from printed scale declarations
and closed drawing frames. On a sheet with several independently drawn sections
that share one printed scale, identical declarations collapsed the whole page
into one `page_scope_single_declaration` view and every dimension inherited the
same view. The new bounded layer is:

- `bim_engine/view_segmentation.py` (`VIEW_SEGMENTATION_VERSION` 1.0.0):
  connected native vector components (8 pt endpoint tolerance) after a
  conservative page-border/title-block/notes exclusion; major components
  (≥ 24 primitives) seed views; a smaller component wholly inside a larger
  drawing group inherits it; a component wholly above a heading receives a
  400 pt reading-order penalty so a lower heading cannot absorb the drawing
  above it; region = assigned components + printed anchor;
- `bim_engine/drawing_views.py` (`VIEW_DETECTION_VERSION` 1.3.0): the layer is
  attempted only when a page has one shared denominator and at least two
  spatially distinct printed view headings. A real closed frame containing a
  heading remains `closed_frame`; only open views become `geometry_cluster`.
  Ambiguity, a missing heading match, or competing overlapping regions returns
  `insufficient_evidence`/`ambiguous` and the page keeps its previous
  representation;
- membership authority: `geometry_cluster_containment` or
  `geometry_cluster_proximity` (≤ 30 pt and ≥ 60 pt closer than the next view);
  a label in the printed gutter is `ambiguous_view_boundary`/`unknown` with no
  applicable scale — it is never awarded to the nearest view. Scale authority is
  the view's own printed declaration (`view_declaration`);
- provenance stays in the existing `drawing_views.evidence_json`: segmentation
  version/status/reason/parameters, cluster id, component counts and region
  basis. No schema or comparison path changed.

`INDEX_RULE_VERSION` and `DIMENSION_ANNOTATION_VERSION` are unchanged, so
existing indexed runs are not silently reinterpreted. CORE 3A still requires
`region_basis=closed_frame`; the new open-view basis never enters that
comparison path. See `GENERALIZATION_4B_VIEW_SEGMENTATION_ACCEPTANCE.md`.

### 2e. GENERALIZATION-4C termination-grounded subject binding (2026-11-07)

G4B answered *which view* a printed dimension belongs to. G4C records *what the
dimension geometrically measures*, independently of the printed value:

- `bim_engine/dimension_subject_binding.py` (`SUBJECT_BINDING_VERSION` 1.0.0,
  `EVIDENCE_STAGE_VERSION` 1.0.0) classifies every annotation into explicit
  stages A–G: printed value, line + two terminations, view-local scale
  membership, measured geometric span, value-independent engineering
  property/subject, cross-view correspondence and comparison admission. A
  qualified stage D does **not** imply E, F or G.
- The subject identity is a SHA-256 over page, view, coordinate frame,
  orientation, termination-bounded boundaries and the denominator. The printed
  value, text position and annotation key are deliberately absent, so the same
  geometric span can be recognised when a producer prints a different value
  against it. A second scale-consistent boundary pair for the same value is a
  persisted competing span and refuses stage D.
- The evidence is additive in the existing
  `dimension_annotations.evidence_json`; no table, migration, result store or
  comparison writer was added. `DIMENSION_ANNOTATION_VERSION` is 2.11.0;
  `INDEX_RULE_VERSION` 2.9.7 and schema v18 are unchanged.
- A label that G4B left unresolved may be attributed from the measured dimension
  line: both termination anchors, or both extension-line far endpoints, must lie
  inside exactly one `geometry_cluster` view; a crossing grid/extension stroke
  makes the boundary two-sided and refuses; the candidates are recomputed with
  that view's scale and re-verified. A valid explicit view relationship is never
  overridden.
- Generic geometry never becomes wall/beam/column/opening. Only an existing
  value-independent printed mark/profile/view-heading subject can reach stage E;
  a value-paired size note is preserved but marked value-dependent. Cross-view
  correspondence (F) and comparison admission (G) remain withheld without an
  admitted transform/reference.

See `GENERALIZATION_4C_SUBJECT_BINDING_ACCEPTANCE.md` and
`GENERALIZATION_4C_SUBJECT_EVIDENCE.json`.

### 2f. GENERALIZATION-4D leader-connected component semantics (2026-11-07)

G4D extends the stage-D geometric span with one explicit, value-independent
stage-E rule, without a new parser, semantic database or comparator:

- A printed label is eligible only when it is an explicit dimension-bearing
  designation: a standard structural profile size (`RHS 70x70x4`, `UNP 160`) or
  a material/thickness declaration (`Flatstál t=6mm`). Arbitrary text, a
  dimension value, a view heading and free prose never match.
- The label must be connected by a real native solid leader to the **exact**
  closed footprint that the stage-D dimension already measures. The leader must
  not cross through the footprint to a component behind it. Two different
  designations reaching one footprint are an explicit ambiguity, never a
  nearest-wins choice. The 160 pt label-distance bound is a performance guard,
  not a semantic admission.
- The raw label is preserved; identity is `COMPONENT:<view>:<LABEL>` with scope
  `view_component_designation`, type-level within one view. The property is
  `component_extent_along_annotation_axis`; direction is part of the identity
  key. `comparison_eligible` and `comparison_admitted` remain false.
- The evidence layer also requires both termination anchors to bound the
  recorded stage-D span (1.0 pt) and fails closed with
  `recorded_terminations_do_not_bound_the_recorded_span`. Termination selection
  ranks an extension line by its own anchor coordinate before the old
  centre/length tie-break.
- Stage F is prepared but not admitted: a stage-E subject carries
  `cross_view_correspondence.status=withheld_no_validated_view_relationship`
  with the missing independent evidence. A shared label or equal value is never
  correspondence. The G4A duplicate-submission comparison path is unchanged.
  (GENERALIZATION-4E later adds the printed local callout view relationship; see
  §4.1b. The G4D stage-E subject itself remains comparison-ineligible.)
- `DIMENSION_ANNOTATION_VERSION` 2.12.0, `SUBJECT_BINDING_VERSION` 1.1.0,
  `EVIDENCE_STAGE_VERSION` 1.1.0, `INDEX_RULE_VERSION` 2.9.8; schema v18 and
  contract 1.34.0 unchanged. The mutable Phase 5H/5I registry was re-baselined.

See `GENERALIZATION_4D_SEMANTIC_BINDING_ACCEPTANCE.md` and
`GENERALIZATION_4D_SEMANTIC_EVIDENCE.json`.

### 2g. GENERALIZATION-4H authority audit and review coverage (2026-11-07)

G4H is an audit-and-presentation slice; it adds no comparator, finding route,
schema, provider, OCR/VLM path, scheduler or second evidence store.

- **Printed-base authority.** The G4G cross-drawing revision distinction is
  accepted only when both `drawing_identities` sides carry proven native/fused
  printed authority (`evidence_json.identifier_authority == "native_printed"`).
  A filename-only, OCR-only or legacy identity is `unknown`, so a revision
  difference still refuses the link. Same-revision navigation is unchanged.
  `VIEW_REFERENCE_VERSION` is `view-reference/1.5.0`.
- **Drawing-set review classification.** An admitted link between two different
  proven printed drawings is navigation evidence, not a revision-authority
  conflict. Only a refused same-base or unknown-base mismatch keeps
  `revision_authority_unresolved`. `DRAWING_SET_REVIEW_VERSION` is
  `drawing-set-review/1.1.0`.
- **Coverage projection.** `analysis_coverage.engineering_evidence` additively
  counts the persisted task statuses (`supported`/`ambiguous`/`observed`/
  `refused`/`partial`), qualified stage-D-or-higher spans and stage-E subjects,
  and pages with a qualified geometric span. `COVERAGE_VERSION` is 1.8.0.
- **Comparison accounting.** `comparisons.by_current_scope`,
  `by_current_authority` and `distinct_current_claims` distinguish page-pair
  records from page-independent engineering claims. A type-level record remains
  `scope=type_level` and is never presented as a physical-instance agreement.
  `CONTRACT_VERSION` is 1.37.0.
- **Presentation.** Results and both reports state the zero-findings-is-not-clean
  limitation, the distinct-claim and type-level scope, the why-not-more
  breakdown and navigation-only reference counts. `REPORT_VERSION` is 1.5.11.
  Schema v18, `INDEX_RULE_VERSION` 2.9.10 and all comparison admission are
  unchanged.

See `GENERALIZATION_4H_AUTHORITY_AUDIT.md`,
`GENERALIZATION_4H_REVIEW_COVERAGE.md` and
`GENERALIZATION_4H_DRAFTER_QUALIFICATION.md`.

### 2h. ADAPTIVE ENGINE-2A generalized measurement subject (2026-11-08)

ADAPTIVE ENGINE-2A adds one reusable, value-independent **measurement-subject**
representation and one non-rectangular subject class. It adds no comparator,
finding route, schema, provider, OCR/VLM path, scheduler or second evidence store.

- **Representation.** `bim_engine/measurement_subject.py`
  (`MEASUREMENT_SUBJECT_VERSION` 1.0.0) builds a class-extensible payload with
  subject class, identifier, explicit property meaning, direction, identity
  scope, deterministic identity key, native evidence, competing candidates,
  admission/refusal reason and an explicit comparison-authority block.
- **Grid-axis span.** The first class is `grid_axis_span`, property
  `grid_span_length`, identity scope `page_grid_axis_pair`. Its identity is a
  stable hash of page uid, page-scoped grid-system id, displayed orientation,
  border edge, axis families and the canonical axis pair. The printed value is
  documentary and is absent from the identity.
- **Evidence reuse.** The class consumes the existing read-only CORE-Q10
  `bim_engine/grid_axes.py` classifier (two printed axes, two unique native grid
  lines, a crossing dimension line, explicit mm scale and 0.1 % agreement) and
  the existing A–G builder in `dimension_subject_binding.py`. Stage D must already
  be qualified; stage E is admitted only then; stage F remains withheld
  (`withheld_grid_axis_cross_page_identity_not_established`); stage G is false.
- **Competing evidence.** An existing explicit element subject is never displaced;
  the grid candidate is recorded as `withheld_competing_explicit_subject`.
  Inset/face, ambiguous axis, ambiguous geometry and insufficient scale are
  preserved as withheld evidence with their exact reasons. A non-grid or
  non-native value creates no grid subject.
- **Production path.** `indexing.index_page` runs the classifier after annotation
  persistence, reusing the already-decoded geometry, and re-persists the enriched
  `dimension_annotations.evidence_json` on the same rows. The comparator still
  consumes only its existing evidence; no grid subject is compared.
- **Coverage/presentation.** `analysis_coverage.measurement_subject_coverage`
  additively reports class counts, qualified observations, distinct identities,
  withheld observations/reasons and the comparison-authority gap.
  `COVERAGE_VERSION` is 1.10.0, `CONTRACT_VERSION` 1.39.0 and
  `REPORT_VERSION` 1.5.13; Results and both PDFs name the grid subjects and state
  that no comparison is recorded.
- **Versions/boundaries.** `DIMENSION_ANNOTATION_VERSION` 2.15.0,
  `INDEX_RULE_VERSION` 2.9.11, `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION`
  1.4.0, `ASSISTANT_VERSION` 1.3.1. Schema v18, `RULE_SET_VERSION` 3.3.0,
  `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0 and the comparator are unchanged.
  The identity is type-level and page-scoped; it is not a physical grid line and
  is not cross-drawing correspondence.

See `ADAPTIVE_ENGINE_2A_DESIGN.md` and
`ADAPTIVE_ENGINE_2A_REAL_WORLD_EVALUATION.md`.

### 2i. CONSTRUCTION REVIEW-17 native feature-span subject (2026-11-09)

CONSTRUCTION REVIEW-17 adds a second measurement-subject class,
`feature_span`, for a supported native linear dimension that has **no**
closed-footprint association. It adds no building-element classifier, comparator,
finding route, schema, provider, OCR/VLM path, scheduler or second evidence store.

- **Reconstruction.** `bim_engine/measurement_subject.py`
  (`FEATURE_SPAN_SUBJECT_VERSION` 1.0.0, `MEASUREMENT_SUBJECT_VERSION` 1.1.0)
  collects native strokes perpendicular to the dimension line at each measured
  boundary (`FEATURE_COORD_TOLERANCE_PT = 1.0`), merges collinear strokes
  (`FEATURE_MERGE_GAP_PT = 6.0`), excludes every annotation's dimension-apparatus
  stroke path on the page, and qualifies a run with length ≥ 20 pt (reach ≤ 60 pt).
  It admits only when **exactly one** independent run meets each boundary. A run
  spanning the dimension-line coordinate has distance 0.
- **Identity.** `page_feature_pair` scope; stable hash of page, view, coordinate
  orientation, the two measured boundaries, the two reconstructed feature extents
  and the scale denominator. **The printed value is absent**; `value_independent`
  is true and `value_used_for_identity` is false.
- **Meaning and authority.** Property `feature_to_feature_spacing`, meaning "the
  distance between the two native feature lines at the measured boundaries"; it is
  a *geometric* subject and deliberately asserts no wall/opening/duct class.
  `comparison.admitted = false`, no `visual_comparison` and no `visual_finding`.
  Cross-view/cross-page identity is `not_established`.
- **Stage model.** Stage E is reached only when stage D is qualified; the feature
  candidate is withheld otherwise. An existing value-independent element subject
  wins; the feature candidate is then `competing_measurement_subjects`.
- **Production path.** `indexing.index_page` builds one `SpatialIndex` per page and
  shares it with the grid pass, computes feature candidates, merges grid candidates
  with precedence, and re-persists the enriched evidence. Failure is recorded and
  never breaks indexing.
- **Imperial arithmetic.** The existing R-J1 chain and R-I1 duplicate-extent
  checks accept CR16's exact normalised `explicit_imperial_value_notation`
  (`RULE_SET_VERSION` 3.11.0); thresholds, chain structure and severity are
  unchanged.
- **Versions.** `DIMENSION_ANNOTATION_VERSION` 2.18.0, `INDEX_RULE_VERSION` 2.9.15,
  `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.5.0, `COVERAGE_VERSION`
  1.19.0, `CONTRACT_VERSION` 1.51.0, `REPORT_VERSION` 1.5.25,
  `ASSISTANT_VERSION` 1.3.13. Schema v18, the comparator, candidate-line selection
  and `NATIVE_DIMENSION_COMPARISON_VERSION` 1.18.0 are unchanged.
- **Real evidence.** WCU 49 pages: 132 admitted / 72 withheld, 132 distinct
  identities, 0 comparisons, findings unchanged; R-J1 completes 8 imperial chains,
  all consistent exact. Metric `case-USK24030047`: 11 admitted, annotation
  status/association row-identical, 0 comparisons. Evaluation is non-blind.

See `CONSTRUCTION_REVIEW_17_SUBJECT_BINDING_IMPLEMENTATION.md` and
`CONSTRUCTION_REVIEW_17_REAL_WORLD_EVALUATION.md`.

### 2j. CONSTRUCTION REVIEW-18 value-independent candidate geometry (2026-11-09)

CR17's serialized `feature_span` identity excludes the printed value, but the
annotation producer's candidate line is selected with a scale-agreement score
and its termination correction is gated on the printed value. A byte-identical
WCU A/B showed that changing only the number can select another real parallel
line with different boundaries. CR18 therefore separates the **annotation
association** from the **value-independent subject claim**:

- `dimension_annotations.evidence_json` gains `candidate_selection`: basis,
  `geometry_stable`, the plausible extents (two real terminations), the selected
  and value-preferred line/boundaries, and the reconstruction stability. A line
  group with two viable extents is marked unstable.
- `feature_span_subject` admits only when every plausible line measures the same
  extent; otherwise it returns `admission="withheld"` with
  `annotation_geometry_selection_value_dependent` and no identifier. It never
  writes a comparison or finding.
- The annotation keeps its established value-validated line, status and
  boundaries. Downstream consumers (R-J1, R-I1, R-J2–R-J4) are unchanged and do
  not claim value independence from this record.
- Coverage exposes the withheld reason; `REPORT_VERSION` 1.5.26 adds the
  feature-span class, withheld count and value-dependent count to both PDFs with
  the explicit non-building-element statement.
- Versions: `DIMENSION_ANNOTATION_VERSION` 2.19.0, `INDEX_RULE_VERSION` 2.9.16,
  `FEATURE_SPAN_SUBJECT_VERSION` 1.1.0, `MEASUREMENT_SUBJECT_VERSION` 1.2.0;
  schema v18, `CONTRACT_VERSION` 1.51.0, `COVERAGE_VERSION` 1.19.0 and the
  comparator are unchanged.
- Real WCU A/B: 1,073 annotations / 244 supported with **zero** geometry
  changes; feature subjects 132 → 111, withheld 72 → 94 (26 value-dependent),
  subjects 171 → 150; 0 comparisons/findings.

See `CONSTRUCTION_REVIEW_18_VALUE_INDEPENDENCE_AUDIT.md` and
`CONSTRUCTION_REVIEW_18_IMPLEMENTATION_AND_TESTING.md`.

### 2k. CONSTRUCTION REVIEW-19 geometry-first correspondence (2026-11-09/10)

CR18 protected a subject when the value could select a different extent, but the
selection itself remained value-influenced. CR19 separates the two operations
inside the existing annotation owner:

- **Operation A — geometric correspondence.** `_geometry_first_correspondence`
  uses only the text bbox/reading direction, the candidate extent, the two real
  terminations and the termination anchors. A candidate qualifies only when the
  text centre is inside the extent, the extent midpoint lies under the printed
  text box, the line is on the text's reading/baseline side, the reconstruction
  is stable, and it beats every competing *different* extent by a clear alignment
  margin. The anchored span never exceeds the drawn stroke span. No printed value
  participates.
- **Operation B — corroboration.** The printed value is compared with the
  independently fixed spans; `measurement_corroboration` records
  `corroborated`/`contradicted`/`no_declared_scale` and both values. A
  contradiction is an advisory evidence state, not a finding.
- **Selection.** The geometry-first candidate replaces the value-validated
  candidate only when CR18 found competing plausible extents and the cue is
  decisive. The original value-preferred line/boundaries remain in
  `candidate_selection`; `geometry_first_applied` records the override.
- **Stage D/E.** `dimension_subject_binding` may qualify stage D from a
  geometry-first correspondence without value agreement; a contradictory value
  does not delete the subject. The subject identity remains the value-free
  geometric key. `feature_span_subject` admits when `geometry_stable` is true or
  `geometry_first_applied` is true.
- **Coverage/report.** `annotations_geometry_first_qualified`,
  `annotations_geometry_first_applied` and `annotations_scale_contradicted` are
  additive coverage counters; both PDFs state the recovered and contradiction
  counts. `CONTRACT_VERSION` 1.52.0, `COVERAGE_VERSION` 1.20.0,
  `REPORT_VERSION` 1.5.27.
- **Versions:** `GEOMETRY_CORRESPONDENCE_VERSION` 1.0.0,
  `DIMENSION_ANNOTATION_VERSION` 2.20.0, `INDEX_RULE_VERSION` 2.9.17,
  `FEATURE_SPAN_SUBJECT_VERSION` 1.2.0, `MEASUREMENT_SUBJECT_VERSION` 1.3.0;
  schema v18, `RULE_SET_VERSION` 3.11.0, `ASSISTANT_VERSION` 1.3.13 and the
  comparator are unchanged.
- **Real WCU A/B:** 1,073 annotations / 244 supported unchanged, 9 annotation
  rows changed, 111 → 129 subjects, 0 lost, 18 recovered, 26 → 8 value-dependent
  withheld, 0 comparisons, 3 findings.

See `CONSTRUCTION_REVIEW_19_GEOMETRY_INDEPENDENCE.md` and
`CONSTRUCTION_REVIEW_19_IMPLEMENTATION_AND_TESTING.md`.

### 2l. CONSTRUCTION REVIEW-20 comparison invocation and page provenance (2026-11-10)

CR20 did not add a comparison engine. It connected two existing components:

- **Normal-review invocation.** `jobs.rs::pipeline_args` added
  `--native-dimension-comparison` only for the `offline_full_review` profile.
  The ordinary V1 `heild` detect step now also adds it; a V2 `detect` step and
  the `grunn` steps are unchanged. The result is the same existing
  `run_native_dimension_comparison` pass, not a second pipeline.
- **Page-level provenance.** `_general_annotation_subjects` now returns the
  admitted subject pairs, the CORE-Q7 validated relationship payload and a
  separate page relationship payload. `_page_relationship_evidence` reads the
  persisted `relationship_edges` (printed reference/callout/shared element mark)
  and `_comparison_record` persists it as
  `deterministic_json.page_relationship`. The payload states the edge type,
  basis, confidence, resolution, reference type, target identifier, edge
  orientation and evidence. It always sets
  `view_relationship_established=false`,
  `physical_instance_correspondence=false` and
  `value_used_for_correspondence=false`. The CORE-Q7 `relationship` block is
  unchanged: a page-level mention is not a view-to-view relationship.
- **Contract.** `review_contract.py` exposes `page_relationship` on the
  comparison item; `CONTRACT_VERSION` 1.53.0.
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.19.0.
- **Verification.** The V2 local UI full review with `BIM_V2_DEV=1` produces the
  same 18 comparisons as the CLI on the 44-sheet set; a V2-disabled project
  falls back to `grunn` with 0 comparisons. The model-derived ARCH/STRUCT pair
  produces one type-level equal comparison and the expected mutation/refusal
  results. Real WCU remains 0 comparisons because it has no value-independent
  target subject.

See `CONSTRUCTION_REVIEW_20_IMPLEMENTATION_AND_TESTING.md` and
`CONSTRUCTION_REVIEW_20_CORRESPONDENCE_AUDIT.md`.

### 2l-1. Desktop interface language (EV-15A, 2026-11-15)

The desktop interface has two languages: Icelandic (default) and English. The
language is not an engine concern and no engine version, schema or report
version changes with it.

- **Storage.** The persisted preference is the existing `locale` settings field
  (`"is"` / `"en"`), saved through `saveSettings`. Rust `save_user` validates it
  with `valid_locale` and keeps the stored value for anything else; a missing,
  empty or invalid value loads as `is`. There is no second storage location and
  no `localStorage` entry.
- **Language module.** `desktop/src/lang.ts` holds `type Lang`, `normalizeLang`
  (only exactly `"en"` is English), `getLang`, `setLang` and `onLangChange`.
  `setLang` also sets `document.documentElement.lang`. `main.ts` reads the
  persisted locale before the first render, so the first paint is already in the
  chosen language.
- **Dictionaries.** `i18n.ts` keeps the Icelandic table (the source of truth) and
  exports `t()` (active language, falling back to Icelandic and then the key),
  `tIs()` (always Icelandic) and `vocab()` (active language, unmapped values
  render the localized "unknown" label, never a raw identifier). The English
  table is the separate `i18n_en.ts`, so source-scanning tests of `i18n.ts` stay
  valid. `presentation.ts` selects `presentation_en.json` or the unchanged
  `presentation_is.json` at call time; both have the same structure.
- **What stays Icelandic.** Any text that is persisted or sent to the engine uses
  `tIs`: the previous-decision confirmation note (including its status label and
  date), the assistant's suggested questions and follow-up questions (the text
  that is sent; a suggestion chip's visible label follows the interface
  language), and the report's `generated_by`. Findings, coverage sentences, both
  PDF reports, the assistant's answers, bridge errors and engine values stay
  Icelandic in this release (EV-15B).
  **Successor note (EV-15B-5, 2026-11-16, source for 0.10.1, unreleased):** the sentence above
  describes 0.10.0. In 0.10.1 findings, coverage sentences, both PDF reports, the assistant's
  answers/questions and the English engine values are shown in English when the interface is
  English: `desktop/src/engine_text.ts` picks the engine's `*_en` sibling (typed by
  `SiblingBase<T>`) and falls back to the Icelandic `*_is` text when no English was stored, never
  translating in the desktop; Results counts such findings from the contract's `english_text` and
  Review hints at them. What is persisted or sent to the engine (review notes, bulk reasons,
  the selected-record context) still uses `tIs`/`*_is`; the report's `generated_by` (printed only, never stored) follows the interface language since the EV-15B-6 native check. English dates drop the
  Icelandic ordinal dot (`formatDate*`); the persisted `formatDateIcelandic` form never changes.
- **Switching.** The Settings control flushes a pending review draft through
  `flushPendingReviewDraft()`, saves the locale, applies the language and reloads
  the window. The shell DOM is built once and has no live re-render path (and no
  module-scope `t()` values exist), so a reload is the honest mechanism; the
  draft flush runs first, so a failed flush has saved nothing. EV-15A-F adds two
  guards in the pure `desktop/src/language_switch.ts`: a language click on a
  drawer with unsaved input (a changed path or a typed API key, read for
  dirtiness only) shows an in-place notice and switches only on an explicit
  "Skipta samt"/"Switch anyway"; and a failed draft flush or a failed locale save
  aborts the switch, leaving the running and persisted language unchanged.
- **Formatting.** `format.ts` follows the active language for thousands/decimal
  separators, month names and the date-time connector; the Icelandic output is
  byte-identical to the pre-EV-15A behaviour. `formatDateIcelandic` is used for
  persisted text.
- **Not translated in this release.** `views/pilot.ts` (qualification build),
  `views/v2dev.ts` (DEV runtime) and `demo.ts` (browser demo) are not reachable in
  the installed release and keep their Icelandic text.

## 3. Persistence (SQLite)

- One SQLite database per project, opened in **WAL** mode with a busy timeout,
  so concurrent workers wait rather than fail.
- **Version-driven, additive migrations.** `_SCHEMA_V1_SQL … _SCHEMA_V18_SQL` in
  `bim_engine/storage.py`; `Database.init_schema()` builds a fresh database at
  the current version or applies ordered, non-destructive migrations
  (`Database._migrate`). Every migration step and the version stamp commit in a
  single transaction; `ALTER TABLE ADD COLUMN` statements already present are
  skipped, so a partially migrated file is repaired rather than failing.
- **Verified pre-migration backup.** Before an existing file database is
  migrated, `Database._migrate` writes a consistent copy through SQLite's backup
  API (or `VACUUM INTO` when the API is unavailable) to
  `<dbfilename>.pre-v<from>-<UTC yyyymmddThhmmssZ>.bak` beside it. It verifies
  `integrity_check`, the source `user_version`, the table-name set and every
  table's row count, and only then applies DDL. Insufficient free space
  (under 1.2× the logical database size), a failed copy or a failed verification
  aborts with `BackupError` and leaves the original database byte-identical and
  unmigrated. The copy is taken under the same `BEGIN IMMEDIATE` lock as the
  migration, so a concurrent opener that loses the race creates no second backup
  and applies no DDL. At most the three newest backups for that exact filename
  are retained; an existing backup name is never overwritten.
- Reads of historical data use `Database.open_readonly` (no WAL, no DDL), so a
  read can never migrate or rewrite a database.
- No migration ever drops, rewrites or reinterprets an existing row.

Current schema version: **18** (`bim_engine/constants.py: SCHEMA_VERSION`).

Key tables: `source_files`, `pages`, `text_spans` (Phase 1);
`drawing_identities`, `markers`, `"references"`, `reference_candidates`,
`relationship_nodes`, `relationship_edges` (Phase 2); `findings`,
`rule_evaluations`, `review_events` (Phase 3/5C); `page_geometry`,
`dimension_chains` and `dimension_candidates` (v10/v11 native element-bound
dimension geometry and candidate audit); `dimension_annotations` (v12 general
printed-dimension annotation evidence) and `drawing_views` (v13 grounded
view/scale declarations; annotation rows carry the chosen view, applicable
scales, scale authority, unit status and notation/property status); `visual_runs`,
`visual_tasks`, `visual_observations`, `visual_comparisons`, `visual_findings`,
`visual_skill_runs`, `visual_usage` (Phase 4–8); the isolated v14–v18
`ocr_runs`, `ocr_regions`, `ocr_lines`, `ocr_hypotheses`, `ocr_cache`,
`analysis_completeness` and `analysis_run_completeness` tables (Stage 1 offline
OCR foundation plus Stage 3 remediation; source full review can enable it, the
installed frozen build remains fail-closed); and v18 `run_inputs`,
`run_input_pages` (Offline Core 2 occurrence-level input accountability, mapped
onto the existing shared `run_pages` evidence). Historical pre-v18 runs keep no
occurrence rows and are projected through an explicit legacy fallback.

## 4. Drawing relationship graph

Built deterministically by `bim_engine/reconcile.py` from stored evidence:

- nodes: `page`, `drawing_identity`, `marker`, `reference_target`;
- edges: `drawing_references_drawing` (callout), `drawing_mentions_drawing`
  (note/body), `marker_points_to_drawing`, `marker_belongs_to_drawing`,
  `identity_of_page`, `drawing_self_reference`, and `shared_element_mark`.

`shared_element_mark` is created only from validated native
`dimension_chains`: two drawings carry the same explicit element mark (for
example column type `S2`) with a geometrically bound cross-section reading. The
element class is confirmed by the printed note `Steyptar súlur S1 til S11 …`, not
merely assumed from the `S` glyph. It is a **type-level** relationship and
authorises only the marked element/property; the routing decision carries that
subject allow-list so an unrelated shared general note on the same pair is never
compared. It is not evidence that two physical instances are the same object.

Reference resolution is a pure function of the stored evidence and is
order-independent (`graph_signature`). A resolved target is only reached from an
explicit identity match or a compatible-parts match; anything partial is
`insufficient`/`ambiguous` (recorded with candidates), never auto-confirmed.
A number match alone never becomes a `confirmed` edge.

### 4.1 View-level printed references (Phase 20)

`bim_engine/view_references.py` extends the same graph with `drawing_view` nodes
and `view_references_view` edges. The edge type is **not** in
`RELATIONSHIP_EDGE_TYPES`; it is view-level navigation/context evidence and cannot
enter the page-level comparison scheduler.

An admitted link requires all of:

1. the printed drawing identifier resolves to one target page (existing
   `"references"` evidence);
2. the source callout is assigned to a grounded source view (page-scope or a
   closed frame containing it, or a uniquely nearest printed declaration anchor
   with a clear margin — never a distance-only guess);
3. the printed callout label equals the *complete* printed target-view heading
   label, with only an optional generic view-kind suffix such as `SNIÐ`. Dotted
   and hyphenated labels are not split, generic words are not identities, and a
   cross-reference-list mention does not admit a view;
4. the link is not the source view itself.

Ambiguous target drawings/views and unresolved source views remain explicit
refusal records with candidates and reasons; they never become edges. Reciprocal
view/page references are recorded as corroboration but never upgrade a link to
engineering instance identity. Target type-level printed subjects may be shown as
context; a property comparison has a separate, stricter gate (matched subject
signature, independently supported source property, explicit equal revisions and
identical explicit units) and Phase 20 writes **no** comparison record.

The read-only DEV inspector (`read_view_references` → bridge `view-references`)
returns the admitted links and bounded refusal summary; the installed production
shell refuses the command. See `PHASE20_VIEW_REFERENCES_REPORT_2026-10-18.md`.

**CORE-Q5 scope constraint (2026-11-01).** The same stored links are now read
(read-only, no new edge type or schema) by the V1 native comparison as a *scope
constraint* on cross-drawing page-pair candidates. When two pages carry different
printed title-block identifiers and the only graph relation between them is
printed drawing callouts, a general-annotation subject comparison is admitted
only if an admitted callout resolves to exactly one target view and the source
reading belongs to the referenced source view while the target reading belongs to
the resolved target view. Subject identity remains the value-independent
`(explicit printed element mark, property, direction)` tuple. An ambiguous,
refused or unresolved view reference — or a reading outside the referenced view —
refuses the subject comparison and is persisted as a performed-but-not-comparable
row with its reason; it is never converted into a finding. A pair joined by an
independent relation (an explicit drawing mention or the shared section/detail
context) keeps that established admission, and a same-printed-base revision pair
remains owned by CORE 3B. The view-reference pass is still not a comparison
writer: `comparison_admitted`/`comparison_record_written` on the link stay false.
The admission distinction is: a **drawing/view relationship** (link) may be
admitted while the **subject-property comparison** is refused. Version
`VIEW_REFERENCE_BINDING_VERSION` 1.0.0.

**CORE-Q6 projection consistency (2026-11-01).** The read-only Phase 20
projection now consumes the same already-admitted native general-annotation
subjects the V1 comparator consumes (`skill_dimension.general_annotation_dimensions`),
respects each subject's persisted `view_key`, and identifies it with the
comparator's value-independent `(normalised element identifier, property,
direction)` identity. The legacy printed-note subject signature no longer
contains the compared numeric value. The projection exposes these as
**candidate** evidence only (`native_subject_status` =
`reference_resolved` / `subject_candidate` / `subject_candidate_match` /
`insufficient_evidence`; `native_subject_authority =
projection_candidate_not_admitted`); it never sets `subject_binding_admitted` or
`comparison_admitted`, never writes `visual_comparisons` or `visual_findings`,
and does not change the CORE-Q5 view gate or the comparator. A matching
`(mark, property, direction)` tuple is still not proof of a physical subject
relationship. `NATIVE_SUBJECT_EVIDENCE_VERSION` and
`VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION` are 1.0.0; the link/relationship
version stays `view-reference/1.1.0`. An independent page-level relation (an
explicit drawing mention or the shared section/detail context) still bypasses
the callout-only view restriction by design; such comparisons remain
`type_level` and advisory and make no view or instance claim.

**CORE-Q7 comparison relationship semantics (2026-11-01).** A comparison record
and its review-contract projection now keep two different facts apart:

- **Observation view** — the view or region in which *one reading* was observed
  (`source_observation_view_key` / `target_observation_view_key`). It is exact
  per-side provenance and proves nothing about correspondence to the other view.
- **Validated view relationship** — the view pair that an independent admission
  path established for the pair: the same-sheet CORE 3A cross-view evidence, or
  an admitted CORE-Q5 printed view reference. Only these populate the
  comparison-level `source_view_key` / `target_view_key` and set
  `view_relationship_established=true`.

`scope` remains the subject identity scope (`type_level`,
`same_sheet_distinct_views`, `cross_revision_type_level`), not a relationship
claim. A page-level body mention or shared-section relation has
`scope=type_level`, no relationship view keys and `cross_view=null`; it is
advisory and never a physical-instance claim. A CORE-Q5 refused or ambiguous
callout may still have observation views but has no relationship view and no
finding. Legacy rows that stored the observation view under the old relationship
names are normalized on read; the persisted row is not rewritten.
`CONTRACT_VERSION` 1.32.0, `NATIVE_DIMENSION_COMPARISON_VERSION` 1.14.0;
`VIEW_REFERENCE_BINDING_VERSION` 1.0.0, `INDEX_RULE_VERSION` 2.7.4 and schema v18
are unchanged.

**CORE-Q10 canonical grid-axis geometry and classification (2026-11-02).** A new
read-only projection (`bim_engine/grid_axes.py`,
`GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0) classifies a supported printed
dimension against the native structural grid:

- The canonical identity vocabulary is extended **additively** in
  `v2_element_binding.canonical_axis_label`: single letters (`A`..`H`), single
  digits (`1`..`9`) and multi-character families (`A8`, `A10`, `AB12`). The V2
  model-declared span parser (`parse_grid_span`, `grid_span_declaration_state`,
  `axis_token`, `verify_span_binding`) is deliberately **unchanged**, so V2
  admission is not widened by this slice.
- A printed axis bubble is associated with one long native axis-aligned line in
  the persisted `page_geometry` subset (through `SpatialIndex`). The line
  coordinate, not the text-bbox centre, is the grid authority; the longest stroke
  in a collinear cluster wins, so an extension tick cannot shift the axis.
- A `grid_axis_span_confirmed` result requires two distinct axis labels of one
  family and border, two native grid lines, a dimension line crossing both, a
  declared millimetre scale, and a grid-line separation that reproduces the
  printed value within 0.1 %. The nearest dimension level outside the axis band
  is used only as a disambiguator between same-pair readings; it is never proof.
- A shorter same-pair reading is `inset_or_face_dimension`; a longer one is
  `insufficient_scale_evidence`; duplicate labels, a missing line, competing
  lines, a non-crossing dimension or a tie at the nearest level are refused with
  an explicit reason.
- The grid system is **page-scoped** (`cross_page_identity=not_established`);
  cross-page/cross-building axis identity is not created. No comparison,
  finding, subject identity or review decision is written. Every result carries
  `authority=read_only_classification_not_admitted`.

`INDEX_RULE_VERSION` 2.7.4, schema v18, the comparator and all existing native
comparison versions are unchanged.


**CORE-Q11 grid-axis engineering-review readiness (2026-11-02).** A read-only
evidence increment over the CORE-Q10 classifier; no production source, schema,
comparator, comparison admission, finding, Results UI, PDF report, provider,
OCR/VLM, installer or installed-data change. `snapshots/core_q11/tools/
build_review_package.py` consumes the production projection, a disposable
44-sheet run database (opened read-only) and the preserved CORE-Q9 inventory.
It emits page observations, repeated-span families, page-pair relationship
candidates and a readiness classification without writing to the database.

- **Reconciliation.** A fresh 44-sheet native run reproduces the CORE-Q10
  classification row-for-row: 108 confirmed observations (98 primary and 10
  chain-level duplicates; 98 unique primary axis pairs), 13 repeated families,
  9 inset, 10 ambiguous geometry, 8 ambiguous axis identity and 1 scale refusal.
  Of the 108 historical CORE-Q9-selected rows, 98 are confirmed, 10 remain
  unconfirmed and 0 are unmatched; the 10 extra confirmed rows are duplicates of
  the same page/pair/value, not new identities.
- **Readiness.** 391 page-pair candidates are classified. Seven relationships
  (four on SHEET-010↔012 and three on SHEET-011↔013) are
  `READY_FOR_ENGINEER_SIGNOFF`; 356 require more source evidence; 28 are
  `AMBIGUOUS_OR_COMPETING_EVIDENCE` because SHEET-016 carries an unresolved
  axis-identity observation with no resolved pair. The category describes
  evidence readiness for a human engineer, not admission. Every candidate
  remains page-scoped: the classifier still reports
  `cross_page_identity=not_established`, and no engineering sign-off exists.
- **Inspection authority.** `snapshots/core_q11/data/source-inspection.json`
  records manual readings, page ROIs, source hashes, deterministic render
  hashes, confirmed annotation identities and declared scale separately from the
  classifier cross-check. A relationship is READY only when the record validates against
  the current run; a missing, stale, conflicting or ambiguous record fails
  closed. `tools/reconcile_runs.py` and `data/reconciliation-inputs.json` make
  the 1,602-row reconciliation reproducible from checked-in sanitised inputs.
- **Refusals and limitations.** The 10 unconfirmed CORE-Q9-selected rows are
  concentrated on SHEET-016/017/036 (ambiguous axis identity or geometry) and
  SHEET-037 (scale/precision). Two SHEET-037 readings are 0.146 % and 0.161 %
  outside the 0.1 % value tolerance and are classified as inset/scale-refused;
  that is a conservative refusal, but it is not proof of a true inset and must
  be re-examined by an engineer. No tolerance was weakened.
- **Presentation gap.** The persisted comparison shape and the review contract
  can carry a grid-span comparison generically, but
  `desktop/src/presentation_is.json` has no `grid_span_length` property label or
  `grid_axis_span` element type, and no grid-axis evidence projection exists.
  These are additive presentation changes, not a schema change.
- **No writes.** The classification and review package create zero
  `visual_comparisons` and zero `visual_findings`; existing 13 equal comparisons,
  0 findings, 2,983 annotations and all accepted reviews are unchanged.

`GRID_AXIS_CLASSIFICATION_VERSION` stays 1.0.0, `INDEX_RULE_VERSION` 2.7.4,
schema v18 and the comparator are unchanged. See
`CORE_Q11_GRID_AXIS_ENGINEERING_REVIEW_RESULT.md` and `snapshots/core_q11/`.
The reconciliation is reproducible from `data/reconciliation-inputs.json` with
`tools/reconcile_runs.py`.

**CORE-Q12 / CORE-Q12R cross-page grid-system correspondence (2026-11-02).** A
read-only production projection (`bim_engine/grid_correspondence.py`,
`GRID_CORRESPONDENCE_VERSION` 1.2.0) asks whether two pages' independently
classified grid spans belong to the same physical grid system. It reuses the
CORE-Q10 page classifier, the canonical axis identity, the persisted native
drawing identity/title-block authority, the reconciled cross-drawing graph and
the persisted `shared_section_reference_context` relationship payload. It writes
nothing: no `visual_comparison`, `visual_finding`, subject identity or review
decision, and every result carries
`authority=read_only_correspondence_not_admitted`.

- **Confirmation rule.** A pair is
  `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` only when both pages have one
  contiguous shared axis interval of at least three canonical labels (two
  independent spans); every shared span is a primary native
  `grid_axis_span_confirmed` with agreeing printed value and the same declared
  scale; the scale-normalised millimetre spacings agree within the CORE-Q10
  0.1 % tolerance; coordinate progression has the same direction; neither page
  has a page-wide unresolved axis identity (including
  `insufficient_grid_system_scope`), an unresolved same-pair reading, a duplicate
  label or a competing confirmed family on the same border; both source
  identities are current; both pages have native text evidence, native
  title-block identity, `agree`/`titleblock_only` printed identity agreement and
  native origins for drawing number, project number and discipline; each page has
  exactly one canonical project number equal to the relationship project; and an
  existing shared-section relationship independently joins the pair. A native
  project *name* is never authority for a fused/OCR project *number*. A matching
  measurement alone is never sufficient.
- **Independent versus dependent evidence.** `independent_support` records only
  the shared-section relationship and the two page-scoped native classifications.
  Project/discipline agreement, current source identity, native printed identity,
  shared labels, matched spans and spacing agreement are `consistency_gates`;
  they are preconditions or derived observations, not additional independent
  corroboration. Page-identity hash tokens are page-scoped and do not establish
  distinct printed drawing identifiers.
- **Candidate and refusal.** Consistent grid evidence without the independent
  relationship, native identity authority, a single canonical project number, a
  scale cohort or a compatible coordinate frame is
  `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW`. Explicit fused/OCR/filename-only
  identity, a changed source hash or a partial/one-span overlap is
  `INSUFFICIENT_EVIDENCE`. A contradiction (page-wide ambiguity, competing
  family, reversed view, value/spacing disagreement, identity ambiguity, two
  conflicting project numbers) is `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM`; a
  project mismatch or no confirmed shared system is `UNSUPPORTED`. The project
  checks run after the relationship and authority gates, so "different project"
  is `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM` when the earlier gates pass.
- **CORE-Q11 reconciliation.** On the fresh 44-sheet run the projection evaluates
  171 page pairs / 177 systems. It maps all 391 CORE-Q11 relationship candidates:
  7 `READY_FOR_ENGINEER_SIGNOFF` -> 2 confirmed page-pair systems (SHEET-010 /
  SHEET-012 with four spans and SHEET-011 / SHEET-013 with three spans), 356
  `REQUIRES_MORE_SOURCE_EVIDENCE` -> 101 candidate systems, and 28
  `AMBIGUOUS_OR_COMPETING_EVIDENCE` -> 18 ambiguous systems (all involving
  SHEET-016's page-wide ambiguity). The remaining 56 systems are partial
  overlaps not counted as CORE-Q11 relationships. Every non-ambiguous Q11 axis
  pair must be contained in the applicable Q12 shared interval; the verifier
  recomputes this from the Q11 records.
- **Source freshness.** `source_ok` is run-internal consistency. The package also
  verifies agreement with the preserved CORE-Q11 source-hash set
  (`source_set_agreement: true`). Current on-disk source bytes were not verified
  (`current_on_disk_source_verified: false`).
- **CORE-Q12R2 evidence integrity.** A shared-section relationship must carry a
  genuine, non-empty set of shared target page identifiers distinct from both
  compared pages; a basis label with an empty target set is only a candidate.
  Native field origin does not make a placeholder or empty discipline/printed
  identifier authoritative: the existing conservative placeholder vocabulary and
  `norm_identifier` rules are reused. Each system records deterministic one-way
  equality witnesses for the project, discipline and drawing identity under a
  versioned canonical-normalisation contract; equal witnesses make the retained
  claim internally auditable, but they do not independently re-read source bytes.
- **Verifier trust boundary.** The package verifier independently re-derives the
  confirmed system's consecutive axis pairs, printed-value equality, scale,
  recomputed grid/spacing errors, coordinate progression, family identity,
  shared-target presence and page/system authority agreement. It re-reads every
  CORE-Q11 candidate, recomputes the Q11 readiness decision from that record's
  own evidence, and requires identical counts across the authoritative Q11
  records, every reconciliation record, the embedded package summary and the
  standalone summary JSON. It rejects a modified Q11 readiness field, an altered
  summary, an empty shared-target set and a placeholder discipline. It does not
  treat a producer-asserted boolean or a zero-write counter as proof.
- **Insufficient-scope semantics.** `insufficient_grid_system_scope` is an
  annotation-scoped unresolved pair, not a page-wide block: the producer retains
  the associated axis labels and pair, and a label with no native grid line is
  not part of the confirmed system. A different, independently confirmed axis
  interval on the same page may still be confirmed (production reproduction in
  the Q12 result record); a page-wide flag is used only when the observation has
  no resolved axis pair.
- **Boundary.** A confirmed correspondence is not engineering sign-off. It does
  not authorize a comparison, finding, subject identity, Results/PDF grid panel
  or review decision. `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0,
  `INDEX_RULE_VERSION` 2.7.4, schema v18 and the comparator are unchanged. See
  `CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md` and
  `snapshots/core_q12/`.

**Phase 21 evidence enrichment.** Each admitted link/edge also carries the exact
source marker balloon bbox (`marker_bbox`, method/confidence) and a
`target_heading_kind` (`section_marker_bubble`, `printed_detail_label`,
`printed_view_label`) with the target heading marker bbox. A pure section
balloon is accepted only as part of a printed heading band that also contains a
`1:N` declaration; it is displayed as a marker bubble, not silently promoted to
a formal view title. The inspector highlights the union of the marker and
reference text on the source and the union of target heading and note on the
target, and lists bounded ambiguous/refused references with reasons.

View-membership ambiguity is evidence, not an invitation to pick a scale. An
annotation whose nearest declaration does not agree with the drawn span retains
the competing declarations (denominator, heading, anchor bbox, distance) in
`view.other_page_declarations`; the refusal states that they were not
substituted. All 43 Phase 19 demotions remain ambiguous under this rule. A
narrow printed-text placement tie-break may select between two parallel
candidates only when they share identical boundaries, both already agree with
the assigned scale, and the printed value is unambiguously beside one line.

### 4.1b GENERALIZATION-4E printed local detail callouts (2026-11-07)

A same-page printed detail/section callout is a second, bounded source of
`drawing_view` → `drawing_view` evidence. It is not a second relationship graph:
the admitted callout is written into the existing `references`/`markers` tables
and the existing `view_references_view` edge type.

- A label is eligible only when it is native printed text matching
  `^[A-Z]{1,3}[.\-]\d{1,3}$` (``F.3``, ``B.1``, ``AH-01``). Dotted labels are
  never element marks (the element-mark grammar remains ``U1``).
- The label must have at least two thin native solid balloon/pointer strokes
  within 25 pt. A bare text label is refused. OCR-only labels are refused as
  geometry authority.
- The label must equal exactly one printed view heading on the page and must not
  be printed inside that heading's bbox. Two competing headings are refused; a
  callout that resolves to its own view is refused.
- The source view is the view region containing the balloon, or the unique
  printed parent view label (``F`` for ``F.3``). Nearest-heading proximity alone
  is never used. A rotated view label immediately beside the view-kind word is
  part of the heading (`VIEW_DETECTION_VERSION` 1.4.0).
- The stage-F evidence is attached to the target view's admitted stage-E subject
  only when the target reduces to one component instance. A source stage-E
  subject at the callout pointer and a matching category/type/property/direction
  are required for a subject property pair; native printed title-block identity
  authority is also required. Otherwise the view relationship is admitted and
  the exact subject/property blocker is recorded.
- Stage-E identity now carries `component_instance_key` (view + type label +
  measured footprint). Two different footprints with the same material note do
  not merge; the two extents of one footprint share the instance but keep
  distinct H/V axis identities. Leader-bound component designations are refused
  by the comparison value adapter, so a type label alone can never create a
  comparison.
- `PRINTED_CALLOUT_VERSION` 1.0.0, `VIEW_REFERENCE_VERSION` 1.2.0,
  `INDEX_RULE_VERSION` 2.9.9, `DIMENSION_ANNOTATION_VERSION` 2.13.0,
  `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.2.0, contract 1.35.0;
  schema v18 unchanged.

### 4.1c GENERALIZATION-4F source-pointer localization (2026-11-07)

An admitted printed callout relates two views; it does not prove that every
object in the referenced detail is the object at the pointer. `bim_engine/source_pointer.py`
(`SOURCE_POINTER_VERSION` 1.0.0) localizes the callout's native pointer to
source-side **drawing geometry** without creating a second relationship graph,
comparison engine or store:

- The callout's own balloon/leader strokes are excluded by exact and
  collinear-contiguous endpoint identity before any contact is measured.
- Native strokes within a bounded 240 pt context window are grouped by shared
  endpoints, T-junctions and a small drafting gap. The existing
  `SpatialIndex.closed_rectangles` supplies component candidates.
- A pointer inside one closed footprint (or within 12 pt of its edge) is
  `localized_component`; more than one candidate is
  `ambiguous_source_components`; native geometry without a single closed
  footprint is `localized_region` (region/assembly context); a pointer with no
  native contact within 6 pt is `pointer_not_on_native_geometry` with the nearest
  non-contact distance preserved. A nearest element is never chosen by proximity
  alone. Nested double-line drafting collapses to one component; a larger nested
  footprint remains a competing component.
- Stage-F authority is value-blind. A source stage-E subject is considered only
  when its persisted footprint is the pointer-localized component (IoU ≥ 0.5 or
  coverage ≥ 0.7; a text bbox is never used). A same-instance property pair still
  requires one target instance, an equal value-independent type identity and a
  compatible property/direction. A region/assembly localization admits only
  `region_or_assembly_correspondence_admitted`; subject identity and comparison
  stay false. The native page-identity gate now applies only to a claimed
  subject-level correspondence.
- The read-only projection (`view-reference/1.3.0`) and the bridge's custom link
  record carry `stage_f` (status, scope, region/subject admission, reason) and
  `source_pointer` (status, region bbox, component count, reason). Results shows
  the distinction in the view-reference inspector and the DEV dimension
  inspector; a region relationship is never labelled same-instance.
- Versions: `SOURCE_POINTER_VERSION` 1.0.0, `SUBJECT_BINDING_VERSION` /
  `EVIDENCE_STAGE_VERSION` 1.3.0, `VIEW_REFERENCE_VERSION` 1.3.0,
  `DIMENSION_ANNOTATION_VERSION` 2.14.0, `INDEX_RULE_VERSION` 2.9.10;
  `PRINTED_CALLOUT_VERSION` 1.0.0, contract 1.35.0 and schema v18 unchanged.
- Real corpus: the one target-bearing callout (F.3) now records a region/assembly
  relationship with a real source-pointer localization; subject identity remains
  withheld because the source region is a gable post/base connection while the
  target's admitted component is a flat steel plate. 0 new comparisons, 0
  findings; the G4A 1445 mm equality is preserved.

### 4.1d GENERALIZATION-4G cross-drawing printed references (2026-11-07)

A printed view reference is navigation/context evidence between views. The Phase
21 title-block revision guard belongs to two revisions of the **same** printed
drawing (the CORE 3B revision proof). Applying it to every view link refused real
cross-drawing detail callouts (a plan at revision B referring to a detail sheet at
revision A). `bim_engine/view_references.py` now classifies the pair by printed
base before applying the guard:

- same normalized printed drawing + different revisions → refused
  (`source_target_revision_mismatch`); CORE 3B owns the revision proof;
- different normalized printed drawings + different revisions → admitted as a
  cross-drawing view reference, with both revisions and
  `revision_difference_accepted=true` persisted;
- unknown printed base + different revisions → refused (fail closed).

The change admits no subject identity, property binding, comparison or finding.
`comparison_admitted` and `comparison_record_written` remain false; the unique
target-view, bare-marker, source-view-grounding, scale, direction and comparison
gates are unchanged. The bridge link record, Results view-reference inspector and
desktop types expose `revision_relationship` and `revision_difference_accepted`.
On the preserved 44-sheet reference collection the read-only projection moves
from 13 to 289 admitted links (276 new cross-drawing revision-difference links,
224 with reciprocal printed page references), with 0 target engineering subjects,
0 new comparisons and 0 findings; the 19-family corpus is row-identical.
Versions: `VIEW_REFERENCE_VERSION` `view-reference/1.4.0`, `CONTRACT_VERSION`
1.36.0; `INDEX_RULE_VERSION` 2.9.10 and schema v18 unchanged. This is **not** a
same-component/same-property cross-view proof; no real example at that evidence
level was available, so the milestone remains blocked.

### 4.1e CONSTRUCTION REVIEW-4 body-text compact/prefixed references (2026-11-08)

`bim_engine/references.py` has a second, cue-gated admission pass for printed
body-text drawing references in the compact/prefixed identifier families used by
plumbing, electrical and structural producers (`P0 000`, `P1 -11`, `B1 036`,
`S-006`, `B201`). The standard pass already handled callout markers and
dotted/structured identifiers; this pass adds the families whose separator is a
space/hyphen or whose compact form has three or four digits.

Admission requires all of:

- `evidence_origin == "native"` (OCR-only and fused-with-OCR runs are refused);
- an explicit reference cue in the same sentence immediately before the code
  (`teikn*`, `drawing*`, `dwg`, `sheet`, `sjá`/`sja`, `sbr.`, `ref.`, `see`,
  `refer*`, `vís*`), with an abbreviation period treated as part of the cue;
- a conservative sheet-code shape (dotted, separated, compact, structured or
  numeric composite) containing a printed letter and digit;
- not a material/concrete grade, scale, date, standard, nominal diameter, paper
  size, unit-suffixed measurement or lower-case spacing token;
- outside the title block;
- not the same normalized identifier at an already-admitted span. Two different
  codes on one printed line (`P0 000 og P0 001`) are both admitted.

The reference is stored in the existing `references` table with exact anchors,
`method="body_text_reference_cue"`. `reconcile.py` resolves it against printed
drawing identities exactly as before. R-D1 3.1.0 derives the drawing-series
prefix from the printed raw token for body references only (an explicit
separator, or the longest imported prefix for a compact token) and treats a
series that matches the imported set or shares its alphabetic family as a
missing sheet; an unrelated series stays external and creates no finding. The
result is an advisory documentary inquiry, never a confirmed defect, engineering
subject, comparison or physical-instance claim.

`INDEX_RULE_VERSION` 2.9.12 re-queues existing indexes. `detection.py` builds
collection prefix/arity from `-`, `.` and whitespace separators so
`P1 -11`/`B1 036` have the same series structure as `C50.101`. The adaptive plan
records R-D1 as selected on reference-bearing pages. The Results view-reference
inspector, management and detailed PDFs consume the same existing
`drawing_set_review` projection. See `CONSTRUCTION_REVIEW_4_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_4_REAL_WORLD_EVALUATION.md` and
`CONSTRUCTION_REVIEW_4_ACCEPTANCE.md`.

### 4.2 Drawing-set reference coverage review (Phase 22)

`bim_engine/drawing_set_review.py` is a deterministic, read-time projection over
the same persisted references, drawing identities, drawing views and marker
evidence. It adds **no** graph database, no extraction pass, no schema migration,
no comparison and no Findings class.

`build_drawing_set_review(...)` reconciles every non-title-block printed
identifier into one of:

- a resolved view link (cross-drawing or same-drawing);
- a resolved document-level mention (a printed drawing identifier in a note or
  body text, with no view claim);
- a self reference or title-block identity (excluded from package issues); or
- one grouped review issue:
  - `referenced_target_not_supplied` — the exact printed identifier is not a
    supplied drawing;
  - `referenced_identifier_variant_supplied` — exact identifier absent, but one
    supplied identifier differs in exactly one segment and shares the final two
    segments;
  - `referenced_outside_project_series` — a variant whose differing segment is
    the project prefix;
  - `incomplete_reference_identifier` / `ambiguous_target_drawing` — the printed
    identifier is too short or matches several supplied drawings;
  - `target_resolution_incomplete` — `insufficient`, `pending`, invalid or any
    future non-terminal target status; never shown as present or absent;
  - `target_view_not_located` — target drawing present, no unique printed view
    heading matched the callout label;
  - `source_view_not_grounded` — the source callout could not be assigned to a
    grounded view without guessing;
  - explicit revision/ambiguous/unresolved view categories.

Each group carries a versioned, run-scoped stable `issue_key`, exact printed
reference, source page/bbox/marker, target availability, source and target
candidate context, evidence state (`confirmed_package_observation`,
`open_review_question`, `ambiguous_identifier`/`ambiguous_evidence`),
`review_status="unreviewed"`, and Icelandic checked/why/resolve text. Groups
deduplicate by evidence identity and retain **all** occurrences, so the UI shows
distinct targets, affected source drawings and referring locations separately.
`review_status` is not wired into the human review ledger; this is a separate
read-only issue class.

A missing target is never described as a required deliverable or a design error.
The bridge refuses stale persisted view evidence before building the review, and
the evidence tool verified the real 116-drawing corpus read-only. See
`PHASE22_DRAWING_SET_REFERENCE_REVIEW_2026-10-19.md`.

### 4.x CR32 user-centred missing-drawing projection

`desktop/src/missing_drawings.ts` is a pure projection over the existing review
contract. It selects only `issue_class="document_completeness"` findings, groups
their persisted `evidence.target_references` by the missing target identifier,
sums the recorded occurrences, collects only observed `source_locations`
drawings and preserves the reviewer state. Results renders the result as
**“Teikningar sem vantar í safnið”**: the missing identifier, resolution status,
source drawings, occurrences and reviewer state, with the exact not-a-defect,
remaining-impact and add-drawing wording.

The actions reuse canonical infrastructure only: the existing `reveal_folder`
command opens the project's source folder, and the existing ordinary local
`start_analysis` path re-analyses the collection behind an explicit confirmation.
No engine table, schema, comparator, reference store, second file manager or
automatic retrieval is added. A full re-analysis creates a new immutable run;
the prior run, its findings, its comparisons and accepted reviews remain as
history. A matching previous human decision is projected as
`previous_decision`, shown in Review as **“Fyrri ákvörðun”**, and must be
confirmed by a human; nothing is applied automatically. The card is unit-tested
and is rendered in the isolated source Tauri/WebView2 app. See
`CONSTRUCTION_REVIEW_32_ACCEPTANCE.md`.

### 4.x CR33 in-application drawing completion

The same card now also performs the action it describes. Two shell commands are
added; both are thin adapters over the existing project folder and job guard:

- `choose_pdf_files` opens the native multi-PDF picker and returns paths only
  (nothing is copied).
- `add_source_drawings` copies the selected PDFs into the project's registered
  source folder (or its verified relink root). It holds the existing exclusive
  job guard (refusing while an analysis is active or paused), validates every
  file (absolute path, regular `.pdf` file, non-empty and size-bounded,
  `%PDF-` header), refuses a file already inside the collection, skips a
  pre-existing destination name instead of overwriting, stages into a unique
  temporary name and renames into place, and rolls back every file added by the
  call if any copy fails. The recursive PDF recount deliberately does not
  traverse nested junctions or other reparse points, so a junction cycle cannot
  make the synchronous command loop or recursively recount the collection; the
  selected source path is still canonicalized, so a junction into the collection
  is recognised as already present. The originals are only read. The result
  refreshes `pdf_count`/`pdf_total_bytes`; the prior run's source hash is
  deliberately untouched so source freshness truthfully reports the change until
  the explicit re-analysis. `INDEX_RULE_VERSION`, schema and every engine table
  are unchanged. CR34 adds executable tests for the real copy path: a mid-call
  copy failure rolls back earlier files, a case-insensitive existing name is
  never overwritten, an interrupted `.tmp` is neither counted nor reused, and
  real junction cases are resolved without following a cycle. See
  `CONSTRUCTION_REVIEW_34_FILE_IMPORT_PREFLIGHT.md`.

Results offers **Bæta við teikningum…** with an explicit copy confirmation and
then the ordinary local `start_analysis` path. There is no second store, file
manager, incremental analyzer or automatic retrieval. See
`CONSTRUCTION_REVIEW_33_USER_DRAWING_WORKFLOW.md`.

### 4.x CR33 bridge crash-cleanup diagnostic

`job_object::assign_child` reports a `JobAssignment` outcome. A failed
`AssignProcessToJobObject` on an **already-exited** child (Win32 5,
`ERROR_ACCESS_DENIED`) is reported as `ChildAlreadyExited`, not as a live
containment failure; a genuine live failure reports the Win32 code and the
parent/enclosing-job diagnostic. The process-wide Job and the CR29 OCR
interpreter Job are unchanged, and no breakaway or bare-PID path was added. See
`CONSTRUCTION_REVIEW_33_JOB_LIFECYCLE.md`.

## 5. Cross-drawing intelligence (Phase 9)

`bim_engine/cross_drawing.py` is a **read-only projection** over the persisted
graph, identities, markers and references (no new source of truth, no new
pipeline). `build_cross_drawing_graph(db, run_id)` returns a `CrossDrawingGraph`:

- `DrawingNode` — identifier, discipline, type, category, revision, scale,
  agreement, evidence-backed `view_kinds`, provenance, confidence;
- `Relationship` — source/target, edge type, basis, confidence, reference id,
  marker kind, **resolution status copied verbatim**, provenance, stable
  `dedupe_key`;
- `missing_references` / `ambiguous_references` (including edge-less unresolved
  references);
- `resolved_page_pairs()` and `candidate_pairs()` — the **narrowed** candidate
  set (only pairs joined by stored evidence), consumed by the Phase 9 router so
  a collection is not treated as independent PDFs and unrelated drawings are
  never compared. The deterministic dimension comparison consumes the
  reconciled relationship-connected pairs; on a reconciled database these equal
  `resolved_page_pairs()` (guarded by
  `tests/test_phase9_skill_router.py::test_controller_compared_pairs_match_resolved_graph_pairs`).

`classify_view_kinds` uses located marker glyphs first and a title-block
category only as a fallback hint; with no evidence it returns `("unknown",)`.

## 6. DeepSeek execution

- Provider access is provider-neutral (`visual_controller.py`,
  `deepseek.py`, `ai_connection.py`). The controller plans tasks, renders crops,
  calls the provider, validates the raw response against a schema
  (`visual_schema.py`), persists the raw response (`raw_response_store.py`) and
  structured observations, then runs **deterministic** comparison
  (`visual_comparison.py`).
- The model never decides a finding; deterministic verification + human review
  do. Model output that fails validation is rejected/quarantined, never
  silently accepted.

## 7. Concurrent worker architecture

Implemented in `visual_controller.py` (Phase 7):

- a bounded worker pool (`max_concurrency`, clamped) with **atomic exactly-once
  task claiming** (`UPDATE … WHERE status='pending'` and a claim index);
- per-thread SQLite connections (short serialized WAL transactions);
- priority bands, dependency-safe dispatch, a shared 429 rate-limit brake, retry
  budgets, and per-request-fingerprint reservation to prevent duplicate billable
  calls;
- durable **Pause/Stop/Resume** via a control file, plus crash recovery
  (`recover_interrupted`) that never downgrades a paused run;
- authoritative live progress derived from the database;
- Rust-side Windows **job objects** (`job_object.rs`) ensure orphaned engine
  child processes are cleaned up.

A worker is an execution resource, not an autonomous agent. One skill may run on
many workers; one worker may run many skills.

## 8. Skill registry and routing

- `bim_engine/skills.py` — the versioned `Skill` contract, `SkillRegistry`, and
  the pure `route()` used since Phase 8.
- `bim_engine/skill_router.py` (Phase 9) — `SkillRouter` builds a `RoutingPlan`
  of `SkillDecision`s for page scope and relationship scope. Each decision
  records **why** a skill was selected (`reason`), why it was skipped
  (`skipped_reason`: `not_applicable` / `prerequisite_unmet` /
  `insufficient_context`), prerequisites, missing context, a stable
  `dedupe_key` and a `context_digest`. `RoutingPlan.summary()` is the bounded
  audit projection persisted on the skill-run provenance row.
- Shipped skills: `dimension_consistency` (v1.4.0) and
  `evidence_finding_validation` (v1.0.0). The dimension skill declares
  `relationship_scope = True`, so it is also scheduled across related pairs.
- See `ENGINEERING_SKILLS.md`.

## 9. Deterministic verification and evidence

- Deterministic comparison (`visual_comparison.py`, `skill_dimension.py`)
  operates only on validated structured observations with matching
  element/property/direction and, for cross-drawing work, an explicit
  relationship edge. It **fails closed** without relatedness.
- Native dimension element identity (`skill_dimension.extract_native_dimensions`,
  extractor v1.4.0) is derived only from a *structural* grid axis: the ISO
  drawing-frame border-ruler zone ticks and already-extracted section/detail
  marker glyphs are never treated as axes. An unclassified marker numeral with a
  leader dash or an adjacent full drawing-number reference is also excluded, and
  a candidate axis pair must be genuinely collinear (2 % of the sheet, not 5 %).
  An unassociated (or quarantined) token stays an honest, located uncertainty —
  never a fabricated `GRID a-b` element — and may justify a bounded, grounded
  visual read (below).
- **Native element-class specification notes** (`Undirstöður: 40 mm`,
  `Veggir að utanverðu: 40 mm`) are a separate native reading family. A
  declaration is admitted only inside the native `Steypuhulur:` (concrete cover)
  note block: from the heading's left edge across its value width, immediately
  below the heading. Spans left of that column and in the far-right
  metadata/revision column remain non-cover readings. The heading is the
  property declaration and only exact whitelisted element-class labels are
  admitted. `Slitplata að ofan` and `Ásteypulag á
  stálplötur` are layer thicknesses, not cover, and are not whitelisted. The
  value must carry an explicit millimetre unit and fall in the defensible
  10–100 mm cover range, and the label itself is the element-class identity
  (`property_name = concrete_cover`, direction `not_applicable`). Inside the
  block the label/value colon is optional. A repeated identical declaration on
  one page is deduplicated; a contradictory or malformed declaration on one page
  is preserved as `quarantined` with its real reason and is never compared. The
  whole block is consumed, so a split label/value line cannot become a bare
  measurement or a fabricated grid span. Equal cover values on two related
  drawings are completed comparisons; a difference is an advisory candidate.
  This family is native-only: a model reading is never substituted for the
  printed value. A cover specification is comparable in its own family but is
  not an ordinary dimension annotation: it does not suppress the
  `dimensions_not_comparable` question and does not remove the page from the V1
  model fallback for genuinely unreadable native dimensions.
- **Tagged level annotations** (`+59.75_TS50`) are a separate native reading:
  the printed tag is the element/property identity, the value is normalised to
  millimetres, and the title-block project number is the datum identity. A level
  is compared only when the same tag, the same project datum and an explicit
  page relationship edge are all present. An untagged level, a frame tick or a
  section-marker glyph never becomes level evidence. This rule is what produced
  the first real (agreeing) cross-sheet comparisons on the five SLN21 PDFs.
- **Element-bound dimension chains** (`bim_engine/tagged_dimensions.py`,
  extractor v2.0.0; `bim_engine/spatial_geometry.py`) bind a printed dimension
  segment to an explicit structural element mark only when *all* of the following
  native evidence agrees:
  - a body-area mark (for example `S2`);
  - a closed axis-aligned footprint made of real non-hairline solid or dashed
    strokes;
  - a **separate** leader stroke from the mark into exactly that footprint;
  - a printed dimension segment on **both** axes whose extension ticks (or
    perpendicular extension-line endpoints) and drawn size agree at the sheet's
    declared scale;
  - a printed millimetre declaration establishing the unit;
  - a printed note establishing the S-mark element class.

  The chain is no longer restricted to a symmetric three-value pattern or a
  dashed footprint; any number of printed values is supported, and the bounded
  segment is matched to the footprint edges. A footprint edge is never used as a
  leader. If a leader endpoint falls inside nested or multiple footprints, the
  candidate is recorded `ambiguous` and refused: the nearest footprint is not
  taken as engineering identity. The result is stored in `dimension_chains` with
  its footprint, chain boundaries, extension ticks, leader, tag bbox, scale,
  printed class note and path/item provenance. Every mark/footprint/chain attempt
  is also stored in `dimension_candidates` with its stage
  (`mark_without_footprint`, `footprint_without_leader`, `ambiguous_footprint`,
  `footprint_without_dual_axis_chain`, `admitted`/`quarantined`), so a geometric
  observation can be inspected without becoming an engineering comparison.
  Repeated occurrences of the same mark/property on one sheet are one
  corroborated reading, not independent subjects; differing same-page values are
  preserved but quarantined. CORE 3A adds one bounded exception: when each
  occurrence is unambiguously bound to a distinct closed-frame view on the same
  sheet, the same mark/property/direction may be compared **between those views**
  at the same declared scale (section 2c). Without that view evidence the
  historical same-page quarantine remains. Cross-sheet comparison requires a
  `shared_element_mark` relationship and is scoped to the marked element only;
  the family is native-only.

  Spatial association uses a Shapely 2.2 / GEOS 3.14 `STRtree` over normalized
  native primitives. The index answers proximity, rectangle closure, tick and
  containment queries only; it never admits an association. On the real SLN21 set
  the rule finds the same four `S2 = 500 × 500 mm` occurrences on three framing
  plans (A41, A43, B41), refuses the nested `S3` composite footprint on A41 as
  ambiguous, and admits no additional subject.
- **General printed-dimension annotations** (`bim_engine/dimension_annotations.py`,
    extractor v2.7.0; schema v13 `dimension_annotations` + `drawing_views`) are
  deliberately weaker than the S2 family and do not depend on it. The evidence
  stages are explicit:
  - **A — located printed value**: a standalone native integer text span with a
    dimension-compatible size and axis orientation;
  - **B — located annotation geometry**: the printed text is centred on a real
    dimension line (including a line broken around the text) with real
    perpendicular extension lines or termination ticks at both boundaries, and
    the drawn span agrees with a scale declaration grounded to the annotation's
    local view. The printed value is always the value source; PDF-point length is
    never converted into a new millimetre value. **Measured boundary (v2.7.0)**:
    the span is the distance between the two real terminations. A
    dimension-line stroke that runs on past both extension lines (the reference
    producer's drafting style) no longer decides the measured extent: when the
    stroke span disagrees with the declared scale, the located termination
    geometry is used instead, provided it reproduces the printed value under the
    same 2 % tolerance. A span that already agrees is never re-measured, the
    correction can never exceed the stroke span, and a correction that still
    disagrees is not admitted. `termination_json.boundary_basis` records
    `dimension_line_stroke` or `dimension_line_termination` and the replaced
    stroke span is preserved as `stroke_span_pt`;
  - **C — local geometric association**: the two measured boundaries coincide
    with the opposite edges of one closed native footprint. This is a geometric
    association only; the property remains `measured_extent_along_annotation_axis`,
    not width, thickness or spacing;
  - **D — printed-note local detail**: a printed size note such as
    `Steypt súla 500x500mm` plus supported horizontal/vertical annotations and a
    matching footprint in compatible local scale evidence. This is type-level
    local evidence (`identity_scope = type_level_local_detail`), not a physical
    instance identity and never a cross-drawing comparison. The note semantics
    live in `structural_notes.py` (`discipline = structural`,
    `specialization = cast_element_size_note`); the common layer preserves them
    as a property candidate, not as a universal structural classification;
  - **Element-mark subject classes** are explicit and are never mixed: a mark
    inside the measured closed footprint is `marked_element_extent`, a structural
    profile designation alongside an elongated member is
    `member_transverse_extent`, and a mark that heads a bounded section/detail
    view is `view_overall_extent` — the *view's* overall extent, never the
    element's own footprint extent, so a section view can never be compared with
    a pad (CORE-Q1);
  - **E/F** (element/property counterpart and V2 comparison admission) are not
    performed by this module. It never writes a comparison table. A Stage-C
    footprint that matches an already admitted S2 chain records a provenance
    link only (`linkage = existing_admitted_chain`, `new_comparison = false`).

  **Stroke width (v2.1.0).** `extraction.MIN_SOLID_STROKE_WIDTH = 0.2` pt.
  The reference production sheets print their dimension chains at 0.283 pt; the
  former 0.3 pt cut-off discarded the actual chain and left only the heavier
  element edge as a footprint candidate. Zero-width hair strokes are still
  excluded. A changed extractor version makes the persisted page geometry
  non-reusable; the processing controller re-queues such pages at the start of
  every processing pass (including a deliberate Full Review of an unchanged
  project, which does not re-run discovery) and invalidates their index
  evidence, so geometry and the derived annotations/chains rebuild without
  manual data clearing (`INDEX_RULE_VERSION` 2.7.1; the annotation rule is 2.7.0).
  Pages with no persisted vector geometry are not re-extracted on every pass.

  **Incremental coverage projection (2026-10-29).** A completed revalidation
  pass that evaluates only the re-queued subset (for example a four-page
  geometry cleanup) does not erase the current read coverage of unchanged pages.
  The default run-level `analysis_coverage.build_coverage_summary` selects the
  newest completed, enabled, same-index-policy row **per page**; an explicit
  `pass_id` request remains strict single-pass history. The merge fails closed
  on a non-completed or disabled pass, a changed source SHA-256, an unextracted
  page, a pending/failed index state, and a pre-v17 row without an identity
  snapshot. V2 engineering partiality and open-question counts are unaffected.

  **Printed element marks (v2.3.0).** A standalone mark is classified as an
  element label, a view title (`U1 SNIÐ`/`SNIÐ U1`), a reference callout (`U1`
  over `C50.141`) or a profile/rebar designation (`HEB260`, `UPN220`). Only the
  element label may become a plan subject under this rule. It must lie inside
  the *same closed footprint* whose extent the admitted dimension measures; a
  mark merely near a long grid dimension line is rejected. A view title owns
  only the widest admitted dimension in its own printed column; a component
  dimension cannot become the title subject. Same-value horizontal/vertical
  readings of one pad remain separate observations; different values against
  one mark are ambiguous.

  **Footprint-relative mark proximity (WP4B, v2.6.0).** The element label must
  also be printed near the boundary of the measured element. The original rule
  measured only the distance to the dimension line and required ≤ 30 pt, which
  is a drafting variable: on the reference 17184 pads some 1500 dimension lines
  are drafted 24–25 pt away and a correct `U2` mark 8 pt inside the pad was
  discarded. The rule now accepts either the existing line-distance bound or a
  near-edge band measured from the footprint itself: the label must lie within
  `max(12 pt, 25 % of the footprint's cross-axis extent)` of the footprint side
  facing the dimension line. A label at the far side, or floating in the middle
  of a larger bay, is still refused; a profile designation is still excluded
  from this rule and handled only by the WP2B member-profile rule. The
  association remains a type-level advisory subject.


  **Printed member profiles (WP2B, v2.5.0).** A structural-profile designation
  (`HEB160`, `UPN220`, `SHS…`) printed *alongside* an admitted member is a
  separate, narrower subject rule; it is never treated as a plan element mark
  by the v2.3.0 rule. All of the following must hold: the dimension is already
  bound to a closed footprint whose long side is at least 3× its short side;
  the dimension measures the member's short (transverse) side; the label is
  native text, parallel to the member's long axis, outside the footprint but
  touching that long side, wholly inside the member's long extent, and within a
  text-size-scaled perpendicular offset; exactly one designation is present (two
  produce an explicit `ambiguous` refusal in `member_profile_refusal`). The
  subject is `TYPELEVEL:<PROFILE>` with
  `identity_scope = type_level_member_profile` and the distinct property
  `member_transverse_extent`. A profile printed inside a bay, opening or the
  measured member, a length/span dimension, a material/clear note, a nested
  column inside a marked pad and an OCR-only label are all refused. The
  projected comparison is advisory
  (`classification = member_profile_association`, `evidence_authority =
  native_mark_association_candidate`) and is produced by the existing
  `native_dimension_comparison` adapter; this module does not compare.

  **Bounded sibling plan context.** Sibling parts of one plan that call out the
  same section/detail sheet (the real foundation plan is printed as `1/4`..`4/4`)
  may enter the existing comparator as a type-level subject when both pages have
  current source/identity, the same project and discipline, and the same printed
  mark/property/direction/unit/scale. A different sheet number's issue letter is
  not a revision claim; a same-sheet revision pair still requires the full CORE
  3B proof. The comparator, evidence store and schema are unchanged.

  **View-local scale authority (v13).** A view is a printed declaration anchor,
  not an invented rectangle. `drawing_views` stores the page identity, heading
  and heading bbox, declaration bbox, a grounded anchor/region in original PDF
  coordinates (`region_basis = closed_frame | declaration_anchor | page_scope`),
  applicable scales, detail/section/plan kind, references, confidence and
  detection version. A real closed frame is used only when the PDF actually
  contains one. With several declarations, the printed value and measured span
  must agree with exactly one local declaration; the alternatives, distances and
  candidate views are preserved. If no unique agreement exists, the annotation
  stays `ambiguous` or `unknown` and scale-dependent validation is refused. A
  page-global declaration is accepted only when all standalone declarations on
  the page agree, or the drawing identity supplies the only scale.

  **Units and notation.** `printed_unit` is null unless the printed value or an
  applicable page declaration states a unit. A bare linear dimension in a scaled
  construction drawing is recorded as `inferred_construction_mm_convention`
  (explicitly inferred, never presented as authoritative). A component note
  such as `Þvermál stangar í mm` is not promoted to a page-level unit rule.
  `annotation_kind` distinguishes a line-supported linear dimension from an
  unclassified numeric annotation; diameter/radius/level/slope/spacing/component
  notation is classified as form only, never as a structural property.

  A closed-footprint side whose perpendicular strokes stop at the candidate and
  are closed by an opposite side is not treated as a separate dimension line;
  extension lines that pass through the candidate are treated as the normal
  dimension layout. Non-crossing extension lines can therefore be conservatively
  refused, and a footprint side with crossing construction lines is a known rare
  ambiguity. Rebar-spacing-looking values whose drawn span contradicts every
  local declaration remain `ambiguous`; they are not promoted. The DEV-only
  Results inspector reads the persisted rows through
  `dimension-annotations --dev-inspection`; the installed production shell
  refuses the command. See `PHASE19_VIEW_LOCAL_EVIDENCE_REPORT_2026-10-18.md`.
- Evidence classification (`skill_evidence.py`): `verified_fact`,
  `ai_supported_candidate`, `uncertain_observation`, `unsupported_claim`. A
  model cannot validate its own claim by restating it. Only a candidate that
  passes the evidence bar is materialised as a finding.

## 10. Human-review pipeline

- `findings.review_status` / `visual_findings.review_status` plus an append-only
  `review_events` audit (v8) with triggers that forbid UPDATE/DELETE. A
  correction appends a new event; history can never be erased.
- Optimistic concurrency via `review_revision`.

## 11. Security boundaries

See `SECURITY.md`. Summary: no cloud transmission without content-bound consent
recorded on the run; credentials in the Windows credential store, never in the
repository; content fingerprints verified before transmission; historical data
is read-only unless an explicit, atomic migration/upgrade command is run.

## 12. Runtime data flows

1. **Ingest:** `discovery` hashes PDFs → `extraction` stores spans/geometry →
   `controller` drives the run and checkpointing.
2. **Index:** `indexing` writes identities/markers/references; `reconcile` builds
   the graph.
3. **Detect:** `detection`/`rules` produce findings with evidence anchors.
4. **Plan:** `visual_planning` turns the graph into bounded, deduplicated tasks.
5. **Execute:** concurrent workers call the provider and persist observations.
6. **Verify:** deterministic comparison + evidence validation.
7. **Learn:** the Phase 9 skill router (page + relationship scope) decides which
   skills are scheduled/persisted for each drawing and related pair and records
   its reasoning; the legacy plan-time skill-extraction fallback
   (`_skill_model_fallback_pages`) selects any model task.
8. **Report:** `report_pdf.py` builds both user-facing PDF kinds
   (management and detailed) from the persisted review contract; the desktop
   Results card calls `generate_review_report` → `bim_bridge.py review-report`
   → `build_review_report_pdf` and writes the path chosen in the native Save As
   dialog. `findings_report.py` / `visual_reporting.py` are separate
   machine-readable JSON projections for the bridge/CLI, not a second PDF
   pipeline.
   **Text measurement (REPORT-PERF-1):** `Fonts.width` sums cached
   per-code-point glyph advances instead of calling PyMuPDF `Font.text_length`
   for every wrapped line/table cell. The arithmetic is identical to
   `text_length`, so layout is unchanged; it removes the dominant detailed-report
   cost (35,141 slow calls on the 82-page fixture). Shipped in 0.9.4; see
   `REPORT_PERFORMANCE_INVESTIGATION.md` and
   `REPORT_PERF_RELEASE_ACCEPTANCE.md`.
   **Branding (Phase 25):** the Verkís template places the operator-supplied
   authentic `bim_engine/assets/verkis-logo.png` (SHA-256
   `f2969ea6f5a042fbd0a636850890eb8d87e0eef48ce9dd80170e3d3cdbd38e19`) at its
   true aspect ratio on every page. `bim_bridge.spec` packages the asset and
   fails the build if it is absent; `verkis_logo_path()` re-verifies the digest
   and fails the export closed rather than drawing a substitute. User-facing
   comparison and reason wording comes from one shared contract,
   `desktop/src/presentation_is.json`, read by both `desktop/src/presentation.ts`
   and `bim_engine/presentation_is.py`. The contract only maps internal
   identifiers to Icelandic labels; it never rewrites persisted evidence or
   comparison state.
9. **Review:** a human accepts/rejects each finding; the decision is appended to
   `review_events`. The read-only review contract (`review_contract.py`,
   `CONTRACT_VERSION` **1.32.1**, PDF report **1.5.8**; the inventory was
   introduced at 1.15.0)
   carries a complete **input/page inventory** —
   every selected occurrence with its kind, status, disposition, reason,
   duplicate-content source, native drawing identifier and per-page evidence
   mapping — plus the run's explicit **analysis mode** (V1 default / V2
   engineering) with the V2 coverage/unresolved-question summary. Core 2 adds a
   `reconciliation` block that separates processing accountability from
   engineering comprehension: selected/PDF/unsupported/corrupt/duplicate inputs,
   discovered and unique evidence pages, native/OCR-required/OCR-completed/
   limited pages, V1/V2 stage completion, outstanding work and explicit
   limitations. It is a pure projection over
   `run_inputs`/`run_input_pages`/`run_files`/`run_pages`/`drawing_identities`/
   `run_events`; historical runs use the explicit legacy projection. The Rust
   shell pipes the whole contract through unchanged, and the PDF report is built
   from it.
   The finding evidence locator (`drawing_evidence.py`,
   `CONTRACT_VERSION` **1.2.0**) distinguishes the **actual source drawing** that
   contains a printed marker/reference from the **referenced target identifier**:
   `source_locations` carry the page's canonical drawing identity (never a marker
   label or the referenced identifier), `target_references` report resolution
   status and a real target PDF when one exists, and `target_locations` entries
   with `observed_evidence: false` are explicitly reference context rather than
   invented target-side observations. A missing/ambiguous target never borrows
   the source PDF. Since Stage 4B-P1 (review contract **1.8.0**; 1.9.0 adds the
   Stage 4B-2 `origin`/native comparison projection), each Phase 3
   finding's `evidence` object also preserves that finding's own producer
   provenance — `origin`, `evidence_contract_version` and `evidence_semantics` —
   instead of relying only on the document-level values. The projection copies
   only non-empty string origin/version values and a mapping semantics object;
   missing, null or malformed optional values are reported as `null` and are
   never replaced with the current document-level metadata. Visual findings keep
   their existing evidence shape; their separate trust level and producer are
   unchanged.

### 12.1.1 Previous-decision carry projection (PHASE 3A)

`review_carry.py` (`REVIEW_CARRY_VERSION` 1.0.0) is a **read-only derive-on-read**
projection over the current run and its immediate `previous_run` predecessor. It
adds no schema, writes no `review_status`/`review_events`/finding row and never
changes a decision. `build_review_contract` adds `previous_decision` to every
finding (null when none) and a top-level `review_carry` block
(`CONTRACT_VERSION` **1.61.0**).

The pointer is parsed only from the exact `runs.notes` value written by
`prepare_fresh_review_run`:
`Fresh review after verified source change; previous_run=<run-id>`. The
predecessor must be in the same database, have the same normalised source root
and carry a completed latest detection pass. Display may walk at most three
valid links; the nearest human decision (`review_events.origin =
human_reviewer_local`) is the source and `chain_depth` records its distance.

A finding is a **candidate** only when the previous human status is
`accepted`/`deferred`, the current finding is unreviewed and not `machine_stale`,
the evidence page-uid union is identical and non-empty, the per-finding
`rule_version` and the two runs' `rule_set_version`/`INDEX_RULE_VERSION`/
`engine_version` all match, and a rule-specific context checker passes.
`rejected`/`resolved` are never candidates. Version differences, changed
evidence, changed context and unknown producers are `needs_confirmation` with a
closed reason code; missing metadata is `version_unproven`/`context_unproven`.
Only the Q3 persisted-context fields are implemented (`R-J2`, `R-J3`, `R-J4`,
`R-J6`, native dimension comparison, duplicate submission, project property,
grid subject; `R-A1`/`R-I1`/`R-J1`/cross-view/cross-revision are evidence-local).
Every other rule or producer, including future unknown ones, fails closed as
`context_unproven`.

Candidates remain `unreviewed` in every existing count, review bucket, PDF and
assistant projection. `review_carry.candidate_count` /
`needs_confirmation_count` are informational only. The UI is read-only over this
projection: PHASE 3C-1 renders the Review banner and the one-click confirm for a
clean accepted/deferred candidate, and PHASE 3C-2 adds the informational list
badge and the opt-in `previous` Review list view. No decision is applied
automatically, and bulk confirmation is not implemented.

### 12.1 Deferred deterministic rules (R-C1)

R-C1 (`rules.py`, `ViewMarkerIdentity`) remains **deferred**: it evaluates with
`deferred_visual`, emits no candidate finding, and does not alter link admission
or reference resolution. `drawing_views` does persist printed target headings,
but an admitted view link requires the source callout and target heading identity
to match already. No independently grounded correspondence currently supports
comparing a source label with a *different* target heading, so a mismatch cannot
be derived without circular reasoning. The Stage 4B-P1 wording correction states
that limitation truthfully; it does not add a comparison contract, a new
identity schema or a relationship-resolution algorithm. Historical persisted
evaluation rows are not rewritten, and no rule version was bumped because rule
semantics, applicability and results are unchanged.

### 12.2 Grounded review assistant (WP6B + WP6-C-R + CORE-AI-6)

The Results card **Spyrja um yfirferðina** is a read-only view over the same
`build_review_contract` projection. Its transport is:

```
nidurstodur.ts → api.askReview(projectId, question, optional context)
→ Tauri ask_review (project id + question + optional selected-record context;
  run/data dir resolved only from the registered project; a context whose
  project/run differs is refused before the bridge is spawned)
→ bridge review-assistant --context-json
→ bim_engine.review_assistant.answer_question(contract, question, context=...)
```

`review_assistant.py` has two explicit layers:

1. **Intent + retrieval** (`interpret_question`, `retrieve_facts`): an ordered,
   explicit Icelandic intent table (overview, counts, review status, drawing and
   mark scope, comparisons, coverage/OCR/VLM, finding by id). Drawing identifiers
   are resolved only against identifiers present in the run; an ambiguous prefix
   asks for clarification and an unknown identifier is `not_found`. A resolved
   reference scopes every supported finding/comparison/count/overview answer;
   run-level coverage questions refuse a reference instead of ignoring it.
   Element marks resolve short forms (`U2` for `TYPELEVEL:U2`), unknown marks are
   refused, and duplicate phase3/visual ids require kind qualification.
   Unsupported questions are refused.
2. **Icelandic rendering** (`answer_question`): deterministic templates over the
   retrieved facts. It cannot invent values. The answer carries one compact facts
   payload plus bounded `items`/`evidence_links`; full row lists are not
   duplicated into `data_layer`.

The command never opens a provider, network connection, OCR engine or VLM, never
writes and never selects a run from the question. It reports current vs stale
findings, keeps rejected history while excluding it from pending/active lists,
labels revision changes separately from discrepancies, groups all persisted
comparison states through the shared presentation contract, states OCR-only
evidence as advisory, and warns when source freshness is stale or unverified.
Evidence links reuse the existing finding/review navigation and the two-sided
comparison modal; no second viewer exists.

**Selected-record context (CORE-AI-6, `ASSISTANT_VERSION` 1.2.0,
`ASSISTANT_CONTEXT_VERSION` 1.0.0).** The optional context is a typed
`{kind, project_id, run_id, ...}` reference to the currently selected finding
(`finding_kind` + `finding_id`) or comparison (`comparison_id`). Results derives
it from the existing `state.selection.findingKey` for findings and from the
comparison row/workspace that the user opened. The Rust command compares the
context's project and run with the registered project before invoking the
bridge; `validate_context` then rechecks the same identities and the exact record
against the current contract, and refuses missing, stale, ambiguous or
machine-stale records. A rejected reference is never replaced by a project-wide
answer.

The context activates only for explicit record-relative questions ("þessi",
"þetta", "hér", "this", "corresponding", and the bounded equivalent forms).
Supported modes are explain, status/inquiry wording, evidence, drawings and open
for a finding, and explain, drawings, evidence, admission and open for a
comparison. A question that lacks a selected record returns
`clarification_required`; a question whose finding/comparison noun disagrees with
the selected record type is also clarified. Ordinary questions without a
selected record keep their previous intent and answer. Context answers return the
same bounded `items`/`evidence_links`; the UI revalidates the answer's
project/run, context identity and record existence through
`desktop/src/assistant_context.ts` before calling the existing
`openFindingInReview`/`openComparisonDetail`. No comparator, evidence store,
schema, provider or model path is involved.

**CORE-AI-6R UI-state corrections (same versions, no transport change).** A
selection change that changes the context preserves the engine-unavailable
capability notice instead of blanking the answer host (a real answer is still
cleared, so a previous record's answer can never be reused), and it clears any
previous comparison-row highlight so the Results page cannot imply two active
records. Both are presentation state only; no contract, comparator, evidence
store, schema or provider behavior changes.

**CORE-AI-7 Results render/bridge scheduling (no transport or evidence change).**
A project selection rebuilds Results on `project`, `contract` and `runStatus`,
and the settle emit can rebuild it again. Previously every rebuild constructed
new dimension/view-reference inspectors that auto-loaded, so one cold open
spawned many child processes ahead of the assistant. The two read-only evidence
sections are now stored in a `WeakMap` keyed by the materialized
`state.contract` object. `loadContract` replaces that object on project
selection, a review-conflict reload or analysis completion, so those events still
refresh the projections; a successful review write applies its result to the
existing contract object in place, so the evidence projections are correctly
reused (they do not depend on the human review decision). A settle emit or
`run-status` poll re-appends the existing section without a bridge call or DOM
rebuild. The DEV-only dimension inspector is explicit-load: its existing
load/reload controls and disclaimer remain, but its large synchronous
parse/render no longer blocks the initial Results render. The installed
view-reference inspector still auto-loads once per contract. The read-only
projection/status commands remain blocking `#[tauri::command]` functions and
therefore still execute on the Tauri main thread; `ask_review`/
`review_assistant_info` continue to use `spawn_blocking`. Measured in the
isolated dev app: deterministic bridge-queue wait 8.116 s → 1.034 s and native
cold ask 37.9 s → ~3.08 s median. See
`CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`.

**CORE-AI-8 cache safety and six-command concurrency qualification (no async
conversion).** The read-only projection sections are keyed by the contract object
but fetch by project id, while the Rust command resolves the project's *current*
stored run. A fresh review moves the registry run id immediately while the
previous Results contract remains displayed until the job settles. A manual
reload in that window used to read the new run's evidence into the old run's
page. The sections now capture their contract and require
`selectedProject().run_id === contract.run.run_id` before the bridge call and
again before rendering; a changed run shows an explicit Icelandic notice and the
cached projection remains bound to the contract it was loaded for. This is
frontend-only and adds no scheduler, parallel pipeline or second source of truth.
The six read-only commands were qualified individually against a disposable copy
of the isolated 44-sheet database: all use separate child processes; the five
database-backed commands use the read-only `mode=ro`/`query_only` path (no
migration or write) and `ocr_status` uses no database at all. Six simultaneous
reads completed with identical facts (2.51× wall speed-up versus sequential), 417
interleaved synthetic reviewer commits produced 0 read or writer errors, an
exclusive lock and a corrupt database failed truthfully, and a killed child left
no lock. The commands are therefore `SAFE_TO_PARALLELIZE`, but no
conversion to `async`/`spawn_blocking` was made in this slice. The installed
view-reference projection is the only read-only call that still queues a
contextual ask after Results has rendered; the cold-open contract/status reads are
mostly per-call interpreter/import and JSON cost, not SQLite. See
`CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md` and
`snapshots/core_ai_8/`.

The Results section caches only the exact question answer under a review/source
fingerprint (per-finding status/revision, comparison currentness, source
freshness). A review decision in the same run invalidates the cached answer and
shows a changed-state notice. The capability probe is module-scoped, and
`ask_review` runs the bridge in `spawn_blocking`. An unsupported/frozen engine is
reported explicitly and the form is disabled.

This path contains no model, provider, network or second database. CORE-AI-5
evaluated an isolated tool-augmented local model over the same contract in
`snapshots/core_ai_5/`; that evaluation is not an integration and did not change
`review_assistant`, the bridge or the Results UI. CORE-AI-6 added only the
deterministic selected-record context and navigation validation described above;
it loads no model and changes no engineering result.

## 13. Project lifecycle: removal, deletion and orphan cleanup (Phase 10)

The Tauri shell exposes three deliberately distinct project-lifecycle operations.
All three live in the Rust shell; none of them touches engineering data through
the engine, and none accepts a filesystem path from the frontend.

- **Remove from application** (`commands::remove_project`, non-destructive):
  drops only the `projects.json` entry (`Registry::remove`). Every file on disk is
  preserved. Refused while an analysis is active or paused in the session
  (`JobManager::begin_exclusive`).
- **Permanent deletion** (`commands::delete_project_data`, `deletion.rs`): removes
  the app-owned engine data directory (typically
  `<engine-data-root>/<project-id>`: `bim_review.sqlite3` and its WAL/SHM
  sidecars, `visual/` evidence and caches, `reports/`) and then the registration.
  A pure classifier (`plan_deletion`) proves the target before anything is
  removed: it must be a **direct child of the canonical engine data root**,
  **exclusively registered** to the project (no other registration shares,
  contains or is contained by it), and resolve strictly inside the root, without
  overlapping any registered source folder. Ownership is the registration plus
  that confinement, not the directory name, so an imported project under the root
  is deletable while an external directory fails closed; see `SECURITY.md` §10.
- **Orphaned-data cleanup** (`commands::scan_orphaned_projects` /
  `commands::delete_orphaned_project_data`, `orphans.rs`): a read-only scan (run
  off the command thread) lists the immediate children of the engine data root
  that no registration points at, classifying each as *orphaned* (a readable
  project database — deletable), *ambiguous* (no/invalid database, unexpected
  name), or *unsafe* (a link or an unreadable tree). Deletion probes the engine
  (bounded, before the lock) and then re-verifies registration, ownership and
  confinement under the registry mutation lock immediately before removal.

**Crash tolerance.** Permanent deletion is ordered filesystem-first,
registry-second, with a durable `pending-deletions.json` journal written before the
directory is removed. `deletion::reconcile_pending_deletions` runs once at startup
and only completes an interrupted unregistration when the directory is already
gone; it never removes a directory and never guesses at data.

**Re-import / fresh analysis.** A fresh project is created by `create_project`,
which calls the engine `scan` to build a brand-new engine database and run under a
new `prj-*` id. It carries no historical rows. Content-bound cloud consent is
re-derived from the *current* registry, so deleting the old registration and
re-importing the same drawings does not inherit the deleted project's consent. A
new analysis defaults to a new visual run (`resume = false`), so a historical run
is never silently resumed.

## 14. Adaptive follow-up eligibility and workload control (DEMO21 remediation)

After the main pass, `VisualController.run` may queue bounded higher-resolution
follow-up rounds (`region_discovery` crops) for unresolved areas. One such round
on the 116-sheet DEMO21 run added 5,184 tasks (2.4x the initial plan). The
planner (`bim_engine/visual_planning.py`) now applies **eligibility policy v2**
before enqueueing:

- **Concrete unresolved only.** A paid crop is scheduled only for: a failed
  discovery task; an observation whose `validation_status` is low-trust
  (`quarantined_unverified_identifier`, `overview_only_small_text`,
  `unverified_target_reference`, `incomplete_output`); a **first-pass**
  model-requested region; a comparison gap; or an incomplete/unreadable page.
  An observation the deterministic validator already accepted is never
  re-inspected merely because the model set `requires_further_inspection`.
- **Anti-amplification.** A `(page, 64 pt cell)` already targeted by a
  `region_discovery` task in the run is never re-scheduled; a follow-up's own
  model request is excluded. At most `DEFAULT_FOLLOWUP_PER_PAGE_CAP` (25) crops
  per drawing per round, by reason priority.
- **Versioned + auditable.** Every follow-up task carries
  `context.followup_policy_version`; `stats["skipped_by_reason"]` records why
  candidates were skipped; the bridge emits `visual_followup_estimate` and
  (when an operator budget would be exceeded) `visual_followup_approval_required`.
- **Operator control.** `--max-followup-tasks` is an approved ceiling: a round
  that would exceed it is not enqueued and the proposed workload/cost is
  returned. `VisualPlanner.followup_estimate_for` reports added tasks by kind and
  drawing, an estimated incremental cost (grounded in the run's measured
  per-crop cost), already-incurred cost and remaining rounds.
- **Reconciliation.** `VisualPlanner.followup_reconciliation` is a read-only
  classifier of *pending* follow-up tasks by their recorded provenance;
  `VisualStore.cancel_pending_tasks` applies it idempotently (pending-only guard)
  for a versioned, auditable in-place correction of a paused run. No schema
  change is required.

The policy constants live in `visual_planning.py`, not `constants.py`, so the
frozen Phase-5H constants artifact is not disturbed.

## 15. Proposed next-generation architecture (research, not implemented)

[`ARCHITECTURE_V2.md`](ARCHITECTURE_V2.md) is a **decision-ready proposal** for a
next-generation architecture (a hybrid intelligent engineering orchestrator with
a canonical shared evidence model and deterministic-first Engineering Skills).
It is **research**: it changes no production code and does not alter the
architecture described above. It documents the current architecture's limits
(from the 2026-10-13 DEMO21 workload and health audits) and a staged
implementation plan, with five companion independent specialist reports under
[`architecture_v2/`](architecture_v2/). Production implementation is deferred
until that package is reviewed.

## 16. V2 canonical evidence foundation (Phases 1–2, off by default)

The approved first two implementation phases of `ARCHITECTURE_V2.md` add a **pure,
read-only, versioned** foundation layer. At that phase it introduced **no table,
no migration (`SCHEMA_VERSION` stayed 9 at that phase), no scheduler, no provider
gate and no autonomous agent**, and it is not imported on the live execution
path. It is disabled by default (`evidence_envelope.V2_EVIDENCE_FOUNDATION_ENABLED
is False`) and changes no legacy behaviour.

| Module | Responsibility |
|---|---|
| `bim_engine/evidence_envelope.py` | Provenance-complete `EvidenceEnvelope`: stable **identity keys** (`run, source_sha256, page_uid, evidence_kind, normalized value, relationship edge`) and **generation keys** (provider/model/prompt/skill/schema), immutable `SourceRef`s, replayable `CorroborationProof`s, and the frozen "who may confirm what" matrix. Owns the new V2 evidence vocabulary so the frozen Phase-5H `constants.py` is untouched. |
| `bim_engine/drawing_model.py` | Canonical `DrawingModel`/`CollectionModel` projection over existing Phase 1–4 evidence (spans, identities, markers, references, relationship graph, regions, observations), with a deterministic `fingerprint()`, a derived unresolved-question ledger, and `EVIDENCE_CONTRACT` extension points (vector geometry / annotations declared, not fabricated). Phase 2 adds the shared `native_span_anchor_key` and the public `drawing_envelopes` accessor. |
| `bim_engine/orchestration.py` | Orchestrator/worker/Skill execution **contracts** (`AnalysisRequirement`, `EvidenceAvailability`, `SharedEvidenceUse`, `FollowUpDecision`, `CoverageStatus`, `SpecialistResult`, `TaskDependency`, `OrchestrationPlan`) plus pure decision functions. Phase 3 adds `AnalysisRequirement.evidence_scopes()` (a relationship-scope requirement needs its evidence on **both** endpoints), `AnalysisRequirement.required_evidence_levels` (an optional usable-evidence allow-list), a `materialize_allowed` guard in `resolve_requirements` (an unsupported claim or a proof-less `verified_fact` is not evidence), and `SpecialistResult.observations`/`detail` for structured results. Still no executor here. |
| `bim_engine/native_evidence.py` (Phase 2) | Native-PDF → canonical-evidence adapters: a live-`PageExtraction` → canonical text/frame adapter that shares the projection's anchor identity; `ExtractionCompleteness` (explicit incomplete-extraction/uncertainty, incl. projection truncation); `NativeSourceRegion` (evidence-bearing source bboxes with provenance); and the composed `NativeEvidenceBundle`. Reuses the production parsers; writes nothing. |
| `bim_engine/semantic_corroboration.py` (Phase 2) | Replayable semantic corroboration: a frozen capability matrix (proof type → claim kind → required aspects), deterministic per-kind verifiers that re-derive the claim from the drawing's own native evidence, and a fail-closed promotion gate. Only deterministic producers verify; model/ambiguous/unresolved/mislocated claims never do. |
| `bim_engine/specialist_planning.py` (Phase 3) | Evidence-driven specialist planning/routing/execution: projects the canonical `CollectionModel` into routing contexts, derives requirements from the *selected* deterministic Skill routing, checks canonical evidence prerequisites (both endpoints for relationship scope), dependency-orders the specialists, executes the deterministic engineering analysis over the canonical evidence (`compare_dimension_pairs`, `assess_evidence`, `build_dimension_candidate`) with no re-extraction and no provider call, preserves structured results/candidates/contradictions/unresolved questions, and assembles a reproducible coverage/decision record (`SpecialistPlan`, `SpecialistExecution`, `FollowUpProposal`). Off by default; writes nothing. |

Invariants enforced by construction (and by tests): a model may never set
`verified_fact`; `verified_fact` requires a replayable corroboration proof, not a
boolean; **a `verified_fact` additionally requires a semantic proof that re-derives
the claim from the source** (`semantic_promotion_allowed`); the orchestrator never
raises an evidence level; identity merges, while a changed source fingerprint or
producer generation invalidates reuse; missing evidence stays distinguishable from
confirmed absence.

Sequencing: the original roadmap Stage 1 (evidence reuse / output efficiency /
resilience) is **deferred, not cancelled** — see `ARCHITECTURE_V2.md` §M. Phases 1
and 2 are contract/projection/verification layers; they do not enable any
unfinished V2 pipeline or orchestrator runtime.

**CR22 integration (2026-11-10).** The canonical `DrawingModel` (`1.4.0`) now
projects the already-persisted, admitted general printed-dimension annotation
subjects through the existing `skill_dimension.general_annotation_dimensions`
adapter. It does not re-extract, re-associate or re-scale anything. The V2
planner/routing/execution path (`1.9.0`) consumes the same value-independent
subjects and the existing `native_dimension_comparison.shared_section_context_pairs`
sibling relation through a mandatory subject allow-list; a pair relation never
widens a comparison to every note two pages share. The V2 comparison record
(`1.2.0`) persists `scope=type_level` for a general printed-mark claim, and the
review contract (`1.54.0`) keeps a V2 row that restates a V1 claim as duplicate
provenance rather than a second claim. On the preserved 44-sheet run the V2 pass
schedules 4 relationship-scope requirements, records 13 equal type-level
comparisons, and leaves the canonical current count at 18 with 10 distinct claims;
a repeat pass inserts 0 and deduplicates 13. The follow-up planner now builds the
per-page envelope projection once, removing an O(open-questions × all-pages)
rebuild (`run_from_plan` 43.1 s → 1.03 s on that run). No schema, comparator,
`INDEX_RULE_VERSION`, provider, OCR/VLM or installed-data change is included.


## 17. Opt-in V2 engineering analysis mode (Phase 12, off by default)

The corrected V2 engineering layer is now reachable through the **normal
application workflow** as an explicit, opt-in *analysis mode* — without a parallel
project database, scheduler, evidence system or application. The mode reuses the
existing run, ingestion, durable V2 orchestration and review/report contract.

**Selection and identity.** A new run may select the mode at `start_analysis`
(`StartAnalysisReq.analysis_mode`), which forwards `--analysis-mode` through
`jobs.rs` to the bridge `pipeline --step visual`. Two modes exist:

- `v1` (default, absent) — the shipped `extract|index|detect|visual` pipeline,
  byte-for-byte unchanged;
- `v2_engineering` — the *visual step* runs the integrated V2 layer
  (`v2_dev_runtime.run_v2_dev_analysis`, two passes: an overview read then an
  evidence-driven localized escalation) instead of the V1 `VisualController`.

The selected mode is recorded **append-only** on the run (`v2_analysis_mode.py`,
`run_events.kind = "analysis_mode_selected"`) with the exact pipeline version set.
A run with no record is V1. `select_analysis_mode` **fails closed**: a run may
never silently change mode, and a resume of a run created as V1 may not become V2.

**Fresh review versus resume.** A deliberate desktop Full Review probes the
registered source manifest read-only through the bridge `run-source-status`
(`ProcessingController.manifest_state`). Verified readable content change starts
a new immutable run from the project's current source collection and moves the
project's `run_id` only after the new discovery/manifest is durable; the old run
and all of its evidence remain historical. Unchanged content keeps the compatible
run. A genuine Resume is a separate path: it never probes for a new run and the
engine's extraction resume still fails closed on a changed manifest.

**Findings integration.** `v2_finding_materialization.py` routes the V2 synthesis
*candidates* into the **existing** `visual_findings` table (via
`VisualStore.upsert_visual_finding`, keyed idempotently on the candidate
fingerprint, under the deterministic materialized visual-run id), so the review
contract, the results view and the PDF report display them with their comparison
payload and evidence authority (`ai_supported_candidate` vs `verified_native`) —
no second evidence model and no promotion of a candidate to a verified fact.
The deterministic `v2_canonical_materialization` visual run is finalized
(`completed` + `completed_at`) only after all finding writes succeed; an
error/interruption marks that same owned run `failed`, and an idempotent resume
reuses it rather than creating a duplicate run or finding.

**Execution status projection.** The review contract's analysis-mode projection
and both PDF report kinds share one precedence: V2 failure/stop/interruption/
pause/running outrank extraction-stage completion, while successful execution
with unresolved mandatory questions remains incomplete engineering coverage
(`completed_with_limits`), not an execution failure. Results uses the same
precedence.

**Fail-closed runtime boundaries.** In the installed release, a full review
automatically selects the V2 layer; the ordinary user makes no native/AI or mode
decision. The release shell sets `BIM_V2_PRODUCTION=1` on its own engine child,
and `v2_dev_runtime.authorize_production_data_dir` admits only the canonical
release data root (`%LOCALAPPDATA%\Teikningayfirferd`), refusing the DEV
qualification and portable roots. The isolated `installed-dev` qualification
distribution sets `BIM_V2_QUALIFICATION=1` plus the exact shell-resolved
`BIM_V2_QUALIFICATION_ROOT`; the engine admits only that root, refuses the
release and portable roots, and refuses every live consent, so the qualification
candidate is local/offline only. A portable development process instead sets
`BIM_V2_DEV=1` and remains confined to an authorized synthetic root (or, for a
real-project trial, the DEV application root under a bound live consent). The
three runtimes never share a writable root. The shell and engine independently
enforce the gate; the frontend cannot set any of these flags.

**Production live routing.** The production path constructs no provider unless a
valid, content-bound consent is present. Without one it performs the
deterministic/native synthesis and reports that AI-capable tasks did not execute;
it never silently claims the most comprehensive review. With one it uses the
existing DeepSeek adapter and the evidence-driven follow-up queue (see §18).

**Development real-project trial data root (Phase 16).** A development run that
carries a valid, content-bound live authorization may operate in the exact engine
data directory that authorization binds, so the *normal DEV application data
root* works without a disposable app-root override. The choice is made by the
**presence of an authorization** — the offline fixture/mock path passes none and
stays synthetic-only. The bound root is refused when it is, or would contain, the
installed release (`%LOCALAPPDATA%\Teikningayfirferd`) or portable
(`.teikningayfirferd`) production root; only the DEV qualification root
(`%LOCALAPPDATA%\Teikningayfirferd-DEV`) can be a trial root, and the shell
additionally refuses a project whose data lives in a foreign distribution root.
`v2_dev_runtime.authorize_live_data_dir` is the single entry point;
`_authorize_run_targets` routes to it only when a live authorization is present.

**DEV offline response fixture (normal route).** Because the V2 pass builds no
live provider, a synthetic GUI run can only surface the interpreted `GRID A-B`
discrepancy if it is given deterministic model-like readings. The normal route
therefore accepts a **structured response file**: `bim_engine/v2_offline_fixture.py`
owns a versioned JSON document (provider-response objects keyed by the same
request identity the shipped `ScriptedVisionProvider` supports), confined to an
authorized synthetic root (`authorize_synthetic_path`, real-path resolved so a
symlink/junction escape is refused), schema-checked, and **bound to the run's
source/acquisition identities** (its `page_uids` and source SHA-256 set). The
shell forwards it only for the V2 visual step and only from the process-scoped
`BIM_V2_OFFLINE_RESPONSES` variable (never a frontend field), as
`pipeline --step visual --offline-responses <file>`. A missing, malformed,
out-of-root or wrongly-bound fixture fails closed (`v2_dev_refused`) and leaves the
engineering questions unresolved; it is mutually exclusive with the Python-only
`--offline-responder` test seam (which the shell never forwards, so no arbitrary
`module:attr` import is exposed to the application). An absent fixture dispatches
nothing. The run records whether a fixture was used
(`analysis_mode.v2.provider_fixture`, durable across a later fixture-less replay),
and the review contract surfaces a synthetic-provenance note so a fixture-derivable
finding is never presented as a live-model reading. No provider credential is
read and no network call is made by this path.

**Honest completeness.** The V2 step envelope carries `engineering_complete` /
`partial_coverage`; `jobs.rs` lifts a partial result (`visual_incomplete`) so the
job shows "Lokið að hluta", and the review contract's `analysis_mode.v2` projection
carries the unresolved-question count; `report_pdf.py` copies that projection and
adds an explicit incomplete-review caveat. A partial V2 result is never presented
as a completed engineering review.

**Durable execution lifecycle (Stage 4C-1).** The V2 pass is interruptible and
recoverable through the existing `V2DurableRun` ledger; no second scheduler or task
store exists.

- **Pause** uses the same per-run `AnalysisControl` file as V1. The pass observes
  it at task/wave/render/dispatch checkpoints through a `threading.Event`-shaped
  adapter, persists `pausing` immediately and `paused` only after in-flight work
  reaches a safe checkpoint, and dispatches nothing new after the boundary. A
  finished/cancelled run is never relabelled; a plain Start on a paused/stopped run
  is refused and requires an explicit Resume.
- **Resume** validates the durable run/source/version identity, re-queues only
  interrupted work, and reuses committed provider results by request fingerprint
  and committed deterministic results by the full plan/evidence fingerprint.
  Materialized model evidence changes that fingerprint, so the reassessment is
  re-derived rather than reused. Findings and human review rows are never rewritten
  by a resume.
- **Crash uncertainty.** The provider-request intent is committed before the
  external call. Recovery converts a surviving in-flight provider row to
  `uncertain`; it is never replayed automatically, never counted as completed, and
  keeps the run `insufficient`. Provider-side exactly-once billing is not claimed.
- **Dispatch linearization (Stage 4C-1R).** The durable dispatch boundary is the
  `begin_provider_attempt` write transaction, which also reads the run's pause flag
  and status. A pre-send gate is checked before and after that reservation. The
  ordering is: pause requested → reservation refused (`paused`/`not_running`) or
  admitted → provider send → in-flight completion at a safe checkpoint → `paused`
  persisted. A reservation abandoned at the post-reservation gate is released as
  `not_dispatched` (the attempt count is decremented); it is not uncertain. A
  durably stopped or terminally finished run refuses a *new* attempt at the same
  admission gate (`not_running`); only an explicit resume moves it back to
  `running`. The process is single-owner; cross-instance coordination is not claimed.
- **Attempt outcome contract.** A persisted `attempt_class` distinguishes
  `not_dispatched` (definitively unsent; safe to retry), `response_received` (a
  known response, even if malformed/unusable → retryable failure), and
  `transmission_unknown` (timeout, connection failure without a server response,
  exception after dispatch intent, or crash → `uncertain`, never automatic). A
  pre-remediation `failed` row with no class is conservatively reclassified
  `uncertain` rather than silently retried.
- **Attempt accounting contract (Stage 4C-1R2).** A request fingerprint may have
  many historical attempts but only one current row status. Cumulative accounting
  is derived from the append-only attempt history, not from the final row state:
  `external_requests`/`cumulative_external_attempts` counts actual or possibly
  external physical attempts; `confirmed_response_attempts` counts known responses
  (including known failures); `failed_attempts`/`historical_failed_attempts` and
  `uncertain_attempts`/`historical_uncertain_attempts` preserve earlier outcomes
  across release and later success; `not_dispatched_attempts` and
  `released_uncertain_attempts` are separate. `unresolved_uncertain_requests`,
  `current_failed_requests`, `current_completed_requests` and
  `current_request_status` describe the *current* logical-request state. The
  categories are not a false equation: a current completed request can coexist with
  historical failed/uncertain attempts.
- **Cost classification.** `measured_cost_usd` covers only known-response attempts;
  `uncertain_cost_usd`/`tentative_uncertain_cost_usd` is tentative cost attached to
  possibly-transmitted attempts and is never confirmed spend. Release does not
  move tentative cost into measured cost. `cost_unknown_attempts`/
  `unknown_potentially_billable_attempts` counts live external attempts with no
  cost evidence. A local pre-transmission refusal is recorded diagnostically but
  has no external request, cost, request-ceiling or retry-budget effect.
- **Request-scoped release.** `release-uncertain` requires the exact request
  fingerprint and a non-empty operator reason. The `uncertain` → retryable
  transition and its `v2_uncertain_released` audit event commit in one
  transaction; the append-only attempt history (including the uncertainty) is
  preserved across a later successful retry. Release alone never sends.
- **Accounting.** Cumulative run totals come from durable rows/attempt history
  (all actual or possible external attempts, confirmed responses, failed and
  uncertain attempts, measured cost where available, explicit unknown state
  otherwise). The current invocation's new requests and reused results are reported
  separately. A reuse-only resume cannot reset totals to zero, and an uncertain
  attempt is never labelled confirmed spend.
- **Legacy counter reconciliation (Stage 4C-1R2-F1).** A synthetic
  `reclassified_legacy_unknown` history entry is a marker, not historical
  evidence: it names one conservatively reclassified attempt but does not contain
  the row's older attempts. A row carrying such a marker stays `history_limited`
  (`history_legacy_rows`) and its durable `attempts` counter is reconciled against
  the history, so a no-dispatch reclassification can never reduce the cumulative
  external/unclassified total, the per-content retry budget or the request ceiling.
  The unrepresented gap is reported as `unclassified_attempts`; it is never
  fabricated into a confirmed response or measured cost. A complete history that
  matches the counter is not reconciled again (no double count). Truncated history
  at the 100-entry bound is reconciled the same way; a non-truncated contradictory
  counter is reported as `history_incomplete_rows`, with proven `not_dispatched`
  events excluded from the external total.
- **Retry budget.** `provider_failed_attempts_by_content` counts historical
  known-response failures and possible/uncertain transmissions, including a
  released uncertain attempt; it does not count an abandoned pre-send reservation or
  a local refusal. Repeated pause/resume therefore cannot exhaust a content budget
  without external work. A synthetic legacy marker is counted once and the durable
  counter is reconciled for the unrepresented earlier attempts.
- **Progress truthfulness.** "Completed"/"Lokið" is the genuinely completed count;
  cancelled, failed, skipped, blocked and uncertain work is never labelled
  completed (`terminal_total` separately names completed + terminally cancelled).
  Initial plan size and follow-up provider tasks are derived from persisted rows;
  retry counts are derived from durable attempts; the last successful provider
  response is not inferred from arbitrary deterministic activity.
- **Version compatibility.** `V2_DURABLE_VERSION` 1.1.0 refuses a 1.0.0 reader or
  run explicitly; historical rows are preserved, never rewritten. The additive
  attempt-history format is 1.1.0; a 1.0.0 history remains readable. An upgraded
  reader never auto-retries an unclassified historical failed attempt, and a row
  without usable attempt evidence is reported as `history_limited` with
  `unclassified_attempts` rather than a fabricated category. The derived
  accounting-envelope contract is 1.1.1 for the legacy-marker correction.
- **Recovery routing.** The shell passes the started analysis mode to
  `visual-recover`; a V2 run is recovered only through the V2 ledger (deterministic
  running → pending, provider running → uncertain, run → stopped), while V1 keeps
  its existing recovery. Windows job objects still terminate only the engine child
  owned by the shell.
- **Progress** is projected read-only from the ledger by the existing
  `visual-status` poller (total/completed/failed/skipped/running/pending/uncertain/
  outstanding, provider counts, pause/resume state, last persisted activity).
  Completion (100%) requires a settled `completed` run with no outstanding task;
  no ETA is fabricated.
- **Consent and cost** are untouched: a pause neither revokes nor extends consent,
  a resume re-validates the source bytes, and request accounting preserves prior
  failed/uncertain attempts.

Installed-UI Pause activation is deliberately not part of this slice; the engine,
bridge, recovery and progress projections are implemented and tested in the
development/synthetic boundary.

**Required relationships and comparisons.** A relationship between a native
drawing and its raster counterpart is discovered *only* from genuine printed
evidence (`references.extract_markers_and_references` → `reconcile`), never from an
injected row; a re-`index` therefore cannot lose a real relationship, and an
unsupported edge cannot survive one. Completion additionally requires that a
comparison that the evidence makes necessary actually happened: an
alternative-read page (native text insufficient) whose conclusive, model-localized,
element-bound reading is comparison-ready but which has **no resolved relationship
to a counterpart drawing** raises the mandatory
`required_comparison_not_performed` question
(`v2_engineering_policy.COMPARISON_NOT_PERFORMED_ORIGIN`, emitted by
`specialist_planning._required_comparison_questions`). The rule is deliberately
narrow — it never marks a natively-readable drawing, or an unreadable page whose
model reading is not element-bound, incomplete merely for lacking
cross-references — and its resolution is a resolved relationship edge (not a
further page read), so it justifies no paid perception.
See [`PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`](PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md).

## 18. Live V2 DeepSeek provider mode (Phase 15, explicit content-bound consent)

The opt-in V2 engineering mode (§17) can use the **existing** live DeepSeek
provider integration through the *normal* desktop route when the operator grants
an explicit, content-bound consent. No second provider stack, scheduler, evidence
model or results store is added: the live path reuses
`vision.build_provider`/`deepseek`, the Phase 9 provider boundary, the durable
ledger and the review/report contract.

**Consent (`bim_engine/v2_live_consent.py`).** A versioned JSON document
(`BIM_V2_LIVE_CONSENT`, injected by the shell into the analysis child
*environment*) declares the authorization id, provider/model (`deepseek` /
`deepseek-flash`), the approved **scope** (whole-page `overview`, bounded
`localized_crops`, and the intrinsic `crop_expansion` within the approved pages),
and the exact **source-file SHA-256 set**. `max_requests` is `None` by default —
**no arbitrary project spending cap** — or an explicit positive ceiling for a
bounded experiment. The engine re-verifies the binding at the backend provider
boundary: it must match either the Gate B internal content fingerprint *or* the
run's exact source-identity set, and the declared regime must match the requested
one, before any render/transmission (`v2_dev_runtime._authorization_binds_to_snapshot`
→ `LiveAnalysisAuthorization`/`V2LiveConsent`). An available API key is never
implied consent; a changed source file invalidates the consent.

**Unbounded, but not unsafe.** `v2_provider_integration.dispatch_provider_requests`
treats `max_requests=None` as "run to the natural end of the finite, de-duplicated
work queue". The reliability safeguards are unaffected: the finite
`MAX_CONTENT_ATTEMPTS` per content identity, request/content deduplication,
canonical/durable reuse, controlled concurrency, cooperative cancellation and the
durable exactly-once result commitment all still bound the work.

**Measured cost.** `V2DevReport` reports `provider_usage` (tokens, images,
external requests, content reuse) and a conservative peak/cache-miss
`estimated_cost_usd`; both are recorded on the run's analysis-mode event and
surfaced in the review contract (`analysis_mode.v2`). They are *reported*, never
enforced as a project cap.

**Shell enforcement.** `desktop/src-tauri/src/v2_consent.rs` owns the per-project
`V2ConsentStore` (content-bound, no secrets). `start_analysis` requires a recorded
consent bound to the project's current content identity **and** a resolvable
credential when a live request is requested; the consent document travels through
the bridge environment (`Bridge::with_v2_live_consent`), never argv. Granting and
revoking consent are available in the installed release as well as in the DEV
application; the GUI shows a live-consent block that names the transmitted
material (whole-page overview and/or bounded localized crops of the approved
pages) and states that the original PDFs and project database stay local. In the
installed release the application decides automatically whether a justified
region is read: a valid consent means the planner's necessary follow-ups are
dispatched, and no consent means the native review runs with an explicit
disclosure that AI was skipped. A live consent and an offline fixture remain
mutually exclusive (no silent fallback).

**Boundary retained.** The development `--live-provider module:attr` and
offline-fixture seams remain DEV-only; the installed release refuses them even if
a local process supplies one. Production admits only the shipped DeepSeek adapter
under a valid content-bound consent.
See [`PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md`](PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md).

## 18. V2 real cross-drawing comparison persistence

The completed 116-drawing V2 acceptance run exposed a gap between *performing* a
deterministic cross-drawing comparison and *persisting/exposing* it. The planner
had scheduled one relationship requirement per stored edge (301), the specialist
had computed equalities and conflicts, but only conflict candidates were mirrored:
equal outcomes (including the proven `+41.10_TS.10` tagged-level equalities) left
no durable record, and the review contract reported zero comparisons.

The corrected path is:

1. **Eligibility** - `SkillRouter` consults the comparable
   `(element, property, direction)` slots projected by `build_skill_contexts`.
   A paired skill with `requires_shared_subject` (currently
   `dimension_consistency`) is scheduled only when both endpoints share at least
   one slot. An edge alone is *eligibility for investigation*, not comparability.
2. **Execution** - the relationship dimension executor returns explicit
   `pair_comparison` observations for equal, conflicting, incompatible and refused
   attempts. Each carries both source anchors (page, drawing identifier, pdf x/y,
   raw/normalised value, unit, basis, datum, evidence text) and the evidence
   authority (`verified_native` or `ai_supported_candidate`).
3. **Persistence** - `bim_engine/v2_comparison.py` writes the records through the
   canonical `visual_comparisons` store
   (`comparison_kind='v2_dimension_consistency'`) exactly once per deterministic
   comparison key. Equal records stay comparisons; only a supported conflict feeds
   the existing advisory candidate/finding path.
4. **Lifecycle** - the V2 orchestration row moves `planned -> running` and then to
   `completed` / `insufficient` / `cancelled` / `error`. A technically completed
   pass with unresolved mandatory questions is `insufficient`; the materialized
   visual run records `completed_at`.
5. **Questions** - the complete question set is persisted in `v2_questions`
   (bounded previews may remain in events, but the canonical list is complete).
6. **Visibility** - `review_contract` exposes the V2 materialization run id, the
   comparison records and their two-sided evidence, the persisted observation
   count, pair coverage (candidate/planned/compared/refused/unexamined/not
   eligible) and the full question ledger. Each comparison item additionally
   carries drawing identifiers, page indices and PDF rel paths, raw/normalised
   readings, unit/unit basis, datum, basis, approximate flags and the canonical
   `EvidenceSide` objects used by the drawing workspace. Results renders them in
   a dedicated, filterable/paged section that keeps equal, different,
   not-comparable and raw-model observations distinct and never turns equality
   into a finding; the Project page derives the V2 comparison stage from this
   persisted coverage (V1 projects keep the legacy stage). `report_pdf` renders
   the same outcomes separately from findings with both drawing identities,
   values and units, basis/datum, page/point evidence and human-verification
   caveats, and marks incomplete coverage truthfully.

The relationship graph's candidate count is not the comparison count. A pair with
no shared comparable subject is reported as **not eligible**, never as examined or
as evidence of agreement.

**Comparison-run provenance is separate from AI dispatch.** A canonical V2
materialization run is exposed as `v2_visual_run_id`; a deterministic-only pass
leaves that field `null`. The durable container that actually holds the
comparison rows is exposed as `comparison_materialization_run_id`; the full set
of containers is `comparison_materialization_run_ids`, and
`comparison_materialization_deterministic` is true only when every container is
deterministic. `comparison_materialization_deterministic_run_ids` names the
deterministic subset, so a mixed run still states which rows imply no provider
read. When the comparison container(s) differ from the canonical visual run, the
contract adds an explicit note: deterministic containers say no external AI
visual read is implied, while any other container only reports the storage
identity and leaves provider/live provenance to the separate fields.
This is a naming/semantics correction, not a new provider path.

In Results, textual authority and coordinate precision are separate badges:
`Native texti` / `AI-studningur` describes how the value was read, while
`Áætluð staðsetning` / `Punktstaðsetning` is derived only from the recorded
location status/rect/point. A native point-only anchor therefore never reads as
an "unverified reading", and the AI-support warning is driven by the reading's
model/non-corroborated provenance (V1 or V2), never by coordinate precision.
Comparison filters are scoped to the selected project: they survive ordinary
navigation and in-project refreshes, and reset only when `selectedProjectId`
changes.

## 19. Offline OCR foundation (Stage 1, experimental, default OFF)

Stage 1 of the approved 2026-10-22 OCR architecture adds a **local, CPU-only OCR
foundation** without changing the default analysis pipeline. The feature flag is
OFF, the default V1/V2 modules do not import the OCR modules, and no production
model is initialised at application startup.

### 19.1 Components

| Module | Responsibility |
|---|---|
| `bim_engine/ocr_engine.py` | Narrow typed adapter (`OcrImage`, `OcrRequest`, `OcrLine`, `OcrResult`), pinned model manifest verification, lazy RapidOCR/ONNX Runtime loading, bounded CPU threads and pixels, explicit errors, no network/model downloads. Returns observations only. |
| `bim_engine/ocr_policy.py` | Pure OCR policy: native sufficiency, region-first planning, raster-only detection, tiled full-page fallback, rotated-text candidates, explicit uncertainty classes and bounded ambiguity hypotheses. No I/O, no pipeline side effects. |
| `bim_engine/ocr_evidence.py` | Shared additive observation contract (`OcrObservation`) compatible with the canonical `SourceRef`, plus the isolated `AnalysisCompleteness` read-coverage model. OCR success is not engineering-fact completeness. |
| `bim_engine/ocr_store.py` | Transactional persistence for runs, regions, lines, hypotheses, cache, read completeness and interrupted-work recovery. |
| `bim_engine/ocr_feature.py` | Explicit opt-in flag (`BIM_OCR_EXPERIMENTAL` or `Config(ocr_experimental_enabled=True)`), default OFF. |
| `bim_engine/ocr_qualification.py` | Isolated synthetic title-block flow: render an image, OCR it, persist observations, retrieve them, prove a cache hit, measure cold/warm/cache performance, and exercise interrupted-work recovery. Refuses production/application data roots. |
| `bim_engine/ocr_models/` | Pinned PP-OCRv6 small detection/recognition + PP-OCRv4 mobile orientation classifier, versioned manifest and Apache-2.0 notices. |

### 19.2 Pinned model bundle

| Model | Bytes | SHA-256 |
|---|---:|---|
| `PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| `PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |

Engine: RapidOCR 3.10.0; runtime: ONNX Runtime 1.31.0, `CPUExecutionProvider`;
source/models: Apache-2.0; commercial redistribution permitted. The adapter
passes explicit local model paths, so RapidOCR cannot enter its download branch.
A missing, size-mismatched, hash-mismatched or incompatible model fails closed.

A qualified frozen engine is bound to the bundled `ocr_models` directory: the
qualification gate validates it against the compiled approval record, and the
loader is passed that exact validated directory (never a caller-supplied
`--ocr-model-dir` alias). The loader re-verifies the manifest and all three model
identities/digests against the compiled record before constructing the backend.
Source/development runs may still point at an isolated model directory; frozen
refusals keep native analysis and record an explicit OCR coverage limitation.

### 19.3 Evidence and storage invariants

- OCR observations are raw evidence in dedicated `ocr_*` tables. `text_spans`
  remains the native-only table and is never overloaded with OCR rows.
- No OCR write creates a drawing identity, reference, relationship edge, rule
  evaluation, finding or verified fact.
- Read coverage is a separate projection. Stage 3 writes it per analysis
  **pass**: `analysis_run_passes` records the pass, `analysis_run_pass_completeness`
  is append-only pass history, and `analysis_run_completeness` remains the
  latest-row pointer. Each pass row carries a compact
  `identity_snapshot_json` of the identity and provenance that pass actually
  interpreted. A same-run re-index with OCR disabled, or a failed page
  re-index, writes an explicit current-pass result and cannot inherit an earlier
  pass's `fully_analyzed` row or identity. The legacy page-scoped
  `analysis_completeness` table is preserved as a Stage 1 snapshot and is not
  used for run reporting. A completed OCR region with no recognized text is
  `unread`; a blank result is never a verified clean drawing.
  `engineering_analysis_status` remains `not_evaluated`.
- Identity is a third dimension. `identity_applicability` distinguishes a
  drawing-like page (`applicable`), a positively classified non-drawing page
  (`not_applicable`: cover, notes, index, legend, supporting document) and a page
  with too little evidence (`insufficient`). Non-drawing pages are never
  downgraded merely for lacking a drawing number, and identity-specific regions
  are not required for their read coverage.
- Identity provenance is exposed separately: title-block-confirmed, native
  supported, OCR supported, filename-only, conflicting, ambiguous, unresolved,
  not applicable and insufficient. Filename-only recognition is useful evidence,
  not title-block confirmation. Coverage distinguishes `selected_pages` (an
  identifier was selected, with native authority retained) from `resolved_pages`
  (clean confirmed resolution). Admitted competing title-block identifiers from
  different evidence origins are counted in `conflicting_pages` and
  `competing_titleblock_pages`; such a page is reported ambiguous and is not
  `fully_analyzed`, even though the selected identifier remains available.
- A bounded local blank/line-work pre-check runs on the rendered region before
  inference. A confidently blank region is recorded `inspected_no_text` and
  skips all rotation/deskew inference; sparse/line-work regions get one upright
  pass and then bounded fallbacks. A region with visible content but no
  recognized text is `no_text` and remains unread. Whitespace never establishes
  engineering completeness.
- OCR evidence is rendered from a per-runtime immutable source snapshot whose
  SHA-256 is verified after copying. An in-place change to the original source is
  still detected at the page boundary and invalidates the current generation's
  observations; historical rows remain auditable but are excluded from normal
  evidence queries. Snapshots live under the app-owned
  `<data_dir>/ocr_source_snapshots/`, are removed on deterministic runtime close
  (including exceptions), and crash leftovers are reclaimed by a bounded
  marker-guarded sweep at OCR runtime start. The sweep preserves active PIDs,
  unowned paths, links/junctions and unrelated files, and never follows links.
  Per-runtime byte and minimum-free-space budgets fail closed before any
  unverified read.
- Observation retrieval requires an explicit `region_id`, `generation_id` or
  `analysis_run_id` scope. Valid queries exclude failed/superseded regions by
  default; `include_invalidated=True` is the deliberate audit path. There is no
  unscoped "return every OCR line" query for engineering consumers.
- Cache identity covers source hash, page, region, bbox, render, rotation, DPI,
  preprocessing, engine/version, manifest and model hash, and parameters.
  Re-running the same region reuses the cache; changing any component misses it.
- Interrupted `running` rows recover to `pending` and the run is recorded as
  `interrupted`, never as successfully completed. Re-saving the same result does
  not duplicate observations.
- Schema v14 is additive and transactional; v13 rows are preserved verbatim.
- Schema v15 is additive and transactional: run-scoped completeness, OCR plan
  generations, a renderer-version cache input and the detection selected-rule
  scope. v14 rows are preserved verbatim; no historical coverage row is
  attributed to a run it was not written for.
- Schema v16 is additive and transactional: pass-scoped coverage history,
  `identity_applicability` provenance, blank-region inspection columns and
  pass/history tables. v15 rows keep their values and receive documented
  defaults; no prior pass is rewritten or deleted.
- Schema v17 is additive and transactional: `identity_snapshot_json` on the
  run-scoped and pass-scoped coverage rows. It preserves the identity and
  provenance a pass actually interpreted even after a later pass replaces the
  live `drawing_identities` row. v16 rows keep NULL and use the documented
  compatibility fallback; no historical coverage row or identity is rewritten.
  The legacy fallback credits a live identity to a v16 pass only when the pass
  completed and its recorded window contains the identity's creation time, no
  other pass window overlaps that time, the pass recorded `resolved`, and the
  source SHA-256 agrees. Missing, unparseable or overlapping timestamps are
  reported as stale/unresolved rather than attributed by guesswork.

### 19.4 Stage 1 measured evidence (synthetic crop, development machine)

`python -m bim_engine.ocr_qualification --workdir <isolated-temp-dir> --json`
produced:

- cold engine initialisation: **1,994.2 ms**
- first OCR (after cold init): **4,187.6 ms**
- warm OCR, same session: **3,423.6 ms**
- cache lookup: **0.47 ms**
- observed process RSS after warm OCR: **194.8 MB**
- configured ONNX threads: **4** intra-op / **1** inter-op
- peak model weights: **30.3 MB**
- all correctness, provenance, bbox, cache, duplicate, completeness, recovery and
  cleanup checks passed.

These are Stage 1 synthetic measurements, not production performance claims.
The architecture gate measured 7–8 s per region and up to ~1 GB RSS on its
benchmark crop; hardware, image size, thread settings and allocator retention
vary. Cold start, warm time, memory and CPU must be re-measured on the frozen
sidecar and a clean Windows installation.

### 19.5 What Stage 1 deliberately does not do

- No OCR in the default `grunn`/`heild` or V2 execution path.
- No OCR in the installed application, frozen sidecar or installer.
- No title-block/identifier/reference/reconciliation/rule behaviour change in
  Stage 1 itself (Stage 2 changes native identity interpretation separately, see
  §21).
- Stage 1 itself adds no native/OCR fusion, duplicate suppression across native
  and OCR, or promotion of OCR text to facts. Stage 3 implements these behind two
  explicit experimental flags; see §22. The default pipeline is unchanged.
- No provider prompt change and no live DeepSeek call.
- No claim that the 44-drawing failure is resolved.
- No production database migration or installed-data modification during Stage 1
  development; migrations were exercised only on disposable synthetic DBs.

### 19.6 Stage 2 and Stage 3 status

Stage 2 is implemented as **native-first generalisation** (§21). It adds
spatial/template-free title-block candidates, a multilingual label lexicon,
collection-adaptive identifier grammar including short IDs, direction-aware
native text grouping and evidence-based profile selection.

Stage 3 is implemented as **experimental native/OCR fusion**, default OFF, in
isolated development only (§22). It adds selective local OCR, a canonical
native/OCR projection, duplicate/conflict handling and truthful read coverage.
It is not packaged, not advertised, and does not change the installed release.

### 19.7 Offline Core 1 — OCR evidence into the normal engineering path

**Status: implemented in source, unreleased, not independently reviewed.**
The normal source-analysis entry point gains one explicit qualification switch,
`bim_engine ... --offline-ocr` (or the equivalent
`Config(ocr_experimental_enabled=True, ocr_fusion_enabled=True)` in an isolated
test). A frozen/installed sidecar still fails closed because
`ocr_feature.ocr_feature_enabled` requires the explicit qualification marker.
The desktop bridge is deliberately not wired, so the installed 0.7.9 shell cannot
activate OCR.

The routing decision is unchanged: native extraction runs first; the existing
`ocr_policy` planner decides whether OCR is required from native sufficiency,
image coverage, sparse/line-work and title-block signals. OCR is region-first and
cache-aware. The new integration is downstream of fusion:

```
index_page
  → integrate_page_ocr (existing policy/runtime/cache/fusion)
  → ocr_engineering_evidence.admitted_dimension_spans
       · native/OCR agreement: not re-admitted (native is authoritative)
       · OCR-only numeric observation: admitted by confidence
       · native/OCR conflict numeric observation: admitted as an alternative
       · low-confidence / non-numeric / unclassified: refused and counted
  → detect_dimension_annotations(spans = native rows + admitted OCR spans)
  → enrich_annotation_provenance (evidence_json: origin, observation id,
       region, confidence, engine/model, render id, page/source hash,
       admission class; comparison_eligible is never set from OCR text)
  → store_dimension_annotations (existing table, additive evidence only)
```

The existing printed-dimension detector remains the only annotation extractor.
OCR spans may use a wider physical text-size band (up to 20 pt) because a scanned
drawing renders the same printed value at a different size; the native band
(4–10 pt) is unchanged.

### 19.8 Offline Core 1R — the OCR value reaches an existing V1 consumer

**Status: implemented in source, tested (synthetic and one real pinned-model
pair), unreleased, not independently reviewed.** Offline Core 1R adds a second,
strictly gated path beside the annotation layer:

```
OCR_ONLY supported dimension value (never S2/unit/class text; never a
native/OCR conflict alternative)
  → existing detect_tagged_dimension_evidence
       native explicit element mark
       native closed footprint + separate leader
       native dual-axis dimension lines + extension ticks
       drawn-size / native declared-scale agreement
       native printed-mm declaration + native element-class note
  → dimension_chains(evidence_origin="ocr", component_provenance,
       comparison_context_origin="native", full OCR provenance)
  → existing run_native_dimension_comparison (V1 type level)
       compare_dimension_pairs over persisted shared_element_mark edges
  → existing visual_comparisons + visual_findings identity
```

The chain detector receives only a bare supported dimension number from OCR
(`is_supported_dimension_number_text`). An OCR observation containing `S2`,
`5000 mm`, a class note, an identifier or a scale is still preserved in the OCR
store, but it is not a dimension-number candidate and cannot supply chain
context. Inside the detector, element marks, unit declarations and class notes
must be native-backed; an OCR-only scale is recorded as `scale=ocr` and
quarantines the chain. Each chain persists the true origin of its dimension
value, mark, class note, unit, scale, footprint, leader and terminations. A
hybrid chain is therefore never presented as entirely native, and
`include_ocr=False` excludes any chain whose comparison-relevant evidence
depends on OCR context.

The three evidence levels are explicit:

- **A** — OCR text only, no grounded geometry/context; advisory, never compared.
- **B** — OCR text with a grounded view/line/note context, or with corroborating
  geometry but **no admitted element-bound chain**, and no comparison admission;
  advisory, never compared. A corroborated annotation without a chain is Level
  B, not Level C.
- **C** — OCR text plus independent native geometry, terminations, scale
  agreement and an **actually admitted** element-bound chain. Only Level C is
  admitted to the existing V1 type-level comparison, as an advisory
  `ocr_corroborated_candidate`. Its basis is
  `ocr_corroborated_tagged_dimension_chain`; pipeline `v1_ocr_assisted`; evidence
  class `ocr_geometry_corroborated`. The finding producer is
  `v1_ocr_assisted`, origin `v1_ocr_assisted_comparison`, provenance class
  `deterministic_ocr_corroborated`; it is never projected as V2 or as purely
  native evidence.

OCR confidence is not an admission signal. A high-confidence value without
geometry produces no chain, no comparison and no finding. `comparison_eligible`
becomes `1` only on a Level C annotation whose exact OCR observation id is bound
to the admitted chain; that is evidence admission, not a confirmed dimension or
defect. The native value remains authoritative in a native/OCR conflict.

V2 remains native-equivalent: `extract_native_dimensions` / the drawing model
defaults to `include_ocr=False`, so V2 findings are unchanged and V2 does not
inherit OCR chains in this slice. The V1 comparison is opt-in through
`Config.ocr_engineering_comparison_enabled` (set by `--offline-ocr`) and is
separate from the Stage 4B-2 `native_dimension_comparison_enabled` flag.

Warm-cache reuse is proven only with the exact same engine identity, manifest,
model hashes, render/preprocessing parameters and source hash. A cache-key change
is a cache miss, not a warm run. An engine/region failure is persisted as
`ocr_regions.inspection_status=ocr_failed` with `status=failed`, the page stays
partial/limited, and the identity evidence records `ocr_execution_status=failed`
or `limited`; it is never presented as a successful OCR-assisted analysis.

Coverage (`analysis_coverage.COVERAGE_VERSION` 1.5.0) reports
`engineering_evidence` (all annotations, native vs OCR) and
`ocr_engineering_evidence` (OCR total, geometry-corroborated,
comparison-admitted, observed/ambiguous advisory), and adds explicit limitations
for OCR-derived values. The native-complete + unresolved-applicable-identity
downgrade applies whether or not OCR is required. Contradictory “native
evidence is complete; OCR not required” wording is not emitted for a page without
readable native text.

No schema change, no migration, no new table, no second comparison/finding
pipeline, no provider path, no cloud OCR, no model download. `INDEX_RULE_VERSION`
stays 2.6.0 because native-only indexing output is unchanged; the OCR integration
has `OCR_ENGINEERING_EVIDENCE_VERSION` (1.2.0 after the 1R-C correction), the V1
comparison integration has `NATIVE_DIMENSION_COMPARISON_VERSION` (1.3.0 after
1R-D), and the existing `OCR_INTEGRATION_VERSION` (1.1.0) is unchanged. The 1R-C
correction adds no schema change; it changes only Python-side admission/projection
semantics and the report label. The Phase 5H/5I registries were
re-baselined only for the new basis constant, with the frozen evaluation
artifacts untouched.

### 19.9A Offline Core 1R-D — semantic invalidation of persisted engineering evidence

**Status: implemented in source, tested, unreleased, not independently
reviewed.** An unchanged PDF source hash and an unchanged `INDEX_RULE_VERSION`
are not proof that a *derived* engineering interpretation is current. 1R-D adds
a separate admission version to every persisted tagged chain:

```
CHAIN_EVIDENCE_ADMISSION_VERSION = 1.0.0   (chain_json)
  dimension_chains.evidence_admission_version + complete component_provenance
  OCR annotation evidence: ocr_engineering_version + ocr_provenance
```

The version is deliberately separate from `TAGGED_DIMENSION_EXTRACTOR_VERSION`:
the geometry extractor is unchanged, while the rules that decide which component
may establish element identity/comparison context changed in 1R-C. A chain
without the current admission version or complete per-component provenance is
legacy: it is preserved but never becomes a current observation. Missing
provenance is never inferred as native, and a native claim containing an OCR
component is refused. V1 and V2 `include_ocr=False` both exclude it.

`IndexStore.evidence_revalidation_pages` is the narrow invalidation boundary. It
returns only pages that actually carry a stale chain or stale OCR annotation, and
`index_run` returns those pages to the existing pending queue. Native-only pages
without such evidence are not re-extracted. `INDEX_RULE_VERSION` stays 2.6.0 and
there is no schema/migration change. Raw OCR observations and the verified OCR
cache are excluded from this check and remain reusable; a warm re-index performs
zero new inference.

While any page is stale, `run_native_dimension_comparison` returns
`deferred_evidence_incompatible` instead of a completed comparison. The review
contract marks the stored native comparison and its findings stale, excludes them
from current counts/PDF confirmed buckets, and preserves the historical review
row. After revalidation, detection creates a fresh comparison container; an
unsupported legacy finding is not re-created and its accepted review remains as
stale history. Interrupted revalidation leaves the page pending, not a partially
rewritten current chain. Versions advanced by this slice:
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.3.0, `NATIVE_DIMENSION_EXTRACTOR_VERSION`
1.7.0 and `DIMENSION_ADAPTER_VERSION` 1.3.0; V2 plan/manifest identities therefore
refuse older durable plans.

### 19.9B Offline Core 1R-E — V2 evidence dependency and OCR coverage truth

**Status: implemented in source, tested, unreleased, not independently
reviewed.** 1R-D made the *V1* comparison and coverage honest while a page's
derived evidence was incompatible. Two derived projections still disagreed:

- a V2 canonical finding/comparison could stay current because V2 staleness was
  derived only from `latest_visual_run_id`;
- coverage classified OCR annotations by `engineering_admission` without asking
  whether that admission contract was still current.

`IndexStore.evidence_revalidation_state()` is now the one read-side state used by
both `evidence_revalidation_pages()` and the projections. Per page it records
chain compatibility/usability, current/stale OCR annotations, the coverage-pass
generation and a derived evidence generation built only from existing durable
rows. Every persisted chain is validated, so corrupt component provenance under a
current version string still fails closed.

A V2 dimension comparison persists an additive `evidence_dependencies` snapshot
inside its existing `deterministic_json`:

```text
EVIDENCE_DEPENDENCY_VERSION = 1.0.0
  chain_dependent: bool
  pages: {page_uid: {generation, chain_stale, annotation_stale,
                     has_chains, chain_comparison_current}}
```

There is no new table or column and no schema migration. Because the snapshot is
part of the existing comparison dedupe identity, a comparison produced again
against revalidated evidence is a genuine refresh; an old row is never silently
reused. `review_contract._comparisons()` marks a V2 row machine-stale when its
snapshot no longer matches current evidence, a dependent chain is
incompatible/not comparable, or its dependency cannot be established.
`_visual_findings()` additionally requires a current V2 comparison with the same
page/element/property/direction signature; the comparison's dependency snapshot
is the freshness authority, so applying a review edit alone cannot make an old
projection current.

Invalidation is page-scoped: only results whose source/target anchors include the
incompatible page become stale. Removing the incompatibility by re-indexing is
not enough to reactivate a historical result; a fresh V2 comparison/materialization
is required, after which an identical claim becomes current, the accepted human
review is preserved and no finding row is duplicated. `counts.confirmed_current`,
`current_by_review_status`, PDF confirmed/stale buckets, coverage and the recorded
V2 analysis-mode completion all consult the same state.

Coverage (`COVERAGE_VERSION` 1.6.0) now separates `annotations_total`,
`annotations_current`, `annotations_stale`, current
`geometry_corroborated`/`comparison_admitted`, their stale historical counts and
`deferred_comparison_candidates`. A stale OCR annotation is preserved and its raw
cache remains reusable, but it is never counted as current admitted engineering
evidence and never described as having entered a current valid comparison. Stale
OCR evidence forces `engineering_analysis_status=partial` and an explicit
limitation; the PDF and Results UI show total/current/stale counts separately.

`CONTRACT_VERSION` advances 1.11.0 → **1.12.0**. `INDEX_RULE_VERSION` stays
2.6.0; the V1 comparison 1.3.0, native extractor 1.7.0, dimension adapter 1.3.0,
OCR engineering evidence 1.2.0 and schema v17 are unchanged.

### 19.9C Offline Core 1R-F — value-specific claim identity and legacy chain proof

**Status: implemented in source, tested, unreleased, not independently
reviewed.** 1R-E made V2 currentness depend on page evidence generations, but
its finding-to-comparison signature covered only
`(pages, element, property, direction)`. Two errors followed:

- a historical 500-vs-550 claim became current after the source was re-extracted
  to 500 vs 500 (or coexisted with a new 500-vs-510 claim);
- a legacy chain-dependent comparison with no dependency snapshot remained
  current when its chain rows were gone, because a coverage-pass generation still
  existed.

`review_contract` now builds one canonical claim signature on both sides:

```text
(sorted pages, element, property, direction,
 normalised value-by-page, per-side canonical unit, per-side datum,
 canonical outcome)
```

The two sides are ordered by page uid, so a reversed source/target orientation is
the same claim. Normalised numbers are compared at 3-decimal canonical precision;
raw display text is not substituted when a normalised value exists. A missing,
non-numeric or unknown component makes the signature `None`, so a historical
finding fails closed with `comparison_dependency_unknown` rather than matching
unrelated evidence. A finding whose claim no longer matches a current comparison
is `comparison_claim_not_current`. A changed claim creates a new finding; the old
row keeps its fingerprint and accepted review as stale history. Identical
evidence keeps the same `visual_finding_id` and accepted review and creates no
duplicate.

`IndexStore.evidence_dependency_is_current()` and
`review_contract._v2_pages_compatible()` now require, for every page of a
`chain_dependent` comparison (current state **and** recorded snapshot):
`chain_stale=false`, `has_chains=true`, a present chain evidence generation and
`chain_comparison_current=true`. A snapshot that records no consumed chain for a
chain-dependent result, or a chain row with no generation of its own, also fails
closed; a coverage-pass timestamp cannot stand in for either. Missing proof is
`source_evidence_unproven:<page>`; an existing but non-comparable chain is
`source_evidence_not_comparable:<page>`; a changed generation remains
`source_evidence_revalidated_since_result:<page>`. Non-chain results (native
level, axis span, specification, model-localized advisory) are not suppressed.

The existing detection coverage projection now receives `v2_results_stale`, so an
unconfirmable V2 comparison/finding makes `native_comparison_complete=false` and
the projected engineering rules `partial`. `counts.confirmed_current`,
`current_by_review_status`, analysis-mode completion, the Results contract and
the PDF confirmed/stale buckets all consume the same machine-staleness state.

`CONTRACT_VERSION` advances 1.12.0 → **1.13.0**.
`EVIDENCE_DEPENDENCY_VERSION` stays 1.0.0 (snapshot shape unchanged, validation
stricter); `COVERAGE_VERSION` 1.6.0 and `INDEX_RULE_VERSION` 2.6.0 are unchanged.
No schema, comparator, provider, OCR engine/scheduler, bridge, installer or
release change.

### 19.9D Offline Core 1R-G — per-chain evidence freshness

**Status: implemented in source, tested, unreleased, not independently
reviewed.** 1R-F required current chain evidence for every dependent *page*, but
the state it consulted (`has_chains`, `chain_comparison_current`,
`chain_generation`) only proved that *some* chain survived on that page. A V2
width comparison could therefore remain current after its consumed width chain
was deleted, because the page's depth chain still satisfied the page-level test.
The same defect reproduced with and without the additive dependency snapshot and
also when the width chain's own generation was emptied.

`IndexStore.evidence_revalidation_state()` is still the one shared read-side
projection, but each page entry now also carries a per-chain map keyed by the
canonical `chain_key`. A record names the element mark, property, direction,
value, unit, scale, validation status, evidence origin, own `created_at`,
admission/provenance compatibility and comparison eligibility. The projection is
built from the same single run-scoped query; no per-finding scan or second
evidence store was added.

The tagged-chain value adapter records the exact durable
`evidence_geometry.chain_key` it consumed in each comparison anchor. The
read-side validator (`review_contract._v2_chain_evidence_current`) resolves that
key in the current page map and requires:

- the exact record exists (a missing key is never replaced by a similar row);
- extractor and `chain_evidence_compatibility` admission are current;
- the chain is comparison-eligible (native, or OCR with an explicitly native
  comparison context) and its validation status is not quarantined;
- page, element mark, property, direction, normalised value, unit and recorded
  scale agree;
- the chain has its own durable generation.

A historical anchor persisted before `chain_key` existed uses a strict
page/element/property/direction/value/unit/footprint/boundary match; zero or more
than one match fails closed. For a dependency snapshot, the snapshot's generation
equality remains the authority for change detection; for a legacy comparison,
the consumed chain's own generation must not postdate the result. Re-indexing
alone therefore cannot reactivate the comparison, while a fresh comparison
records the new generation/key and becomes current.

The same rule is applied in the comparison and V2-finding projections. A finding
is current only when a current comparison of the same value-specific claim
exists; its own payload must additionally name an existing, compatible,
comparison-eligible chain. Historical findings and accepted reviews are
preserved; a fresh comparison preserves the same finding id and review without
creating a duplicate. Missing/incompatible/generation-less evidence yields
`source_evidence_unproven`, `source_evidence_incompatible` or
`source_evidence_not_comparable`; a legacy chain newer than the result yields
`source_evidence_revalidated_since_result`.

`CONTRACT_VERSION` advances 1.13.0 → **1.14.0**. `EVIDENCE_DEPENDENCY_VERSION`
stays 1.0.0 because the snapshot shape is unchanged (the per-chain rule is a
stricter read-side validation); `COVERAGE_VERSION` 1.6.0 and
`INDEX_RULE_VERSION` 2.6.0 are unchanged. No schema, migration, comparator,
provider, OCR engine/scheduler, bridge, installer or release change.

## 20. Product-neutral analysis UI (Stage 1 copy update)

Teikningayfirferð is the analysis product. The local engine is always the
foundation; external AI (DeepSeek) is an optional assistant, not the product
identity. This is a **copy/presentation-only** update authorized alongside
Stage 1. It does not change analysis modes, V1/V2 routing, consent enforcement,
provider requests, stored provider identifiers, schema or execution semantics.

### 20.1 Presentation model

- `desktop/src/analysis_status.ts` is a pure mapper from authoritative state
  (authorized, consent state, whether a provider key is configured) to neutral
  copy keys. It performs no I/O, never upgrades consent and always reports
  offline availability.
- The ordinary analysis page uses "Heildaryfirferð teikninga" as the primary
  action and "Gervigreindaraðstoð — valfrjáls" for optional external assistance.
- Missing optional AI/consent is informational (`callout info`), not a warning.
  Warning styling remains for actual blockers such as stale content-bound
  consent.
- Offline availability is always stated: "Staðbundin greining er tiltæk án
  gervigreindar."
- When consent is missing: "Gervigreindaraðstoð er ekki virk fyrir þetta
  teikningasafn. Staðbundin yfirferð heldur áfram." A key-configured/no-consent
  hint is shown separately when the key state is known.
- DeepSeek remains identifiable in Settings (`settings.ai.provider.deepseek`)
  and in the detailed consent interaction, which still names the receiving
  provider and the image/crop categories that may leave the workstation.
- Internal identifiers (`v2_engineering`, `provider: "deepseek"`, API routes,
  database fields, consent records and content hashes) are unchanged.

### 20.2 Capability honesty

The analysis copy describes only implemented local capabilities: native PDF
reading, drawing index, references/relationships, deterministic engineering
checks and local visual/geometry analysis. OCR is **not** advertised: Stage 1
provides the foundation, Stage 3 provides experimental fusion behind two
default-OFF flags in isolated development, and neither is packaged or installed.
The actual 44-drawing corpus has not been used; no universal-completeness claim
is made.

Dynamic capability metadata rendering is deliberately deferred to the later UI
integration stage. Doing it properly requires a versioned capability/status
contract from the engine, which is outside this copy-only change.

### 20.3 UI verification

- `npm run test:analysis` exercises the assistance-state mapper with isolated
  fixtures: no key/no consent, key configured/no consent, stale consent, valid
  content-bound consent and unknown key state.
- `npm run test:analysis-copy` pins the exact Icelandic wording, rejects
  provider/V1/V2 branding in ordinary analysis labels, preserves provider
  disclosure in consent and Settings, and verifies no OCR is advertised.
- `npm run test:layout` verifies the existing start/resume controls, consent
  commands and provider dispatch path are unchanged.
- `npm run test:localization` and `npm run test:state` remain green.

## 21. Stage 2 adaptive native generalisation (OCR still OFF)

Stage 2 removes the narrow assumption that a valid drawing must use the familiar
SLN21/Tekla title-block template and a long multi-part number. It is a
**native-PDF-only** change: Stage 2 itself adds no native/OCR fusion (Stage 3
adds it behind separate default-OFF flags; see §22), the relationship graph and
engineering rules are untouched, and no provider request or consent behaviour
changed.

### 21.1 Modules and ownership

| Module | Responsibility |
|---|---|
| `bim_engine/titleblock.py` | Shared spatial title-block discovery. Recognises label clues, discovers structured regions from page geometry, returns multiple ranked hypotheses, and exposes the direction-aware geometry used by field association. Right/bottom placement is a prior, never a hard requirement. |
| `bim_engine/profiles.py` | Versioned profile registry, multilingual generic label lexicon, adaptive identifier grammar (`tekla`, `structured`, `dotted`, `short`), collection hints and evidence-based `detect_profile`. `get_profile("auto")` now resolves to the general-purpose profile, never Tekla by default. The `verkis_is` profile models the dot-separated Verkis sheet number and its title-block value slots; it is selected only by positive label evidence. |
| `bim_engine/textgroups.py` | Deterministic direction-aware reconstruction of text runs. Spans are grouped in their own reading frame (0/90/180/270) and are never merged across orientations. Preserves original spans, bboxes and direction metadata. |
| `bim_engine/drawing_identity.py` | Canonical identity assembly. Preserves labelled and spatial observations, raw text, page/source identity, bbox, grammar, parsed parts, normalisation steps, evidence origin, score, ambiguity and rejection reason. Still writes the existing `drawing_identities` / `titleblock_fields` rows. |
| `bim_engine/references.py` | Uses the same adaptive candidate grammar, with short body identifiers admitted only by a drawing-reference cue, callout geometry or collection membership. |
| `bim_engine/indexing.py` | Computes collection hints once per run, selects a profile from positive label evidence, passes the same hints/evidence into identity and reference interpretation, and records `INDEX_RULE_VERSION` 2.6.0. |

### 21.2 Identity interpretation pipeline

Native text coordinates are stored in the page's **unrotated** frame. The viewer
keeps the displayed `width_pt`/`height_pt` and `/Rotate`, but title-block
discovery, project metadata and OCR region planning compare against the
unrotated CropBox frame (`extraction.page_frame_size`) so `/Rotate` 90/270 does
not invert a region or shift the title block.

The same contract applies to native vector geometry (`WP2A`). `page.get_cdrawings`
reports in the identical unrotated CropBox frame as `page.get_text`, so the
extractor preserves lines, ticks, curves and rectangle edges verbatim for
`/Rotate` 0/90/180/270. Layout and engineering orientation are display concepts:
`extraction.PageCoordinateFrame` maps points, boxes and directions between the
stored and displayed frames without changing evidence coordinates. Tagged chains
therefore label a displayed-horizontal width even when a `/Rotate` 90/270 page
stores that chain on the Y axis, and title-block/scale-bar exclusions are
evaluated on the displayed sheet. Chain footprints, annotation boxes, span boxes
and line segments always remain in the stored frame, which is what the viewer's
`rectToUser` + page-rotation transform expects. An unknown rotation fails closed
rather than being treated as upright.

```text
native text spans (preserved)
  ? direction-aware runs (0/90/180/270)
  ? title-block label + spatial region hypotheses
  ? identifier candidates (raw ? grammar ? parsed parts)
  ? contextual admission (label field / filename / collection / geometry)
  ? deterministic ranking + explicit ambiguity/rejection
  ? canonical DrawingIdentity + additive evidence JSON
```

No candidate becomes a sheet identity merely because it looks like an
identifier. Short identifiers require a labelled drawing-number field, an exact
filename correlation or collection membership; an unlabeled short candidate is
retained as an observation with its rejection reason. The canonical hypothesis
array remains in `evidence_json` as `identifier_hypotheses` (including rejected
and unadmitted hypotheses); the earlier duplicate
`spatial_candidates`/`rejected_candidates` keys were removed. No schema table
was added for Stage 2.

### 21.3 Compatibility and invalidation

- `tekla_is` remains available and, when explicitly selected or supported by
  positive label evidence, keeps its own label vocabulary. Generic labels do not
  split an existing Tekla value area.
- `INDEX_RULE_VERSION` moved from `2.5.0` to `2.6.0`, so existing pages become
  pending rather than being presented as Stage 2 evidence under an old version.
- No schema change in Stage 2; v14 was current at that time. No
  production/installed database was migrated or modified.
- The shared run/candidate contract is deliberately usable by Stage 3 OCR
  evidence: OCR text can be projected onto `SpanRef`/`TextRun` objects and passed
  through the same title-block, identifier and reference interpretation.

### 21.4 Limits

- Native text only. Scanned/image-only sheets still require Stage 3 OCR.
- The real 44-drawing collection was not available; no claim is made that its
  exact failure is resolved.
- Cross-drawing graph construction, engineering-rule coverage and provider
  enhancements are Stage 4–5.
- Packaging/installer acceptance for Stage 2 has not been performed; 0.7.9 is
  unchanged and must not be rebuilt.

## 22. Stage 3 experimental native/OCR fusion (default OFF)

Stage 3 joins the Stage 1 OCR engine/store to the Stage 2 native parsers. It is
not a second application, pipeline, graph or task scheduler. The default
`grunn`/`heild` and V2 paths remain native-only; both an isolated development
flag and the Stage 1 master flag are required.

### 22.1 Activation

| Flag | Default | Meaning |
|---|---|---|
| `ocr_experimental_enabled` / `BIM_OCR_EXPERIMENTAL` | OFF | Stage 1 master opt-in (qualification tool, OCR engine tests). |
| `ocr_fusion_enabled` / `BIM_OCR_FUSION` | OFF | Stage 3 indexing fusion. Requires the master flag. |

The installed application, frozen sidecar and accepted installer 0.7.9 do not
set either flag. OCR requires no API key and makes no provider request.

### 22.2 Flow

```text
native page signals + existing geometry
  -> OCR policy (none / region / full page / bounded tiles)
  -> render planned crops with the existing renderer
  -> local RapidOCR/ONNX inference (one engine per indexing run)
  -> ocr_* evidence persistence (isolated tables)
  -> canonical native/OCR fusion
  -> existing Stage 2 title-block/identity/reference parsers
  -> existing relationship graph, deterministic rules and reporting
```

A raster-only page is automatically tiled and also gets one broad right/bottom
title-block crop so a long line is not split at a tile boundary. A mixed page
OCRs only image-dominant/missing-text regions. A well-read native page is not
OCRed merely because OCR exists; native ambiguity (`0/O`, `1/I`) is preserved as
identity evidence, not used as a reason to OCR a complete sheet.

### 22.3 Modules

| Module | Responsibility |
|---|---|
| `ocr_fusion.py` | Project OCR observations onto `SpanRef`/`TextRun`; agree/conflict/OCR-only classification; tile and truncated-fragment duplicate suppression; ambiguity variants; reference duplicate suppression. |
| `ocr_integration.py` | Page signals, policy plan, bounded render/OCR, cache reuse, region/run persistence, optional raster title-block prior, completeness recomputation. |
| `analysis_coverage.py` | Run-level coverage separate from task completion (extraction, OCR, indexing, references, rules, limitations). |
| `indexing.py` | Feature-flagged integration point, run-level coverage, page/region cancel hook. |
| `drawing_identity.py` / `references.py` | OCR provenance, conservative OCR confidence, complete-line tie-break and duplicate control; no second parser. |

Schema v16 is additive: pass-scoped coverage history
(`analysis_run_passes` + `analysis_run_pass_completeness`), identity
applicability/provenance, recorded blank-region inspection, OCR plan
generations, a renderer version in render-dependent cache identity, and the
latest plan's `deskew_degrees`. Schema v17 adds a compact
`identity_snapshot_json` to the run-scoped and pass-scoped coverage rows so each
pass keeps the identity/provenance it interpreted after the live
`drawing_identities` row is replaced. `text_spans` remains native-only;
OCR observations stay in `ocr_*` tables. Fused runs reuse the existing
`drawing_identities`, `titleblock_fields`, `text_groups`, `references` and graph
contracts. OCR source bytes are resolved through the registered project-file
resolver, copied to an immutable snapshot whose hash is verified, and the
original is rechecked at the page boundary; a changed source fails closed. The
snapshot root is app-owned, cleaned deterministically on runtime close, and
crash leftovers are reclaimed by a bounded marker-guarded startup sweep that
preserves active runs and never follows links.

### 22.4 Evidence rules

- Agreement: one canonical run with native coordinates, linked to both raw
  observations.
- OCR-only region: text is exposed to the shared parsers with OCR provenance and
  confidence; contextual admission rules are unchanged.
- Disagreement: both observations are retained; native text is never silently
  replaced.
- Duplicate control: duplicate OCR tiles/crops and truncated fragments are
  suppressed; the same text at a genuinely different position is preserved.
  Native/OCR duplicate references are suppressed with native priority.
- Uncertainty: OCR confidence alone cannot promote a candidate to a verified
  fact; ambiguity is retained for review.

### 22.5 Coverage and completion

`complete` on indexing/detection keeps its legacy task-execution meaning.
`analysis_coverage` / `coverage_status` separately reports
`fully_analyzed`, `partially_analyzed`, `not_analyzed`,
`analyzed_with_findings` or `analyzed_with_no_reportable_findings` (the last two
only after the deterministic rules complete). A raster page that produced no
text is `unread`; a mixed page with readable native evidence and failed required
OCR is `partially_analyzed`. OCR success is not engineering understanding;
`engineering_analysis_status` stays `not_evaluated` until rules run.

The original 2026-10-23 gate found this definition insufficient for drawing
identification: a mixed 90-degree scanned title block could be OCRed, produce no
identity, and still be reported `fully_analyzed` because all required regions
were "read". The completeness projection was page-scoped (not run-scoped), so a
historical run's coverage could be rewritten by a later run; see
`PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` (preserved as failed-gate evidence).

The remediation implements the corrected contract (schema v15; closure v16;
narrow closure v17):

- read coverage is pass-scoped: `analysis_run_passes` names each processing
  attempt, `analysis_run_pass_completeness` is append-only history, and
  `analysis_run_completeness` remains the latest-row pointer. A same-run
  re-index cannot inherit an earlier pass's success; OCR-disabled and failed
  re-indexes write explicit current-pass rows. Each pass row also stores the
  compact identity/provenance snapshot it interpreted, so a later successful
  pass cannot erase the earlier pass's evidence;
- OCR regions carry a stable `generation_id` derived from the analysis run,
  page, source hash, plan signature and engine/model/renderer generation; superseded
  generations stay auditable but are excluded from current evidence;
- interpretation is a separate `identity_status` (`resolved`, `ambiguous`,
  `unresolved`, `not_applicable`, `insufficient`) plus
  `identity_applicability`; a required identity that is neither resolved nor
  explicitly ambiguous downgrades the page, unless the page is positively
  classified non-drawing. Admitted competing title-block identifiers make the
  page ambiguous and block a clean `fully_analyzed` result even when native
  authority selects one candidate;
- `coverage_status` is read+identity coverage; `overall_status` additionally
  requires the applicable engineering rule set to complete. The three
  dimensions are exposed independently.

### 22.6 Durability

OCR work is keyed by source/page/region/engine/model/renderer/preprocessing.
The renderer version and the engine/model generation are part of that identity;
a warm cache performs no render and no inference. `ocr_cache_key` preserves
existing non-deskew keys, so an unrelated software change does not invalidate a
valid cache entry. `index_run` recovers interrupted work for the current
analysis run only, not globally. Completed current-generation work is not
invalidated by historical pending regions. Cancellation is honored at safe
page/region boundaries; unprocessed regions stay pending and the OCR run is
interrupted, never completed. A page is left pending unless the current plan has
no unprocessed required region. The V2 job layer still does not pass a cancel
callback into this hook (documented limitation).

### 22.7 Measured isolated evidence

Real local OCR in an isolated environment (network blocked): **23 passed** in
802.38 s. The suite now includes raster 90/180/270, skew 5°, mixed native/rotated
title block, rotated reference and an independently computed bbox/evidence-crop
check. All five title-block fixtures recovered `A-101`; the reference-only page
recovered `S-202` and produced no false identity. Base suite: **2,049 passed,
12 skipped**. Full Rust: **157 passed, 1 ignored**. Desktop typecheck and
contracts: **99/99 layout**, localization/analysis/copy/state passed. Packaging
contracts passed with **two** host-dependent skips (the release-publication
symlink scenario and the qualification historical-artifact scenario).

Remediation benchmark (`tools/benchmark_stage3_remediation.py`, disposable
synthetic fixtures): cold OCR 10.7–57.3 s per raster page, warm re-index
0.04–0.07 s with 0 inferences and cache hits; observed process peak RSS 633 MB;
fusion candidate enumeration for 5,000 native × 5,000 zero-overlap OCR runs fell
from 45.96 s (global fallback) to 0.048 s (bbox grid), a 968× improvement. These
are not production accuracy or performance claims.

### 22.8 Limits

- Rotated/skewed raster-only text is verified only on synthetic fixtures. The
  real 44-drawing corpus and real customer scans remain unverified.
- Blank raster tiles are conservatively `unread`, so raster-only coverage can be
  `partially_analyzed` even when the title block was read.
- The right/bottom title-block crop is a bounded prior, not a universal template.
- Tile planning is capped (64 default) and an aggregate 128 Mpx page budget
  forces partial coverage if exceeded; adaptive contrast returns grayscale.
- Frozen production builds fail closed unless they carry the explicit
  qualification marker; ambient `BIM_OCR_*` variables are stripped by the bridge
  and Rust launcher.
- V2 job-layer pause/resume wiring and Stage 6 packaging are not done.
- The original final gate (2026-10-23, SELF-REVIEW) **FAILED** on the coverage,
  generation, source-integrity and rule-scope issues. The remediation outcome
  and closure evidence are recorded in §22.9 and
  `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` (the original failed-gate section is
  preserved). At the time of that closure Stage 4 had not begun. The later
  bounded Stage 4A read-only audit and Stage 4B-P1 evidence-provenance/deferral
  slice are separate, owner-authorized changes; Stage 4B-P2 and later remain
  unauthorized.

### 22.9 Final-gate remediation outcome (2026-10-23)

| Defect | Correction | Verification |
|---|---|---|
| N1 rotated/skewed raster identity | bounded 0/90/180/270 candidate set, label-order uprightness, bounded ±5° deskew fallback, correct polygon inverse transform | real OCR 90/180/270 and 5° skew recovered `A-101`; bbox/evidence crop check passed |
| N2 run-scoped coverage | additive `analysis_run_completeness` keyed by run+page; legacy page-scoped table preserved but not used for reporting | later failing run cannot change earlier run; feature-disabled run reports `not_evaluated`; cache reuse isolated |
| N3 stale generations | stable `generation_id`; generation-suffixed region keys; current-generation counts only; scoped recovery | old pending generation remains auditable and does not interrupt the current plan |
| N4 source integrity | source resolution/hash before durable OCR run/region; TOCTOU stat recheck around render; evidence rejected on change | changed/missing source creates no OCR run or region |
| N5 rule completeness | deduplicated selected rule IDs, full applicable-set comparison, executed/failed/incomplete/not-applicable counts | one rule, repeated rule ID, interrupted, failed and full-set tests; run/status/report agree |
| N15 fusion fallback | bbox-cell index; no global same-orientation fallback; dedupe and cross-block grouping use spatial indexes | 968× candidate-enumeration improvement; boundary/rotated cases retain links |

Classification of this remediation remains **SELF-REVIEW** unless an independent
review is performed. At the time of this remediation Stage 4 had not started and
requires a fresh adversarial gate; the later Stage 4A/4B-P1 authorization is a
separate bounded change recorded in `PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md` and
`PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md`.

### 22.10 Stage 3 F1–F10 closure (2026-10-23)

The subsequent closure supersedes the run-scoped-only model:

- coverage is **pass-scoped** (schema v16): `analysis_run_passes` +
  `analysis_run_pass_completeness` history, with
  `analysis_run_completeness` as the latest-row pointer. A same-run re-index
  with OCR disabled or a failed page writes an explicit current-pass row and
  cannot inherit an earlier pass's success;
- `identity_applicability` distinguishes drawing-like, non-drawing and
  insufficient-evidence pages; a positively classified cover/notes/index page
  is `not_applicable`, not an unresolved drawing;
- identity provenance is exposed separately (title-block-confirmed,
  native/OCR-supported, filename-only, conflicting, ambiguous, unresolved, not
  applicable, insufficient);
- a bounded local blank/line-work pre-check records `inspected_no_text` and
  skips inference only for confident blankness; faint/line-work content still
  reaches OCR;
- OCR renders from an immutable verified source snapshot; the original is
  stat-checked at the page boundary. Observation queries require an explicit
  region/generation/run scope and exclude failed/superseded regions unless the
  audit flag is deliberate.

Evidence: `PHASE35_STAGE3_CLOSURE_2026-10-23.md` and
`snapshots/phase34-stage3-closure/`.

### 22.11 Stage 3 narrow closure (2026-10-23)

The narrow closure addresses the two residual review findings without a new
identity engine or pipeline:

- **schema v17** adds `identity_snapshot_json` to the run-scoped and pass-scoped
  coverage rows. The live `drawing_identities` row is replaced on re-index, so
  the snapshot is what makes pass history independent. Coverage derives
  `selected_pages`/`resolved_pages`, support provenance and conflict counters
  from the current pass's snapshot (plus source-hash agreement), never from an
  earlier pass's live row.
- **conflicting title-block evidence**: admitted title-block hypotheses from
  distinct evidence origins with distinct normalized identifiers are exposed as
  `conflicting_pages` and `competing_titleblock_pages`; any admitted competing
  identifiers make the identity ambiguous. The native selection remains in
  `drawing_identities`, but the page is not a clean `fully_analyzed` identity and
  the competing value does not become a graph/reference key.
- **snapshot lifecycle**: `OcrRuntime` owns its root, closes deterministically
  through `index_run`'s `finally` and context-manager support, and a bounded
  startup sweep reclaims only marker-matching crash leftovers with conservative
  liveness/staleness checks. Budgets fail closed; links and unowned paths are
  never followed or deleted.

Evidence: `PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md`,
`tests/test_stage3_narrow_closure_2026_10_23.py` and
`tests/test_stage3_snapshot_lifecycle_2026_10_23.py`.

The aggregate conflict projection described here was correct, but the persisted
pass-scoped completeness row still recorded `identity_status=resolved` and
`page_status=fully_analyzed` for the same page. Section 22.12 closes that
discrepancy; the historical claim is preserved here and corrected there.

### 22.12 Stage 3 final two-blocker closure (2026-10-23)

A separate-session adversarial review found two reproducible defects in the
narrow closure. Both are fixed inside the existing schema and controller:

- **A1 — historical v16 attribution.** The compatibility fallback previously
  accepted a live identity whose creation time was merely after the selected
  pass started, so a later pass's live identity could be credited to an older
  pass. The fallback now requires a completed pass window that contains the
  identity creation time, no overlapping pass window, a `resolved` pass row and
  source-hash agreement. A v17 marker or pass snapshot remains authoritative.
  Unproven legacy attribution is reported through `stale_identity_pages` and
  `unresolved_pages`; it is never turned into historical certainty. Historical
  pass rows and identities are not rewritten.
- **B1 — persisted ambiguity.** `identity_status_from_evidence` is the single
  status decision used by native, fused and OCR indexing. It evaluates admitted
  competing title-block hypotheses and explicit ambiguity before treating a
  selected `full_identifier` as resolution. An admitted conflict persists
  `identity_status=ambiguous` and downgrades `page_status` to
  `partially_analyzed`, matching the aggregate coverage projection. The native
  selection remains the live identity; the competing value is evidence only.
  Unadmitted OCR noise is excluded because only admitted title-block hypotheses
  are considered.
- **Migration evidence.** v16→v17 remains additive; a regression builds a
  genuine v16 database, migrates it through the production path, and asserts
  that pass, completeness and identity rows are preserved verbatim and
  `identity_snapshot_json` stays NULL until a new pass writes it.

Verification on the fixed tree: full Python suite **2,063 passed, 12 skipped**
(829.60 s); real local RapidOCR (network blocked) **23 passed** (998.28 s);
OCR qualification **5 passed**; Rust **157 passed, 1 ignored**; desktop
typecheck and contracts passed (layout 99/99); packaging contracts passed with
two host-dependent skips. Baseline reproduction against the pre-edit checkpoint
failed both new regressions before the fix.

Evidence: `PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`,
`tests/test_stage3_two_blocker_2026_10_23.py` and
`tests/test_stage3_narrow_closure_2026_10_23.py`.


## 23. Stage 4B-2: ordinary V1 reuse of the type-level comparison (2026-10-24)

**Status.** Implemented in source, **feature-flagged OFF by default** and not
wired to the bridge or installed analysis. It reuses the existing deterministic
comparison; it is not a second comparator, parser, geometry library, relationship
graph, finding store or OCR/provider path. Installed MAIN 0.7.8, accepted offline
0.7.9 and all production data are unchanged.

### 23.1 Why the integration is safe

The V2 engineering pipeline already contained a genuine deterministic,
type-level dimension comparison
(`skill_dimension.compare_dimension_pairs` over `DimensionObservation` values,
with `build_dimension_candidate` for an advisory candidate). Stage 4B-2 adds only
a value adapter and an orchestration boundary:

```
persisted V1 dimension_chains
  -> skill_dimension.native_tagged_dimension_observations()   (existing evidence)
  -> compare_dimension_pairs()                                (existing comparator)
  -> build_dimension_candidate()                              (existing candidate)
  -> VisualStore.record_comparison_once / upsert_visual_finding
```

`native_dimension_comparison.py` is the boundary. It never re-extracts a PDF,
never builds geometry, never starts a visual job and never calls a provider.

### 23.2 Gate A — independent type-level correspondence

A subject is exactly:

```
(normalized explicit element mark, declared property, measurement direction)
```

The compared value is **not** part of the key. Two observations are admitted only
when all of the following hold:

- both are persisted V1 native tagged chains (`DIM_BASIS_NATIVE_TAGGED_CHAIN`);
- both are `validated` and carry `element_type=column`, an explicit
  `COLUMN TYPE <mark>` identifier, `matching_basis` containing
  `explicit_element_mark`, and a printed-millimetre unit basis;
- the property is `cross_section_width` (horizontal) or
  `cross_section_depth` (vertical);
- the pages are connected by an existing persisted
  `EDGE_SHARED_ELEMENT_MARK` edge whose evidence names the same mark and
  property. Drawing-reference edges alone are not enough, and no pair is created
  from equal values.

The value adapter is read-only and run-scoped. It never invents an identity or
upgrades a quarantined chain.

### 23.3 Gate B — revision, project and current-source validity

The native dimension observation does not carry `revision_context`, so V1
establishes comparability from existing title-block and run evidence. For the
pair to be admitted, **both** pages must have:

- a non-conflicting drawing identity;
- exactly one explicit normalized title-block issue/revision value, and the two
  values must be equal;
- exactly one explicit normalized `project_number`, and the two values must be
  equal;
- a current source page: `pages.sha256 == run_files.sha256`,
  `page_uid == content-derived id(sha256, page_index)`, and
  `extraction_status=extracted`.

Missing, empty, multiple/conflicting or different revisions or projects are
refused. The system never invents a revision, never equates missing information,
and never borrows a historical pass's identity. Two different sheets whose
revision codes differ are conservatively refused rather than assumed comparable.
A refusal is persisted as a `not_comparable` comparison record, produces no
finding, and makes engineering coverage partial.

**Stage 4B-2R conservative validation (schema v17 / contract 1.10.0).** Equal
placeholder values never establish compatibility. Punctuation-only values and
known placeholders (`N/A`, `NA`, `NIL`, `NONE`, `TBD`, `?`, `-`, …) are refused
with `revision_placeholder`/`project_placeholder`; unparseable values are refused
with `revision_unparseable`/`project_unparseable`. A project value consisting only
of zeros is a placeholder. Revision `0` is **not** globally rejected: it is
accepted when the field carries an independent explicit `REV`/`REVISION` token
(the production label/spatial evidence), and refused when the only available
evidence is an unlabelled/ambiguous `0`. The rule is deliberately fail-closed
where the evidence cannot distinguish a genuine initial revision from a
placeholder. `drawing_identities.revision_issue` is only a fallback when the page
has no issue/revision title-block field, so it cannot erase the field's explicit
`REV` evidence.

### 23.4 Gate C — integration point, activation and duplicate handling

- **Integration point.** Ordinary `DetectionController.detect` runs the
  comparison after `<index>` has completed (`index_run_meta.status=completed`)
  and after V1 reconciliation has written the shared-mark edges. If the index is
  incomplete, the comparison is deferred (not run over a partial graph) and
  engineering coverage is partial. Stage 4B-2R also requires
  `index_run_meta.rule_version == INDEX_RULE_VERSION`; a completed legacy index
  such as `0.0.0` is deferred as `deferred_index_incompatible` and cannot qualify
  as current comparison evidence. A current-version index remains reusable
  without migration. Tagged-chain extractor generation is independently checked
  by the existing value adapter.
- **Activation.** `Config.native_dimension_comparison_enabled` is the only
  control. It defaults to `False`; the bridge does not set it, so installed
  analysis never starts this workload. There is no hidden environment override.
  It must be enabled explicitly for development/tests.
- **Idempotence and cross-producer integrity.** Comparison rows reuse the
  existing durable comparison identity; V1 findings reuse the existing fingerprint
  keyed by `(run_id, fingerprint)`. A repeated detection pass refreshes the same
  rows and reports `findings_refreshed`, never a duplicate issue. A later V2
  comparison of the same native pair produces the same candidate fingerprint and
  the same durable comparison key. Stage 4B-2R preserves every producer's
  evidence under `comparison_json.provenance_variants`; the row's projected
  machine fields are chosen by deterministic evidence quality, not write order.
  A producer switch with the same engineering claim keeps a human review; a
  materially changed claim (different compared values, subject or target
  identifiers) resets the current review state and appends a
  `machine_claim_changed` audit event. The review contract exposes both
  producers' full durable comparison records and one canonical item per
  `comparison_key`.
- **Bridge status transport.** `DetectionOutcome.to_dict()` and the bridge
  `detect` step carry the real `native_dimension_comparison` result (or `null`
  when the development flag is OFF). The `index` step no longer invents that
  field.
- **Pass isolation.** The V1 comparison container id includes the index digest,
  the revision/project/current-source context and a digest of the admitted
  observations/edges. A changed input creates a new container; findings that were
  not reconfirmed in the newest V1 container are reported stale by the review
  contract. A stored pass whose index digest or integration version no longer
  matches is projected with `stale_index`/`stale_version` and its findings are
  stale. Historical rows are never rewritten.
- **Bounded work (corrected).** Only subjects with an existing shared-mark edge
  enter the comparator. Reconciliation still builds the complete pair graph per
  mark: one mark on P pages creates `P(P-1)/2` page-pair edges, which is O(P²)
  and is an existing `cross_drawing`/`tagged_dimensions` behaviour, not a Stage
  4B property. Stage 4B-2R bounds the comparison/finding work per subject with a
  deterministic anchor page (O(P) comparisons); the graph enumeration itself
  remains O(P²). Every distinct observation for the subject is preserved in the
  finding payload. Refused pairs are still evaluated for all candidate pairs and
  reported. See §23.8 for measured limits.

### 23.5 Results contract

| Outcome | Persisted record | Finding | Coverage |
|---|---|---|---|
| Comparable and equal | `comparable_equal`, outcome `equal_comparable` | none | counts as a performed comparison, not agreement proof |
| Comparable and different | `comparable_different`, outcome `different_comparable` | one existing `conflicting_dimension` advisory candidate per property (severity `inquiry`) | `analyzed_with_findings` |
| Incompatible | `not_comparable` | none | partial when a candidate subject was refused |
| Refused revision/project/source | `not_comparable`, reason `refused:<reason>` | none | partial |
| Unrelated (no shared-mark edge) | no comparison row | none | not eligible, never "compared, no issue" |

The advisory candidate carries both drawing identifiers, both source evidence
anchors (page, `pdf_x`/`pdf_y`, raw value, normalized value, unit, unit basis,
datum, validation status, evidence geometry), the shared type-level mark, the
property and direction, the delta, the comparison method/compatibility state,
revision/project context, and an explicit `scope=type_level`. Its title and
uncertainty text state that it is a type-level comparison, not a physical
instance, and not a confirmed design defect.

### 23.6 Persistence and contract versions

- **No schema change.** V1 comparison rows use the existing `visual_runs` /
  `visual_comparisons` / `visual_findings` tables. The V1 container phase is
  `v1_native_dimension_comparison`; it is a deterministic comparison container,
  not a provider visual pass.
- `NATIVE_DIMENSION_COMPARISON_VERSION=1.1.0` (Stage 4B-2R validation, index-version,
  provenance and subject-anchor semantics). This changes the deterministic
  comparison container identity; older unreconfirmed findings are stale, not
  rewritten.
- `CONTRACT_VERSION=1.10.0`: visual findings carry `origin`
  (`native_dimension_comparison`, `v2_deterministic_comparison` vs
  `visual_discovery`), a per-finding `producer`/`provenance` projection, the
  contract exposes `native_dimension_comparison` status/counts/refusals and
  `native_dimension_comparison_run_ids`, one logical comparison item per
  `comparison_key` with `provenance_kinds`/`provenance_variants`, and an additive
  `analysis_coverage` projection that preserves detection coverage.
- `REPORT_VERSION=1.3.0`: the PDF labels native and V2-deterministic comparison
  findings as mechanical (not AI), distinguishes admitted/refused/subject-anchor
  work, reports the genuine coverage status, and the AI/model finding count
  excludes deterministic comparisons.
- `V2_FINDING_MATERIALIZATION_VERSION=1.1.0` records the deterministic V2
  producer marker added to materialized candidates.
- `COVERAGE_VERSION`, `INDEX_RULE_VERSION` and `RULE_SET_VERSION` are unchanged.
  The report's `additional_reportable_findings` input makes the coverage status
  reflect advisory comparison candidates without relabeling Phase 3 findings.

### 23.7 Measured synthetic evidence and limits

On an independent synthetic two-page collection (S2 column, 500 mm vs 550 mm):
two admitted subjects (width/depth), two persisted `comparable_different`
records, two advisory candidates, no Phase 3 finding, and no duplicate on a
second pass. The 500/500 control produced two `comparable_equal` records and no
finding. A mixed revision/project/missing-unit/source-invalid fixture produced
explicit refusals and no finding. Full results are in
`PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`.

Incremental cost on that 2-page synthetic collection (5 runs, single process):
detection median 4.5 ms without the feature vs 43.7 ms with it; the comparison
module itself median 31.9 ms; traced peak ~0.2 MB. These numbers must not be
extrapolated to the real 44- or 116-drawing collections.

**Limits.** This is a type-level comparison of an explicitly marked column
cross-section family only. It does not establish physical-instance identity, does
not compare across missing/differing revisions or projects, does not run OCR, and
adds no general engineering accuracy claim. A difference is an advisory candidate
that still requires human review. The installed application does not enable the
feature.

### 23.8 Stage 4B-2R remediation semantics (2026-10-24)

The independent Stage 4B-2 review confirmed six findings. This correction keeps
the existing comparator and persistence tables and adds no schema change:

- **D1 cross-producer integrity.** `visual_findings` remains one logical row per
  `(run_id, fingerprint)`. `comparison_json.provenance_variants` preserves the
  V1-native, V2-deterministic and any provider/visual producer's full comparison
  payload plus provider/model/prompt/skill attribution. The canonical row
  projection is ranked by evidence authority, evidence class, anchor
  completeness and scope presence, with a stable serialisation tie-break. A later
  writer cannot remove `scope=type_level`, `evidence_class`, anchors, original
  values or validation metadata, and order cannot change the projected meaning.
  A V2 deterministic candidate materialized in a provider container is
  `v2_deterministic_comparison`, never a provider finding.
- **D2 conservative context.** Missing/placeholder/unparseable/ambiguous
  revision or project values never prove compatibility. Explicit `REV 0` remains
  supported; a bare ambiguous `0` fails closed. Refusal reasons are explicit and
  persisted.
- **D3 truthful transport.** Comparison status is carried by the detection
  result and the bridge `detect` step, not the index step.
- **D4 truthful coverage.** The review contract adds
  `coverage.native_dimension_comparison` and `analysis_coverage`; the PDF
  distinguishes admitted, refused and subject-anchor-suppressed work. A refusal
  never becomes a finding and never counts as a completed check.
- **D5 fan-out.** The shared-mark graph remains O(P²), but comparisons/findings
  per subject are bounded to O(P) using one deterministic anchor page. All
  distinct readings remain in the candidate payload. Measured synthetic
  collections: 2 pages → 2 comparisons/2 findings; 3 → 6 candidate pairs,
  4 admitted, 2 suppressed; 5 → 20 candidate pairs, 8 admitted, 12 suppressed;
  8 → 56 candidate pairs, 14 admitted, 42 suppressed. These are synthetic
  measurements, not real-project throughput estimates.
- **D6 stale index.** `index_run_meta.rule_version` must equal
  `INDEX_RULE_VERSION`. A completed `0.0.0` index is deferred and produces no
  comparisons or findings. Current caches remain reusable; changed source bytes,
  content-derived page ids and tagged-chain extractor versions are independently
  checked.

The feature remains default-OFF and is not wired to installed normal analysis.

### 23.9 CORE 3B cross-revision admission (2026-10-27)

CORE 3B reuses the Stage 4B-2 page-pair comparator; it does not add a second
comparison engine, evidence store, finding lifecycle, graph or schema. The only
new admission is a proven `drawing_revision_of` relationship in the existing
`shared_element_mark` subject:

- **Proof is title-block evidence, not a guessed suffix.** Both pages must have
  a non-conflicting drawing identity, the same complete, unambiguous normalized
  **printed title-block** drawing number (CORE 3B-R; see 23.10), distinct complete
  non-placeholder issue/revision values, the
  same normalized project number, current source bytes (`pages.sha256 =
  run_files.sha256`, content-derived page id, `extraction_status=extracted`) and
  at least one positively agreeing discipline/type/category field with no
  conflicting one. An identifier that embeds the revision (for example
  `...-A41`) is not split by this slice; it remains `revision_mismatch` unless
  the whole printed identifier and explicit revisions independently prove the
  pair. Similar-looking numbers are never used as a base.
- **No chronology is invented.** The persisted proof records both explicit
  revisions, `revision_order_known=false` and
  `revision_order_basis=not_established_by_authoritative_metadata`. The
  comparator's source/target order is ascending page uid, not age. The read path
  re-orients the proof to the actual comparator anchors and checks page, value,
  unit and chain key before projecting it.
- **The comparator is authoritative.** Both sides must be native
  `DIM_BASIS_NATIVE_TAGGED_CHAIN` observations; OCR-assisted cross-revision is
  refused in this slice. `skill_dimension.compare_dimension_pairs` still decides
  equality/difference/incompatibility. The durable comparison key adds the
  proven base and both revisions only for this new scope, so a revision edit
  creates a new claim instead of silently refreshing the old one.
- **Revision change is not a defect.** A changed cross-revision value is
  persisted as `conflicting_dimension`-shaped data but projected as category
  `revision_dimension_change`, severity `inquiry`, confidence
  `revision_change`, with Icelandic text that says it is a revision change, not
  a confirmed design error, and that neither revision is asserted to be newer or
  correct. An equal cross-revision value is a completed `comparable_equal`
  comparison with no finding.
- **Refusal and quarantine stay visible.** Missing/ambiguous/placeholder
  revisions, an unproven base, project/context/source mismatch and OCR-assisted
  evidence are refused (the historical `revision_mismatch` pair reason is kept;
  an additive `revision_pair_refusal` block records the precise reason).
  Quarantined same-subject chains on a proven revision pair are counted as
  coverage limitations without admission or a finding. A refusal or quarantine
  makes `engineering_complete` false; a failed/deferred cross-revision pass is
  `cross_revision_status=failed/not_evaluated` and can never be full coverage.
  Unrelated drawings with no proven pair are not treated as a requirement.
- **V2 duplicates are provenance, not current defects.** V2 is unchanged and
  may record the same value-specific page-pair claim. The review contract
  attaches an exact or subject-equivalent V2 duplicate to the canonical V1
  revision change (including the V2 review status/note) and removes it from the
  current comparison/finding counts. A stale V1 revision claim never absorbs a
  current V2 claim.
- **Current versus history.** Comparison projection adds
  `current_count`/`stale_count`, `by_current_state`/`by_current_kind` and
  `current_revision_changes`. A superseded native container (for example after a
  skill-version change) or a source-mutated comparison is preserved but excluded
  from current totals; Results shows a `Saga (úrelt)` badge and both PDFs show a
  separate history row. The existing duplicate-number Phase 3 warning is not
  reclassified in this slice.
- **Versions and boundaries.** `CONTRACT_VERSION` 1.21.0, V1 native comparison
  1.6.0, dimension skill 1.7.0, cross-revision adapter 1.0.0, PDF 1.5.2;
  `COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
  The feature remains source-only and unreleased; installed/frozen analysis,
  V2 authority, OCR packaging, the view-reference property gate and all later
  CORE slices are untouched. See `CORE3B_CROSS_REVISION_IMPLEMENTATION.md`.

### 23.10 CORE 3B-R cross-revision printed-identity authority (2026-10-27)

CORE 3B-R is a bounded correction inside the same V1 cross-revision path. It
changes no comparator, parser, evidence store, finding lifecycle, scheduler,
provider/OCR path or schema:

- **The printed title-block identifier is the only base authority.** The
  admission proof uses `drawing_identities.titleblock_identifier` (plus its
  normalized form), not `full_identifier` and not the filename. A page whose
  identity layer reports `filename_only`, whose printed number is missing or
  placeholder, or whose persisted identity evidence contains a competing
  title-block identifier is refused. A filename is supporting context only and
  can never independently authorize a revision family.
- **Ambiguity is read from persisted evidence.** `_contexts` reads
  `drawing_identities.evidence_json` and refuses any non-empty `ambiguity`. It
  independently re-derives competing admitted title-block hypotheses when the
  ambiguity field is absent, so a selected primary display number does not hide
  a competing printed number.
- **Refusals are distinct and durable.** Missing printed identity
  (`revision_pair_printed_identity_missing`) and ambiguous printed identity
  (`revision_pair_printed_identity_ambiguous`) are separate persisted reasons;
  a placeholder vocabulary exists for an already-admitted malformed value. The
  exact `page_uid` pair is retained, no base is fabricated from a filename, no
  finding is created and engineering coverage becomes partial. Valid pairs
  elsewhere in the same run remain admitted.
- **Provenance is bound to the compared pair.** `revision_pair.identity_evidence`
  records both page identities, printed and normalized title-block identifiers,
  filename context, agreement classification, ambiguity evaluation, native/OCR
  identity origin and the admission reason. The same fields are present on each
  side. When the comparator anchors are reversed, the identity provenance moves
  with the source/target sides.
- **Versions and boundaries.** `CONTRACT_VERSION` 1.22.0, V1 native comparison
  1.7.0, cross-revision adapter 1.1.0, PDF 1.5.3; `COVERAGE_VERSION` 1.6.0,
  dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
  The feature remains source-only and unreleased. See
  `CORE3BR_IDENTITY_CORRECTION.md`.

### 23.11 CORE 3B-F identity evidence authority and visual resume (2026-10-27)

CORE 3B-F is a bounded correction inside the same V1 cross-revision and job
lifecycle paths. It changes no comparator, evidence store, finding lifecycle,
provider or OCR engine, scheduler, bridge packaging or schema:

- **Evidence authority is part of the revision proof.** The identity layer now
  additively persists `evidence_json.titleblock_field_origins` for the selected
  title-block fields (native / fused / ocr / unknown). The per-field origin is
  sourced from the existing `FieldValue.evidence["evidence_origin"]`; no schema
  or parser change. A legacy identity without the map is `unknown`, not native.
- **OCR-only identity is not a base.** `_printed_identity_problem` refuses a page
  whose `ocr_only_titleblock_identity` is true or whose
  `titleblock_evidence_origin` is `ocr` with
  `revision_pair_printed_identity_ocr_supported`. A missing/unrecognised identity
  origin is refused with `revision_pair_printed_identity_authority_unproven`.
  Native and fused title-block identity remain admitted. Filename agreement is
  not corroboration and one side never inherits the other's authority.
- **Required scalar fields are independent.** The revision and project evidence
  must each be native: a native drawing number cannot corroborate an OCR-read
  revision/project field. An OCR/fused/missing per-field origin refuses the pair
  with `revision_pair_evidence_authority_unproven`. The exact reason counts are
  persisted in `cross_revision_refusal_counts`; refusal creates no finding and
  makes engineering coverage partial.
- **The visual resume decision belongs to the job step.** The shell asks the
  engine for the persisted `phase=full` visual run before forwarding `--resume`.
  If no full run exists (for example only the deterministic
  `v1_native_dimension_comparison` row), the step establishes a genuine new full
  visual pass. If a full run exists, `--resume` is preserved and the engine's
  strict compatibility checks still fail closed. V2 keeps its own ledger/resume
  semantics. A status probe failure preserves the original resume path rather
  than silently starting over.
- **Failure display is truthful.** A failed job step renders the failed step and
  the Icelandic `job.error` in the project progress card; the technical detail is
  written to the process log and is not shown as a raw traceback. A completed
  execution with incomplete engineering coverage remains a partial/limitation
  state, not a crash.
- **Versions and boundaries.** `CONTRACT_VERSION` 1.23.0, V1 native comparison
  1.8.0, cross-revision adapter 1.2.0, PDF 1.5.4; `COVERAGE_VERSION` 1.6.0,
  dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
  Source-only and unreleased. See `CORE3BF_IDENTITY_AND_RESUME_CORRECTION.md`.

### Truthful PDF execution and provider accounting (Core 3B-P, 2026-10-27)

`review_contract.py` additively projects `analysis_mode.v1` for a V1 run:
the latest persisted `phase=full` visual run's status, task counts, page-coverage
counts, failure reasons and the per-run `visual_model_responses` accounting
(external / local-refused / scripted / unclassified, with HTTP-status counts).
A completed detection stage is never treated as proof that the later full visual
pass succeeded. A recorded failed/incomplete pass forces
`analysis_coverage.engineering_rules=partial`, adds explicit
`visual_pass_complete`/`visual_pass_limitations`, and makes the shared
`_execution_status_projection` report `Lokið með villum`, `Mistókst`, `Staðvað`,
`Rofið`, `Í bið`, `Í vinnslu` or `Óvíst` with `Hlutaþekja`. The management and
detailed PDFs take `Framkvæmdarstaða`, `Verkfræðileg þekja` and the provider
statement from that one projection; the Results status helper consumes the same
`analysis_mode.v1` state. Provider truth distinguishes configured, attempted,
used, scripted, offline and unknown. A configured provider name is not evidence
of use; a local refusal is not an external response; HTTP 200 proves
communication, not useful inference or content. V2 keeps its durable ledger as
authority and is not mixed with V1 accounting. Versions: `CONTRACT_VERSION`
**1.24.0**, PDF **1.5.5**; `COVERAGE_VERSION` 1.6.0, V1 native comparison 1.8.0,
cross-revision adapter 1.2.0, dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0
and schema v18 unchanged. Source-only, unreleased. See
`CORE3BP_PDF_TRUTH_CORRECTION.md`.

## 24. Stage 4C-2 bounded concurrent V2 provider dispatch (default OFF, 2026-10-25)

The V2 engineering pass already executes dependency-ordered deterministic
specialists in a bounded `ThreadPoolExecutor` (`max_workers`) inside the single
owning run. Stage 4C-2 adds a **separate, explicitly configured** provider-dispatch
worker count (`worker_pilot`) for already-planned, independent provider intents.

- **Default.** `worker_pilot = 1` (sequential). Authorized pilot counts are 2 and
  4. Any other count requires `worker_pilot_stress=True` (synthetic-only, hard cap
  8). There is no environment-variable activation and no installed-GUI control;
  the installed shell never passes the argument. A count above 1 requires
  `BIM_V2_DEV=1` plus an authorized synthetic data root. The pre-existing
  deterministic-wave `max_workers` behavior is unchanged.
- **One pipeline, not a second one.** The concurrent path calls the same
  `plan_provider_dispatch`, the same `dispatch_task` validation, the same durable
  ledger and the same provider adapter as the sequential path. There is no new
  queue, scheduler, database, agent framework or provider stack.
- **Exclusive claiming.** `V2DurableRun.begin_provider_attempt` reserves a request
  inside one `BEGIN IMMEDIATE` transaction before the provider call. A second
  reservation for the same fingerprint returns `completed`, `in_flight`,
  `uncertain` or `not_running`, never `started`. Same-content intents are grouped
  deterministically: one leader is transmitted and followers reuse its
  observations. A leader with no usable observation does not block a genuine
  follower attempt.
- **Atomic ceilings.** The optional live request ceiling and per-content attempt
  ceiling are evaluated in the **same** reservation transaction. The request
  counter treats a row without a `provider_live` flag as possibly live
  (conservative); the content counter includes in-flight reservations as well as
  failed/uncertain history. Concurrent workers therefore cannot both spend the
  last unit of budget. Abandoned/pre-send reservations and definitively unsent
  local refusals consume no budget.
- **Live admission-scan cost (documented limitation).** With a live request
  ceiling, every admission scans all `provider_visual_read` rows of
  `v2_requirement_results` inside that same transaction. The synthetic mock
  benchmark does not supply a live ceiling and therefore does not measure it.
  The independent Stage 4C-2 review measured ≈0.4 ms per admission on a clean
  disposable database and ≈93.9 ms on one with ≈20,003 historical provider rows
  (≈2.25 s extra for 24 requests). This can affect live throughput and SQLite
  contention on long-lived databases. It is not replaced with an unsafe cached
  count and atomic enforcement is unchanged; a future authorized performance
  slice may add a reconciled durable summary or indexed identity after
  correctness verification.
- **Explicit worker configuration.** The count is validated as an integer at the
  shared engine boundary and at both bridge entry points. Omission is 1; an
  explicit `0`, a negative count, a boolean, a float or a malformed/non-integer
  value is refused rather than coerced. The count is never read from the
  environment, and the installed shell contains no forwarding argument.
- **Connections and queues.** Each worker opens its own short-lived SQLite
  connection to the same file (`Database.open_worker`), uses it and closes it on
  that thread. Transactions stay short and are never held across a provider call.
  The executor is bounded by the explicit worker count; only already-planned
  intents are submitted.
- **Determinism.** Outcomes are reassembled in plan order. Worker completion order
  cannot change execution results, canonical evidence, finding fingerprints,
  review state or accounting. A worker count change is a timing change only.
- **Pause/resume/crash.** Each worker evaluates a per-worker gate (cancellation
  Event + control file + the worker's own durable ledger) immediately before and
  after the reservation. A reservation committed before Pause may finish; no new
  reservation is admitted after the durable pause boundary. A crash leaves
  `running` provider rows that recovery marks `uncertain`; they are never replayed
  automatically. The existing single-owner/job-object model is unchanged.

Measured on synthetic 8/24/48-file collections with a scripted provider and an
**artificial** 120 ms latency, the V2 pass median improved 1.40×/1.36×/1.36× at 4
workers versus the accepted sequential baseline, with identical content
fingerprints, findings, provider outcomes and durable counts. Rendering is now the
largest stage and did not scale; independent page rendering is the next candidate,
not part of this slice. See `PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`.

## 25. WP4A/WP4B: controlled local VLM assistance (advisory only, not packaged)


The local visual model is an **advisory evidence source**, not an engineering
authority. It plugs into the existing provider-neutral contract
(`VisionRequest` → `VisualModelProvider.analyze` → `VisionResponse`) and never
writes `dimension_annotations`, `visual_comparisons` or `visual_findings`.

1. **Runtime.** `local_vlm.LocalLlamaCppProvider` starts a bundled
   `llama-server` on `127.0.0.1` with an ephemeral port, one request at a time.
   A manifest binds the exact model, mmproj projector, quantization and runtime
   build to SHA-256 digests; the adapter verifies them before loading. A frozen
   build refuses this path because WP4A does not package weights.
2. **Eligibility.** `vlm_assist.plan_vlm_tasks` selects only persisted
   `ambiguous`/`refused` dimension→subject associations with at least two printed
   candidate identifiers within a bounded crop, plus verified source bytes. A
   page with no such association (for example a cover page) is never sent. Caps
   are explicit per run and per page; every excluded annotation is counted.
   Since WP4B each candidate task is also classified as
   `deterministic_admission_available` or `advisory_only_no_verifier` and scored
   deterministically (partial measurement geometry, candidate count, an
   already-admitted subject identifier, element-mark stability, termination
   geometry); tasks are ordered by that score, never by the model. The
   classification is exposed in the coverage block so a pass cannot present
   advisory work as engineering coverage.
3. **Contract.** The prompt supplies a computed candidate allowlist and asks for
   one of `candidate_A…`, `__ABSTAIN__`, a bounded confidence and a short
   explanation. The response schema has no value, unit, coordinate or comparison
   field. Parsing rejects an unknown candidate, contradictory abstention,
   out-of-range confidence, and an explanation that names a different or
   additional candidate.
4. **Validation.** The task exists precisely because the deterministic binding is
   ambiguous/refused, so a model choice cannot be verified by new engineering
   evidence. The result is recorded as
   `VISUAL CANDIDATE — NOT ENGINEERING VERIFIED` (or an abstention/refusal); it
   cannot enter current comparison counts or PDF confirmed buckets. WP4B's
   forensic result is that every eligible question in both real corpora is
   advisory-only for exactly this reason; the deterministic evidence recovered
   instead came from correcting the subject rule (see §"Footprint-relative mark
   proximity"), not from a model answer.
5. **Lifecycle/cache.** The pass honours the existing per-run control file between
   tasks and stops the server in a `finally` block. A content-addressed report
   (source digests + annotation evidence + candidate set + model/prompt/schema/rule
   versions) makes an unchanged repeat a zero-inference cache hit. `review_contract`
   exposes a read-only `local_vlm` block (`CONTRACT_VERSION` 1.29.0) with
   `engineering_admitted`, `comparisons_created` and `findings_created`.
6. **Not included.** No installer, model download, installed-shell activation, V2
   provider-path change, schema migration, comparator or new finding pipeline.
   The desktop shell does not yet forward `--local-vlm`; the capability is
   reachable through the source bridge/CLI only.

`INDEX_RULE_VERSION` remains 2.7.0, schema remains v18, and the Phase 5H tracked
`constants.py` hash is unchanged (the new provider kind is declared in
`vision.py`). See `WP4A_CONTROLLED_LOCAL_VLM_INTEGRATION_RESULT.md` and
`WP4B_EVIDENCE_COMPLETABLE_VLM_RESULT.md`.



## 26. CORE-REPORTS-1 report truth and native export acceptance (2026-11-02)

The existing two PDF experiences are unchanged in kind and scope: the management
overview and the detailed engineering report, both selectable between the neutral
and Verkís templates, built from the persisted review contract through
`report_pdf.build_review_report_pdf`. The Results card sends the user's
scope/kind/template/evidence/history choices through
`generate_review_report` → `bim_bridge.py review-report` and writes the path the
operator chooses in the native Save As dialog. `findings_report.py` and
`visual_reporting.py` remain separate machine-readable JSON projections; they
are not a second report engine.

CORE-REPORTS-1 made only bounded truth/presentation corrections:

- `by_current_state` is authoritative when present even if it is empty. The
  report no longer falls back to the all-history `by_state` map and presents
  stale comparisons as current (management summary, coverage limitation and
  subject table).
- The management subject table and source-grounded examples are current-only.
  The detailed report lists historical comparisons in a separate
  `Úreltir samanburðir` section with an explicit `ÚRELDT` row per item; stale
  rows are never counted in current totals.
- Changed/unavailable source limitations and notes are valid Icelandic (the
  double-encoded literals were corrected), and the approximate-location label
  now matches Results (`Áætluð staðsetning - ekki nákvæm`) instead of calling a
  native point anchor a model assessment.
- A label/value block is kept on one page, so a long technical value no longer
  leaves an unlabeled continuation at the top of the next page. Singular/plural
  agreement in the findings summary was corrected.
- The management `Dæmi með upprunasönnunargögnum` heading is emitted only when at
  least one source-grounded image was actually verified and rendered; an
  unavailable source never produces an empty heading.

No report type, comparator, finding pipeline, schema, provider, OCR/VLM path,
installer or installed data changed. `CONTRACT_VERSION` is 1.32.1 and
`REPORT_VERSION` is 1.5.8. The isolated synthetic probe generated 13 variants
(both kinds, both templates, all/confirmed scope, evidence on/off, changed
source, unavailable source and an empty/no-comparison run) and inspected the
rendered pages; the actual Tauri/WebView2 debug app exported management,
detailed and confirmed/default/no-evidence reports through the native Save As
dialog, opened the last report and reported cancellation. Installed/frozen GUI
export remains NOT VERIFIED. See
`CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md` and `snapshots/core_reports_1/`.

### GENERALIZATION-4A duplicate-submission correspondence (2026-11-07)

A bounded **correspondence adapter** (`bim_engine/duplicate_submission.py`) now
feeds the existing V1 dimension comparator when two different source documents
are duplicate submissions of the same drawing sheet. It adds no comparator,
evidence store, review table, Results projection or schema.

The adapter reads the persisted native evidence for one run and admits a pair
only when:

- the native printed project number, drawing title and scale agree;
- the project/title/scale/date fields carry native authority (OCR-only,
  unproven or ambiguous fields fail closed);
- the printed submission dates are distinct and parseable and the source
  documents have distinct SHA-256 hashes;
- a native printed drawing number, if present on both sides, agrees; one-sided
  or conflicting numbers are refused;
- the page-structure Jaccard meets a calibrated **provisional** floor (0.90;
  the labelled positive is 0.9563 and the strongest labelled negative 0.8712;
  the floor is never sufficient alone);
- at least one unique native dimension has the same orientation and the same
  dimension-line/boundary coordinates within 0.5 PDF points on both pages;
- no competing candidate sheet or ambiguous geometry match exists.

The **printed value is never an input to pair selection**. The observation
subject identity is a value-blind hash of the correspondence and the exact
geometry. The comparator decides equal/different afterwards.

The pass reuses `skill_dimension.compare_dimension_pairs`,
`native_dimension_comparison._comparison_record`/`_persist_record` and the
existing finding lifecycle. Equal comparisons create no finding. A changed
value at the same geometry creates one advisory
`classification=duplicate_submission_change` inquiry; it is not a confirmed
design defect and no revision chronology is inferred. The comparison payload
records both file/page identities, submission dates, scale, structural
similarity, printed-identity classification, dimension line/boundaries and an
exact evidence bounding box. `drawing_evidence.build_comparison_side` exposes
that box as an exact location only for
`evidence_geometry.kind=duplicate_submission_layout_dimension`; every other
comparison anchor keeps its existing point/sheet-only contract.

Real `case-USK23070155` (two archive submissions, identical 1445 mm geometry,
Jaccard 0.9563, a native printed drawing number on both documents) is admitted through the production
extract/index/detect path, persisted, displayed in the Tauri/WebView2 Results
modal with exact evidence rectangles, reflected in both report kinds and
answered by the deterministic assistant. The run reports 1 admitted pair, 5
truthful candidate refusals and 7 screened negatives, so coverage remains
partial by design. `NATIVE_DIMENSION_COMPARISON_VERSION` is 1.15.0,
`CONTRACT_VERSION` 1.34.0, `REPORT_VERSION` 1.5.10; `INDEX_RULE_VERSION` 2.9.7
and schema v18 are unchanged. This is not arbitrary drawing-set
generalization. See `GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`,
`GENERALIZATION_4A_COMPARISON_EVIDENCE.json` and
`snapshots/generalization_4a/`.

## Adaptive Engine-1 analysis orchestration (unreleased, 2026-11-08)

`bim_engine/adaptive_analysis.py` adds a read-only, versioned
(`ADAPTIVE_ANALYSIS_VERSION` 1.0.0) plan over the evidence the existing pipeline
already persisted. It classifies each page's real evidence strategy (native
geometry, native documentary, mixed, raster/OCR, unreadable), records an explicit
supported-check registry, and persists planned/outcome-recorded records as append-only
`run_events` (`adaptive_analysis_plan`) with no schema change. Each record states
which checks were selected, eligible, not applicable, deferred for missing
evidence or unsupported, and which escalation route was applied, available,
disabled, failed or not implemented. The plan is never evidence by itself: every
existing check keeps its fail-closed admission gates.

`bim_engine/duplicate_dimension.py` adds rule `R-I1`: the same measured extent
must not carry two different printed values. The extent is selected from page,
grounded view, explicit scale and a closed native footprint (never from the
printed value). The measured axis is derived from the footprint geometry, so a
rotated sheet is handled correctly. A non-scale-consistent reading is only
attached when its dimension line is near the anchored footprint; a far
same-coordinate reading is not a conflict. Equal values are a completed
corroboration, not a finding; conflicting values are one advisory inquiry, never a
confirmed defect. R-I1 is run by the canonical `DetectionController` and uses the
ordinary finding/review lifecycle.

The review contract exposes `adaptive_analysis` and
`analysis_coverage.adaptive_analysis`; the adaptive limitation lines are rendered
by the Results coverage card and both PDF kinds. The normal full review requires
no developer-only command. Versions: `RULE_SET_VERSION` 3.3.0,
`CONTRACT_VERSION` 1.38.0, `COVERAGE_VERSION` 1.9.0, `REPORT_VERSION` 1.5.12;
`INDEX_RULE_VERSION` 2.9.10 and schema v18 are unchanged. See
`ADAPTIVE_ENGINE_1_ARCHITECTURE_AUDIT.md`,
`ADAPTIVE_ENGINE_1_IMPLEMENTATION.md`,
`ADAPTIVE_ENGINE_1_REAL_WORLD_EVALUATION.md`,
`ADAPTIVE_ENGINE_1_ACCEPTANCE.md` and `snapshots/adaptive_engine_1/`.

## CONSTRUCTION REVIEW-1 cross-page grid-system comparison (unreleased, 2026-11-08)

`bim_engine/grid_subject_comparison.py` (`GRID_SUBJECT_COMPARISON_VERSION` 1.0.0)
connects the CORE-Q12 read-only cross-page grid-system correspondence with the
ADAPTIVE ENGINE-2A admitted page-scoped `grid_axis_span` measurement subjects.
Inside a `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` system it matches the
same value-independent canonical axis pair on both pages and produces two
`DimensionObservation`s for the unchanged
`skill_dimension.compare_dimension_pairs`. The printed value never selects a pair;
a page with two different readings for one axis pair, a non-mm unit, a non-native
value, a missing scale agreement or an axis pair outside the confirmed interval is
refused. The comparison is type-level (`scope=cross_page_grid_system`), not a
physical grid-line instance and not engineering sign-off. A refusal keeps coverage
partial; an equality creates no finding.

`run_native_dimension_comparison` runs the adapter in a bounded pass after the
duplicate-submission pass and persists through the same comparison/finding store.
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.16.0 adds the grid report block and the
`grid_correspondence` provenance; `CONTRACT_VERSION` 1.40.0 exposes it in the
review contract; `COVERAGE_VERSION` 1.10.1, `REPORT_VERSION` 1.5.14 and
`ASSISTANT_VERSION` 1.3.2 add truthful coverage, PDF and assistant text.
`INDEX_RULE_VERSION` 2.9.11 and schema v18 are unchanged. On the 44-sheet
reference: 2 confirmed systems, 5 value-independent axis pairs, 5 equal
comparisons, 0 different/refused/findings and 18 current comparisons. See
`CONSTRUCTION_REVIEW_1_ARCHITECTURE.md`,
`CONSTRUCTION_REVIEW_1_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_1_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_1_ACCEPTANCE.md` and
`snapshots/construction_review_1/`.

**CR13 first-pass correction (2026-11-09).** The grid pass originally read the
confirming `shared_section_reference_context` only from persisted
`visual_comparisons` rows. On a fresh full review no such rows exist yet, so it
admitted **0** grid comparisons until a second pass. `run_native_dimension_comparison`
now computes the admitted annotation subjects and their graph-derived
shared-section relationship **before** the grid pass and passes that bounded,
value-independent evidence to
`find_grid_subject_correspondences(independent_shared_section=...)`; persisted
relationship evidence is merged, not replaced. No gate, comparator, schema or
version changed. A fresh 44-sheet first pass now produces the accepted 2 systems
/ 5 grid comparisons (13 + 5 = 18 current, 10 claims); a repeat inserts 0. See
`CONSTRUCTION_REVIEW_13_COMPARISON_PATH_EVALUATION.md`.

**CR14 cross-discipline source gate (2026-11-09).** No production capability was
added. The intake audit found no newly supplied, authorized coherent real
construction project, so the cross-discipline engineering gate remains **BLOCKED
BY SOURCE EVIDENCE**. The preserved corpus provides no native architectural plan
paired with a native structural plan from the same project;
`case-USK24100226` has native MEP sheets but raster-only architectural A-series
sheets, and `case-0-51` is all-discipline but raster-only. The exact required
source package is in `CONSTRUCTION_REVIEW_14_EVIDENCE_READINESS.md`. No
comparator, correspondence contract, view/subject layer, schema, provider,
scheduler, installer or version changed.

## CONSTRUCTION REVIEW-2 value-independent cross-drawing correspondence (unreleased, 2026-11-08)

The accepted CORE-Q12 rule confirms a cross-page grid-system correspondence only
when the shared printed values and scale-normalised spacings agree. That is sound
for proving one grid system, but it cannot detect a disagreement in the values it
requires to agree. CONSTRUCTION REVIEW-2 adds a second, additive tier.

`bim_engine/correspondence_contract.py` (`CORRESPONDENCE_CONTRACT_VERSION`
1.0.0) is a reusable evidence vocabulary. It separates
`identity_inputs` (value-independent evidence) from `observed_value_inputs` (the
values to compare), refuses any overlap, and always records
`physical_instance_correspondence=false`. A provider must therefore prove the
correspondence before the values are examined.

`build_grid_correspondence(..., correspondence_mode="value_independent")` reuses
every CORE-Q12 identity, authority, scale, progression, ambiguity and
shared-section gate. It removes only the requirement that the printed span values
agree. Each page's own printed value must still match its own native geometry
under the existing CORE-Q10 rule; that is a page-scoped consistency check, not a
cross-page identity. The printed values are carried as observed values to the
unchanged `skill_dimension.compare_dimension_pairs`. A different value therefore
reaches the existing `visual_comparisons`/`visual_findings` lifecycle and becomes
an advisory `conflicting_dimension` inquiry, never a confirmed defect. If the
values agree but the native spacings disagree, the rule fails closed.

The accepted `value_agreement` mode remains the default and is unchanged.
`grid_subject_comparison.py` 1.1.0 consumes both confirmed tiers, reports
value-independent systems/pairs and pairs with a value difference, and validates
the comparison-eligibility contract when present.
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.17.0, `CONTRACT_VERSION` 1.41.0,
`COVERAGE_VERSION` 1.10.2, `REPORT_VERSION` 1.5.15 and `ASSISTANT_VERSION` 1.3.3
expose the result through persistence, Results, both PDFs and the deterministic
assistant. `INDEX_RULE_VERSION` 2.9.11, `RULE_SET_VERSION` 3.3.0 and schema v18
are unchanged.

On the real 44-sheet reference the structural rule confirms exactly the same 2
systems and 5 axis pairs as CORE-Q12 (both Q12-corroborated), with 5 equal, 0
different, 0 refused and 0 grid findings; the 13 existing type-level comparisons,
18 current comparisons, 10 claims and the 1 stored R-H1 inquiry are preserved.
No real different-value correspondence was found. The different-value path is
proven with materialised production-pipeline PDFs and at the production
comparison/finding boundary, so real-world Gate B is **PARTIAL**. Plan/section/
detail, cross-discipline and physical-instance correspondence remain unsupported.
See `CONSTRUCTION_REVIEW_2_ARCHITECTURE.md`,
`CONSTRUCTION_REVIEW_2_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_2_REAL_WORLD_EVALUATION.md`,
`CONSTRUCTION_REVIEW_2_ACCEPTANCE.md` and
`snapshots/construction_review_2/`.

## CONSTRUCTION REVIEW-3 project-scoped explicit-property consistency (unreleased, 2026-11-08)

`bim_engine/project_property_consistency.py`
(`PROJECT_PROPERTY_CONSISTENCY_VERSION` 1.0.0) adds one bounded **non-grid**
drawing-set capability. It runs inside the existing V1 comparison pass (which
`DetectionController.detect` already invokes) and reuses the native extractor,
`DimensionObservation`, the unchanged `compare_dimension_pairs`, the existing
`visual_comparisons`/`visual_findings` lifecycle, and the persisted
`drawing_identities`/`titleblock_fields` contract.

The pass has two coupled outcomes.

1. **Project identity coherence.** A page contributes a project number only from a
   native printed `titleblock_fields.project_number` and a single distinct value.
   The drawing-number series is derived from the normalised identifier. Within a
   series, a single project number is coherent; a strict majority forms the project
   scope and each minority sheet is an advisory `conflicting_project_identity`
   inquiry and is excluded from the property comparison; a tie or unresolved
   authority is `project_identity_unresolved` and is never guessed. A filename,
   OCR-only or fused field with no native origin is not authority.
2. **Explicit-property comparison.** Inside a resolved scope, native tagged levels
   (`+41.000 TC10`) and concrete-cover declarations (`Súlur: 40 mm` inside a
   `Steypuhulur:` note block) are read by `extract_native_dimensions`. The subject
   is `(printed element identifier, property, direction)`; the project datum scopes
   levels, and the printed value is never used for correspondence. One
   representative per value group is compared through the unchanged comparator.
   Equal → completed comparison with no finding. Different → completed comparison
   plus an advisory `conflicting_explicit_property` inquiry. A same-page value
   conflict is a separate inquiry and excludes that page from cross-sheet
   comparison. The payload records `physical_instance_identity=false` and
   `printed_value_used_for_identity=false`.

`NativeComparisonReport` carries a `project_property` mapping spread into the flat
`project_property_*` contract fields. `engineering_complete` and
`engineering_gap_reason` treat minority project numbers, same-page conflicts and
incompatible pairs as coverage gaps; a completed difference is a completed outcome.
`adaptive_analysis.py` registers `v1_project_identity_coherence` and
`v1_project_property_consistency`, probes pages for a tagged level or
`Steypuhulur` heading, and selects the property check only on pages with explicit
property evidence.

Real evidence: the 44-sheet reference (native-only run) reports 4
`conflicting_project_identity` inquiries for `C50.001/.101/.102/.103` (printed
`03076` vs the C50 majority `17184`), preserves its 13 type-level equal comparisons
and the R-H1 inquiry, and is truthfully partial because the four sheets are
excluded. The 116-sheet real acceptance collection has 111/116 pages with explicit
property evidence, 12 tagged-level identities (349 readings), 8 cover classes
(426 readings), 20 equal comparisons, 0 different/refused/findings, 24 current
comparisons total and complete engineering coverage. No real different-value pair
was found; the difference path is proven with production-pipeline PDFs.
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.18.0, `CONTRACT_VERSION` 1.42.0,
`COVERAGE_VERSION` 1.11.0, `REPORT_VERSION` 1.5.16 and `ASSISTANT_VERSION` 1.3.4;
`INDEX_RULE_VERSION` 2.9.11, `RULE_SET_VERSION` 3.3.0 and schema v18 unchanged.
See `CONSTRUCTION_REVIEW_3_SCOPE_DECISION.md`,
`CONSTRUCTION_REVIEW_3_IMPLEMENTATION.md`,
`CONSTRUCTION_REVIEW_3_REAL_WORLD_EVALUATION.md` and
`CONSTRUCTION_REVIEW_3_ACCEPTANCE.md`.

## CONSTRUCTION REVIEW-24 cross-drawing revision admission (unreleased, 2026-11-10)

The existing V1 type-level comparison refused any page pair whose revision
strings differed. That is correct for two revisions of one base drawing (CORE 3B)
but wrong for two distinct, explicitly cross-referenced drawings with independent
revision histories. `_cross_drawing_revision_evidence()` adds one bounded
exemption inside the existing `REVISION_MISMATCH` branch of
`run_native_dimension_comparison`.

The exemption is evidence-gated, not value-gated. It requires a resolved printed
`drawing_references_drawing`/`drawing_mentions_drawing` edge whose target names
the other page; an explicit `callout_target`/`note_reference` reference type;
distinct complete printed title-block identifiers; no same-base printed identity;
equal native project identity; distinct, unambiguous, native revisions; native
`native_general_annotation` or `native_tagged_chain` observations with a
`TYPELEVEL:*` mark subject; and a mark property
(`marked_element_extent`, `cross_section_width`, `cross_section_depth`,
`member_transverse_extent`). Levels, grid spans, OCR-only evidence, filename-only
identity, bare body numbers and manual/inferred edges are refused. The printed
value is never read by the admission decision.

The record persists `revision_basis =
different_sheet_identifiers_explicit_cross_drawing_reference` and a
`cross_drawing_revision` payload with both page UIDs, identifiers, revisions,
optional disciplines, project, edge/reference type, resolution and confidence. It
explicitly records `revision_order_known=false`,
`same_base_revision_pair=false`, `physical_instance_correspondence=false` and
`value_used_for_correspondence=false`. The CORE 3B same-base path, the
shared-section path, the comparator, the evidence store, the finding lifecycle and
issue grouping are unchanged.

`review_contract.py` exposes `revision_basis` and `cross_drawing_revision` on the
comparison item. `NATIVE_DIMENSION_COMPARISON_VERSION` **1.20.0** and
`CONTRACT_VERSION` **1.55.0**; `REPORT_VERSION` 1.5.29,
`INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0, coverage 1.20.0,
assistant 1.3.13 and schema v18 are unchanged.

The controlled buildingSMART Medical-Dental Clinic benchmark (five model-derived
IFC2X3 disciplines, CC BY 4.0, hidden oracle, PDFs only to the engine) produces
one equal A/S `K1` column-width comparison, one advisory different comparison
when the architectural value is changed, and the existing three `ST1/ST2/ST3`
project-property level comparisons. The real 44-sheet V1 baseline remains 18
current comparisons (13 type-level + 5 grid) with 0 new cross-drawing admissions.
Native GUI, native Save As and installed/frozen acceptance are not verified. See
`CONSTRUCTION_REVIEW_24_SCOPE_AND_BASELINE.md`,
`CONSTRUCTION_REVIEW_24_SOURCE_ACQUISITION.md`,
`CONSTRUCTION_REVIEW_24_CORRESPONDENCE_GAP.md`,
`CONSTRUCTION_REVIEW_24_IMPLEMENTATION_AND_TESTING.md`,
`CONSTRUCTION_REVIEW_24_ACCEPTANCE.md` and
`snapshots/construction_review_24/`.

## CONSTRUCTION REVIEW-25 cross-drawing correspondence authority (unreleased, 2026-11-10)

CR25 confirms adversarially that a *page-level* printed note/mention is
relationship evidence only. It does not establish that two same-printed-mark
type-level subjects are the same engineering type or property. The
`_cross_drawing_revision_evidence()` admission therefore gains a mandatory
`subject_local_admitted` argument; the production caller sets it only when the
existing CORE-Q5 `view_reference_pairs[(subject, page_pair)]` binding is admitted
(printed callout to exactly one target view, both readings inside the referenced
views).

A page note, mention, callout to a view carrying another subject, same-mark reuse
and an ambiguous target view are refused with
`cross_drawing_subject_local_reference_unproven`. The cross-drawing evidence adds
`relationship_authority=subject_local_admitted_view_reference`,
`revision_claim=false` and
`revision_semantics=independent_drawing_revision_histories_no_order`. The
comparison remains type-level only; no revision chronology or physical-instance
identity is created. CORE 3B same-base revision ownership, the comparator, the
evidence store, schema v18, the candidate/geometry rules and the CR1–CR13 rules
are unchanged.

`NATIVE_DIMENSION_COMPARISON_VERSION` **1.21.0**, `CONTRACT_VERSION` **1.56.0**,
`REPORT_VERSION` **1.5.30**; `INDEX_RULE_VERSION` 2.9.18,
`RULE_SET_VERSION` 3.11.0, coverage 1.20.0, assistant 1.3.13 and schema v18 are
unchanged. The real 44-sheet baseline remains 18 current comparisons (13
type-level + 5 grid) with 0 new cross-drawing admissions and 4 findings. The CR24
model-derived clinic page-note equal/changed cases are correctly refused under
CR25; a controlled subject-local callout pair remains a valid equal/different
case. See `CONSTRUCTION_REVIEW_25_CORRESPONDENCE_AUTHORITY_AUDIT.md`,
`CONSTRUCTION_REVIEW_25_IMPLEMENTATION_AND_TESTING.md`,
`CONSTRUCTION_REVIEW_25_ACCEPTANCE.md` and
`snapshots/construction_review_25/`.

## CONSTRUCTION REVIEW-26: raster coverage truth

A page whose completeness row says `ocr_required = 1` is not automatically
engineering-complete. `analysis_coverage.build_coverage_summary` now builds the
set of OCR-required pages and subtracts pages with a `supported` dimension
annotation or a qualified geometric measurement (stage D/E/F/G). If any unqualified
page remains and the caller requested `engineering_rules="complete"`, the
effective engineering rule state becomes `partial`, the engineering analysis
status becomes `partial`, the overall status becomes `partially_analyzed`, and an
explicit limitation is added. Read coverage, annotations, subjects, comparisons,
findings, review events and schema v18 are unchanged; the correction is a
read-time coverage projection and needs no re-index.

This is not raster engineering support. CR26's benchmark found that raster
dimension lines and terminations are recoverable, but no genuine raster scan
established a scale-corroborated annotation, a qualified engineering subject or
a completed engineering check, so no raster admission path was added. The
production rule consumers (R-J1 and R-I1) still require native evidence. See
`CONSTRUCTION_REVIEW_26_RASTER_BENCHMARK_AND_DECISION.md`,
`CONSTRUCTION_REVIEW_26_IMPLEMENTATION_AND_TESTING.md`,
`CONSTRUCTION_REVIEW_26_ACCEPTANCE.md` and
`snapshots/construction_review_26/`.
## CONSTRUCTION REVIEW-31: R-J6 authority and finding precision

R-J6 (`bim_engine/level_consistency.py`, `LEVEL_CONSISTENCY_VERSION` 1.1.0)
remains a read-only cross-drawing level check, but it is now explicit that the
correspondence is the **ascending rank of distinct printed GK values**, not an
independently identified storey. Every comparison requires a defensible native
project identity: a native printed `project_number` (a plausible identifier), or
the single native project number present in the whole run. A run with two
plausible project numbers cannot merge them; ambiguous or missing identity is a
refusal. The report records `independent_storey_identity=false`,
`rank_correlated=true`, `printed_value_order_used_for_rank=true`,
`correspondence_proven=false` and
`identity_tier=numerically_rank_correlated_level`. A bounded signature-level
compatible-subgroup pass can recover pages that the modal reference excluded.

Finding rules now separate evidence quality from defect language:

- R-B1: an unknown marker kind is `insufficient_evidence`, not a finding.
- R-D1: an absent target is `document_completeness` (never an engineering
  defect, never suppressed); malformed and foreign references are
  `reference_quality`.
- R-E1: an overlapping compiled submission is one `duplicate_submission_context`
  when distinct source hashes, agreeing printed title/scale/revision context and
  a compiled source are present; independent single-sheet duplicates remain a
  conflict warning.

`bulk_review` exposes a `document_completeness` issue class and groups absent
targets and duplicate-submission contexts by their document evidence, without
mutating findings. `analysis_coverage` exposes reference dispositions. The V1
native comparison report adds a read-only
`related_page_pairs_without_subject_by_reason` breakdown; it does not create a
subject or a comparison. Schema v18, the comparator, `INDEX_RULE_VERSION`
2.9.19 and the provider/OCR/scheduler paths are unchanged. See
`CONSTRUCTION_REVIEW_31_ACCEPTANCE.md`.

## CURRENT 0.9.7: presentation truth and user workflow

This section records the state delivered by the installed 0.9.7 production build
(installed 2026-11-12 over 0.9.6; see `OWNER_INSTALL_097_ACCEPTANCE.md`). It adds
no engineering rule.

### Comparison currentness versus history

A persisted `visual_comparisons` row is not current merely because it exists.
`review_contract` classifies each row against the current derived evidence:

- a legacy row with no `evidence_dependencies` snapshot and no current
  pass-scoped page evidence is stale (`source_dependency_page_missing:<page>`);
- a row whose consumed chains came from an incompatible extractor/evidence
  generation is stale (`source_evidence_incompatible:<page>`);
- only a row whose required pages, chains and value-specific claim signature are
  current is counted in `current_count` and `distinct_current_claims`.

The contract exposes both totals. Results names the current number
**Núverandi samanburðir** and preserves the rest as **Saga (úrelt)**; a legacy
comparison row keeps its identity and human review but is labelled history. No
migration engine, reclassification or silent promotion exists. A fresh ordinary
V1 analysis produces new qualified current rows; the old rows remain history.

### Truthful legacy coverage

Read coverage is known only when the run recorded pass-scoped coverage rows. For
a legacy run those rows may not exist although the pages were processed. Results,
the deterministic assistant and both PDF report kinds therefore say that reading
coverage is **not evaluated** and report the registered page count, instead of a
fabricated `0 of N`. A single helper phrase is shared by the UI, the assistant
and `report_pdf` so the three surfaces cannot disagree.

### Review history

Human review remains append-only. Status decisions, reviewer identity, notes and
timestamps are read from the existing review ledger and rendered in Review as
`previous → new`. The arrow and the falling-back en-dashes are stored as the
actual Unicode characters; no reviewer event or stored row was rewritten by the
0.9.7 presentation fix.

### Missing drawings and adding drawings

An absent referenced drawing is classified as `document_completeness`, not an
engineering defect and not suppressed. Results exposes **Teikningar sem vantar í
safnið** from the existing findings, with the identifier, resolution status,
source drawings and occurrence count. **Bæta við teikningum…** opens a native PDF
picker; the user confirms an explicit copy into the project's registered source
collection (or verified relink root), files are staged and renamed, and any
failure rolls back every file added by that call. Originals are only read, an
existing name is never overwritten, and an active/paused job blocks the action.
Re-analysis is the ordinary existing local review, not a second pipeline.

### OCR runtime containment

Offline OCR inference runs in a persistent child process launched as the real
interpreter, created suspended, assigned to an owned Windows Job before it can
run, and verified with `IsProcessInJob`. The parent terminates the Job on timeout,
on handle close and on parent death; the child receives a strict environment
allowlist and no database handle or provider credential. A terminated inference
is never accepted as a read.

### Current contract facts

Schema **v18**; `INDEX_RULE_VERSION` **2.9.19**; `RULE_SET_VERSION` **3.14.0**;
`CONTRACT_VERSION` **1.60.0**; `COVERAGE_VERSION` **1.25.0**; `REPORT_VERSION`
**1.5.35**; `ASSISTANT_VERSION` **1.3.18**; `NATIVE_DIMENSION_COMPARISON_VERSION`
**1.22.0**; `VIEW_REFERENCE_VERSION` **view-reference/1.5.0**. The 0.9.7 changes
are confined to presentation and one localized check title; no version was
advanced by that slice.

