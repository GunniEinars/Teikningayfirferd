# PHASE 39 — Stage 4A Read-Only Architecture, Capability and Performance Audit (2026-10-24)

**Status: COMPLETE — READ-ONLY AUDIT. NO IMPLEMENTATION.**
**Baseline: frozen Stage 1–3 commit `f8de9c6e8142f9afac47c22cf15897606cfe8615`,
tree `2fed873e9dd6fa1c4530935051fb10cc65f5d2e8`; documentation successor
`8ebd73d15c9525e7206fcfd2a4ba254d9510fe96`.**
**Audit date: 2026-10-24 (UTC).**

> This audit was performed under the project-owner authorization recorded in
> `PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md` (Decisions A1/B1). It changed no
> production code, test, schema, migration, configuration, flag, dependency,
> database, installed application, provider connection, or release artifact. No
> production project, `%LOCALAPPDATA%\Teikningayfirferd`, `DEMO21` project, or
> real client drawing was accessed. No OCR inference, benchmark, installer build,
> or network call was performed.

---

## 0. Method and evidence classes

**Method.** Source-level tracing of the production call paths, persisted schema,
tests, and preserved measurement evidence. Line references are to the frozen
source tree unless stated otherwise. The only commands executed were read-only
Git inspection, file reads, searches, and the 21 documentation tests needed to
verify the acceptance commit. The Stage 3 technical suite was deliberately not
re-run (owner instruction: no broad Stage 3 acceptance repetition).

| Class | Meaning in this report |
|---|---|
| **PROVEN** | Read directly from production code, schema, or Git objects at the stated commit. |
| **MEASURED** | A number copied from an existing repository evidence file; not re-run here. |
| **REPORTED** | A prior review or phase report states it; recorded, not independently re-run. |
| **NOT VERIFIED** | Requires a real corpus, installed build, live provider, or a new measurement. |

No finding below is based on a mock, a plan document, or a README claim alone.

---

## 1. Verified existing capability inventory

### 1.1 Native document interpretation

| Capability | Production location | Evidence |
|---|---|---|
| PDF discovery, content hashing, manifest diff, resume fail-closed | `discovery.py:51,65,84,140`; `controller.py:98,112,161,239` | PROVEN |
| PyMuPDF text extraction: blocks/lines/spans, bbox, origin, font, size, flags, direction, bidi | `extraction.py:389-476` | PROVEN |
| Page rectangle, media/crop box, rotation, image blocks | `extraction.py:400-412,478-491` | PROVEN |
| Bounded native vector geometry: solid/dashed strokes, ticks, small rects/curves, 150k cap | `extraction.py:214-313` | PROVEN |
| Rotated-page handling: text preserved, vector geometry skipped with warning | `extraction.py:505-515` | PROVEN |
| Text-run grouping and direction-aware 0/90/180/270 handling | `textgroups.py:173,293` | PROVEN |
| Spatial title-block discovery, Icelandic/English lexicon, profile selection | `titleblock.py:283,348`; `profiles.py:288` | PROVEN |
| Drawing identity: filename/title-block agreement, ambiguity, identifier grammar, revision, explicit scale | `drawing_identity.py:510-527,743` | PROVEN |
| Marker and reference extraction; deterministic resolution; partial matches refused | `references.py:210`; `reconcile.py:86,128-133` | PROVEN |
| Native tagged dimensions and element-bound dimension chains | `tagged_dimensions.py:571,1087,1135`; `spatial_geometry.py` (Shapely/GEOS `STRtree`) | PROVEN |
| General printed-dimension annotations with scale/view/unit/property evidence | `dimension_annotations.py:1007`; schema `storage.py:1147-1184` | PROVEN |
| View-local scale authority and view/section/detail detection | `drawing_views.py:739`; schema `storage.py:1194-1229` | PROVEN |
| View-reference projection: callout → source view → target page/view/subject | `view_references.py:1017,1507` | PROVEN |
| Cross-drawing graph projection | `cross_drawing.py:392` | PROVEN |
| Deterministic rule set R-A1…R-H1 | `rules.py:883-895`; `detection.py:170` | PROVEN |
| Findings, evidence locators, human review events, PDF/JSON reports | `findings_store.py:245`; `drawing_evidence.py:601`; `review_mutation.py:156`; `report_pdf.py:381,1521` | PROVEN |
| Coverage truthfulness: read / identity / engineering-rule dimensions | `analysis_coverage.py:381,783-867` | PROVEN |

### 1.2 Visual and AI-supported analysis

| Capability | Production location | Evidence |
|---|---|---|
| Visual planning: discovery, tiling, follow-up policy | `visual_planning.py:369,739` | PROVEN |
| Visual execution: bounded worker pool, pause/control, retries, 429 brake | `visual_controller.py:194,203-260,1170-1221` | PROVEN |
| Rendering: full page, region, anchor; on-disk content-addressed output | `visual_rendering.py:748-759`; `visual_controller.py:1750-1789` | PROVEN |
| Deterministic comparison of validated structured observations | `visual_comparison.py`; `skill_dimension.py:1954-2015` | PROVEN |
| Evidence classification: verified fact / AI-supported candidate / uncertain / unsupported | `skill_evidence.py:8-17,62-75` | PROVEN |
| Native dimension extraction, tagged chains, cover notes, levels | `skill_dimension.py:1049,1253`; `tagged_dimensions.py` | PROVEN |
| Provider-neutral vision adapter; DeepSeek provider | `vision.py`; `deepseek.py`; `ai_connection.py:206` | PROVEN |
| Visual observations/comparisons/findings persistence and reporting | `visual_store.py`; `visual_findings`; `report_pdf.py:1648-1727` | PROVEN |
| V2 canonical evidence, specialist planning, orchestrator, durable ledger | `drawing_model.py:1272`; `specialist_planning.py:1613`; `orchestrator.py:1719,1908`; `v2_durable.py:264` | PROVEN |
| V2 live provider boundary with content-bound consent | `v2_live_consent.py:176-196,247-348`; `v2_dev_runtime.py:1781-1800`; `v2_provider_integration.py:279-308` | PROVEN |
| Optional offline OCR foundation and native/OCR fusion | `ocr_engine.py:906`; `ocr_fusion.py:585`; `ocr_integration.py:1910` | PROVEN (code); feature-gated OFF |

### 1.3 Desktop, execution and persistence

| Capability | Production location | Evidence |
|---|---|---|
| Out-of-process engine bridge; one child per bridge call | `desktop/bridge/bim_bridge.py:1632,2424-2430`; `bridge.rs:209,287` | PROVEN |
| One OS thread per project job; sequential `extract → index → detect → visual` | `jobs.rs:330,592-761` | PROVEN |
| Visual concurrency default 8, hard ceiling 32 | `jobs.rs:24-35`; `visual_controller.py:194` | PROVEN |
| SQLite WAL, busy timeout, additive migrations v1…v17 | `storage.py:1515,1552-1562`; `storage.py` `_SCHEMA_V1_SQL…_SCHEMA_V17_SQL` | PROVEN |
| V1 durable page claims and crash recovery | `controller.py:255-258`; `storage.py:2397-2411` | PROVEN |
| V1 visual pause/stop/resume with manifest/digest guards | `visual_controller.py:813-910,1287-1313`; `jobs.rs:417-466` | PROVEN |
| V2 durable ledger, plan/snapshot immutability, provider dedupe | `v2_durable.py:264-316,655-710`; `v2_provider_integration.py:940-989` | PROVEN |
| OCR cache keyed on source SHA + bbox + model + render id | `ocr_store.py:198-243`; `ocr_integration.py:2150-2155` | PROVEN |
| Verified immutable OCR source snapshots with crash cleanup | `ocr_integration.py:1608,546-552`; `PHASE36` | PROVEN (code); lifecycle limits documented |

---

## 2. End-to-end processing and data-flow map

### 2.1 Native V1 (default production path)

```
Tauri UI
  └─ analysis job thread (jobs.rs) → one bridge child per step
       ├─ scan      → ProcessingController.create_run
       │              discovery.py (hash, manifest) → run_files/run_pages
       ├─ extract   → ProcessingController.process
       │              extraction.py → text_*, vectors, page_geometry
       ├─ index     → IndexingController.index_run
       │              textgroups → titleblock/profiles → drawing_identity
       │              references → reconcile graph
       │              tagged_dimensions → dimension_chains/dimension_candidates
       │              dimension_annotations + drawing_views
       │              optional OCR/fusion (default OFF)
       │              coverage pass + summary
       ├─ detect    → DetectionController.detect
       │              RuleContext (identities, refs, markers) → R-A1…R-H1
       │              → rule_evaluations/findings/finding_evidence
       └─ visual    → VisualController.run (only `heild` / explicit)
                      planning → render → provider → observations
                      → deterministic comparisons/verification → visual_findings
Report / review contract ← findings + visual findings + inventory + coverage
```

### 2.2 V2 engineering mode (opt-in; installed shell enables the runtime flag)

```
_analysis_mode = v2_engineering
  → _run_v2_analysis (bim_bridge.py:2069)
     → run_v2_dev_analysis (v2_dev_runtime.py:1601)
        → build_collection_model + cross_drawing graph
        → plan_specialist_work + evidence snapshot
        → V2DurableRun.plan/begin_execution
        → run_from_plan (orchestrator.py:1719)
             dependency waves → bounded deterministic executor
             → provider intent boundary → sequential dispatch
        → canonical materialization → visual_observations
        → comparison persistence → v2_questions → findings
        → terminal status / coverage
```

### 2.3 OCR/fusion (default OFF)

```
index_page (indexing.py:217)
  → integrate_page_ocr (ocr_integration.py:1910)
     → plan_ocr → verified source snapshot → region cache/render
     → local OCR → observations → completeness → fusion
  → Stage 2 identity/reference parsers (unchanged)
  → pass-scoped identity/provenance snapshot
```

---

## 3. Current subsystem integration map

| Producer | Consumer(s) | Status |
|---|---|---|
| `text_spans`, `page_geometry` | index, dimension annotation, V2 canonical model | Wired |
| `drawing_identities`, `titleblock_fields` | reconcile, detection, report, drawing-set review, V2 | Wired |
| `"references"`, `markers`, `reference_candidates` | reconcile, detection, view-references, cross-drawing, rules | Wired |
| `relationship_edges` (`drawing_references`, `drawing_mentions`, `shared_element_mark`) | cross-drawing graph, visual routing, V2 | Wired |
| `view_references_view` edges | only counted (`index_store.py:654-657`); excluded from `RELATIONSHIP_EDGE_TYPES` (`cross_drawing.py:71-75`); projection recomputed at read time (`drawing_set_review.py:1392-1470`) | **Isolated** |
| `dimension_annotations`, `drawing_views` | only `view_references.py:1538-1540` | **Not consumed by rules/graph** |
| `dimension_chains` | `skill_dimension._tagged_chain_dimensions`, shared-element edges | Partially wired |
| `dimension_candidates` | **no production reader** (accessor only in `storage.py:2003`) | **Unconsumed** |
| `text_groups` | only counts (`indexing.py:710`; `index_store.py:664`) | **Audit-only** |
| `property_comparisons_admissible` | counted (`view_references.py:1495-1497`); `property_comparisons_written` hard-coded **0** (`:1498`) | **Admission without write** |
| `visual_observations/comparisons/findings` | report/review contract; `drawing_model` for V2 | Wired |
| Visual outputs → deterministic rules | **no read** in `detection.py`/`rules.py` | **Separate streams** |
| `semantic_corroboration` | **not imported** anywhere in `bim_engine` | **Dead on runtime path** |
| `dimension_interpretation` task builders | **not imported** anywhere in `bim_engine` | **Offline-only** |
| OCR `ocr_lines`/`ocr_hypotheses` | completeness counts; no downstream semantic consumer | **Audit-only** |
| OCR `coverage_status` | bridge JSON; **no desktop TS consumer**; V2 coverage is consumed in `nidurstodur.ts`/`v2dev.ts` | **V1 OCR UI gap** |

---

## 4. Confirmed engineering-analysis capabilities

The system already performs these genuinely (not proposals):

1. **Drawing-set identity and revision discovery** from native title blocks and filenames, with explicit agreement, ambiguity and evidence (`drawing_identity.py`).
2. **Cross-drawing reference resolution** with deterministic target matching; unresolved/partial matches are not auto-resolved (`reconcile.py:86-133`).
3. **Relationship graph** of drawing/page/identity/marker/reference nodes and explicit relationship edges (`reconcile.py`, `cross_drawing.py`).
4. **Dimension evidence** at three levels:
   - printed dimension annotation with view-local scale/unit/notation (`dimension_annotations.py`);
   - element-bound dimension chain tied to a structural mark, footprint and leader (`tagged_dimensions.py`, `spatial_geometry.py`);
   - native cover notes, levels and tagged levels (`skill_dimension.py`).
5. **Deterministic cross-drawing comparison** of validated dimension observations, restricted to related drawings and matching subject/property/direction (`skill_dimension.py:1954-2015`).
6. **Deterministic discrepancy rules** R-A1 (identity conflict), R-B1 (marker/target conflict), R-D1 (unresolved/malformed references), R-E1 (duplicate identity), R-E2 (conflicting targets), R-F1 (reciprocal marker mismatch), R-H1 (identity convention), with R-C1/R-G1 explicitly deferred (`rules.py:343-368,785-809`).
7. **Evidence-bearing findings and human review**, including stale-detection handling and review revisions (`review_contract.py:116-156`; `review_mutation.py`).
8. **View-reference projection** that grounds a callout to a source view and target page/view/subject, with admissible type-level property comparisons (`view_references.py`).
9. **AI-supported visual candidate pipeline** with evidence classification and fail-closed validation (`visual_controller.py`, `skill_evidence.py`, `visual_comparison.py`).
10. **V2 specialist planning/orchestration** with dependency-ordered deterministic specialists, a durable ledger, provider dedupe and question coverage (`specialist_planning.py`, `orchestrator.py`, `v2_durable.py`).

---

## 5. Demonstrated integration and correctness gaps

Severity is engineering impact, not release status. All are code-confirmed unless marked otherwise.

### G1 — Deterministic detection is dimension/view-blind (High)

`DetectionController._build_context` loads only identities, references, markers and
run pages (`detection.py:112-167`). `RuleContext` has no dimension or view fields
(`findings.py:173-190`). `rules.py` contains no reference to
`dimension_annotations`, `drawing_views`, `dimension_chains` or
`view_references_view`. R-C1 and R-G1 still return `EVAL_DEFERRED_VISUAL` with
reasons that say individual views/sections are not recorded
(`rules.py:356-367,797-808`).

That reason is now factually stale: schema v12/v13 persist general printed
dimension annotations and view-local scale authority (`storage.py:1147-1229`;
`dimension_annotations.py:1007`; `drawing_views.py:739`). The engine produces rich
evidence that the default deterministic rule path never sees.

**Impact:** the main deterministic engineering findings remain identity/reference
oriented; dimension, scale and view evidence cannot produce or corroborate a rule
finding. This is the largest unused capability in the current system.

### G2 — Admissible property comparisons are counted but never written (High)

`view_references.py:1495-1498` reports `property_comparisons_admissible` and
hard-codes `property_comparisons_written: 0`. The architecture document states
that stages E/F (element/property counterpart and V2 comparison admission) are
not performed (`ARCHITECTURE.md:425-428`).

**Impact:** cross-drawing comparison stops at admission. The system can identify
that a type-level property comparison is admissible but does not create a
candidate comparison or finding from it.

### G3 — View-reference evidence is isolated from graph and rules (Medium)

The projection is written as `view_references_view` edges during reconcile
(`reconcile.py:282-288`) but only counted (`index_store.py:654-657`), excluded
from the cross-drawing graph (`cross_drawing.py:71-75,410-412`), and recomputed at
read time for the drawing-set review (`drawing_set_review.py:1392-1470`).

**Impact:** the richer view-level relationship is visible in one report projection
but cannot influence graph-based routing, rule findings or V2 planning. The
exclusion may be deliberate (page-level references already create drawing edges),
but the result is duplicated computation and an unused evidence layer.

### G4 — Finding evidence semantics/version are dropped by the review contract (Medium)

`drawing_evidence.build_finding_evidence` returns `origin`,
`evidence_contract_version`, `evidence_semantics` and the finding envelope
(`drawing_evidence.py:652-680`). `review_contract._phase3_findings` copies only
`source`, `target`, locations, target references and linked drawings
(`review_contract.py:150-154`).

**Impact:** the UI/report cannot distinguish evidence semantics or the evidence
contract version at the finding level, even though the engine computed them. This
narrows provenance at the last mile.

### G5 — Coverage asymmetry between OCR-enabled and native-only paths (Medium)

When OCR fusion is enabled and the plan says OCR is not required,
`compute_completeness` sets a native-complete page to `fully_analyzed`
(`ocr_evidence.py:500-506`). `record_interpretation` downgrades an applicable
unresolved identity only when `current.ocr_required` is true
(`ocr_store.py:1250-1260`). The native-only branch downgrades an applicable
unresolved identity unconditionally (`indexing.py:342-361`).

**Impact:** with fusion enabled, the same native-complete page with an unresolved
applicable identity can report `fully_analyzed`, while the fusion-disabled path
reports `partially_analyzed`. OCR is default OFF, so this is not a current
production defect; it is a correctness gap in the experimental path. Not executed
on a real corpus.

### G6 — Native/OCR conflict provenance is asymmetric (Low/Medium)

On a conflict, the OCR-side run is emitted with a `CONFLICT` link, but the matching
native run is still emitted as `NATIVE_ONLY` (`ocr_fusion.py:690-749`). Consumers
of the native link cannot tell that the native observation conflicted.

**Impact:** a downstream reviewer or graph consumer sees the conflict only from
the OCR side. Native authority is preserved as designed, but conflict provenance
is incomplete.

### G7 — The page pixel budget can be exceeded by one region (Low)

`_apply_page_pixel_budget` keeps the first planned region unconditionally
(`ocr_integration.py:1561`). If that single region exceeds the aggregate budget,
the budget is exceeded.

**Impact:** the bounded-resource claim is slightly weaker than stated. The excess
is bounded to one region, not unbounded.

### G8 — V2 pause/stop/crash-recovery parity is missing (Medium)

- Shell pause writes the V1 `visual-control` request (`jobs.rs:437-456`).
- The V2 bridge path constructs no `AnalysisControl` and reports `paused=False`
  (`bim_bridge.py:2069-2326,2414`).
- `v2_dev_recover` exists (`v2_dev_runtime.py:2339`) but the desktop calls only
  `visual-recover` (`jobs.rs:344`); `v2-dev-recover` is a bridge/CLI command with
  no production caller (`bim_bridge.py:3234`).
- A killed V2 run can leave `v2_orchestration_runs.status = running`; a fresh pass
  re-executes requirements rather than resuming from the durable ledger.

**Impact:** V2 is opt-in, so the default V1 workflow is unaffected. In V2 mode,
Pause is not cooperative, and crash recovery is not part of the normal shell
lifecycle.

### G9 — Operator budget flags are ignored in V2 (Medium)

`--max-tasks`, `--max-cost` and `--allow-unbounded` are parsed into the V1 budget
(`bim_bridge.py:1732-1743,1828-1831`). The V2 path reads only the consent
`max_requests` ceiling (`bim_bridge.py:2288-2310`).

**Impact:** in V2 mode the operator's explicit budget does not bound deterministic
or provider work; the consent ceiling is the only external-request bound. This is
a cost-control asymmetry, not a correctness defect.

### G10 — V1 deterministic stages are serial (Medium)

Extraction iterates files and pages serially (`controller.py:268,385`); indexing
iterates pages serially (`indexing.py:562`); detection evaluates rules serially
(`detection.py:232`). Only the visual step uses a worker pool
(`visual_controller.py:1170`).

**Impact:** large collections cannot use multiple cores for PDF extraction,
indexing or rule evaluation. The impact is unmeasured on a real collection.

### G11 — Resume re-hashes the collection twice (Medium)

`resume` discovers with `hash_files=True` (`controller.py:239`), then
`_verify_unchanged` hashes each pending file again immediately before reading
(`controller.py:333`). The second hash is a deliberate TOCTOU guard; the first is
manifest verification.

**Impact:** two full reads of pending PDFs on resume. The safety property must be
preserved; the opportunity is to avoid the duplicate I/O without weakening the
pre-read verification.

### G12 — Visual rendering has no in-process cache (Medium)

`_render_full`, `_render_rect` and `_render_anchor` open the PDF and render on
every call (`visual_controller.py:1750-1789`). The on-disk output is
content-addressed, but repeated tasks for the same page still re-rasterize.
There is no in-process page/crop cache.

**Impact:** with 8 workers, the same page can be rasterized repeatedly. The cost is
unmeasured in the installed pipeline.

### G13 — UI status polling spawns bridge children on the main thread (Medium risk)

The UI polls every 2000 ms (`state.ts:576,670,687`). `run_status` and
`visual_status` are synchronous Tauri commands (`commands.rs:1766,2257`), and each
spawns a Python bridge child that opens the database read-only
(`bim_bridge.py:481-498,2487-2504`). In Tauri 2, non-`async` commands execute on
the main thread.

**Impact:** each poll tick can block the UI thread for a process spawn plus
queries. The exact stall is not measured; the call pattern is confirmed.

### G14 — V2 repeats deterministic work across escalation passes (Medium)

Each `_run_pass` rebuilds the collection model, graph, plan and snapshot, then
runs the deterministic specialists (`v2_dev_runtime.py:1770-1815`). The bridge can
run two passes when localized escalation is enabled (`bim_bridge.py:2303-2326`).
The durable ledger is committed after execution (`_mirror_results`,
`v2_dev_runtime.py:1819`), so it does not skip deterministic work on a later pass.

**Impact:** duplicated deterministic planning/execution in the two-pass V2 path.
Provider calls are deduped; deterministic work is not. Unmeasured.

### G15 — Stale documentation contradicts the code (Low)

Examples:
- `orchestrator.py:35-36` says no production path imports the module; the bridge
  reaches it through `v2_dev_runtime` (`v2_dev_runtime.py:70`).
- `v2_analysis_mode.py:15` says `SCHEMA_VERSION` stays 9; current schema is 17.
- `v2_dev_runtime.py:26-42` describes a DEV/mock-only path, while the installed
  shell enables the production V2 runtime (`bridge.rs:174-176`).

**Impact:** a reviewer can under-estimate which code is reachable. No runtime
effect.

### G16 — Persisted audit outputs have no downstream reader (Low/Medium)

- `dimension_candidates` has an accessor but no production caller
  (`storage.py:2003`).
- `text_groups` is counted, not read (`indexing.py:710`; `index_store.py:664`).
- `ocr_lines`/`ocr_hypotheses` are persisted for audit; downstream semantic
  consumers use live fusion observations, not stored rows.
- `semantic_corroboration` is not imported anywhere in `bim_engine`.
- `dimension_interpretation` task builders are not imported anywhere in
  `bim_engine`.

**Impact:** useful evidence exists but is not part of the production decision
path. Some of this is deliberate audit/qualification material; it should not be
mistaken for active capability.

### G17 — Visual and deterministic findings are separate streams (Medium)

`detection.py` and `rules.py` never read `visual_observations`,
`visual_comparisons` or `visual_findings` (confirmed by search). The report and
review contract read both streams.

**Impact:** a visual observation cannot deterministically corroborate or
contradict a rule finding. A human must reconcile two candidate streams. This is
consistent with "AI is an assistant, not truth", but it limits cross-checking.

### G18 — Page-status recovery is keyed to a content-addressed page (Low)

`reset_processing_run_pages` updates `pages.extraction_status` for every pending
page of the run (`storage.py:2406-2410`). `page_uid` is content-addressed
(`identity.py:14`), so the same page can be shared by another run. A pending page
in one run can downgrade the shared page status while text rows remain.

**Impact:** potential cross-run re-extraction; no data loss was found. The
recovery is otherwise sound and fail-closed for the run itself.

---

## 6. Performance and concurrency findings

### 6.1 What is already measured (MEASURED, not re-run)

| Measurement | Result | Source |
|---|---|---|
| Visual concurrency, 60 tasks / 12 pages / 0.25 s injected latency | 1 worker 17.942 s; 8 workers 3.830 s (4.68×); 0 network calls | `snapshots/phase7/concurrency-benchmark-large.json` |
| V2 deterministic executor, 35 requirements / 23 independent, no provider | 10.16 ms at 1 worker; 11.05 ms at 4 workers (0.919×) | `snapshots/phase4/orchestrator-concurrency.json` |
| OCR dense A0 at 200 dpi | cold 370.32 s / 76 inferences / 21 renders; warm 2.90 s / 16 cache hits; peak RSS 1165.8 MB | `snapshots/phase34-stage3-closure/bench-dense-A0-200.json` |
| OCR dense A1 at 200 dpi | cold 238.23 s; warm 0.79 s; peak RSS 1250.0 MB | `snapshots/phase34-stage3-closure/bench-dense-A1-200.json` |
| OCR sparse A0 at 200 dpi | cold 98.46 s; warm 9.02 s; RSS 1155.6 MB; identity `S-201` | `snapshots/phase34-stage3-closure/bench-sparse-A0-200.json` |
| OCR fusion candidate enumeration, 5000×5000 zero-overlap | 45.96 s → 0.048 s (968×) | `PHASE34` (reported in `PHASE35`) |
| Full Python suite (prior review) | 2063 passed / 12 skipped / ~900 s | `PHASE38` §4.1 (REPORTED) |

The 4.68× visual number is a **latency-injected synthetic** benchmark, not a
real-provider measurement. The V2 4-worker number shows **no speedup** for
sub-10 ms deterministic tasks; it must not be presented as a parallel-scaling
claim. The OCR numbers are **synthetic raster fixtures**, not a production corpus.

### 6.2 Confirmed execution topology

- One OS thread per project job (`jobs.rs:330`); steps are sequential.
- One bridge child per step; the shell can run multiple project jobs concurrently;
  there is no global cap on concurrent projects (`jobs.rs:137-155`).
- Visual step: bounded `ThreadPoolExecutor`, default 8, hard ceiling 32; every
  worker has its own SQLite connection (`visual_controller.py:537-565,1175`).
- SQLite: WAL, `BEGIN IMMEDIATE`, 30 s busy timeout (`storage.py:1515,1552-1562`).
- V2: deterministic specialists use a bounded executor
  (`orchestrator.py:597`); rendering and provider dispatch are sequential
  (`v2_dev_runtime.py:1230`; `v2_provider_integration.py:955`).

### 6.3 Bottleneck assessment

| ID | Finding | Evidence | Measurement status |
|---|---|---|---|
| P1 | Deterministic V1 stages are serial | `controller.py:268,385`; `indexing.py:562`; `detection.py:232` | Architecture-proven; impact unmeasured |
| P2 | Resume hashes pending files twice | `controller.py:239,333` | Code-proven; impact unmeasured |
| P3 | Per-page extraction uses four write transactions | `controller.py:386-417`; `storage.py:2413,2265,2146,2421` | Code-proven; impact unmeasured |
| P4 | Per-task rendering reopens the PDF; no in-process cache | `visual_controller.py:1750-1789` | Code-proven; impact unmeasured |
| P5 | UI poll spawns two bridge children every 2 s on sync commands | `state.ts:576,670,687`; `commands.rs:1766,2257` | Call pattern proven; stall unmeasured |
| P6 | V2 replans/rebuilds and re-executes deterministic work per pass | `v2_dev_runtime.py:1770-1819`; `bim_bridge.py:2303-2326` | Code-proven; impact unmeasured |
| P7 | V2 provider dispatch is sequential | `v2_provider_integration.py:955` | Code-proven; throughput unmeasured |
| P8 | `_fp_locks` grows for the controller lifetime | `visual_controller.py:577-594` | Code-proven; bounded by task count in practice |
| P9 | Page-status recovery can re-extract a shared page | `storage.py:2406-2410`; `identity.py:14` | Code-proven; impact unmeasured |

### 6.4 Safe concurrency candidates (require measurement before implementation)

- **Per-file extraction in separate processes** (not threads; PyMuPDF document
  objects are not thread-safe). Must preserve deterministic DB ordering and
  page-level claims.
- **Bounded per-page index work** only if DB write contention and per-page
  identity/profile dependencies are proven independent.
- **Bounded V2 provider dispatch** within the existing provider boundary and
  consent ceiling; must preserve content dedupe and per-fingerprint serialization.
- **Report/drawing-set projection caching** only if provenance freshness can be
  proven; otherwise keep read-time recomputation.

The existing visual worker pool is the only component with a measured concurrency
justification. Do not generalize that number to other stages without a new
benchmark.

---

## 7. Evidence and verification quality assessment

**Strong.**

- Deterministic fixtures with persisted-row assertions, migration tests
  (`test_migration.py`), and real v16→v17 migration evidence.
- Real local RapidOCR/ONNX suite with network blocked; model hashes pinned in
  `ocr_models/manifest.json`.
- Fail-closed source integrity, snapshot lifecycle and coverage tests from
  `PHASE35`–`PHASE37`.
- Visual concurrency benchmark with a deterministic latency-injected fixture and
  zero network calls.
- V2 consent boundary tests: content fingerprint, source set, data root,
  provider identity, request ceiling, malformed consent.
- Contract/report tests for evidence locators, review events and stale findings.

**Weak or missing.**

- No real 44-drawing corpus acceptance; generalization and accuracy are not
  measured.
- No production timing for V1 extraction/index/detection, UI polling, or V2
  two-pass duplication.
- The visual concurrency benchmark measures injected latency, not provider
  latency; the OCR benchmarks measure synthetic rasters.
- No test currently targets the G5 coverage asymmetry, G6 conflict provenance, or
  G7 first-region budget.
- No cross-drawing engineering-accuracy benchmark; the 330 accepted comparisons
  and 59-comparison offline acceptance are historical evidence, not a current
  accuracy metric.
- Some docstrings overstate isolation (`orchestrator.py`, `v2_dev_runtime.py`,
  `v2_analysis_mode.py`).
- The Stage 3 technical review was a separate-session AI review, not human or
  organizational certification (`PHASE38` §3). This audit is also a
  source-grounded self-audit, not independent certification.

---

## 8. Features and modules that must be preserved

Do **not** replace or bypass these. Extend them.

1. **PyMuPDF extraction and the native-first pipeline** — the deterministic
   foundation; OCR is optional and default OFF.
2. **Shapely/GEOS spatial association** — `spatial_geometry.py`,
   `tagged_dimensions.py`; the STRtree answers proximity/closure/tick queries but
   never admits an association by itself.
3. **Drawing identity/title-block/profile logic** — `drawing_identity.py`,
   `titleblock.py`, `profiles.py`, `textgroups.py`.
4. **Reference/marker resolution and the relationship graph** — `references.py`,
   `reconcile.py`, `cross_drawing.py`.
5. **Dimension evidence hierarchy** — printed annotations, view-local scale,
   element-bound chains, cover notes, levels.
6. **Rule/finding/review contract** — `rules.py`, `detection.py`,
   `findings_store.py`, `review_contract.py`, `review_mutation.py`.
7. **Visual planner/controller/executor and evidence classification** —
   `visual_planning.py`, `visual_controller.py`, `visual_comparison.py`,
   `skill_evidence.py`.
8. **V2 canonical evidence, specialist planning, orchestrator and durable ledger**
   — `drawing_model.py`, `evidence_envelope.py`, `specialist_planning.py`,
   `orchestrator.py`, `v2_durable.py`.
9. **OCR/fusion and pass-scoped coverage** — `ocr_*.py`,
   `analysis_coverage.py`; keep default OFF and fail-closed.
10. **Rust job manager, bridge, consent and project lifecycle** — `jobs.rs`,
    `bridge.rs`, `commands.rs`, `authorization.rs`, `v2_consent.rs`,
    `deletion.rs`, `orphans.rs`.
11. **Schema v17 and additive migrations** — no drops, no rewrites, no
    reinterpretation of historical rows.
12. **Phase reports and snapshots** — evidence, not disposable documentation.

---

## 9. Prioritized improvements with measurable acceptance criteria

Priority definitions: **P0** truthfulness/architecture enabler; **P1** high-value
engineering integration; **P2** operational/performance; **P3** optional AI.

### I1 — Bring dimension/view evidence into deterministic detection (P1, High value)

Extend `RuleContext` with read-only views, dimension annotations/chains and the
view-reference projection. Implement R-C1 using **only admitted** view links; keep
R-G1 deferred in the first slice. Do not invent a view or scale.

**Acceptance criteria.**
- A synthetic two-page fixture with one admitted view link and a differing
  marker/view identifier emits exactly one candidate finding; an agreeing link
  emits zero; an ambiguous/refused link emits zero findings and an explicit
  insufficient-evidence evaluation.
- The finding evidence cites source view key, target view key, marker label, link
  status and scale authority; no identifier is fabricated.
- Rule version and `RULE_SET_VERSION` are bumped; historical findings are
  preserved and superseded, not rewritten; review events remain attached.
- Existing rule tests pass; new tests fail against the pre-change code.
- No schema change (`SCHEMA_VERSION` stays 17), no provider call, no OCR.
- Detection wall time on a 100-page synthetic fixture regresses by <5%; peak RSS
  by <10% (measured in the test harness).

### I2 — Preserve finding evidence semantics in the review contract (P0, Low risk)

Copy `origin`, `evidence_contract_version` and `evidence_semantics` into the
phase-3 finding evidence projection; bump `CONTRACT_VERSION`; add a contract
snapshot test.

**Acceptance criteria.**
- Contract JSON contains the three fields for every phase-3 finding.
- Existing fields are unchanged; UI/report consumers tolerate the addition.
- A snapshot test fails if any field is dropped.
- No schema change; no production data.

### I3 — Correct the OCR-path truthfulness gaps (P0 if OCR is enabled, Low risk)

Align the `ocr_required=False` unresolved-identity downgrade with the native-only
path; mark both sides of a native/OCR conflict; record when the first planned
region alone exceeds the pixel budget.

**Acceptance criteria.**
- A synthetic fusion-enabled page with native-complete + unresolved applicable
  identity reports `partially_analyzed`, identical to the fusion-disabled path.
- A conflict fixture shows the native link and OCR link both marked conflict;
  native authority remains unchanged.
- A single over-budget region is recorded as truncated/exceeded, not silently
  accepted.
- New tests fail before the change and pass after; OCR flags remain default OFF.

### I4 — Restore V2 pause/stop/recovery parity (P1, Medium risk)

Wire the existing `AnalysisControl`/`v2_dev_recover` primitives into the V2 bridge
path; do not create a second control mechanism.

**Acceptance criteria.**
- A V2 job honours the durable pause request within one in-flight provider call
  and reports `paused=true`.
- Stop requeues running requirements; a fresh start recovers them.
- A killed V2 run is requeued by the normal shell recovery path.
- V1 pause/stop behaviour is unchanged; no provider call is made without consent.
- Synthetic fixture test only; no production data.

### I5 — Add stage-level measurement before optimization (P0/P1, Low risk)

Instrument V1 extract/index/detect and V2 pass timings, commits, renders and RSS.
Do not optimize yet.

**Acceptance criteria.**
- A synthetic 50–200 page fixture emits a machine-readable timing report
  (p50/p95 per stage, DB commits, renders, peak RSS).
- Baseline is recorded in `snapshots/`.
- No behaviour change; no production data; no provider call.

### I6 — Reduce measured redundant work (P2, Medium risk)

Candidates, in order after I5:
1. Reuse the discovery hash when the file's stat identity is unchanged, while
   keeping the pre-read TOCTOU check for changed files.
2. Batch per-page claims/extraction/completion into fewer transactions.
3. Add a bounded per-run render cache with byte-identical output.
4. Move status polling off the UI thread or serve it from a cached snapshot.

**Acceptance criteria.**
- Resume hashes each unchanged file once; a changed file still fails closed and
  creates no mixed-run evidence.
- Crash recovery still requeues in-flight pages; no text row is lost; commit count
  is measurably lower.
- Render count drops on repeated crops; images are byte-identical; RSS stays
  within a declared bound.
- UI poll no longer blocks the main thread; measured command latency is recorded.
- Each change is gated by the I5 baseline and a before/after measurement; no
  unmeasured performance claim.

### I7 — Avoid duplicated V2 deterministic work across passes (P2, Medium risk)

Reuse the durable plan/results for the escalation pass where the plan digest and
snapshot are unchanged; keep provider dedupe and consent invariants.

**Acceptance criteria.**
- The second pass does not re-execute completed deterministic requirements with
  the same digest/snapshot.
- Output JSON and findings are identical; provider calls are unchanged.
- Plan/result reuse is asserted from the durable ledger, not from timing alone.
- No change to V1.

### I8 — Implement deterministic type-level property comparison admission (P2/P3, High domain risk)

Use the existing view-reference admissible links and `skill_dimension` comparison
rule to write candidate comparisons, not verified facts. This is the E/F stage
currently not performed.

**Acceptance criteria.**
- A synthetic fixture with an admitted type-level property comparison produces one
  candidate comparison with source/target view, property, scale and provenance.
- Ambiguous/refused/type-level-only cases are refused; no comparison without an
  explicit relationship.
- The existing 330 accepted comparisons and 59-comparison offline acceptance are
  unchanged.
- A structural-engineer review accepts the rule semantics before release.

### I9 — Optional AI dimension/reference interpretation through existing infrastructure (P3, High risk)

Reuse `dimension_interpretation.py` task builders and `v2_provider_integration.py`
under content-bound consent. Do not build a new provider pipeline.

**Acceptance criteria.**
- No dispatch without a valid consent document, source-set match, data-root
  authorization and provider identity.
- Model output is a proposal; deterministic validation against the cited native
  evidence is mandatory; unvalidated output becomes unsupported, never a finding.
- The existing request ceiling, dedupe and per-attempt cap apply.
- Offline synthetic fixtures only; no live call in Stage 4.

### I10 — Correct stale documentation and add reachability tests (P0/P1, Low risk)

Update `orchestrator.py`, `v2_analysis_mode.py` and `v2_dev_runtime.py`
docstrings; add tests asserting the default-off gates and the installed-runtime
enablement.

**Acceptance criteria.**
- Docstrings match the actual import/reachability graph.
- Tests assert `V2_*` defaults and the production runtime flag behaviour.
- No runtime change.

---

## 10. Recommended implementation order

| Order | Slice | Content | Why |
|---|---|---|---|
| 4B-0 | Truthfulness/measurement guardrails | I2, I3 (if OCR work resumes), I5, I10 | Cheap, protects evidence, establishes the baseline |
| **4B-1** | **First engineering slice** | **I1 (R-C1 only) + I2 provenance** | Uses existing view evidence; smallest high-value rule |
| 4B-2 | Deterministic engineering expansion | R-G1; dimension annotation/chain consistency | Builds on 4B-1 evidence plumbing |
| 4B-3 | V2 operations and efficiency | I4, I7 | Makes the opt-in V2 mode honest and less wasteful |
| 4B-4 | Performance | I6 (after I5) | Optimize only measured bottlenecks |
| 4C | Cross-drawing property admission | I8 | Higher domain risk; needs engineer review |
| 4C/5 | Optional AI interpretation | I9 | Consent-bound, validated, optional |

Do not begin 4B-2 before 4B-1's rule versioning, evidence provenance and
regression tests are accepted.

---

## 11. Proposed first Stage 4 implementation slice

### 4B-1 — Deterministic view-reference consistency (R-C1) with preserved evidence semantics

**Goal.** Make one existing, already-persisted view-level relationship produce a
conservative deterministic candidate finding, without adding a new pipeline,
schema, provider call, OCR path or dependency.

**Scope.**
1. Add a read-only detection evidence adapter that loads:
   - `drawing_views` for the run/page;
   - `dimension_annotations` / `dimension_chains` only as context (no comparison
     rule in this slice);
   - `build_view_reference_graph(db, store, run_id)` once per detection pass.
2. Extend `RuleContext` with immutable tuples/dicts for these artifacts.
3. Implement R-C1 using only links with a grounded source view and an **admitted**
   target view; compare the callout/marker identifier to the target view
   identifier.
4. Emit:
   - a candidate finding when both sides are grounded and differ;
   - no finding when they agree;
   - an explicit insufficient/deferred evaluation when the link is ambiguous,
     refused, unresolved or self.
5. Preserve `origin`, `evidence_contract_version` and `evidence_semantics` in the
   phase-3 finding evidence projection (the I2 subset needed by the new rule).
6. Bump `R-C1.rule_version` and `RULE_SET_VERSION`; preserve historical findings
   and review events.

**Explicit non-goals.**
- No R-G1 implementation.
- No dimension comparison or property admission (I8).
- No cross-drawing graph vocabulary change.
- No V2 change.
- No OCR change.
- No schema/migration.
- No provider/AI call.
- No UI redesign.

**Tests and proof obligations.**
- New synthetic fixture: admitted view link + differing identifier → one finding.
- Agreeing link → zero findings.
- Ambiguous/refused/unresolved link → zero findings + explicit evaluation reason.
- No source view or no target view → no finding; never infer.
- Persisted-row assertion: `rule_evaluations` and `finding_evidence` carry the
  view keys, link status, marker label and scale authority.
- Determinism: two detection passes on the same fixture produce identical finding
  fingerprints.
- Regression: existing rule tests and the full Python suite pass; new tests fail
  against the pre-change code.
- Contract test: evidence semantics/version present.
- Performance: detection wall time <5% regression and RSS <10% on a 100-page
  synthetic fixture.
- Safety: no provider/OCR/network; flags default OFF; no production data.

**Acceptance evidence required before merge.**
- The new tests and their pre-change failures.
- A persisted-row dump from a disposable fixture database.
- The full Python suite result.
- Desktop typecheck/layout/analysis tests if the contract shape changes.
- A written note that the finding is a candidate requiring human review.
- Independent adversarial review of the change (repository policy).

---

## 12. Remaining uncertainties and required acceptance evidence

| ID | Uncertainty | Why it remains | Required evidence |
|---|---|---|---|
| U1 | Real-corpus generalization and accuracy | No 44-drawing corpus in this audit; no new runs | Stage 7 real-corpus acceptance |
| U2 | Production V1 stage timings | No instrumentation; no production run | I5 synthetic baseline, then disposable-copy measurement |
| U3 | Visual concurrency on real provider latency | Existing benchmark injects latency | Provider-bound benchmark with consent, or explicitly label synthetic |
| U4 | UI main-thread stall from status polling | Call pattern proven; stall not measured | Profiled UI run on a synthetic project |
| U5 | G5 coverage asymmetry reachability | Code-confirmed; not executed on a real OCR-enabled corpus | Synthetic regression + OCR-enabled fixture |
| U6 | V2 pause/recovery behaviour under a real kill | Code-confirmed; not executed | Synthetic job kill/restart test |
| U7 | View-reference/R-C1 domain semantics | Requires structural-engineer judgment | Written rule acceptance and false-positive review |
| U8 | Type-level property comparison admissibility | Type-level evidence is not a physical instance | Engineer review + fixture matrix |
| U9 | V2 question-ledger replacement risk | Code shows per-digest delete/reinsert; exact pass digest behaviour not executed | Two-pass durable test with distinct question sets |
| U10 | OCR dense A0 production cost | Synthetic raster only | Real-corpus measurement before any OCR release claim |
| U11 | Evidence completeness of the audit itself | Self-authored source audit, not independent | Independent adversarial review of PHASE39 and any 4B change |

---

## 13. Risk register

| Risk | Likelihood | Impact | Mitigation | Trigger |
|---|---|---|---|---|
| R-C1 false positives from view semantics | Medium | High (engineer trust) | Admitted links only; no inference; human review; engineer sign-off | New finding on accepted fixture |
| Rule-version change invalidates historical findings | High (expected) | Medium | Preserve rows/review events; supersede, never rewrite; document re-detection | Detection pass after version bump |
| Contract change breaks desktop consumers | Medium | Medium | Additive fields; contract version bump; typecheck + snapshot tests | Desktop typecheck failure |
| Performance regression from loading views/annotations | Medium | Medium | Load once per pass; measure <5% / <10% bounds | Benchmark regression |
| V2 recovery change affects V1 | Low | High | Separate code path; V1 tests unchanged; feature flag | Any V1 pause/stop test failure |
| AI interpretation weakens determinism | Low if gated | High | Proposal-only; deterministic validation; no finding without evidence | Any unvalidated model claim materialized |
| Optimizing hashing weakens TOCTOU | Medium | High | Keep pre-read verification; only reuse when stat identity is unchanged | Changed-file test failure |
| Render cache memory growth | Medium | High (OCR already ~1.2 GB/worker) | Bounded LRU; per-run budget; measure RSS | RSS above declared bound |
| Cross-run page-status downgrade | Low | Medium | Scope recovery to run-owned pages or revalidate text rows | Shared-page fixture |
| Stale documentation misleads Stage 4 | High (currently) | Low/Medium | I10 doc corrections; reachability tests | Reviewer cites a false isolation claim |

---

## 14. Evidence classification summary

**PROVEN (source-read).**
- Native extraction/index/identity/references/graph/rules/findings/review/report paths.
- Dimension annotations, drawing views, tagged chains and view-reference projection exist and persist evidence.
- Detection/rules do not consume dimension/view/visual evidence.
- `property_comparisons_admissible` is counted; `property_comparisons_written` is hard-coded 0.
- Review contract drops evidence semantics/version.
- OCR coverage asymmetry, conflict-link asymmetry and first-region budget behavior.
- V2 pause/recovery/budget gaps and sequential provider dispatch.
- V1 serial deterministic stages, double hash on resume, per-page transactions, per-task rendering.
- UI polls two sync commands every 2 s.

**MEASURED (repository evidence, not re-run).**
- Visual concurrency 4.68× (synthetic latency).
- V2 deterministic 4-worker 0.919× (sub-10 ms tasks).
- OCR dense/sparse cold/warm timings and RSS.
- Fusion 968× candidate-enumeration improvement (synthetic).

**REPORTED (prior review, recorded not re-run).**
- Stage 3 frozen-commit technical review PASSED; 2063 Python / 157 Rust etc.
- Stage 3 limitations: no real 44-drawing corpus; no real deskew necessity; no V2 job-layer OCR pause/resume; no Stage 6 packaging.

**NOT VERIFIED.**
- Real-corpus accuracy/generalization.
- Production V1/V2 timings, UI stall, V2 crash recovery under a real kill.
- G5 reachability on a real OCR-enabled corpus.
- R-C1/R-G1 domain correctness.
- Type-level property comparison correctness.
- Any release, installer, OCR-enabled, or live-provider claim.

**LIMITATIONS.**
- This is a read-only source audit, not an independent adversarial review, not a human engineering certification, and not a production acceptance.
- Line references are to the frozen source; documentation successors do not change them.
- The audit did not execute the Stage 3 technical suite, OCR inference, benchmarks, or any provider call.
- The audit cannot decide structural-engineering rule semantics; that requires the project owner/engineer.

---

## 15. Final status

**STAGE 4A ARCHITECTURE AND CAPABILITY AUDIT COMPLETE — IMPLEMENTATION PLAN READY FOR OWNER REVIEW.**

No implementation, schema change, production-data access, provider call, OCR
activation, build, installation, or release occurred. Stage 4B and later remain
unauthorized until the project owner reviews this assessment and explicitly
authorizes an implementation slice.
