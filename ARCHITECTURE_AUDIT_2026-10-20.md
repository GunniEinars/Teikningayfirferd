# Teikningayfirferð — Independent Principal Architect Review

**Date:** 2026-10-20
**Scope:** Architecture, codebase, engineering reliability, product quality
**Mode:** Audit only. No application source was modified; no build, install, commit, push, tag or provider call was performed.
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (verified via `git rev-parse --show-toplevel`)
**Reviewed state:** `HEAD = 91002ee` on branch `fix/pdf-localization`, working tree clean at session start.

---

## A. Executive verdict

### SOUND WITH TARGETED IMPROVEMENTS

Teikningayfirferð is built on a **defensible, deliberately engineered architecture** that is appropriately
sized for its problem. It is not overengineered in its core, and it is not a prototype wearing a product's
clothes. The decisive evidence:

- **The AI boundary is a single verifiable choke point.** Exactly one module in the 98-module engine imports
  networking (`bim_review_engine/bim_engine/vision.py`). I verified this by grepping every engine module for
  `requests`/`urllib`/`httpx`/`socket`/`http.client`. The offline-first claim is therefore structurally true,
  not aspirational.
- **The persistence layer is better than most commercial desktop software.** 53 tables, 67 indexes, an ordered
  additive migration chain to v13, migrations applied statement-by-statement inside one explicit
  `BEGIN IMMEDIATE` (`storage.py:1389-1421`), a forward-version refusal (`storage.py:1361`), and a genuinely
  read-only open path that never migrates a historical database (`storage.py:1298`).
- **Epistemic honesty is encoded in the code, not just the documentation.** The comparison core refuses rather
  than guesses (`skill_dimension.py:2033` `_related()` fails closed); `drawing_set_review.py` distinguishes
  eleven distinct reference states rather than collapsing them into "missing"; `jobs.rs` treats an unreadable
  status as *incomplete* rather than as success (`jobs.rs:744`).
- **Dependency hygiene is excellent.** Two runtime npm dependencies (`@tauri-apps/api`, `pdfjs-dist`), a narrow
  Tauri capability set (no `fs`, no `shell`), a CSP without `unsafe-eval`, and a PyInstaller spec that
  explicitly excludes pandas/scipy/PIL/pytest.
- **SQL is uniformly parameterized.** I probed for f-string and `%`-interpolated SQL across the whole engine and
  the bridge: no injection surface exists. Dynamic SQL is limited to `?` placeholder counts and column lists
  derived from code constants.

**No P0 finding was identified.** I did not find data loss, a security exposure, or a mechanism that fabricates
a false engineering conclusion.

The weaknesses are real but **localized and cheap to fix**. They cluster in four places: (1) the frontend's
shared-state layer lacks the request-generation guard that the same codebase already implements correctly in its
PDF pane; (2) the release-provenance chain is recorded but not *enforced*, and the released source exists only on
one unpushed local branch; (3) engine subprocess calls from the UI have no timeout; (4) the deterministic
offline pipeline — the primary product capability — is the only stage with no parallelism.

**I would authorize continued development on this foundation. I would not refactor before further feature work,
with one exception: the five P1 items below should land first, and four of them are hours-to-days of work.**

---

## B. System architecture (as implemented)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ WebView2 (Chromium)                                                          │
│   TypeScript frontend — desktop/src/  (~9.5k LOC)                            │
│   main.ts ──► navigation.ts ──► views/{verkefni,nidurstodur,                 │
│                                        teikningayfirferd,v2dev}.ts           │
│   state.ts  : single mutable AppModel + keyed pub/sub (emit/on)              │
│   api.ts    : thin typed wrapper over Tauri invoke                           │
│   pdf/viewer.ts : pdfjs-dist, local worker, generation-guarded loads         │
│   i18n.ts + presentation_is.json : Icelandic presentation contract           │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ Tauri IPC — 51 commands, all in commands.rs
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ Rust shell — desktop/src-tauri/src/  (~10.5k LOC)                            │
│   lib.rs        : WebView2 runtime_guard (pre-flight, Icelandic msgbox)      │
│   commands.rs   : 51 #[tauri::command] (3153 lines) — the IPC surface        │
│   jobs.rs       : JobManager — per-project job, step sequencing, pause/stop  │
│   bridge.rs     : locates + launches the engine; JSON envelope parsing       │
│   job_object.rs : Windows Job Object, KILL_ON_JOB_CLOSE (orphan prevention)  │
│   paths.rs      : data-root resolution, reparse-point & containment checks   │
│   registry.rs / settings.rs / credentials.rs (DPAPI) / v2_consent.rs         │
│   deletion.rs / orphans.rs / authorization.rs                               │
│   NO engineering logic lives here (verified)                                 │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ one child process PER CALL
                                │ argv in, single-line JSON envelope on stdout
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ Python engine — frozen to bim_bridge.exe (PyInstaller onedir)                │
│   desktop/bridge/bim_bridge.py (3305 lines) — argparse dispatch, ~35 commands│
│     stdout discipline: sys.stdout rebound to stderr; _REAL_STDOUT private    │
│   bim_review_engine/bim_engine/ — 98 modules, FLAT package, ~73k LOC         │
│     ingest     : discovery → extraction (PyMuPDF) → controller               │
│     identify   : drawing_identity, indexing, index_store, references         │
│     relate     : reconcile, cross_drawing, drawing_views, view_references    │
│     decide     : rules (R-A1…R-H1), detection, findings*                     │
│     measure    : skill_dimension, dimension_annotations, tagged_dimensions,  │
│                  spatial_geometry, visual_comparison (compare_observations)  │
│     V2 layer   : drawing_model, evidence_envelope, orchestration,            │
│                  specialist_planning, semantic_corroboration, v2_*           │
│     present    : review_contract, report_pdf, presentation_is               │
│     AI         : vision.py  ◄── THE ONLY NETWORKING MODULE                   │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ SQLite (WAL, foreign_keys ON, busy_timeout 30 s) — schema v13                │
│   53 tables / 67 indexes. One file per project under the per-distribution    │
│   data root. Additive migrations only; read paths open mode=ro + query_only. │
└──────────────────────────────────────────────────────────────────────────────┘
```

### Key execution facts established by reading the code

| Fact | Evidence |
|---|---|
| The engine is invoked as a **short-lived subprocess per call** — there is no long-lived engine service | `bridge.rs:call()` → `spawn` + `wait_with_output` |
| Secrets and consent travel in the **child environment, never argv** | `bridge.rs:base_command()`; proven by two unit tests in that file |
| When no credential/consent is carried, the variable is **explicitly removed** so an ambient key cannot leak in | `bridge.rs` `env_remove` branches |
| The production V2 flag is decided by the **compiled distribution**, not the frontend | `bridge.rs`: `if crate::paths::is_installed() { env(ENV_V2_PRODUCTION) … env_remove("BIM_V2_DEV") }` |
| **Stage ordering is owned by the Rust job runner**, not the engine | `jobs.rs:steps_for_level()` returns the fixed step list |
| Orphaned engine children are killed by a **Windows Job Object** on any desktop-process death | `job_object.rs`, `KILL_ON_JOB_CLOSE` |
| A completed job never claims visual success it cannot prove | `jobs.rs:visual_stage_incomplete()` returns `true` on read failure |

### Workflow traces (A–M)

| # | Workflow | Owning modules | Where correctness depends on an implicit assumption |
|---|---|---|---|
| A | App start | `lib.rs` runtime_guard → `paths.rs` roots → `registry.rs` | Data-root resolution depends on compiled-in distribution flags; `BIM_*` overrides honoured in non-installed builds only |
| B | Create project | `commands.rs:create_project` → `registry.rs` → `paths::project_engine_dir` | Project id ↔ engine data dir mapping is by convention, re-derived rather than stored-and-verified |
| C | Import PDFs | `commands.rs:inspect_folder/draft_project` → engine `discovery.py` | Folder fingerprint (`authorization::folder_fingerprint`) is the consent anchor |
| D | Extract | `controller.ProcessingController.process` → `extraction.py` (PyMuPDF) | **Serial**; each file re-hashed before read (`_verify_unchanged`) |
| E | Relationships | `indexing.py` → `reconcile.py` → `drawing_views.py` → `view_references.py` | Evidence version gate (`projection.stale_evidence`) refuses stale rule output — good |
| F | Plan comparisons | `specialist_planning.py`, `orchestration.py` | Pair eligibility from relationship edges only |
| G | Admit/reject | `visual_comparison.assess_compatibility` → `compare_observations` | **Single central gate** — a genuine strength |
| H | Findings & questions | `findings_store.py`, `review_mutation.py`, `review_events` (append-only, v8) | Review revision counter + audit table |
| I | Results → PDF evidence | `nidurstodur.ts` → `resolve_source`/`read_source_pdf` → engine `resolve-file` (hash re-verified) | Frontend never supplies a path that is opened directly |
| J | PDF reports | `report_pdf.py` (2917 lines) + `findings_report.py` | Both report kinds share `collect_report_data`; the drawing-set section is assembled **twice** (see F-07) |
| K | Save/close/reopen | SQLite is the only state; no in-memory session to persist | Durable by construction |
| L | DeepSeek | `commands.rs:start_analysis` consent gate → `bridge` env → engine `vision.py` | Consent is content-fingerprint-bound in **both** Rust and the engine |
| M | Build/install | `build_release.ps1` (1400 lines) + `desktop/packaging/*.ps1` | Source commit and dirty flag recorded; **dirty never blocks** (see F-03) |

### Documentation vs implementation

Documentation is unusually accurate. I spot-checked `README.md`'s capability table against code and found no
false claim. Two verifications worth recording:

- The prompt's stated installer identity for 0.7.7 is **correct**: `dist/phase6c/release/build-manifest-0.7.7.json`
  records `source_commit eacb46e…`, `source_dirty false`, `source_canonical true`, and
  `installer_sha256 801DEEDC6B2F5B6EDC7A46C08ED54A1928189599EAF52B7FB76484F4F8E57876`.
- MAIN 0.7.6's manifest records `source_commit ab474c18…`, `source_dirty false`, and the annotated tag `v0.7.6`
  dereferences to `ab474c1`. The release-identity chain for 0.7.6 is intact.

The one documentation gap: `README.md` presents 0.7.7 as a built, hash-verified artifact (true) in the **release**
channel directory, but it carries no annotated tag. See F-02.

---

## C. Architecture assessment by subsystem

### C.1 Rust/Tauri shell — **strong; keep**

*Works well.* The shell is genuinely thin: no engineering comparison logic lives in Rust. Path safety is unusually
thorough (`paths.rs`, 1206 lines: reparse-point detection, `resolves_within`, `path_within`, virtualization
candidates, protected-root lists per distribution). The Job Object orphan-prevention mechanism solves a real,
billable-cost problem that most desktop apps ignore. Destructive operations are guarded by an RAII `Exclusive`
admission token (`jobs.rs:begin_exclusive`) that fails closed against active *and* paused jobs.

*Risky.* No timeout on any engine subprocess call (**F-04**). `AppState::bridge()` is reconstructed on every
command — a settings file read each time, plus, in development, a `python --version` probe subprocess
(`bridge.rs:probe_python`). `bridge_version` is emitted by the engine and never checked by the shell (**F-09**).

*Unnecessarily complex.* Nothing material. The hand-rolled `crypt32`/`kernel32`/`advapi32` FFI declarations are
small, correct and documented with their reason (avoiding a heavy `windows-sys` dependency on the GNU target). Keep them.

*Should remain unchanged.* `job_object.rs`, `paths.rs`, `credentials.rs`, the consent gating in `start_analysis`.

### C.2 The Rust↔Python bridge — **sufficient; do not replace**

*Works well.* The contract is narrow and auditable: argv in, one JSON envelope out. The stdout discipline on the
Python side is exactly right — `sys.stdout` is rebound to `sys.stderr` and a private `_REAL_STDOUT` is pinned to
UTF-8 (`bim_bridge.py:69-75`), so a stray `print()` anywhere in 73k lines of engine code cannot corrupt the
protocol. That single decision eliminates the most common failure mode of this architecture. `main()` catches
every exception and still emits a well-formed `ok:false` envelope.

*Risky.* Four separate places interpret the envelope with four different rules (**F-13**):
`bridge.rs:parse_envelope` (whole stdout, strict), `jobs.rs:bridge_output_paused` (last non-empty line),
`jobs.rs:bridge_output_partial` (last non-empty line, different keys), `jobs.rs:bridge_error_reason` (whole
output, lenient). A future multi-line or progress-emitting engine command would silently diverge across them.

*Verdict on §5's question.* **The existing bridge is sufficient.** Do not introduce a long-lived engine service, a
socket protocol, or microservices. The process-per-call model gives crash isolation, trivially correct
cancellation (kill the child), and a clean security boundary. The smallest reliable improvement is a shared
envelope type in Rust plus a declared/validated `bridge_version` — a day's work, not an architecture change.

### C.3 Python analysis engine — **strong domain logic in a flat package**

*Works well.* The domain modelling is the best part of this system:

- `visual_comparison.assess_compatibility` is a **single, centralized admission gate** checking, in order: known
  comparison type; both observations present; both have observed values; both carry *valid, verified* evidence;
  neither conflicts with its corroborating native source text; revision context does not invalidate; same element
  and property; **elevations require a datum on both sides and the datums must match**; unit families compatible.
  It explicitly "never picks one side's declared type, never converts an elevation comparison into a generic
  numeric one, and never manufactures an element identity to make a comparison succeed." The code matches the comment.
- `skill_dimension._related` fails closed: without an explicit relationship edge, two same-labelled grid spans on
  unrelated sheets are never compared. A false negative is preferred over a false positive. That is the correct
  engineering choice, and it is implemented rather than merely documented.
- `drawing_set_review._classify` distinguishes eleven states and routes non-terminal resolution states to
  `CATEGORY_TARGET_RESOLUTION_INCOMPLETE` with the comment "a review question, never evidence that a drawing is
  present or absent."
- `cross_check_verdict` records a model verdict the deterministic evidence does not support as
  `model_verdict_conflicts_with_evidence` — a model can never silently produce a clean result.

*Risky.* **Stage prerequisites are weak.** `DetectionController._build_context` raises `NotIndexedError` only when
there are **zero** indexed identities (`detection.py:102`). If 90 of 116 drawings indexed and 26 failed, detection
runs on the 90 with no guard and no recorded caveat. Similarly, `pipeline --step detect` can be invoked without
`extract` having completed; ordering is enforced only by `jobs.rs`. The engine does not own its own stage DAG.

*Unnecessarily complex.* The package is **flat: 98 modules in one namespace**, with names that encode project
history rather than domain structure (`phase5h_regression`, `phase5i_evaluation`, `phase5j1_evaluation`,
`phase5j_runner`, `v2_*` ×24). There are three logical import cycles, each broken by a function-local import
rather than a dependency inversion (**F-16**). And ~10,500 lines (14% of the engine) of
evaluation/qualification/benchmark/DEV-runtime harness code sits inside the shipped package and is force-included
into the frozen production binary by `collect_submodules("bim_engine")` (**F-11**).

*Should remain unchanged.* `visual_comparison.py`'s admission gate, `_related`'s fail-closed rule,
`drawing_set_review.py`'s category taxonomy, every tolerance and threshold.

### C.4 Persistence — **the strongest subsystem; preserve**

*Works well.* See §F. SQLite is the correct choice; I found no evidence that would justify replacing it.

*Risky.* Unbounded growth of per-run evidence tables with no retention or archival story; no pagination on the
read-contract projection (**F-12**).

### C.5 Frontend — **functional, maintainable, two real defects**

*Works well.* The store is a deliberately tiny keyed pub/sub (`state.ts`, 627 lines) — appropriate; no framework
is needed. Event targeting is thoughtful: filter changes refresh only the findings list, selection changes only
toggle a row class. Stale detached handlers are explicitly nulled on re-render (`nidurstodur.ts:129-131`). The
`pdf/viewer.ts` pane uses a correct **generation guard** (`loadToken`) so a slow overlapping load can never
resurrect a stale document.

*Risky.* Two confirmed defects: cross-project stale writes in the shared loaders (**F-01**) and a full page
rebuild plus two engine process spawns every 1.2 s during analysis (**F-06**).

*Unnecessarily complex.* `views/nidurstodur.ts` is 3054 lines with 58 top-level functions — it owns the summary,
inventory, comparisons, dimension evidence, view references, drawing-set review, review progress, report controls
and findings table. It is readable (clear section banners, good naming) but it is the file most likely to become
unmaintainable next.

*Scroll restoration — §11 asked specifically.* The mechanism (`renderGeneration` + `requestAnimationFrame` +
`restoringRender` suppression flag + project-identity check) is **sound**. It has no timers, cannot cross a
project boundary, and the generation counter correctly discards a superseded restore. The complexity is justified
by the problem: a programmatic `clear()` clamps `scrollTop` to 0 and is otherwise indistinguishable from a user
scroll. **Do not rewrite it.**

*Would a different framework help?* **No.** The app has four views, one mutable model and a small number of event
keys. React/Svelte would add a build-time and dependency cost without removing the two defects above, both of
which are async-ordering bugs that a framework does not fix. Keep vanilla TypeScript.

### C.6 PDF reporting — **good contracts, one duplication**

*Works well.* Content and layout are separated: `collect_report_data` builds a pure data model from the persisted
contract; `_Writer` owns pagination, wrapping, tables, callouts and the Verkís header/footer. The `Fonts` class
handles the real problem of base-14 Latin-1 fonts versus Icelandic text with an explicit typographic replacement
map and a `_needs_unicode_text` escalation. Branding is hash-verified (`_verify_verkis_logo`). The `_limitations`
section is the most professionally honest output in the system — it states that equal values are not design
approval, that a reference observation is not a confirmed contractual deficiency, and that coverage is not
completeness.

*Risky.* The drawing-set review section is assembled by **two independent copies** of the same ~50-line page-map +
projection construction — `bim_bridge.py:788-860` (UI) and `report_pdf.py:370-422` (PDF) — with **divergent error
handling**: the bridge propagates, the report swallows every exception and prints a generic "unavailable"
(**F-07**). `_drawing_set` likewise swallows query failure and silently reports an empty drawing set. And the
exported report carries a *qualitative* caveat about extraction but no *quantified* coverage statement, although
the numbers exist in the same contract (**F-08**).

*Verdict on §12's question.* The two report types share the right abstractions. **Do not migrate PDF frameworks** —
PyMuPDF is already required, so reporting adds zero dependency cost, and no layout limitation was found that
would justify ReportLab or a browser-print pipeline.

### C.7 DeepSeek integration — **already correctly isolated; retain as-is**

*Works well.* This is the cleanest answer in the audit. One networking module. `v2_provider_boundary.py` produces
a *dispatch-intent plan* with `V2_PROVIDER_DISPATCH_ENABLED = False` and `dispatch_allowed` permanently false —
provenance without a call. Consent is enforced at three independent layers: a Rust pre-check against the current
content fingerprint (`commands.rs:start_analysis`, with explicit `Authorized`/`Stale`/`Required` states where a
*legacy authorization carrying no content identity is treated as stale*), the consent document passed in the child
environment, and the engine's own `authorized`/`collection_authorized` gates in `vision.py`. A configured API key
is explicitly **not** authorization — stated in a comment at `vision.py:83` and enforced in code.

*Verdict on §13's questions.* AI integration adds **no** unwanted complexity to the deterministic workflow; it is
**already** isolated as effectively a plugin layer; the local engine is fully functional without a key; **retain it
as an optional extension with no additional development**. Do not add AI calls to increase finding counts.

---

## D. Codebase health

| Metric | Value | Assessment |
|---|---|---|
| Engine source (`bim_engine/*.py`, tracked) | 73,140 LOC / 98 modules | Large but navigable |
| Engine tests | 50,800 LOC / 187 files / 1,823 test functions | Test:source ≈ 0.70 — healthy |
| Rust shell | ~10,500 LOC / 17 files / 147 `#[test]` | Appropriate |
| TypeScript frontend | ~9,500 LOC / 20 files | Appropriate |
| PowerShell packaging | ~2,000 LOC + 1,400-line `build_release.ps1` | Monolithic but guarded by its own tests |
| Runtime npm dependencies | **2** | Excellent |
| SQL injection surface | **none found** | Verified by probe |
| Import cycles | 3, all broken by function-local imports | Fixable in hours |

**Files needing attention by size and responsibility count** (maintainability, not style):

| File | LOC | Concern |
|---|---|---|
| `bim_engine/visual_controller.py` | 3,634 | Concurrency, dispatch, budget, pause/resume, recovery in one module |
| `src-tauri/src/commands.rs` | 3,153 | 51 commands: registry, review, reports, AI settings, V2, deletion |
| `desktop/bridge/bim_bridge.py` | 3,305 | ~35 handlers + duplicated projection assembly |
| `src/views/nidurstodur.ts` | 3,054 | 9 distinct UI sections in one file |
| `bim_engine/report_pdf.py` | 2,917 | Data collection + layout engine + evidence rendering |
| `bim_engine/specialist_planning.py` | 2,668 | Planning, requirements, routing, coverage record |
| `bim_engine/skill_dimension.py` | 2,505 | Classification, extraction, admission, comparison, prompts |
| `bim_engine/v2_dev_runtime.py` | 2,418 | **DEV-only; frozen into the production binary** |

None is a reason to restructure on its own. `commands.rs` and `nidurstodur.ts` are the two I would split along
their existing section banners when next touched.

**Typed boundaries.** Rust↔TS is typed on both sides (`types.ts`, 1267 lines, mirrors the Rust serde structs) but
the mirror is **hand-maintained** and unverified by any generator or test. Rust↔Python is `serde_json::Value` —
untyped on the Rust side by design. Inside the engine, dataclasses are used well (`DimensionObservation`,
`StructuredObservation`, `ComparisonResult`, `CompatibilityDecision`), but cross-module payloads are
`Mapping[str, Any]` dicts, and `_value(row, key, default)` helpers paper over row/dict/dataclass polymorphism.

**Technical debt that is genuine (not style):**
1. ~10,500 LOC of harness code shipped inside the production engine package (**F-11**).
2. Phase-numbered module names that will be meaningless to a new maintainer in two years.
3. The hand-mirrored `types.ts`.
4. Four divergent interpretations of one wire contract (**F-13**).
5. Two copies of the drawing-set-review assembly (**F-07**).

**Can one strong developer maintain this with AI assistance?** **Yes** — with a caveat. The code is unusually well
commented *with reasons rather than restatements*, which is exactly what makes an unfamiliar area tractable for
both a human and an assistant. The flat 98-module namespace is the main friction: it defeats "show me the
comparison subsystem" as a navigation question. Grouping modules into subpackages (a mechanical, import-only
change) would materially improve one-developer throughput.

---

## E. Engineering correctness and evidence trust

This is the area I probed hardest, because a wrong answer here is the only kind of defect that could discredit
the product.

### What the system gets right

Against §6's checklist, the implementation **correctly distinguishes**:

| Distinction | Where enforced |
|---|---|
| Comparable values vs. same engineering property | `assess_compatibility` → `_same_element_and_property` |
| Same physical element vs. same element type | `dimension_subject` = (element identifier, property, direction) **plus** a relationship-edge requirement |
| Different views of the same condition | `drawing_views.py` / `view_references.py` view-level resolution, separate from page level |
| Legitimate drawing revisions | `_revision_invalidates`, `CATEGORY_REVISION_UNRESOLVED` |
| Different datum systems | Elevation comparison **requires** a datum on both sides and refuses on mismatch |
| Different scale contexts | Competing scale declarations surfaced (Phase 21); `drawing_views` scale evidence |
| Textual notes vs. dimensioned geometry | `DIM_BASIS_*`, `native_text_corroborated`, `OBS_EVIDENCE_LOCALIZED` vs `_VERIFIED` |
| Equal values vs. valid design | `presentation_is.json`: `"Samanburði lokið — gildi samsvara"`, guarded by `localization_contract_test.mjs` |
| Package omission vs. proven contractual deficiency | `drawing_set_review._summary_is`: "Þetta er pakkaathugun, ekki fullyrðing um að skjalið vanti eða að hönnun sé röng." |
| Unknown vs. actual discrepancy | `DCMP_INSUFFICIENT` / `DCMP_NOT_COMPARABLE` kept distinct from `DCMP_DIFFERENT` throughout |

The provenance chain is **auditable end to end**: a finding carries evidence anchors with page UID, PDF
coordinates and basis; `resolve-file` re-verifies the source SHA-256 before any byte is read for display;
`review_events` is append-only from schema v8; comparison identity is a deterministic `stable_hash` so an
evidence pair can never be counted twice. Evidence validation is **centralized** in `assess_compatibility`, not
scattered — the single most important structural fact in the engine's favour.

I specifically looked for hidden confidence inflation and found the opposite: `_to_structured` deliberately
refuses to label a model-localized reading with the strongest evidence level, and `cross_check_verdict` records
disagreement rather than resolving it.

### Where evidence trust is weaker than it looks

**The reference-review conclusion is not coupled to extraction coverage.** `build_drawing_set_review` derives its
`supplied` set purely from persisted `drawing_identities` (`drawing_set_review.py:1100-1105`). A PDF physically
present in the delivered package but which failed extraction (or produced no identity) contributes nothing to
`supplied`, so printed references to it are classified `referenced_target_not_supplied`. The Icelandic wording is
technically precise — it says "no **registered** drawing bears this identifier" — and `CATEGORY_EVIDENCE_STATE`
labels it `confirmed_package_observation`, honest about what was actually checked. The **UI** also surfaces a
warning callout when `incomplete_pages > 0` (`nidurstodur.ts:352-361`).

But the **exported PDF report** — the artifact that leaves the building — contains no quantified coverage
statement. `report_pdf.py` never reads `incomplete_pages`, `failed_pages` or `processed_pages` (verified by grep),
and `_drawing_set` lists files with a blank identifier column rather than a status. A reader of the report cannot
tell whether "referenced drawing not in package" rests on a complete extraction or a 78%-complete one. This is
**F-08**, and the fix is to print numbers the contract already computes.

**Partial stages can reach conclusions without a recorded caveat.** Only the *visual* stage has honest
incompleteness lifting (`jobs.rs` `visual_incomplete`). A partially failed `extract` is reported as a completed
step in `JobState.completed_steps`, and `detect` proceeds on whatever was indexed. The information needed to flag
this exists (`run_files.status`, page states); it is simply not propagated into the stage verdict.

**An equal numerical result is correctly never treated as certification** — I confirmed the wording contract, the
report limitations, and that `comparable_equal` is stored as a completed comparison and never as a finding.

### Systemic failure mode I would watch

The root cause behind F-08 and the weak stage prerequisites is the same: **coverage is a first-class fact in the
database but not a first-class input to conclusions.** The architectural fix is one small shared projection —
`coverage(run_id) -> {registered, extracted, failed, identified, unidentified}` — consumed by the stage verdict,
the drawing-set review payload, and the report limitations. That single addition would close three findings.

---

## F. Persistence and data protection

**Strengths (verified in `storage.py`):**

- `PRAGMA foreign_keys = ON`, `journal_mode = WAL`, `synchronous = NORMAL`, `busy_timeout = 30000`.
- `transaction()` uses `BEGIN IMMEDIATE` by default with commit/rollback and cursor cleanup.
- `init_schema` is **version-driven**: a fresh database is built once from the concatenated DDL *plus the version
  stamp in one atomic transaction*, so an interrupted fresh build leaves nothing half-created. Opening no longer
  re-runs the whole script, so a read cannot create a table as a side effect.
- `_apply_ddl` deliberately avoids `executescript` (which commits and then runs in autocommit, defeating
  atomicity), splitting statements with `sqlite3.complete_statement` — which correctly handles the two
  `CREATE TRIGGER … BEGIN … END;` bodies in the schema — and executing them inside one `BEGIN IMMEDIATE`.
- `_migrate` composes every needed step **plus** the version bump into a single atomic DDL application, so an
  interruption leaves the original version and the migration is retryable. Each step is commented with why it is additive.
- A database newer than the engine is **refused**, not downgraded (`storage.py:1361`).
- `open_readonly` uses a `mode=ro` URI plus `PRAGMA query_only`, never `ensure_dirs` or `init_schema`. The bridge
  routes every read-only contract command through it and raises `DatabaseNotReadableError` rather than falling
  back to a write-capable open — the correct fail-closed choice.
- Recovery is real: `reset_processing_run_pages`, `reset_running_rules`, and `visual-recover` after a stop/crash.
- Worker concurrency is supported properly: per-thread `Database(check_same_thread=False)` connections, short
  serialized transactions, and `busy_timeout` rather than immediate "database is locked".

**Weaknesses:**

- **No retention or growth management.** `visual_model_responses`, `visual_renders`, `text_spans`, `page_geometry`
  and `visual_observations` grow monotonically per run. Nothing prunes, archives or vacuums; no `VACUUM` path
  exists. Re-running a 500-drawing project ten times accumulates ten full evidence sets.
- **No read pagination.** `review-contract` returns every finding, comparison, observation and inventory row in one
  JSON document; the only `LIMIT`s in `review_contract.py` are two `LIMIT 1` lookups (**F-12**).
- `idx_vtasks_claim` is created outside the version chain (idempotent and documented, so acceptable).
- `PRAGMA user_version` is set on **every** `init_schema` call, including on an already-current database — a write
  on an otherwise read-only-intent open path. Harmless (same value) but it does dirty the file.

**Can it support hundreds to thousands of drawings?** The schema and indexing choices, yes. The *projections over
it*, not without pagination. I found no query with an unbounded `IN (…)` list — `vrids` is bounded by the number
of visual runs, which I verified is derived from a `GROUP BY visual_run_id` over one run.

**Do not replace SQLite.** Nothing in the evidence justifies it.

---

## G. Performance and scalability

No measurements were taken (see Coverage matrix). The following is complexity analysis from the source.

### G.1 The deterministic pipeline is single-threaded — the biggest gap

`ProcessingController.process` (`controller.py:247-293`) is a plain `for run_file in self.db.get_run_files(run_id)`
loop. PDF text and geometry extraction via PyMuPDF — the dominant CPU cost of the offline-first product — uses
**one core**. Meanwhile the *optional* cloud visual stage ships with `DEFAULT_VISUAL_CONCURRENCY = 8` and a
measured 4.68× speedup. The parallelism budget is allocated to the optional capability and withheld from the
primary one.

This is **safe to fix with a mechanism the repository already proves out**: `visual_controller.py` uses
`ThreadPoolExecutor` with per-worker `Database(check_same_thread=False)` connections (lines 551, 1175, 1265),
pages are already claimed individually (`claim_run_page`), and `reset_processing_run_pages` already handles
abandoned claims. Caveat to measure first: PyMuPDF releases the GIL for MuPDF work, so threads should help, but if
measurement shows GIL contention a process pool is the fallback. **Do not claim a speedup without measuring.**

Secondary extraction cost: each source file is read at least twice per pass — a full-file SHA-256 re-hash in
`_verify_unchanged` and then the PyMuPDF open. That is a deliberate integrity control and I would keep it, but on
a 1,000-file × 10 MB collection it is roughly 20 GB of reads per pass.

### G.2 The 1.2 s poll is expensive and compounding

`state.ts:ensurePolling` runs every 1200 ms during an active analysis and calls `refreshJob` (pure Rust, cheap),
`refreshRunStatus` and `refreshVisualStatus`. The latter two each go through `state.bridge()?.call(...)`, i.e.
**two frozen-engine process spawns per tick**, each opening SQLite — plus two `settings.load()` file reads, plus
(in development only) two `python --version` probe subprocesses. Each tick also `emit("runStatus")`, and
`nidurstodur.ts` registers `on("runStatus", render)`, so the **entire Results page is torn down and rebuilt** —
summary, full inventory list, comparisons page, dimension evidence, view references, review progress, report
controls and the **complete unpaginated findings table** — every 1.2 seconds, for the whole duration of the run.

Additionally, `setInterval` with an `async` callback does not await the previous tick: if a tick's two subprocess
calls exceed 1200 ms (entirely plausible on a loaded machine mid-analysis) ticks overlap and spawns pile up.

### G.3 Rendering does not scale uniformly

Comparisons are paginated at `CMP_PAGE_SIZE = 40`. The **findings table and the inventory list are not** — every
finding becomes roughly 25–30 DOM nodes in a synchronous loop, and every registered file becomes an inventory
row. The right pattern already exists in the same file; it was simply not applied to the other two lists.

### G.4 Quadratic pair comparison inside a subject group

`compare_dimension_pairs` (`skill_dimension.py:1975-2000`) iterates all `i<j` pairs within each
(element, property, direction) subject group and **rebuilds `_to_structured(a)`/`_to_structured(b)` inside the
inner loop** — so an observation shared by *n* drawings is re-converted O(n) times and `compare_observations`
re-parses its label each time. Every refused pair is additionally retained in `analysis.refused_unrelated`, which
is O(n²) memory in the worst case. At the 116-drawing benchmark (330 admitted comparisons) this is invisible. At
1,000 drawings with a grid label shared across 300 sheets it is roughly 45,000 pair evaluations and 45,000
retained refusal tuples **for one subject**. Two cheap fixes: memoize the structured conversion per observation,
and iterate the relationship adjacency rather than the full cross-product (the `allowed` set is already available
and is almost always far sparser than n²).

### G.5 Large IPC payloads

`read_review_contract` returns the whole contract; `read_source_pdf` reads an entire PDF into memory and returns
it as one IPC response. Each payload exists simultaneously as engine-side JSON text, a Rust `String`, a
`serde_json::Value`, and a JS object. I could not measure actual sizes without touching production data.

### G.6 Concurrency safety assessment

Could the application exploit multiple cores safely? **Yes, for extraction**, using the existing pattern. Shared
resources that would make naive parallelization dangerous: the single connection per `Database` object (already
handled by per-worker connections), the WAL single-writer constraint (handled by short transactions +
`busy_timeout`), and the `pages`/`run_pages` claim protocol (already exists). **A new parallel pipeline or a new
worker framework is not needed and would add unjustified complexity** — extend the proven scheduler.

---

## H. Security and privacy

### Verified strengths

| Control | Evidence |
|---|---|
| No SQL injection surface | Probe for f-string/`%`/`.format` SQL across engine + bridge: zero hits; dynamic SQL limited to `?` counts and constant column lists |
| Credential at rest | Per-user **DPAPI** blob with app-specific entropy, `deepseek_api_key.dpapi`; plaintext never written (`credentials.rs`) |
| Credential in transit to the engine | Child **environment only**, never argv; `SecretString` redacts itself from `Debug`; three unit tests enforce all three properties |
| Ambient-credential leakage | Explicit `env_remove` when a bridge carries no key/consent |
| Tauri capabilities | `core:default` + `window:allow-start-dragging` + `dialog:allow-open/save` **only** — no `fs`, no `shell`, no `http` plugin |
| CSP | `default-src 'self'; script-src 'self'` (no `unsafe-eval`), `connect-src 'self' ipc: http://ipc.localhost` |
| Path safety | `paths.rs`: `resolves_within`, `path_within`, `resolve_real`, reparse-point detection, per-distribution protected-root lists |
| Arbitrary file read | `read_source_pdf` never opens a frontend-supplied path; the engine's `resolve-file` resolves it **and re-verifies the content hash** first |
| Subprocess safety | Engine run directly, never through a shell; arguments built only from validated JSON in the Rust command layer |
| Error/log redaction | `paths::redact` applied to bridge stderr tails and error details |
| Network reachability | Exactly one engine module imports networking |
| Supply chain | 2 npm runtime deps; PyInstaller `excludes` list; WebView2 source installer **Authenticode signature validated at build time** plus a minimum-size assertion so a setup cannot silently omit the runtime |

### Weaknesses

- **`redact()` is whitespace-tokenized** (`paths.rs:793`). `looks_secret` matches `starts_with("sk-")`, the
  substrings `api_key=`/`apikey=`/`authorization:`/`bearer`, or a ≥32-char alphanumeric token. A key embedded in
  dense punctuation with no marker — e.g. `{"api_key":"sk-abc…"}` as a single token — matches none of these: it
  does not *start* with `sk-`, it contains `api_key":` not `api_key=`, and it fails the alphanumeric-only entropy
  test. A substring regex (`sk-[A-Za-z0-9]{8,}`) would close it (**F-15**).
- **PDF attack surface.** `pdfjs-dist ^6.4.299` is current and well past CVE-2024-4367, and the CSP's lack of
  `unsafe-eval` already blunts the eval-based font path. But `getDocument({ data })` is called without explicit
  hardening options (`isEvalSupported: false`, `disableAutoFetch`) (**F-17**).
- **Malformed/adversarial PDF handling** is tested broadly in the engine (46 test files mention `malformed`, 65
  `truncated`, 21 `corrupt`, 16 `encrypted`) — stronger than typical. I found **no** test for very large files
  (`huge`/`large_file`: zero matches), so resource-exhaustion behaviour on a 500 MB or deeply nested PDF is
  **unverified**.
- **Consent is content-bound and enforced at every dispatch boundary I could trace** — Rust pre-check, consent
  document in the child environment, engine-side `authorized`/`collection_authorized` gates. A legacy
  authorization with no content identity is treated as **stale**, the correct conservative choice. I executed no
  provider path (not authorized, and correctly so).
- `std::env::set_var` inside `bridge.rs` unit tests mutates process-global state while cargo runs tests in
  parallel threads — a test-flakiness and (under Rust 2024) soundness concern, not a product risk (**F-18**).

### Windows installer and elevation — correcting a common confusion

`x86_64-pc-windows-gnu` is **only a compiler/linker toolchain choice** (MinGW-w64 instead of MSVC). It has no
relationship to administrator elevation, UAC, Authenticode signing, or SmartScreen reputation. Verified facts:

- NSIS `installMode` is **`currentUser`** — a per-user install requiring **no elevation/UAC prompt**.
  `qualification.ps1:399` actively *refuses* a qualification config that is not `currentUser`.
- `tauri.conf.json` sets `webviewInstallMode: { type: "skip" }` for the ordinary build. **MAIN 0.7.6 therefore
  does not install WebView2** and requires it to be present already. This is handled *gracefully*, not silently:
  `lib.rs::runtime_guard` probes the three standard Evergreen locations on disk **and** the HKCU/HKLM `pv`
  registry values *before* building the Tauri app, and shows an accurate Icelandic message box instead of dying
  invisibly. The `-OfflineWebView2` 0.7.7 build removes the prerequisite entirely.
- **SmartScreen remains the real distribution blocker.** The installers are **unsigned** — I found no
  `codesign_identity`, no `signtool`, and no certificate handling anywhere in `build_release.ps1`. An unsigned,
  low-reputation NSIS setup will show "Windows protected your PC" when downloaded and run on other machines. No
  security control should be bypassed; the correct path is an **OV/EV Authenticode certificate** before any wider
  internal deployment. A managed corporate Windows environment may additionally block per-user installs by
  policy — an IT question, not a code change.

---

## I. Windows offline application readiness

### What is genuinely verified

- The frozen engine is self-contained: PyInstaller onedir with private CPython 3.12, PyMuPDF, Shapely **plus the
  GEOS DLLs from `shapely.libs`** (explicitly collected because `collect_dynamic_libs("shapely")` misses them — a
  real bug that was found and fixed), sqlite3 and TLS. No system Python, no pip, no Node, no repository.
- The engine ignores the development `BIM_ENGINE_DIR` override when frozen (`bim_bridge.py:_engine_dir`), and the
  shell prefers a **bundled** engine over any `BIM_BRIDGE_EXE` environment override, so an ambient variable cannot
  redirect a packaged build.
- Branded release resources (`verkis-logo.png`, `presentation_is.json`) are asserted present at spec time and
  bundled as data — no runtime discovery of a developer path.
- No necessary function depends on an external API, the internet, a developer environment variable, a
  developer-only path, a preinstalled Python package, or a local development service. I traced startup, project
  creation, analysis, results, PDF rendering (local `pdf.worker.min.mjs`, never a CDN), report export and local storage.
- Application updates: there is **no auto-updater**, so there is no hidden network dependency. Upgrades are
  manual installer runs.
- The 0.7.7 offline integration is verified *statically and thoroughly*: config assertion, NSI-script evidence
  that the runtime is embedded, source-installer presence, product-version extraction, **Authenticode signature
  status validated**, and a minimum installer-size assertion.

### The honest gap — stated as four distinct levels

| Level | Status |
|---|---|
| Payload/static verification of 0.7.7 | **Done**, and done well |
| Installed DEV qualification (0.5.3 / `phase29-offline-trial-20261019`) | **Done**: installed, hash-verified, exercised, silently uninstalled; MAIN 0.7.6 untouched |
| Genuine clean-machine installation test | **NOT DONE** — no clean Windows VM/sandbox was available |
| Absent-WebView2 / no-network test | **NOT DONE** |

I did not launch the 0.7.7 installer (it carries release identity and would upgrade the accepted MAIN 0.7.6), and
I installed, migrated and modified nothing. **Clean-machine qualification must not be described as complete.** The
repository's own documentation already says so, and that honesty should be preserved. This is the single most
important remaining gate before wider internal deployment, and it needs one disposable Windows VM — Windows
Sandbox is insufficient for a reboot-and-persistence test but adequate for the absent-WebView2 and no-network cases.

---

## J. Testing confidence

**Measured inventory** (counted from source, not taken from a prior report): 1,823 Python test functions across
187 files and 50,800 LOC; 147 Rust `#[test]`; `layout_contract_test.mjs` + `layout_browser_check.mjs` +
`localization_contract_test.mjs`; four PowerShell packaging guard suites. The previously reported
"~1,881 / 146 / 97" is consistent with what I counted.

**This is not a case of false confidence from a large test count.** Evidence:

- **Only 10 `skipif` markers in 187 files**, and zero environment-gated skips of the `BIM_*` form. The suite
  genuinely runs by default rather than quietly skipping its hard parts.
- **82 of 187 test files import PyMuPDF/fitz**, i.e. they drive the real production extraction path over real
  (synthetic) PDF bytes rather than mocking it.
- `test_phase116_rehearsal.py` is a real end-to-end integration test: **116 genuinely distinct synthetic PDFs**
  (asserted: `distinct_source_sha256 == 116`, `all_source_distinct is True`) through shipped ingestion,
  deterministic detection, the real V1 skills stage and the V2 orchestrator with a deterministic mock provider,
  with planted ground truth and asserted recall, in a temporary directory.
- Negative/robustness coverage is broad: `malformed` 46 files, `truncated` 65, `recover` 54, `locked` 40,
  `concurren*` 37, `crash` 36, `interrupt` 31, `migration` 24, `corrupt` 21, `race` 17, `encrypted` 16.
- Packaging is guarded by executable tests (`workspace_paths.tests.ps1`, `release_publish.tests.ps1`,
  `qualification.tests.ps1`, `toolchain.tests.ps1`, `offline_installer.tests.ps1`) — unusual and valuable.
- Rust tests assert *properties that matter*, not implementation details: the credential is in the environment and
  not in argv; `Debug` does not leak it; a rejected duplicate start does not clear a running job's pause.

**Genuine gaps, in priority order:**

1. **No large-file or resource-exhaustion test.** Zero matches for `huge`/`large_file`. A 500 MB PDF, a
   10,000-page PDF, or a deeply nested object graph is untested.
2. **No test of the packaged executable's behaviour as a contract.** `test_phase5i_frozen_artifacts.py` and
   `test_phase23_release_integration.py` touch frozen artifacts, but there is no end-to-end "launch
   `bim_bridge.exe` and assert the envelope" smoke test — exactly what would catch a `collect_submodules` or
   DLL-collection regression.
3. **No cross-project UI race test.** F-01 is the kind of defect the layout tests cannot see, because it lives in
   `state.ts`'s async ordering rather than in the DOM contract.
4. **No test that a report's stated facts match the contract it was built from.** The localization contract test
   guards *wording*, not *agreement with data*.
5. **No scale test above 116.** The rehearsal is excellent but fixed at 116 documents.
6. **No migration-interruption test** (`rollback`: zero matches), although migration atomicity is designed for
   and 24 files exercise migrations.

### Proposed testing pyramid and release gates for *this* application

```
             ┌──────────────────────────────────────────┐
   Gate 4    │ Clean-machine install (VM): WebView2      │  manual, per release
             │ absent + no network + reboot + uninstall  │
             ├──────────────────────────────────────────┤
   Gate 3    │ Packaged-engine smoke: launch the frozen  │  automated, per release
             │ exe, assert envelope + bridge_version;    │
             │ GUI acceptance on the installed build     │
             ├──────────────────────────────────────────┤
   Gate 2    │ Integration: 116-doc rehearsal + one      │  automated, per PR
             │ 500-doc synthetic scale run (timed) +     │
             │ report-vs-contract consistency assertion  │
             ├──────────────────────────────────────────┤
   Gate 1    │ Unit/contract: pytest, cargo test,        │  automated, per commit
             │ typecheck, layout + localization          │
             └──────────────────────────────────────────┘
```

Add to Gate 1: a cross-project async-race test for `state.ts`; a large/adversarial PDF corpus; a
migration-interruption test. Add to Gate 2: a timed scale run so a performance regression becomes a number rather
than a feeling.

---

## K. Prioritized findings

Confidence levels: **Confirmed** = read in the source and the failure mechanism is unambiguous.
**Strongly supported** = read in the source, but the practical trigger depends on data or runtime conditions I
could not exercise. **Hypothesis** = plausible from the source, needs a named test to resolve.

### P0 — Critical

**None identified.** No data-loss mechanism, no security exposure, and no mechanism that fabricates a false
engineering conclusion was found.

---

### F-01 — P1 — Stale cross-project async results overwrite shared UI state

- **Location:** `desktop/src/state.ts:427` (`loadContract`), `:459` (`refreshRunStatus`), `:471`
  (`refreshVisualStatus`), `:488` (`refreshJob`); callers at `:406-411` (`selectProject`) and the poll loop at `:496`.
- **Evidence:** each loader captures `const id = projectId ?? state.selectedProjectId`, `await`s an IPC call, then
  **unconditionally assigns** the result (`state.contract = await api.readReviewContract(id);`). Nothing re-checks
  that `state.selectedProjectId` is still `id` after the await. `selectProject` resets state and fires all four
  loaders via `Promise.all`; a second `selectProject` can run while the first four are still in flight.
- **Trigger:** select project A (large collection, so `read_review_contract` spawns an engine subprocess and takes
  seconds), then select project B before it returns. B's faster loaders populate state; A's then resolve and
  overwrite `state.contract`/`runStatus`/`visualStatus`/`job`. The Results page header shows project B while the
  findings, inventory and comparisons belong to project A.
- **Impact:** a reviewer can read, and act on, another project's engineering findings under the wrong project
  heading. This is the most consequential defect in the audit precisely because the data shown is *real* — just
  attributed to the wrong collection.
- **Confidence:** **Confirmed** (code path), **strongly supported** for user-visible occurrence (requires a slow
  contract load, which large collections produce).
- **Root cause:** no request-generation discipline in the shared state layer. The correct pattern already exists
  in this codebase: `desktop/src/pdf/viewer.ts:188` uses `const token = ++this.loadToken` and checks
  `token !== this.loadToken` after every await.
- **Minimal correction:** in each of the four loaders, after the await, `if (state.selectedProjectId !== id) return;`
  before assigning. Optionally add a module-level `projectGeneration` counter incremented in `selectProject`.
- **Larger refactor justified?** No. Four guard lines.
- **Regression tests:** a `state.ts` unit test with a deliberately delayed `api.readReviewContract` for project A,
  a `selectProject("B")` in between, asserting `state.contract` ends as B's (or null) and never A's.
- **Risk of change:** very low. **Effort:** under 1 hour plus the test.

---

### F-02 — P1 — Released source exists only on one unpushed local branch; the 0.7.7 source commit is untagged

- **Location:** repository refs, not source code.
- **Evidence:**
  - `git branch -vv`: `fix/pdf-localization` has **no upstream**; `master` is at `0818397` and **ahead 35** of `origin/master`.
  - `git for-each-ref refs/tags`: only `v0.7.2` and `v0.7.6` exist. `v0.7.6` dereferences to `ab474c1` (correct).
  - `git branch -a --contains ab474c18…` → `fix/pdf-localization` only. Same for `eacb46eb…` (0.7.7).
  - `git rev-list --count origin/master..fix/pdf-localization` → **61** commits not on the remote mainline.
  - `dist/phase6c/release/build-manifest-0.7.7.json` records `source_commit eacb46e…`, but **no tag references it**.
- **Trigger:** disk failure, accidental branch deletion, or `git gc` after the branch ref moves or is removed.
- **Impact:** the exact source of the **installed, accepted MAIN 0.7.6** and of the **0.7.7 offline release
  candidate** exists on one computer. `v0.7.6` is protected by its annotated tag; **`eacb46e` is protected by
  nothing but a single local branch ref.** This directly contradicts `AGENTS.md` ("Every future qualified
  installer must be traceable to one exact commit (commit → annotated version tag → installer SHA-256)") and its
  workflow rule ending in "→ push".
- **Confidence:** **Confirmed.**
- **Root cause:** release work accumulated on a long-lived feature branch; the push and tag steps of the documented
  workflow were not applied for 0.7.7.
- **Minimal correction:** verify the confidentiality exclusions in `GIT_WORKFLOW.md` still hold for every commit
  in the range, then (a) annotate-tag `eacb46e` (e.g. `v0.7.7-rc`), (b) push `master`, `fix/pdf-localization` and
  all tags to `origin`, (c) merge or fast-forward `master` so the mainline contains the released code.
- **Larger refactor justified?** No, but a branch-hygiene decision is needed: releases should be cut from `master`.
- **Regression tests:** a release-time guard in `build_release.ps1` that refuses a `-Channel release` build whose
  `HEAD` is not reachable from the configured mainline **or** is not pushed to `origin` (warn-only at first).
- **Risk of change:** low technically; the real risk is pushing confidential material, so the exclusion review is
  mandatory and must precede any push. **Effort:** 1–2 hours including the exclusion audit.

---

### F-03 — P1 — A dirty working tree is recorded but never blocks a release build

- **Location:** `build_release.ps1:148` (`Assert-AuthoritativeRepoRoot`), `:353`, `:623`, `:682`
  (`-SourceDirty $RepoInfo.Dirty` passed to the manifest writer);
  `desktop/packaging/workspace_paths.ps1:238-242` (dirty computed from `git status --porcelain`, fail-safe to dirty).
- **Evidence:** `$RepoInfo.Dirty` appears **only** as a manifest field. Grepping `build_release.ps1` and
  `release_publish.ps1` for `Dirty` yields three manifest-write sites and no conditional, no `Fail`, no warning.
- **Trigger:** run `build_release.ps1 -Mode installed -Channel release -Version X.Y.Z` with any uncommitted
  modification. The build succeeds and publishes an immutable release artifact.
- **Impact:** the installer's recorded `source_commit` does not describe the bytes that were built, breaking the
  installer→commit traceability the project mandates. Both current releases happen to be clean
  (`source_dirty: false` in both manifests, verified), so **no shipped artifact is affected today** — the control
  is simply absent.
- **Confidence:** **Confirmed.**
- **Root cause:** provenance is treated as something to *record* rather than something to *enforce*.
- **Minimal correction:** after line 148, for `-Channel release` only: `if ($RepoInfo.Dirty) { Fail "… working tree is dirty …" }`,
  with an explicit `-AllowDirtySource` escape hatch mirroring `-AllowNonCanonicalSource`. The check must stay
  *before* the `-Version` edit at line 417, which necessarily dirties the tree itself — line 148 is already the
  right place.
- **Larger refactor justified?** No. One conditional.
- **Regression tests:** extend `release_publish.tests.ps1` with a dirty-tree fixture asserting refusal, and a
  `-AllowDirtySource` case asserting the manifest records `source_dirty: true`.
- **Risk of change:** low; could surprise a workflow that relies on building with edits in place, hence the switch.
  **Effort:** 1–2 hours with tests.

---

### F-04 — P1 — No timeout or cancellation on synchronous engine subprocess calls

- **Location:** `desktop/src-tauri/src/bridge.rs` `Bridge::call()` (`child.wait_with_output()` with no timeout);
  consumed by `commands.rs:read_review_contract`, `run_status`, `visual_status`, `read_drawing_evidence`,
  `read_dimension_annotations`, `read_view_references`, `resolve_source`, `read_source_pdf`,
  `generate_review_report` and others.
- **Evidence:** grepping `bridge.rs` and `commands.rs` for `timeout`/`Duration::from_secs` returns **nothing**.
  By contrast `jobs.rs:665` does bound its stdout drain (`recv_timeout(30s)`), and four commands deliberately use
  `tauri::async_runtime::spawn_blocking` for slow filesystem work (`commands.rs:449, 1288, 2375, 2464`) — so the
  authors were aware of blocking, but engine calls were not covered.
- **Trigger:** an engine child that does not exit — a PyMuPDF pathology on a crafted or damaged PDF, or SQLite
  lock contention (the engine sets `busy_timeout = 30_000`, so a single statement can legitimately stall 30 s and
  a sequence of them far longer).
- **Impact:** the Tauri command never returns. The UI shows a spinner with no error and no way to cancel; there is
  no watchdog. Because the 1.2 s poll keeps issuing new commands (F-06), blocked invocations can accumulate.
- **Confidence:** **Confirmed** that no timeout exists. **Hypothesis** for the severity of the thread-model
  consequence: whether blocked sync commands exhaust a pool or block the event loop depends on Tauri 2's
  dispatch for non-`async` commands, which I did not verify empirically.
- **Root cause:** the bridge exposes only a blocking call; no call-site expresses a deadline.
- **Minimal correction:** add `Bridge::call_with_timeout(args, Duration)` that polls `try_wait()` and `kill()`s on
  expiry (the exact pattern `jobs.rs:run_steps` already implements), returning a truthful Icelandic timeout error.
  Give read-only projections a generous default (e.g. 120 s) and report generation a longer one.
- **Larger refactor justified?** No — reuse the existing polling pattern.
- **Regression tests:** a Rust test with a `Bridge` pointed at a deliberately sleeping stub asserting the call
  returns a timeout error and the child is killed. **Verification for the hypothesis:** instrument a debug build
  with a stub engine that sleeps 60 s, then confirm whether the window still responds to resize/drag.
- **Risk of change:** low–medium (a too-tight timeout would abort legitimate long operations, so defaults must be
  generous and configurable). **Effort:** 1 day with tests.

---

### F-05 — P1 — The deterministic offline pipeline is single-threaded while the optional cloud stage is 8-way parallel

- **Location:** `bim_review_engine/bim_engine/controller.py:247-293` (`ProcessingController.process`), versus
  `desktop/src-tauri/src/jobs.rs:30` (`DEFAULT_VISUAL_CONCURRENCY = 8`) and
  `bim_engine/visual_controller.py:1175` (`ThreadPoolExecutor`).
- **Evidence:** `process()` is a plain `for run_file in self.db.get_run_files(run_id)` loop with no executor,
  no pool, and no concurrency parameter. The visual stage has a benchmark-selected concurrency of 8 with a
  documented 4.68× speedup.
- **Trigger:** any analysis. The cost scales linearly with collection size.
- **Impact:** the stated primary capability — offline deterministic analysis — is the slowest stage and uses one
  core on machines that have 8–16. At 1,000 drawings this is the difference between a coffee break and an
  afternoon, and it directly limits the product direction stated in the brief.
- **Confidence:** **Confirmed** that extraction is serial. **No measurement was taken**, so the achievable speedup
  is unquantified.
- **Root cause:** parallelism was added where cost was visible (billable provider latency) rather than where total
  wall-clock time is spent.
- **Minimal correction:** reuse the proven pattern — `ThreadPoolExecutor` over pending `run_page` ids with a
  per-worker `Database(check_same_thread=False)` connection, bounded by a `--max-concurrency` argument defaulting
  to 1 so current behaviour is the default until measured. `claim_run_page` and `reset_processing_run_pages`
  already provide the claim and recovery protocol.
- **Larger refactor justified?** No. If measurement shows GIL contention dominates, escalate to a process pool —
  still not an architecture change.
- **Regression tests:** a determinism test proving identical persisted content at concurrency 1 and N over the
  116-document fixture; a crash-mid-extract test proving claimed pages revert to `pending`; a timed scale run in Gate 2.
- **Risk of change:** medium — it touches the ingestion path that every conclusion rests on. Mitigate by defaulting
  to 1 and requiring the determinism test to pass before changing the default. **Effort:** 3–5 days including measurement.

---

### F-06 — P2 — The 1.2 s poll rebuilds the whole Results page and spawns two engine processes per tick

- **Location:** `desktop/src/state.ts:496-507` (`ensurePolling`); `desktop/src/views/nidurstodur.ts:216`
  (`on("runStatus", render)`); `commands.rs:run_status` and `visual_status` (each `state.bridge()?.call(...)`).
- **Evidence:** the interval calls `refreshJob` (pure Rust), `refreshRunStatus` and `refreshVisualStatus` (each a
  subprocess spawn plus a `settings.load()`; in development also a `python --version` probe). `emit("runStatus")`
  triggers `render`, which does `clear(page)` and rebuilds all nine sections, including the **unpaginated**
  findings table and inventory list. `setInterval` with an `async` callback does not await the prior tick.
- **Trigger:** any active analysis; worsens with collection size and with machine load.
- **Impact:** continuous process-creation and SQLite-open overhead competing with the analysis itself; full DOM
  teardown every 1.2 s; scroll/focus preserved only by the compensating machinery in `nidurstodur.ts`; possible
  overlapping ticks and spawn pile-up on slow machines.
- **Confidence:** **Confirmed.**
- **Root cause:** one coarse event key (`runStatus`) drives a full-page re-render, and three separate projections
  are fetched by three separate engine invocations.
- **Minimal correction:** (a) add one engine command returning run status + visual status in a single envelope, or
  cache them in Rust with a short TTL; (b) give the Results view a targeted `refreshStatus()` (like the existing
  `refreshFindings`) so `runStatus` updates only the badge and summary; (c) use a self-rescheduling
  `setTimeout` chain instead of `setInterval`; (d) widen the interval to 2–3 s.
- **Larger refactor justified?** No.
- **Regression tests:** assert that an `emit("runStatus")` does not detach the findings table (e.g. node identity
  preserved); a test that polls do not overlap.
- **Risk of change:** low. **Effort:** 1–2 days.

---

### F-07 — P2 — The drawing-set review assembly is duplicated with divergent error handling

- **Location:** `desktop/bridge/bim_bridge.py:788-860` and `bim_review_engine/bim_engine/report_pdf.py:370-422`.
- **Evidence:** the same ~50-line `page_rows` SQL, the same `page_map` construction (including the identical
  `frame`/`coordinate_origin`/`coordinate_unit` literals), the same `build_view_reference_graph` call, the same
  `stale_evidence` short-circuit, and the same `build_drawing_set_review(...)` invocation appear in both files.
  Error handling differs: the bridge propagates; `report_pdf._drawing_set_review` wraps everything in
  `except Exception:` and returns a generic "unavailable" reason, losing the actual error.
- **Trigger:** any schema or projection change (a new `pages` column, a changed frame contract) applied to one copy.
- **Impact:** the UI and the exported PDF can disagree about the same project's reference review, and the PDF path
  can mask a genuine defect as "unavailable". This is a correctness-of-presentation risk, not just duplication.
- **Confidence:** **Confirmed.**
- **Root cause:** no shared read-side projection function; each consumer assembles inputs itself.
- **Minimal correction:** extract one function — e.g. `drawing_set_review.load_drawing_set_review(db, run_id)` —
  returning the review (or a typed unavailable reason), and call it from both sites. Narrow the report's `except`
  to the specific expected exceptions and include the exception type in the recorded reason.
- **Larger refactor justified?** No. One function and two call-site replacements.
- **Regression tests:** a test asserting the UI payload and the report payload are equal for the same fixture run.
- **Risk of change:** low. **Effort:** half a day.

---

### F-08 — P2 — The exported report states no quantified extraction coverage

- **Location:** `bim_review_engine/bim_engine/report_pdf.py:604-668` (`_limitations`), `:559-601` (`_drawing_set`);
  the data exists at `bim_engine/review_contract.py:862-874` (`processed_pages`, `incomplete_pages`,
  `failed_pages`, `alternative_required_pages`, per-file `status`).
- **Evidence:** grepping `report_pdf.py` for `incomplete_pages`/`processed_pages`/`failed_pages`/`inventory`
  returns **nothing**. `_drawing_set` lists files with identifier/revision/scale columns but no status column, and
  swallows query failure with `except Exception: rows = []`, which would silently render an empty drawing set.
  `_limitations` does include a qualitative caveat ("… ekki fullyrðing um … að útdráttur hafi mistekist") but no counts.
- **Trigger:** export a report for a project where some drawings failed extraction or produced no identity.
- **Impact:** the artifact that leaves the building cannot be read with the correct epistemic caution. A
  "referenced drawing not in the package" group looks identical whether extraction was 100% or 78% complete. The
  in-app UI does warn (`nidurstodur.ts:352-361`), so the risk is specific to the exported document.
- **Confidence:** **Confirmed** (the report omits the figures). **Strongly supported** that this could mislead a
  reader, given how carefully every other caveat is worded.
- **Root cause:** coverage is a first-class database fact but not a first-class input to conclusions (see §E).
- **Minimal correction:** add one `_limitations` line when `incomplete_pages > 0` or any registered file has no
  identity ("N af M skráðum skjölum luku ekki útdrætti; pakkaathuganir ber að lesa í því ljósi."), add a status
  column to the drawing-set table, and narrow the two `except Exception` blocks so a query failure is reported
  rather than rendered as emptiness.
- **Larger refactor justified?** The shared `coverage(run_id)` projection described in §E is worth doing because it
  closes this plus the stage-prerequisite gap.
- **Regression tests:** a report built from a fixture with deliberate extraction failures, asserting the coverage
  sentence and the numbers appear.
- **Risk of change:** low. **Effort:** 1 day (2–3 days with the shared projection).

---

### F-09 — P2 — `bridge_version` is declared by the engine and never validated by the shell

- **Location:** `desktop/bridge/bim_bridge.py:42` (`BRIDGE_VERSION = "1.0.0"`), emitted by `_ok`/`_fail`;
  `desktop/src-tauri/src/bridge.rs:parse_envelope` reads only `ok`, `error`, `error_kind`, `data`.
- **Evidence:** grepping the whole Rust and TypeScript tree for `bridge_version` returns **no match**.
- **Trigger:** a shell paired with a mismatched engine — a stale `engine/` directory beside a new application
  binary, a `BIM_BRIDGE_EXE` override in a development/test run, or a partially replaced installation.
- **Impact:** a version mismatch is not detected at the boundary. It surfaces later as a missing key or a
  confusing engine error rather than as "the engine does not match this application". Note that the *database*
  boundary is protected (`storage.py:1361` refuses a newer schema) — the protocol boundary is not.
- **Confidence:** **Confirmed.**
- **Minimal correction:** declare the supported major version in Rust, compare it in `parse_envelope`, and return
  a clear Icelandic mismatch error. Bump `BRIDGE_VERSION` on any envelope-contract change.
- **Larger refactor justified?** Bundle it with F-13 — one shared envelope type that validates the version once.
- **Regression tests:** a Rust test feeding an envelope with an incompatible `bridge_version` and asserting refusal.
- **Risk of change:** low. **Effort:** 2–4 hours (combined with F-13: 1 day).

---

### F-10 — P2 — Quadratic pair comparison with repeated conversion and unbounded refusal retention

- **Location:** `bim_review_engine/bim_engine/skill_dimension.py:1975-2000` (`compare_dimension_pairs`).
- **Evidence:** nested `for i … for j in range(i+1, len(group))` over each subject group;
  `compare_observations(_to_structured(a), _to_structured(b), …)` constructs both structured observations **inside
  the inner loop**; every unrelated pair is appended to `analysis.refused_unrelated`.
- **Trigger:** a dimension subject (element, property, direction) shared by many drawings — e.g. a grid span
  labelled identically across 300 sheets of a large collection.
- **Impact:** at the 116-drawing benchmark, negligible. At 1,000 drawings with large subject groups: on the order
  of 45,000 pair evaluations and 45,000 retained tuples **for a single subject**, with the structured conversion
  and label re-parse repeated O(n) times per observation.
- **Confidence:** **Confirmed** by complexity reading; **no measurement taken**.
- **Root cause:** the relationship adjacency is consulted *inside* the full cross-product rather than used to
  enumerate candidate pairs.
- **Minimal correction:** build the structured observation once per observation (dict keyed by `id(o)`), and
  enumerate pairs from the `allowed` adjacency restricted to the subject group rather than from the cross-product.
  Cap or summarize `refused_unrelated` (keep a count plus a bounded sample).
- **Larger refactor justified?** No. Both changes are local and behaviour-preserving.
- **Regression tests:** a test proving identical `DimensionAnalysis` output before and after on the existing
  fixtures; a synthetic high-fan-out subject test asserting bounded memory.
- **Risk of change:** low–medium (it touches comparison enumeration, so output equality must be proven).
  **Effort:** 1–2 days with the equivalence test.

---

### F-11 — P2 — ~10,500 lines of harness, evaluation and DEV-runtime code are frozen into the production engine

- **Location:** `desktop/packaging/bim_bridge.spec` (`hiddenimports += collect_submodules("bim_engine")`);
  modules `phase5h_regression`, `phase5i_evaluation`, `phase5j1_evaluation`, `phase5j_runner`, `benchmark`,
  `benchmark_fixtures`, `qualification`, `vision_qualification*`, `v2_qualification`, `v2_live_pilot`,
  `v2_offline_fixture`, `v2_dev_runtime` (2,418 LOC), `v2_diagnostic_capture` — 10,567 LOC in total.
- **Evidence:** `collect_submodules` forces **every** module in the package into the bundle. Five of these modules
  (`phase5h_regression`, `phase5i_evaluation`, `phase5j1_evaluation`, `phase5j_runner`, `v2_live_pilot`) are
  referenced by **zero** engine modules, the CLI, or the bridge — only by `tests/` and `tools/` (verified by grep).
- **Trigger:** every release build.
- **Impact:** the production binary contains DEV-only and evaluation code paths. Activation is defended at runtime
  — `bridge.rs` explicitly `env_remove`s `BIM_V2_DEV`, `BIM_V2_OFFLINE_RESPONSES` and `BIM_V2_SYNTHETIC_ROOTS` for
  installed builds, and `v2_dev_runtime` re-enforces its own gate — so this is **defence-in-depth weakening, not
  an exploitable hole**. The concrete costs are a larger bundle, a larger attack surface, and a blurred
  production/harness boundary for a future maintainer.
- **Confidence:** **Confirmed.**
- **Root cause:** harness code lives in the shipped package namespace, and the spec collects the namespace wholesale.
- **Minimal correction:** move the harness modules to `bim_review_engine/tools/` (or a `bim_engine/_harness/`
  subpackage), update the tests' imports, and either enumerate `hiddenimports` explicitly or add the harness
  package to the spec's `excludes`. Keep `v2_dev_runtime` if the production V2 path genuinely imports it — verify
  that first, since it is referenced by `bim_bridge.py`'s V2 gate.
- **Larger refactor justified?** This is a natural first slice of the subpackage grouping recommended in §N.
- **Regression tests:** a packaging test asserting the frozen bundle does **not** contain the harness modules; the
  Gate 3 frozen-engine smoke test to prove nothing needed was dropped.
- **Risk of change:** medium — a wrongly excluded module breaks the frozen engine only at runtime, which is exactly
  why the Gate 3 smoke test must land first. **Effort:** 2–3 days, after Gate 3.

---

### F-12 — P2 — The read contract is unpaginated end to end

- **Location:** `bim_engine/review_contract.py` (only `LIMIT 1` lookups at `:110` and `:293`);
  `commands.rs:read_review_contract`; `nidurstodur.ts:findingsTable` and `inventorySection`.
- **Evidence:** the contract returns every finding (with evidence), every comparison, every observation and every
  inventory file/page row in one JSON document. `findingsTable` renders one `<tr>` (≈25–30 nodes) per finding with
  no pagination; `inventorySection` renders one row per file. Comparisons *are* paginated
  (`CMP_PAGE_SIZE = 40`) — the pattern exists but was not applied to the other two lists.
- **Trigger:** a collection several times larger than the 116-drawing benchmark.
- **Impact:** payload size and DOM node count grow linearly with no ceiling, and each payload is materialized four
  times (engine JSON text → Rust `String` → `serde_json::Value` → JS object). Combined with F-06 the full tree is
  rebuilt every 1.2 s.
- **Confidence:** **Confirmed** structurally; **hypothesis** on the exact threshold — I could not measure payload
  sizes without reading production data, which was out of scope.
- **Minimal correction:** apply the existing pagination pattern to the findings table and inventory list first
  (frontend only, no contract change). Add server-side paging to the contract only if measurement shows the
  payload itself is the bottleneck.
- **Larger refactor justified?** Only if measured. Do not add server paging speculatively.
- **Regression tests:** a Gate 2 scale run asserting contract size and render time stay within a recorded budget.
- **Risk of change:** low for the frontend change. **Effort:** 1–2 days frontend; contract paging is a separate, larger item.

---

### F-13 — P2 — One wire contract, four divergent interpretations

- **Location:** `bridge.rs:parse_envelope`; `jobs.rs:bridge_output_paused`; `jobs.rs:bridge_output_partial`;
  `jobs.rs:bridge_error_reason`.
- **Evidence:** `parse_envelope` requires the **whole** trimmed stdout to be one JSON document.
  `bridge_output_paused` and `bridge_output_partial` each scan **lines in reverse**, parse the last non-empty one,
  and `return false` if that line does not match their particular keys. `bridge_error_reason` parses the whole
  output leniently and falls back to a raw tail. Four rules, four failure modes.
- **Trigger:** any future engine command that emits more than one JSON line, or a progress line, or a trailing
  newline-delimited record.
- **Impact:** silent divergence. A genuine Pause reported on a non-final line would be read as completion by
  `bridge_output_paused` while `parse_envelope` would reject the same output outright. A related smaller defect
  sits next to this: `jobs.rs:665` does `out_rx.recv_timeout(30s).unwrap_or_default()`, so a slow drain silently
  yields an **empty** envelope — after which `bridge_output_paused`/`_partial` both return false. The fallback
  path happens to stay honest (`visual_stage_incomplete` then reports *incomplete*), but by accident rather than design.
- **Confidence:** **Confirmed.**
- **Root cause:** no single Rust type owns the envelope.
- **Minimal correction:** one `BridgeEnvelope` struct with `ok`, `bridge_version`, `error`, `error_kind`, `data`,
  a single `parse(stdout) -> Result<BridgeEnvelope>` used by all four call sites, and typed accessors for `paused`
  / `analysis_mode` / `engineering_complete` / `partial_coverage`. Fold F-09's version check in here. Replace the
  `unwrap_or_default()` with an explicit "envelope unavailable" state.
- **Larger refactor justified?** No — this *is* the small consolidation.
- **Regression tests:** table-driven Rust tests over single-line, multi-line, empty, non-JSON and
  wrong-version outputs asserting identical interpretation at all call sites.
- **Risk of change:** low; well covered by existing `jobs.rs` tests. **Effort:** 1 day (with F-09).

---

### F-14 — P3 — The comparison core round-trips numeric values through a lossy formatted string

- **Location:** `bim_engine/skill_dimension.py:1923` (`label = f"{o.value:g} {o.unit}"` in `_to_structured`);
  `bim_engine/visual_comparison.py:107` (`_MEASURE_RE = ^\s*([+-]?\d+(?:[.,]\d+)?)\s*([A-Za-z]{0,4})\s*$`);
  `parse_quantity` and `assess_compatibility` both re-parse that label.
- **Evidence:** an already-typed numeric observation is formatted with `%g` (6 significant digits, exponent form
  when the exponent is ≥ 6 or < −4) and then re-parsed by a regex that accepts **no exponent notation**. A value
  of 1,234,567.8 mm formats as `1.23457e+06`, which the regex rejects, yielding
  `COMPAT_INSUFFICIENT_METADATA` → `DCMP_INSUFFICIENT`. Within range, `%g` also rounds: 100000.4 and 100000.0 both
  format as `100000`, and the comparison tolerances are `_DEFAULT_NUMERIC_TOLERANCE_MM = 0.5` and
  `_DEFAULT_ELEVATION_TOLERANCE_MM = 1.0`.
- **Trigger:** a dimension whose magnitude needs exponent form (|v| ≥ 10⁶ mm = 1 km, or a very small non-zero).
- **Impact:** **fail-closed** — a legitimately comparable value is *refused*, never mis-compared. The rounding loss
  (≤ 0.5 in the 6th significant digit) stays below the tolerances at realistic structural magnitudes. Practical
  likelihood is low; I rate this P3 on impact, not on principle.
- **Confidence:** **Strongly supported** (static analysis of standard `%g` semantics and the regex; I could not
  execute Python in this sandbox to demonstrate it at runtime).
- **Root cause:** the systemic point, and the reason it is worth recording: the comparison core carries values as
  **display strings** rather than typed quantities, so the type system permits a state (an unparseable label
  derived from a valid number) that should be unrepresentable.
- **Minimal correction:** carry the typed value and unit on `StructuredObservation` alongside the display label,
  and have `compare_observations` prefer the typed field when present, falling back to parsing only for
  genuinely text-sourced observations. Separately, accept exponent notation in `_MEASURE_RE` as defence in depth.
- **Larger refactor justified?** No, but this is the clearest example of where stronger typing inside the engine
  would pay off (alternative C in §18).
- **Regression tests:** parametrized tests over 7200, 123456.7, 1234567.8 and 1e-6 asserting the comparison outcome
  and that no value silently becomes `DCMP_INSUFFICIENT` once the typed path exists.
- **Risk of change:** low–medium — it touches the comparison core, so output equality on existing fixtures must be proven.
  **Effort:** 1–2 days.

---

### F-15 — P3 — `redact()` misses secrets embedded in punctuation-dense text

- **Location:** `desktop/src-tauri/src/paths.rs:793` (`redact`), `:821` (`looks_secret`).
- **Evidence:** redaction splits on ASCII whitespace and tests each token for `starts_with("sk-")`, the substrings
  `api_key=`/`apikey=`/`authorization:`/`bearer`, or a ≥32-char token of only `[A-Za-z0-9_-]`. The token
  `{"api_key":"sk-abc…"}` satisfies none: it does not *start* with `sk-`, it contains `api_key":` rather than
  `api_key=`, and its punctuation defeats the entropy test. (`bearer`/`authorization:` *substring* matches do
  correctly catch the common header shapes, including JSON-packed ones.)
- **Trigger:** an engine or provider error message that embeds a key in compact JSON without an auth marker.
- **Impact:** a credential could appear in a UI error detail or stderr diagnostic. No code path is known to emit
  one — the engine never prints the key and it is passed only via the environment — so this is a
  defence-in-depth gap, not a demonstrated leak.
- **Confidence:** **Confirmed** for the redaction gap; **hypothesis** that any real path reaches it.
- **Minimal correction:** add a substring regex (`sk-[A-Za-z0-9]{8,}`) applied to the whole string before
  tokenization, and treat a quoted value following any `api[_-]?key` key as secret.
- **Regression tests:** extend the existing redaction tests with JSON-packed, URL-query and
  `api_key":"…` shapes. **Risk:** very low. **Effort:** 2–3 hours.

---

### F-16 — P3 — Three import cycles broken by function-local imports rather than dependency inversion

- **Location:** `drawing_model.py:794` ↔ `native_evidence.py:37`; `skills.py:162` ↔ `skill_dimension.py:73`;
  `skills.py:163` ↔ `skill_evidence.py:39`.
- **Evidence:** I built the engine's import graph (450 edges across 98 modules) and detected mutual pairs. In each
  pair, one direction is a module-level `from .x import …` and the other is a deferred import inside a function
  body — a deliberate, working workaround.
- **Impact:** no import-time failure (the code runs). The cost is comprehension and testability: `skills.py` holds
  the shared `SkillContext` contract *and* a registry that must know its concrete skills, so neither side can be
  reasoned about or imported in isolation.
- **Confidence:** **Confirmed.**
- **Minimal correction:** extract `SkillContext` (and the registration hook) into a small `skill_contract.py` that
  both `skills.py` and the concrete skills import, letting skills register themselves. Apply the same inversion to
  the `native_span_budget` dependency.
- **Risk:** low. **Effort:** half a day.

---

### F-17 — P3 — pdf.js is loaded without explicit hardening options

- **Location:** `desktop/src/pdf/viewer.ts:197` (`pdfjsLib.getDocument({ data: new Uint8Array(bytes) })`).
- **Evidence:** no `isEvalSupported`, `disableAutoFetch` or `disableStream` option is passed. Mitigating context:
  `pdfjs-dist ^6.4.299` is current and well past CVE-2024-4367; the CSP sets `script-src 'self'` with **no**
  `unsafe-eval`, which already blocks the eval-based font path; the worker is bundled locally
  (`pdf.worker.min.mjs?url`), never a CDN; and `worker-src 'self' blob:` matches that.
- **Impact:** defence-in-depth only. Imported PDFs are untrusted input, so explicit hardening is cheap insurance.
- **Confidence:** **Confirmed** (options absent); no exploitable path identified.
- **Minimal correction:** pass `{ data, isEvalSupported: false, disableAutoFetch: true }` and keep `pdfjs-dist`
  pinned with a dependency-review step at each release.
- **Risk:** very low. **Effort:** under 1 hour.

---

### F-18 — P3 — Rust unit tests mutate process-global environment under parallel execution

- **Location:** `desktop/src-tauri/src/bridge.rs`, test `frozen_bridge_env_override_requires_an_existing_file`
  (`std::env::set_var(BRIDGE_EXE_ENV, …)` / `remove_var`).
- **Evidence:** cargo runs tests in parallel threads within one process; `set_var` is process-global and, from
  Rust 2024, `unsafe`.
- **Impact:** intermittent, hard-to-reproduce test failures, which erode trust in the suite; no product risk.
- **Minimal correction:** serialize the env-mutating tests behind a mutex (or the `serial_test` pattern), or
  refactor `resolve_frozen_bridge` to accept the override as a parameter so the test needs no global mutation.
- **Risk:** very low. **Effort:** 1–2 hours.

---

### F-19 — P3 — Job Object assignment happens after spawn (inherent race window)

- **Location:** `desktop/src-tauri/src/bridge.rs` (`job_object::assign_child(&child)` immediately after `spawn()`
  in both `call` and `spawn`); `job_object.rs:assign`.
- **Evidence:** the child is already running when `AssignProcessToJobObject` is called. The code acknowledges the
  requirement ("Must be called promptly after `spawn` so that any process the child subsequently starts inherits
  job membership") and assignment is best-effort by design.
- **Impact:** a descendant spawned by the engine in the microseconds before assignment would not inherit job
  membership and could survive a desktop-process crash. In practice the engine performs substantial work before
  spawning anything, so the window is extremely small; the mechanism is a large net improvement over having none.
- **Confidence:** **Confirmed** as a theoretical window; **hypothesis** that it is ever hit.
- **Minimal correction:** spawn with `CREATE_SUSPENDED`, assign, then resume the main thread. This requires
  `ResumeThread` and the child's main-thread handle, which `std::process::Command` does not expose — so it means
  either a small `CreateProcessW` wrapper or accepting the current best-effort behaviour.
- **Recommendation:** **accept as-is** and document the window. The cost of a hand-rolled process creator exceeds
  the risk reduction. **Effort if pursued:** 2–3 days; not recommended.

---

## L. Top ten improvements

Ordered by practical value per unit of risk.

| # | Improvement | Finding | Benefit | Effort | Risk | Priority | Dependencies | Acceptance criteria |
|---|---|---|---|---|---|---|---|---|
| 1 | Generation-guard the four shared state loaders | F-01 | Removes the only defect that can show one project's engineering findings under another's name | < 1 h + test | Very low | P1 | none | A delayed project-A contract load during a switch to B never mutates B's state; unit test proves it |
| 2 | Tag, push and consolidate the released source | F-02 | The accepted MAIN release and the 0.7.7 candidate stop existing on one disk only | 1–2 h | Low (after exclusion audit) | P1 | Confidentiality exclusion review | `eacb46e` is tagged; `master`, the branch and all tags exist on `origin`; mainline contains the released code |
| 3 | Refuse a `-Channel release` build from a dirty tree | F-03 | Restores installer→commit traceability as an enforced control | 1–2 h + tests | Low | P1 | none | Dirty tree is refused; `-AllowDirtySource` records `source_dirty: true`; `release_publish.tests.ps1` covers both |
| 4 | Add timeouts to engine subprocess calls | F-04 | A hung engine produces a truthful error instead of an unbounded spinner | 1 d | Low–medium | P1 | none | A sleeping stub engine yields a timeout error and the child is killed |
| 5 | Parallelize deterministic extraction (measure first) | F-05 | The primary offline capability uses the machine it runs on; unlocks 500–1,000-drawing collections | 3–5 d | Medium | P1 | Determinism test; Gate 2 timed run | Identical persisted content at concurrency 1 and N; measured speedup recorded; default changed only on evidence |
| 6 | One shared coverage projection, consumed by stage verdicts, the review payload and report limitations | F-08, §E | Closes three findings at once; makes "not in the package" readable with correct caution | 2–3 d | Low | P2 | none | Report prints the coverage sentence and numbers; a partially failed extract is visible in the stage verdict |
| 7 | One `BridgeEnvelope` type with a validated `bridge_version` | F-13, F-09 | Eliminates four divergent readings of one contract and detects engine/shell mismatch at the boundary | 1 d | Low | P2 | none | All four call sites use one parser; a wrong-version envelope is refused; table-driven tests pass |
| 8 | Targeted status refresh + single status command + self-rescheduling poll | F-06 | Removes a full DOM rebuild and two process spawns every 1.2 s for the whole run | 1–2 d | Low | P2 | none | A `runStatus` event does not detach the findings table; one engine call per tick; ticks cannot overlap |
| 9 | Extract the shared drawing-set review loader; narrow the swallowed exceptions | F-07 | UI and PDF can no longer disagree; a real defect stops being masked as "unavailable" | 0.5 d | Low | P2 | none | One function serves both; a fixture run yields identical payloads; failures name the exception |
| 10 | Gate 3 frozen-engine smoke test, then move harness code out of the shipped package | F-11 | Catches packaging regressions automatically and clarifies the production boundary | 1 d + 2–3 d | Low, then medium | P2 | Smoke test must land first | Frozen exe answers a command with a valid envelope in CI; harness modules absent from the bundle; smoke test still green |

Items 1–4 are, together, roughly one engineer-week and close four of the five P1 findings. I would do them before
any new feature work. Item 5 is the one P1 that needs real measurement and should be its own milestone.

---

## M. Proposed target architecture

The target is the **current architecture with four seams tightened**. No layer is added, removed or replaced.

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ TypeScript frontend                                                          │
│   state.ts  +  ◄NEW► request-generation guard in all project-scoped loaders  │
│   views/*   +  ◄NEW► targeted refreshStatus() (no full rebuild on runStatus)  │
│             +  ◄NEW► pagination applied to findings + inventory (as cmp)     │
│   views/nidurstodur.ts ◄SPLIT when next touched► sections/*.ts               │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ Rust shell                                                                   │
│   ◄NEW► envelope.rs : BridgeEnvelope — one parser, version-validated,        │
│                        typed paused/partial/mode accessors                   │
│   bridge.rs  + call_with_timeout(args, Duration)  (reuses the jobs.rs poll)  │
│   commands.rs ◄SPLIT when next touched► commands/{projects,review,report,    │
│                                                   ai,v2,lifecycle}.rs        │
│   ◄NEW► one status command returning run+visual status in a single envelope  │
│   jobs.rs / job_object.rs / paths.rs / credentials.rs  — UNCHANGED           │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │  same process-per-call contract — UNCHANGED
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ Python engine — same modules, grouped into subpackages (imports only)        │
│   bim_engine/ingest/     discovery, extraction, controller                   │
│             + ◄NEW► bounded ThreadPoolExecutor over pending run_pages,       │
│                      per-worker connection (the visual_controller pattern)   │
│   bim_engine/identity/   drawing_identity, indexing, index_store, references  │
│   bim_engine/relate/     reconcile, cross_drawing, drawing_views,             │
│                          view_references, drawing_set_review                 │
│             + ◄NEW► load_drawing_set_review(db, run_id) — ONE loader          │
│   bim_engine/measure/    skill_*, dimension_*, spatial_geometry,              │
│                          visual_comparison   ◄ADMISSION GATE UNCHANGED►       │
│             + ◄NEW► typed quantity carried on StructuredObservation           │
│   bim_engine/decide/     rules, detection, findings*                          │
│             + ◄NEW► stage prerequisite check consuming coverage()             │
│   bim_engine/present/    review_contract, report_pdf, presentation_is         │
│             + ◄NEW► coverage() in limitations + a drawing-set status column   │
│   bim_engine/ai/         vision  ◄STILL THE ONLY NETWORKING MODULE►           │
│   ◄MOVED OUT of the shipped package► tools/harness/: phase5*, benchmark*,     │
│                          *_qualification, v2_live_pilot   (spec-excluded)     │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ SQLite — schema UNCHANGED. ◄NEW► a documented retention/VACUUM procedure     │
│ (operator-invoked, never automatic, never touching historical runs).         │
└──────────────────────────────────────────────────────────────────────────────┘
```

**What explicitly does not change:** the process-per-call bridge contract; the admission gate and every tolerance;
the schema and migration chain; the consent model; the Job Object mechanism; `paths.rs`; the DPAPI credential
store; the Icelandic presentation contract; the frozen-engine packaging model; the choice of SQLite, PyMuPDF,
Tauri, vanilla TypeScript and PyMuPDF-based reporting.

The subpackage grouping is an **import-only** change: no function moves between modules, no behaviour changes, and
it is independently verifiable (the full suite must pass unchanged). I recommend doing it *after* items 1–4, and
only together with the harness extraction (item 10) so the package is touched once.

---

## N. Practical phased roadmap

### Phase 1 — Immediate safety and correctness (target: 1 week)

Items 1–4 plus F-15 and F-17.

- **Stop condition:** any of the four P1 fixes requires touching the admission gate, the schema, or the consent
  model → stop and reassess. None should.
- **Verification:** full `pytest` suite, `cargo test`, `npm run typecheck`, `npm run test:layout`, the four
  PowerShell packaging suites, plus the new `state.ts` race test and the new bridge-timeout test. A dirty-tree
  release build must be refused. `eacb46e` must be tagged and `origin` must contain the released history.
- **Exit:** a qualification build from a clean tree, installed as DEV, exercised, uninstalled; MAIN 0.7.6 untouched.

### Phase 2 — Near-term architecture improvements (target: 3–4 weeks)

Items 6, 7, 8, 9, plus F-10, F-16, F-18; then the Gate 3 frozen-engine smoke test; then item 10's harness move and
the subpackage grouping.

- **Stop condition:** the frozen-engine smoke test is not green **before** any module is moved → do not move
  anything. A packaging regression that only appears at runtime on a user's machine is the worst outcome available here.
- **Verification:** full suites unchanged; a fixture run proving UI and PDF drawing-set payload equality; a
  report-vs-contract consistency test; `DimensionAnalysis` output equality before/after F-10; the frozen exe
  answering a command with a valid envelope in CI.
- **Exit:** an installed DEV qualification exercised end to end with a real project trial, and a report exported
  and read for factual consistency.

### Phase 3 — Clean-machine qualification and distribution readiness (target: 1–2 weeks, partly procurement-bound)

- Obtain one disposable Windows VM. Test 0.7.7: install with WebView2 **absent**, with **no network**, across a
  reboot, then uninstall and verify no residue outside the per-user data root.
- Decide on an **OV/EV Authenticode certificate** and add signing to `build_release.ps1`. This is the actual
  blocker for installing on anyone else's machine, and it is procurement, not engineering.
- **Stop condition:** if clean-machine install fails, do not weaken any security control to make it pass — fix the packaging.
- **Exit:** a signed installer that installs on a clean machine with no network and no pre-existing WebView2, with
  the evidence recorded in the usual phase-report form.

### Phase 4 — Optional longer-term scalability (only on measured need)

Item 5's measurement and rollout; a timed Gate 2 scale run at 500 documents; contract-level pagination **only if**
measurement shows the payload is the bottleneck; the documented retention/VACUUM procedure; the
`commands.rs`/`nidurstodur.ts` splits as those files are next touched.

- **Stop condition:** no measurement, no optimization. Do not change a default concurrency without a recorded before/after.
- **Exit:** a recorded 500-document timing baseline and a decision log for each default that changed.

---

## O. What NOT to change

This section is mandatory, and I want it to carry weight: several of these decisions are better than what I would
expect from a team, and changing them would make the product worse.

1. **The process-per-call bridge.** Do not build a long-lived engine service, a socket protocol, an RPC layer or
   microservices. Crash isolation, trivially correct cancellation and the security boundary all come free from the
   current model. Fix the envelope type and add timeouts; keep the model.
2. **The single-module network boundary.** `vision.py` being the only networking importer is the structural fact
   that makes the offline-first claim auditable. Never add a second networking module; if a new provider is ever
   needed, it goes behind the same boundary.
3. **The admission gate in `visual_comparison.assess_compatibility`**, and every tolerance and threshold
   (`_DEFAULT_NUMERIC_TOLERANCE_MM = 0.5`, `_DEFAULT_ELEVATION_TOLERANCE_MM = 1.0`). Centralized evidence
   validation is the engine's most valuable property. Do not duplicate it, do not inline special cases, do not
   tune thresholds without a dedicated evidence study.
4. **`_related()`'s fail-closed rule.** Preferring a missed related drawing over a false positive on unrelated
   building elements is the correct engineering trade for this product. Do not relax it to raise finding counts.
5. **The `drawing_set_review` category taxonomy and its Icelandic wording.** Eleven distinct states, each with a
   reason and a basis, and wording that explicitly refuses to assert a missing deliverable or a design error. This
   is the product's professional credibility. Add the coverage qualifier (F-08); change nothing else.
6. **SQLite, WAL, and the additive migration chain.** Including the forward-version refusal, the `BEGIN IMMEDIATE`
   DDL application, the `sqlite3.complete_statement` splitter, and the `mode=ro` + `query_only` read path. Do not
   introduce a server database, an ORM, or a "clean up the old migrations" rewrite.
7. **The consent model.** Content-fingerprint-bound, re-verified in both Rust and the engine, with a legacy
   authorization treated as stale. A configured API key is not consent. Keep all of it.
8. **`job_object.rs`.** Orphan prevention via `KILL_ON_JOB_CLOSE` is correct and solves a real billable-cost
   problem. Accept the microsecond assignment window (F-19) rather than hand-rolling `CreateProcessW`.
9. **The DPAPI credential store** and the environment-not-argv injection rule, including the `env_remove` branches
   and the three unit tests that enforce them.
10. **`paths.rs`.** The reparse-point detection, containment checks and per-distribution protected-root lists look
    like overkill until you remember the app can permanently delete project directories. Keep every check.
11. **Vanilla TypeScript with the tiny keyed store.** No framework. The two frontend defects are async-ordering
    bugs that no framework would have prevented.
12. **The scroll-restoration mechanism** in `nidurstodur.ts`. It is sound and its complexity is justified.
13. **PyMuPDF-based PDF reporting**, the `Fonts` Icelandic/base-14 handling, and the hash-verified Verkís
    branding. No PDF framework migration is justified.
14. **The `presentation_is.json` shared contract** and `localization_contract_test.mjs`. One wording source for
    both the UI and the PDF, with the completed-comparison-vs-design-approval distinction guarded by a test, is
    exactly the right abstraction.
15. **The honesty machinery:** `visual_incomplete` lifting, "Lokið að hluta", `classify_visual_incomplete`
    treating an unreadable status as incomplete, and the `_limitations` section. These are product features.
16. **The historical evidence:** `PHASE*.md`, `snapshots/**`, every published installer and manifest, `DEMO21` in
    both of its forms, and the paused 116-sheet run. Preserve them; do not resume, reconcile or reinterpret.
17. **The two-dependency frontend and the PyInstaller `excludes` list.** Supply-chain restraint is a feature.
18. **The `currentUser` NSIS install mode** and the `runtime_guard` WebView2 pre-flight check.

---

## P. Final recommendation to the operator

**1. Is the architecture appropriate for this engineering product?**
Yes. The layering matches the problem: a thin native shell for OS integration and process control, a Python engine
where the PDF and geometry libraries live, SQLite because the product is deliberately local-first, and a single
networking module because AI is deliberately optional. I found no layer that exists without justification and no
missing layer. It is appropriately sized — neither a monolith nor a distributed system pretending to be a desktop app.

**2. Can a single developer maintain and evolve it with AI coding assistance?**
Yes. The comment culture — explaining *why*, including why an alternative was rejected — is what makes this
tractable for one person plus an assistant, and it is better than most team-maintained code. The one real friction
is the flat 98-module package, where names encode project history rather than domain structure. The subpackage
grouping (import-only, fully test-verifiable) is the highest-leverage maintainability investment available.

**3. What is the largest genuine technical risk?**
**Single-machine release provenance (F-02).** The source of the installed, accepted MAIN 0.7.6 and of the 0.7.7
offline candidate is reachable only from one unpushed local branch, and `eacb46e` has no tag protecting it. Every
other risk in this report is a bug that can be fixed; this one is a loss event that cannot be undone. It is also
the cheapest to close — hours, once the confidentiality exclusions are re-verified.

**4. What is the largest risk to engineering-result correctness?**
**Conclusions drawn over incomplete coverage, with the incompleteness not travelling with the conclusion (F-08
and the weak stage prerequisites).** The deterministic logic itself is careful and honest — I tried hard to find a
path that fabricates a false positive and did not. But a reference-review group saying "no registered drawing
bears this identifier" reads very differently at 100% extraction than at 78%, and the exported PDF — the artifact
a client or manager actually reads — does not state which it was. The fix is small because the numbers already
exist one function away.

**5. What is the most valuable architecture improvement?**
**One shared `coverage(run_id)` projection consumed by stage verdicts, the review payload and the report
limitations.** It closes three findings, requires no new layer, and converts an implicit assumption into an
explicit, testable contract. If you want the most valuable *performance* improvement instead: parallelizing
deterministic extraction (F-05) using the pattern `visual_controller.py` already proves out.

**6. Would you authorize continued development on this foundation?**
**Yes, without reservation.** This is a foundation I would be willing to maintain and extend for five years.

**7. Would you refactor before further feature development?**
**No large refactor. Yes to one week of targeted fixes first** — items 1–4 of the top ten (the state-loader guard,
the tag-and-push, the dirty-tree gate, the bridge timeouts). Each is hours to a day, each is independently
testable, and together they close four of five P1 findings. Then resume feature work, and take the Phase 2 items
opportunistically as you touch those files.

**8. Is a complete rewrite justified?**
**No. Emphatically.** I looked for the usual justifications and found none: the domain logic is sound, the
persistence layer is a genuine asset, the test suite is real rather than decorative, the dependency surface is
tiny, and the documentation matches the code. A rewrite would discard roughly 125,000 lines of working, tested,
domain-specific engineering — including the hard-won details (the Shapely GEOS DLL collection, the base-14 font
handling for Icelandic, the WebView2 pre-flight guard, the `complete_statement` DDL splitter) that are invisible
until they are missing. The weaknesses in this report total a few engineer-weeks.

**9. What must be resolved before wider internal deployment?**
Four things, in order:
- **Clean-machine qualification** on a disposable VM: WebView2 absent, no network, across a reboot, plus uninstall
  residue verification. This is currently incomplete and must not be described otherwise.
- **Authenticode code signing.** Unsigned installers will trip SmartScreen on every colleague's machine. This is
  procurement, not engineering, and it has a lead time — start it now.
- **P1 items 1–4**, in particular the cross-project state guard (F-01): an engineering review attributed to the
  wrong project is the kind of error that destroys trust in a tool permanently.
- **Release provenance pushed and tagged** (F-02), so the deployed version is reproducible by someone other than you.

**10. What should the next development milestone actually be?**
**"Trustworthy 0.7.8": the one-week P1 fix set, plus clean-machine qualification, plus the coverage projection.**
Concretely — generation-guard the state loaders; add bridge timeouts; gate dirty-tree release builds; tag and push
the released history; add the shared `coverage(run_id)` projection and print it in the report; then qualify 0.7.7
(or 0.7.8) on a clean VM with WebView2 absent and no network, and begin the code-signing procurement in parallel.

That milestone makes the product *trustworthy to deploy*, which is the binding constraint right now — not more
analysis capability. Parallelized extraction (F-05) should be the milestone after it, because it is what makes
500–1,000-drawing collections practical, and it deserves its own measurement cycle rather than being squeezed in.

---

## Review coverage matrix

Honest disclosure of what was and was not inspected. "Read closely" means I read the implementation and reasoned
about its behaviour; "surveyed" means I read the structure, interfaces and comments plus targeted sections;
"not inspected" means exactly that.

| Subsystem | Depth | Notes |
|---|---|---|
| `bridge.rs` | **Read closely** | Entire file including tests |
| `jobs.rs` | **Read closely** | Lines 1–900 including `run_steps`, outcome handling, tests |
| `job_object.rs` | **Read closely** | Lines 1–200 (the Windows mechanism) |
| `lib.rs` | **Read closely** | Startup and the WebView2 `runtime_guard` |
| `commands.rs` | **Surveyed** | Full command inventory; read closely: `start_analysis`, `read_source_pdf`, `resolve_source`, `resolve_file_args`, `run_status`, `visual_status`, `read_review_contract`, `AppState`, consent helpers |
| `paths.rs` | **Surveyed** | Full public API; read closely: `redact`, `looks_secret` |
| `credentials.rs` | **Surveyed** | DPAPI mechanism and storage contract |
| `deletion.rs`, `orphans.rs`, `authorization.rs`, `registry.rs`, `settings.rs`, `v2_consent.rs`, `error.rs` | **Not inspected** | ~3,200 LOC. Reached only through their call sites in `commands.rs`/`jobs.rs`. **Destructive-operation code was deliberately not exercised.** |
| `bim_bridge.py` | **Surveyed** | Full command map; read closely: stdout discipline, `_emit`/`_ok`/`_fail`, `_open`/`_open_ro`, `main`, `cmd_pipeline`, `cmd_view_references`, step runners |
| `storage.py` | **Read closely** | `Database`, transactions, `init_schema`, `_apply_ddl`, `_migrate`, `_iter_sql_statements`; table/index inventory |
| `visual_comparison.py` | **Read closely** | `assess_compatibility`, `compare_observations`, `parse_quantity`, `to_base_value`, `cross_check_verdict`, `_MEASURE_RE`, tolerances |
| `skill_dimension.py` | **Surveyed** | Full function map; read closely: `dimension_subject`, `_to_structured`, `compare_dimension_pairs`, `_related`, `_normalise_pairs`, the model schema doc |
| `drawing_set_review.py` | **Read closely** | `_classify`, `_target_availability`, `_summary_is`, `build_drawing_set_review`, category/reason/evidence-state maps |
| `controller.py` | **Read closely** | `process`, `_verify_unchanged` |
| `detection.py` | **Read closely** | `DetectionController.detect`, `_build_context`, `NotIndexedError` |
| `review_contract.py` | **Surveyed** | Read closely: document inventory, `_PROCESSED_PAGE_STATES`, `IN (…)` list sizes |
| `report_pdf.py` | **Surveyed** | Read closely: `_drawing_set_review`, `_drawing_set`, `_limitations`, `collect_report_data` keys, `Fonts` contract |
| `v2_comparison.py` | **Read closely** | Entire module |
| `v2_provider_boundary.py` | **Surveyed** | Dispatch-disabled contract and its rationale |
| `vision.py` | **Surveyed** | Networking imports and authorization gating only — **no provider path executed** |
| `visual_controller.py` (3,634 LOC) | **Not inspected in depth** | Confirmed the `ThreadPoolExecutor` + per-worker-connection pattern only. **The largest single unreviewed module**: the billable dispatch loop, budget enforcement, retry/429 brake, duplicate-call detection and pause/resume internals are not independently verified here. |
| `specialist_planning.py`, `orchestrator.py`, `orchestration.py`, `semantic_corroboration.py`, `drawing_model.py`, `evidence_envelope.py`, `v2_durable.py`, `v2_element_binding.py` | **Not inspected** | ~11,000 LOC of the V2 layer. Judged only through their interfaces, module docstrings and the comparison records they emit. |
| `dimension_annotations.py`, `view_references.py`, `drawing_views.py`, `tagged_dimensions.py`, `spatial_geometry.py`, `extraction.py`, `indexing.py`, `references.py`, `reconcile.py`, `rules.py` | **Surveyed only** | Structure, rule inventory (R-A1…R-H1) and selected functions. Individual rule bodies were **not** verified line by line. |
| Engine import graph | **Analyzed** | 450 edges / 98 modules; mutual-cycle detection |
| `state.ts` | **Read closely** | Model, all loaders, `selectProject`, polling |
| `views/nidurstodur.ts` | **Surveyed** | Read closely: `mountNidurstodur`, `render`, scroll restoration, `findingsTable`, `inventorySection`, comparison pagination |
| `pdf/viewer.ts` | **Surveyed** | Read closely: `load()` and its generation guard |
| `views/verkefni.ts`, `views/teikningayfirferd.ts`, `views/v2dev.ts`, `i18n.ts`, `types.ts`, `api.ts`, `navigation.ts`, `components/*`, `styles/*` | **Not inspected** | ~6,500 LOC |
| `build_release.ps1` | **Surveyed** | Read closely: parameters, version sync, source-identity handling, WebView2 verification, manifest fields |
| `workspace_paths.ps1` | **Surveyed** | `Assert-AuthoritativeRepoRoot`, commit/dirty derivation |
| `bim_bridge.spec` | **Read closely** | Entire file |
| `tauri.conf.json`, `capabilities/default.json` | **Read closely** | CSP, permissions, bundle/WebView2 settings |
| Release manifests 0.7.6 / 0.7.7 | **Verified** | Source commit, dirty flag, canonical flag, installer SHA-256 |
| Git refs, tags, branch ancestry | **Verified** | Tag dereferencing, `--contains`, unpushed counts |
| Test suite | **Surveyed quantitatively + sampled** | Counts, skip markers, mock vs. real-path ratio, negative-coverage keyword sweep; read closely: `test_phase116_rehearsal.py` header and assertions, `localization_contract_test.mjs` |
| `*.tests.ps1` packaging suites | **Surveyed** | Read closely: the `installMode` assertions in `qualification.ps1`/`.tests.ps1` |
| Installed application (MAIN 0.7.6) | **Not exercised** | Deliberately: no install, launch, migration or data access. `%LOCALAPPDATA%\Teikningayfirferd` was never read or written. |
| 0.7.7 installer | **Not executed** | Deliberately: it carries release identity and would upgrade MAIN 0.7.6 |
| Test suites (`pytest`, `cargo test`, `npm`) | **Not executed** | Python, Node and Cargo were not reachable from this session's shell (`python`, `where.exe` and `py` all unavailable on `PATH`). **Every claim in this report is from static source inspection, git metadata and build manifests — no runtime measurement, no test run, no profiling.** |
| `snapshots/**`, `PHASE*.md`, `ARCHITECTURE_V2.md` (138 KB), `CHANGELOG.md` (241 KB) | **Not inspected** | Treated as preserved historical evidence. `README.md`, `AGENTS.md` and selected sections of `BUILD.md`/`TESTING.md` were read. |

### Consequences of the gaps, stated plainly

- **No performance claim in this report is measured.** §G is complexity analysis. Items 5, 8, 10 and 12 of the
  findings all require measurement before any default is changed.
- **`visual_controller.py` is the largest unreviewed risk surface.** It owns the billable dispatch loop. Nothing I
  saw suggests a defect, and `jobs.rs` plus `v2_comparison.py` constrain it from both sides — but an independent
  review of that one module would be the highest-value follow-up to this audit.
- **The V2 specialist/orchestrator layer (~11,000 LOC) was judged by its interfaces.** The comparison records it
  emits are well-formed and honestly aggregated, which is evidence about its outputs, not about its internals.
- **Individual deterministic rule bodies (R-A1…R-H1) were not verified line by line.** The framework around them
  (context construction, claim/recovery, finding upsert, review audit) was.

---

*Prepared as an independent audit. No application source, build artifact, installed application, project database
or historical result was modified, and no provider request was made.*
