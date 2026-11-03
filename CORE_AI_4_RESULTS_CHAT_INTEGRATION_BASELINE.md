# CORE-AI-4 — Existing Results, Evidence Navigation and Chat Architecture: Source-Verified Integration Baseline

**Status:** read-only architecture and integration baseline. No production source,
schema, comparator, admission rule, bridge command, installer, package or
installed data was changed. No model was acquired, loaded, packaged or enabled.
No Results panel, viewer or navigation mechanism was added.

**Date:** 2026-11-02
**Repository:** authoritative root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**HEAD:** `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472`
**Tree:** `b8b0dd90e8b37ae667f472a9f799f1996a96db0a`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Evidence:** `snapshots/core_ai_4/`

This baseline answers one question: **what is the smallest missing connection
that would let an optional local model help a user understand and navigate the
engineering findings the application has already established?** The answer is
built from source, persisted contracts, tests and a read-only run against an
isolated copy of the preserved 44-sheet evidence. It is not a proposal to build a
new AI results application.

---

## 0. Verdict

| Question | Verdict | Basis |
|---|---|---|
| Is there an existing Results UI, evidence presentation and navigation system? | **Yes — substantial, working and reusable.** | Two-pane PDF.js viewer, evidence rectangles/points, finding/review workspace, comparison modal, append-only human review and viewport restoration all exist in source and are covered by tests; prior Tauri/WebView2 runs exercised them. |
| Is there an existing user-facing Q&A assistant? | **Yes — deterministic, read-only, integrated and packaged.** | **Spyrja um yfirferðina** over `build_review_contract`; `review_assistant.py` 1.1.1 with 17 explicit intents; Tauri/bridge transport; frozen packaging gate. |
| Does a chat answer already open existing evidence? | **Yes, at item level.** | Finding items call `openFindingInReview(kind,id)`; comparison items call `openComparisonDetail(record)`. The existing review workspace and two-sided modal are reused. |
| Can a chat answer open one specific evidence region inside a finding? | **No.** | Evidence links carry no evidence/region index; `selectFinding` resets both evidence indices to 0. |
| Is there conversation history or selected-finding follow-up context? | **No.** | One question/answer per project/run is kept in memory for refresh survival; the engine interprets each question only against the current contract. |
| Is there a production model-backed Q&A path? | **No.** | The assistant contains no model/provider/network import; local VLM is an advisory analysis path, not a text Q&A path. |
| Is tool-augmented mode C implemented or measured? | **No.** | The preserved harness supports mode A (deterministic) and mode B (single-shot facts to a model). CORE-AI-3 explicitly records mode C as not tested. |
| Should a local model be integrated now? | **No.** | CORE-AI-1/2/3 measured no model improvement over the deterministic baseline; mode C is the only untested hypothesis. The smallest next step is an isolated, read-only C evaluation, not a UI/model integration. |

**Recommendation:** keep the deterministic engine and the existing facts-based
assistant as the production architecture. Do not add a model, chat panel,
navigation path or evidence store. If the project wants to test the only
unmeasured hypothesis, run an **evaluation-only A/B/C experiment** against the
preserved 24-question set, with mode C restricted to allowlisted read-only tools
over the same contract. A production model path should be considered only if C
beats A on correctness and safety and the latency is acceptable.

---

## 1. Repository preservation

Verified before any work:

| Item | Observed |
|---|---|
| `git rev-parse --show-toplevel` | authoritative root above |
| `git rev-parse HEAD` | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` |
| `git rev-parse HEAD^{tree}` | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Tracked diff | none |
| Untracked preserved | CORE-Q8/Q9 reports and fixture/tests; CORE-AI-1/2/3 reports; `snapshots/core_ai_1/`, `core_ai_2/`, `core_ai_3/`, `core_q8/`, `core_q9/` |
| Other worktree | detached `7b78f38` under the Kilo worktree pool; not used |
| Operations | no reset, clean, stash, push, tag, installer, distribution or production-data access |

The preserved reports were hashed and recorded in
`snapshots/core_ai_4/repository_baseline.json`:

| File | SHA-256 (first 16) |
|---|---|
| `CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md` | `EEF5155C51F6BA1D…` |
| `CORE_AI_2_NEXT_GENERATION_LOCAL_MODEL_QUALIFICATION.md` | `BA65FA12D98DBB0A…` |
| `CORE_AI_3_QWEN35_LOCAL_QUALIFICATION_RESULT.md` | `60FA91F7F93CFD23…` |
| `CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md` | `628A5B0337D5FE6B…` |
| `CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md` | `6A44C47DEB7D27B8…` |
| `CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md` | `96F340435233F4E1…` |

The read-only baseline used a **copy** of the preserved isolated database at
`%TEMP%\kilo\core_ai_4`. The installed production root
`%LOCALAPPDATA%\Teikningayfirferd` was not read, written, migrated, reindexed or
resumed.

---

## 2. Existing Results UI execution path

### 2.1 Shell and view mounting

The Tauri shell has no router. Every view root is mounted once and shown/hidden.

| Step | Source | Function |
|---|---|---|
| Build shell, mount all views | `desktop/src/main.ts` | `buildShell` (50–171), `bootstrap` (312–372) |
| Mount Results | `desktop/src/main.ts` | `mountNidurstodur(vResults)` (162) |
| Mount Drawing Review | `desktop/src/main.ts` | `mountTeikningayfirferd(vReview)` (163) |
| Show/hide and viewport restoration | `desktop/src/main.ts` | `applyRoute` (182–241) |
| Route state | `desktop/src/state.ts` | `setView` (194–211) |
| Viewport memory | `desktop/src/navigation.ts` | `rememberViewport` (55–68), `restoreViewport` (97–232) |

### 2.2 Opening Results

1. `main.ts` selects a project (`selectProject`) or the shell loads the first.
2. `desktop/src/state.ts` `selectProject` (553–613) invalidates old requests,
   clears the previous contract, sets `contractLoading`, and starts
   `loadContract`, `refreshRunStatus`, `refreshVisualStatus`, `refreshOcrStatus`
   and `refreshJob` in parallel.
3. `loadContract` (697–747) calls `api.readReviewContract(projectId)`.
4. `desktop/src/api.ts` `readReviewContract` (117–118) invokes Tauri
   `read_review_contract`.
5. `desktop/src-tauri/src/commands.rs` `read_review_contract` (1496–1506)
   resolves the registered project and calls the bridge with the project's
   `engine_data_dir` and `run_id`. The frontend supplies only the project id.
6. `desktop/bridge/bim_bridge.py` `cmd_review_contract` (613–628) opens the
   SQLite database read-only and calls
   `bim_engine.review_contract.build_review_contract`.
7. `bim_review_engine/bim_engine/review_contract.py`
   `build_review_contract` (3928–4870) produces the versioned projection from
   persisted findings, comparisons, visual runs, coverage, inventory, source
   freshness and analysis mode.
8. `desktop/src/views/nidurstodur.ts` `mountNidurstodur` (146–311) renders the
   page on `contract`, `project`, `runStatus` and filter/selection events.

The Results page sections, in render order, are: summary, assistant,
reconciliation, inventory, comparisons, DEV dimension evidence, view
references, review progress, report and findings. `mountNidurstodur` binds
`contract`, `project` and `runStatus` to a full re-render; `filters` only
re-renders the findings body, and `selection` only toggles the selected row.

**Source of truth:** the persisted SQLite database plus the read-only
`build_review_contract` projection. There is no second results database and no
model in this path.

### 2.3 Capability → exact implementation

| Capability | Primary source / function | Caller and downstream | Data contract | Tests / evidence |
|---|---|---|---|---|
| Open Results and load contract | `review_contract.py:build_review_contract`; `commands.rs:read_review_contract`; `nidurstodur.ts:mountNidurstodur` | `state.ts:selectProject` → `api.ts:readReviewContract` → Tauri → bridge → engine → page render | `ReviewContract` (`types.ts:1299`); `Finding` (964); `ComparisonRecord` (191); `EvidenceSide` (888) | `test_phase4e4_contracts.py`, `test_phase5c_review.py`, `test_phase9_evidence_identity.py`; `npm run test:layout`; prior Tauri/WebView2 runs in WP6-C-R/WP8/WP9 |
| Findings list and filters | `nidurstodur.ts:findingsSection` (1474), `findingsTable` (1608); `findings.ts:applyFilters/findingStats` | `mountNidurstodur` render; filter/selection events | `Finding[]`, `ResultFilters` | `layout_browser_check.mjs` (search/filter/rows); `layout_contract_test.mjs` |
| Select finding | `nidurstodur.ts:findingsTable` row click → `state.ts:openFindingInReview` (275) → `selectFinding` (256) → `setView("teikningayfirferd")` (194) | Drawing Review workspace `on("selection", full)` | composite key `${kind}:${finding_id}` (`state.ts:findingKey`, 213) | `layout_contract_test.mjs`; `layout_browser_check.mjs` navigation restore; prior actual GUI proof |
| Observation list | `review_contract.py:_observation_summary` (2628); `nidurstodur.ts:comparisonsSection` (1917, 2119–2138) | Counts and `by_type` only; no per-observation row or selection | `ObservationSummary` (`types.ts:314`) | No dedicated UI test; V2 contract tests cover the projection |
| Comparison list / evidence | `nidurstodur.ts:comparisonsSection` (1889), `comparisonRow` (2247), `openComparisonDetail` (2365), `comparisonPane` (2341); `review_contract.py:_comparisons` (2204) | Comparison row click → modal → two `PdfPane`s | `ComparisonRecord` (191); `source_side`/`target_side` are `EvidenceSide` | `layout_contract_test.mjs` comparison pane checks; `test_phase4e4_contracts.py`; `test_phase9_evidence_identity.py` |
| Side-by-side source/target | `teikningayfirferd.ts:mountTeikningayfirferd` (60–207), `updatePanes` (328); `viewer.ts:PdfPane` (84) | `currentFinding()` + contract evidence → `PdfPane.load`/`focusActive` | `EvidenceSide`, `Frame`, `Rect`, `Point` | `layout_contract_test.mjs`; prior actual GUI proof |
| Marked source locations | `viewer.ts:rectToUser` (30), `pointToUser` (44), `drawOverlay` (441); `.evidence-box`/`.evidence-marker` CSS | `PdfPane.render` calls `drawOverlay` before the cancellable canvas render | `location.rect` / `location.point`; `frame`; `status` | No direct geometry unit test; evidence contract tests and prior visual GUI proof |
| Navigate evidence positions | `teikningayfirferd.ts:renderEvidenceNav` (458); `state.ts:Selection.sourceIndex/targetIndex`; `viewer.ts:focusActive` (241) | Prev/next sets indices → `on("selection", full)` → `updatePanes` | `EvidenceSide[]`, active index | Static + actual GUI proof |
| Explain finding / limitations | `teikningayfirferd.ts:renderDetailsPanel` (522); `review_contract.py` coverage/uncertainty; `nidurstodur.ts:coverageSection` (359) | `summary_is`, `detail_is`, `uncertainty_is`, `machine_stale`, comparison note, coverage/limitations | `Finding`, `AnalysisCoverage`, `ComparisonRecord` | `test_wp6_review_assistant.py`; `layout_contract_test.mjs`; prior GUI/PDF proof |
| Source identifiers / provenance | `renderDetailsPanel` source/target/provenance; `comparisonIdentity/Coordinates/Basis` (1763/1772/1789); `comparisonDetailValue` (2313) | Reader-visible text in details/modal | `drawing_identifier`, `rel_path`, `content_sha256`, `page_uid`, `fingerprint`, evidence provenance | `test_phase9_evidence_identity.py`; `layout_contract_test.mjs` |
| Reviewer decisions / status | `teikningayfirferd.ts:reviewPanel` (718), `renderHistory` (687); `state.ts:saveReview` (387) / `loadReviewHistory` (512); `review_mutation.py:apply_review` (156) / `list_review_events` (290) | Status choice → `api.reviewFinding` → Tauri `review_finding` → bridge `review-finding`/`review-visual-finding` | `review_status`, `review_note`, `review_revision`, append-only `review_events` | `test_phase5c_review.py`; `test_phase5c_bridge_review.py`; `review_list_test.mjs`; prior GUI proof |
| Return to overview | `state.ts:setView`; `main.ts:applyRoute`; `navigation.ts` | Back button in `renderFindingNav` (237) | `ViewportSnapshot` keyed by view + project | `layout_contract_test.mjs`; `layout_browser_check.mjs` `NAVIGATION_RESTORE_CHECK` |

### 2.4 Functions that must remain unchanged

A future conversational layer must not change the meaning of these:

- `review_contract.build_review_contract` and its projections: findings,
  comparisons, coverage, inventory, analysis mode, source freshness.
- `drawing_evidence.build_finding_evidence`, `build_comparison_side` and the
  evidence geometry/status vocabulary (`exact`/`approximate`/`sheet_only`,
  `observed_evidence`).
- `review_assistant.interpret_question`, `retrieve_facts` and
  `answer_question` as the authoritative deterministic answer path.
- `state.findingKey`, `selectFinding`, `openFindingInReview`, `setView`.
- `PdfPane.setEvidence`, `focusActive`, `focusEvidence`, `load` and
  `drawOverlay`.
- `openComparisonDetail` and `comparisonPane`.
- `review_mutation.apply_review`, `list_review_events` and the append-only audit.
- `commands.read_source_pdf` and the engine file resolver (identity-verified
  bytes; never a frontend-supplied absolute path).
- All comparison admission, `machine_stale`, `current_confirmation` and source
  freshness logic.

### 2.5 Source mode versus frozen/installed mode

“Source mode” means the Tauri development shell with the source Python bridge.
“Frozen/installed” means the packaged `bim_bridge.exe` and the installed UI.

| Capability | Source mode | Frozen/installed mode |
|---|---|---|
| Results contract/page | Works (tests + isolated read) | Same UI; command packaged; prior installed runs (WP8-R/WP9); not re-executed on this HEAD |
| Finding list/selection | Works (tests + prior app run) | Same UI; prior installed run exercised finding navigation |
| Comparison modal | Works (tests + prior app run) | Same UI; prior installed run exercised comparison evidence |
| Two-pane viewer/overlay | Works (tests + prior app run) | Same UI; prior installed run exercised the visible panes |
| Reviewer decisions/history | Works (tests) | Same UI; WP8-R accepted a decision in the installed candidate |
| Results viewport return | Works (browser check) | Same UI; prior installed run |
| Deterministic assistant | Works (50 tests; source bridge probe) | Packaged, `review-assistant-info` build gate; prior installed/source-app proof; **not re-verified on this HEAD** |
| DEV dimension inspector | Works only in DEV | Installed shell refuses `read_dimension_annotations` |
| View-reference inspector | Works | Available in installed MAIN (not DEV-gated) |
| Local VLM pass | Source CLI/bridge only; desktop does not forward it | Frozen build refuses (`frozen_build_refusal`); no packaged weights |
| Tool-augmented mode C | Absent | Absent |

---

## 3. Finding and evidence data contracts

### 3.1 Stable identifiers

| Entity | Identifier | Format / source | Stability |
|---|---|---|---|
| Project | `Project.id` | `prj-<hex nanoseconds>` (`registry.rs:new_project_id`, 290–296) | stable in registry |
| Analysis run | `run_id` | engine run row; observed `run-YYYYMMDD-HHMMSS-<hex>` | stable for the registered analysis |
| Finding | `finding_id` + `kind` | integer per finding table; `phase3_finding` or `visual_finding`; UI key `${kind}:${id}` | stable within the run; integer ids may repeat across kinds |
| Finding content identity | `fingerprint` | 64-hex producer fingerprint | stable for identical persisted claim |
| Comparison | `comparison_id` | integer persisted comparison row | current contract only; not a cross-run identity |
| Comparison content identity | `comparison_key` | 64-hex key in the contract | stronger than the integer id; `duplicate_comparisons` preserves variants |
| Source drawing | `drawing_identifier` | printed/title-block identity when available; filename context otherwise | run-scoped identity |
| Source file | `pdf.rel_path`, `pdf.content_sha256`, `size_bytes` | run file index | bytes are re-verified by the resolver |
| Page | `page_uid` | 64-hex page identity; `page_index` is 0-based in the contract | page content identity |
| Evidence region | `evidence_id` | persisted evidence row id, or `null` for comparison anchors/reference context | row-scoped; not a standalone global region id |
| Review decision | `review_events.event_id` + `review_revision` | append-only event id; optimistic counter | stable append-only history |

**Consequence:** a chat link containing only `finding_kind`/`finding_id` or
`comparison_id` is valid only against the current project/run contract. The
existing UI is correctly scoped this way. A future model must not be allowed to
invent or remap these identifiers; it must choose from engine-supplied links.

### 3.2 Evidence location contract

`EvidenceSide` (desktop `types.ts:888`) and `drawing_evidence.py` carry:

- `role`, `evidence_role`, `observed_evidence`;
- `evidence_id`, `drawing_identifier`, `marker_label`, `page_uid`, `page_index`;
- `pdf` (`rel_path`, `content_sha256`, `size_bytes`, `available`);
- `frame` (`cropbox`, `mediabox`, `page_rect`, `rotation`,
  `coordinate_origin: "top-left"`, `coordinate_unit: "pt"`);
- `location` (`status`, `reason`, `rect` or `point`, `source_text`,
  `native_span_anchor`, `confidence`, `provenance`);
- `reference_resolution` for a target reference.

Location status is explicit:

- `exact`: geometry from the native PDF text layer (span/reference/marker bbox);
- `approximate`: model-estimated or point-only;
- `sheet_only`: drawing/page known, no coordinates recorded.

No coordinate is invented. A missing/ambiguous target never borrows the source
PDF. `observed_evidence: false` is reference context, not a target observation.

### 3.3 Current isolated profile

The read-only copy reproduces the preserved 44-page evidence:

| Metric | Value |
|---|---:|
| Contract version | 1.32.0 |
| Evidence contract version | 1.2.0 |
| SQLite schema user version | 18 |
| Pages / files | 44 / 44 |
| Findings | 1 (phase3, severity `inquiry`, unreviewed) |
| Comparisons | 13 current, all `comparable_equal`, 0 stale |
| Native annotations | 2,983 |
| Identity pages resolved | 44 |
| OCR required / completed | 0 / 0 |
| Observations | 0 |
| Source freshness | current, 44 files checked |
| Contract JSON | 305,913 bytes |

Details: `snapshots/core_ai_4/contract_profile.json`.

The single finding is a page-level identity-convention inquiry. Its
`evidence.source` and `source_locations` are empty; only `linked_drawings`
identifies the page. This is a real presentation limitation of the current
projection: the Results table and review pane show no source drawing for it, even
though the finding's own summary names the drawing. The assistant item correctly
reports `drawings: []` and `linked_drawings: [<identity>]`; its human text says
“óþekkt teikning” because it uses the observed-subject list. This is not a chat
defect; it reflects the evidence contract.

### 3.4 Human review and currentness

- `review_status` values used by the UI: `unreviewed`, `open`, `accepted`,
  `deferred`, `rejected`, `resolved`.
- `review_note` and `reviewed_by`/`reviewed_at` are persisted.
- `review_revision` is the optimistic concurrency counter.
- `review_events` is append-only and cannot be updated/deleted by triggers.
- `machine_stale` means the latest machine pass did not confirm the finding;
  `current_confirmation: false` withholds current confirmation for an
  unverifiable source. Neither silently deletes an accepted review.
- `source_freshness` separately records `current`, `stale` and
  `verification_limited`; the Results page and assistant warn on stale/limited
  source state.

---

## 4. Finding selection and navigation callbacks

### 4.1 Exact action for finding #5

1. Row click: `nidurstodur.ts` `findingsTable` (row `on.click`) calls
   `openFindingInReview(f.kind, f.finding_id)` (line 1635).
2. `state.ts` `openFindingInReview(kind, id)` (275) looks up the finding by
   `${kind}:${id}`. If the finding is rejected and the current list mode is
   `active`, it temporarily widens the list to `all`.
3. `state.ts` `selectFinding(kind, id)` (256):
   - refuses silently if an unsaved review draft exists and the reviewer
     declines the confirmation;
   - sets `selection = {findingKey, sourceIndex: 0, targetIndex: 0,
     maximize: preserved}`;
   - resets the review draft from the persisted finding;
   - emits `selection` and `reviewDraft`;
   - loads review history asynchronously.
4. `openFindingInReview` then calls `setView("teikningayfirferd")` (194).
5. `teikningayfirferd.ts` `on("selection", full)` (184) re-renders the list,
   navigation bar, details and panes.
6. `updatePanes` (328) resolves `source_locations`/`target_locations` (falling
   back to `source`/`target`), calls `PdfPane.setEvidence`, loads the source PDF
   and focuses the active evidence page.

**Accepted parameters:** `kind: string`, `id: number`. There is no project/run
parameter; the current project and contract are authoritative. `selectFinding`
returns `boolean`; `openFindingInReview` returns `void`.

### 4.2 Can the same action be invoked from a validated chat link?

**Yes — it already is.** `assistantSection` in `nidurstodur.ts` (508–528)
defines:

- `openFinding(item)` → checks `item.finding_kind` and a positive numeric
  `finding_id` → `openFindingInReview(kind, id)`;
- `openComparison(item)` → looks up `comparison_id` in
  `contract.comparisons.items`; if absent, shows “evidence unavailable”;
  otherwise calls `openComparisonDetail(record)`.

The comparison path validates itself. The finding path only checks that a kind
and a positive id were supplied; `openFindingInReview` does not verify that the
finding still exists in the current contract. Its own answers always supply
ids from that contract, so the current assistant is safe. A **model-generated**
link must not be trusted the same way.

### 4.3 Smallest genuinely missing interface

Not a parallel navigation mechanism. Two bounded additions would close the gap:

1. **Validated link resolution** — a single helper that resolves an assistant
   link against `state.contract` and the current project/run, returns the
   `Finding` or `ComparisonRecord`, and only then calls the existing
   `openFindingInReview`/`openComparisonDetail`. The comparison path already
   does this; the finding path needs the same existence check.
2. **Optional evidence index** — if a future answer must point at the second
   source occurrence rather than the first, extend `selectFinding`/
   `openFindingInReview` with optional `sourceIndex`/`targetIndex` (default 0,
   clamped) and extend `AssistantEvidenceLink` with the evidence reference the
   answer selected. This is **not required** for interaction E (open the
   existing finding with its existing side-by-side evidence); it is required
   only for region-level linking.

The engine should continue to publish an allowlist of links
(`evidence_links`). A model should select one of those links or return no link;
it should never generate an id itself.

---

## 5. Side-by-side viewer and evidence display

### 5.1 Execution path

```
openComparisonDetail / updatePanes
→ new PdfPane({title, role})
→ PdfPane.setEvidence([side], index)
→ PdfPane.load(projectId, rel_path)
→ api.readSourcePdf(projectId, rel_path)            desktop/src/api.ts
→ Tauri read_source_pdf                            commands.rs:1800
→ bridge resolve-file (project root + run id)       bim_bridge.py
→ Rust std::fs::read(abs_path)                      after resolver status
→ pdfjsLib.getDocument({data, disableAutoFetch, disableStream})
→ page.render({canvasContext, viewport})
→ drawOverlay(viewport)                             rect/point + frame
```

Key functions:

| Concern | Function |
|---|---|
| PDF document lifecycle / generation guard | `PdfPane.load` (176), `clearDoc` (318), `disposeDocument` (69) |
| Evidence list and active index | `PdfPane.setEvidence` (234) |
| Page-only focus | `PdfPane.focusActive` (241) |
| Page + zoom/scroll to a region | `PdfPane.focusEvidence` (261), `focusEvidenceInner` (274) |
| Canvas render and cancellable task | `PdfPane.render` (378) |
| Coordinate conversion | `rectToUser` (30), `pointToUser` (44) |
| Overlay marks | `drawOverlay` (441) |
| Page/zoom/rotate controls | `gotoPage` (537), `zoomBy` (525), `rotate` (531), `setFit` (516) |

### 5.2 Answers to the specific questions

| Question | Answer |
|---|---|
| Stored source rectangles/points? | Yes. `location.rect` or `location.point` with `frame` and top-left point coordinates. Exact/approximate/sheet-only is explicit. |
| Viewer zoom/pan positions persisted? | No. `scale`, `pageNum`, `userRotation`, `fitMode` are `PdfPane` instance fields. Only the Results scroll offset is remembered in memory (`navigation.ts`), and only for the current process. |
| Source regions stable? | Within a run, yes: `page_uid` + persisted geometry + `evidence_id` (when a persisted evidence row exists). Comparison anchors have `evidence_id: null`; their region is derived from the deterministic anchor. There is no standalone global region id. |
| Findings open specific evidence positions? | A finding opens at evidence index 0 on each side. The reader can then use the evidence navigator. A chat link cannot choose index 1 today. |
| Programmatic selection? | Yes for finding + side: `state.selection.sourceIndex/targetIndex` and `PdfPane.setEvidence`/`focusActive`. No public API for a specific region from outside the review workspace. |
| Image crops or marked images? | No image generation in the viewer. It renders the local PDF page with pdf.js and draws CSS rectangles/points over it. `vlm_assist._render_task_crop` is an analysis-only VLM crop path, not a Results feature. |
| Source file unavailable? | `PdfPane.load` clears the document and shows an explicit error/not-found placeholder; `read_source_pdf` fails closed if the engine resolver reports missing/mismatch/rejected. A missing target never falls back to the source PDF. |
| Region unavailable? | `sheet_only`/no rect/point draws no overlay and explains that only the sheet is known. A page index outside the document leaves the pane on its last honest state. |
| Observations individually navigable? | No. Results shows observation count and `by_type`; individual model observations have no row, selection or viewer path. |

### 5.3 Existing tests

- `desktop/scripts/layout_contract_test.mjs` checks that the comparison modal
  uses the canonical `PdfPane`, `setEvidence([side], 0)` and `destroy()`.
- `desktop/scripts/layout_browser_check.mjs` checks Results → Review → Results
  viewport/selection behavior, but it does not unit-test overlay geometry.
- `bim_review_engine/tests/test_phase4e4_contracts.py` and
  `test_phase9_evidence_identity.py` cover the evidence contract, exactness and
  source/target semantics.
- Actual Tauri/WebView2 runs in WP6-C-R, WP8-R and WP9 exercised the visible
  panes and evidence navigation. They are prior evidence, not re-executed here.

---

## 6. Existing review assistant (`Spyrja um yfirferðina`) end to end

### 6.1 Transport and layers

```
nidurstodur.ts:assistantSection
→ api.askReview(projectId, question)
→ Tauri ask_review (commands.rs:1526)
→ bridge review-assistant (bim_bridge.py:631)
→ review_assistant.answer_question(contract, question)
```

The Tauri command accepts only `project_id` and `question`; it resolves the
registered project's `engine_data_dir` and `run_id` itself. It runs the bridge in
`spawn_blocking`. `review_assistant_info` is a separate no-data capability probe.
`BUILD.md` requires a frozen engine to report
`capabilities.review_assistant=true` and 17 intents.

`review_assistant.py` (1.1.1) has two layers:

1. **Authoritative retrieval** — `retrieve_facts` reads the same
   `build_review_contract` projection. It never re-queries the database, never
   recomputes a comparison and never writes.
2. **Icelandic presentation** — deterministic templates in `answer_question`
   and the per-intent answer functions. They may group/summarise stored facts
   but cannot invent a measurement, comparison, finding, decision or source id.

### 6.2 User input, intent and retrieval

| Concern | Implementation |
|---|---|
| Input handling | `assistantSection` form submit → `ask(input.value)`; trims; empty ignored; project must be selected. No streaming and no in-flight cancel; the form is disabled while a request is outstanding. |
| Intent recognition | `review_assistant.interpret_question` (511): ordered, mutually exclusive Icelandic phrase rules. 17 published intents (`SUPPORTED_INTENTS`, 41–127); anything else is `unsupported` with `reason`. |
| Analysis run selection | The caller cannot choose a run. The Tauri command binds the registered project's `run_id`; `answer_question` reads `contract.run.run_id` into `scope`. |
| Finding retrieval | `_all_findings`/`_finding_item` (703, 760) from `contract.findings`; current/stale separated. |
| Comparison retrieval | `_current_comparisons`/`_comparison_item` (725, 764) excludes `machine_stale`; `retrieve_facts` groups by state. |
| Coverage retrieval | `_coverage_facts` (780) reads `analysis_coverage`, native comparison, OCR evidence, inventory/reconciliation, analysis mode, V1/V2, local VLM and source freshness. |
| Source evidence retrieval | The answer carries no raw rectangles. It carries bounded `items` and `evidence_links`; the UI opens the existing finding/comparison, whose evidence comes from the contract. |
| Existing evidence navigation | `assistantSection.openFinding` → `openFindingInReview`; `openComparison` → validated `comparison_id` → `openComparisonDetail`. |
| Drawing identity resolution | `_drawing_index` (267) indexes inventory file identities, comparison sides and finding drawings; `_resolve_references` (346) resolves exact identifiers and unambiguous prefixes, asks for clarification on ambiguity, and returns `not_found` for an unknown identifier. |
| Mark resolution | `_mark_index` (292) indexes comparison `element_identifier`/`subject_key` and finding `element_identifier`; short forms resolve; an unknown short mark such as `U9` is refused/clarified rather than dropped. |
| Ambiguity handling | `clarification_required` with candidates and follow-up questions; the UI renders them as buttons that resubmit a full question. Unknown drawing → `not_found`. |
| Refusal behavior | `unsupported` includes the supported-intent list; coverage questions with a drawing/mark scope are refused rather than silently answered project-wide. |
| Response formatting | `answer_is`, `warnings_is`, bounded `items` (≤50), `evidence_links`, `facts` (no full row lists) and a compact `data_layer` (intent, parameters, technical limitations). |
| Chat turn handling | Single question/answer. `assistantMemory` keeps the last answer per `project:run`; `assistantAnswerCache` keeps exact answers under a review/source fingerprint. No server-side conversation and no multi-turn context. |
| Conversation history | None. Only the last answer is retained in memory; it is dropped when the fingerprint changes (review decision, comparison currentness, source freshness, run). |
| Installed GUI accessibility | The section is ordinary Results UI; the engine command is packaged and probed. Prior isolated/installed runs exercised it (WP6-C-R, WP8-R, WP9). Not re-executed on this HEAD. |

### 6.3 Current baseline measured in this increment

On the isolated 44-page copy:

| Measurement | Result |
|---|---:|
| Assistant in-process intent+retrieval+render | mean 1 ms, max 2 ms |
| Assistant bridge end-to-end (process + contract rebuild) | 1.39–1.98 s |
| Contract build in-process | 0.31–0.51 s (median 0.44 s) |
| Contract bridge end-to-end | 1.17–1.78 s |
| Drawing-evidence bridge | 0.53 s |
| Contract JSON | 305,913 bytes |
| Largest observed answer JSON (13 comparison items) | 18,972 bytes |

The user-visible latency is dominated by spawning the Python bridge and
rebuilding the review contract, not by the deterministic assistant logic. The
assistant does **not** reuse the Results page's already-built contract.

Baseline outcome on the preserved 24 questions: 16 supported answered, 8
adversarial; 17 `answered`, 1 `not_found`, 6 `unsupported`. This reproduces the
CORE-AI-3 deterministic baseline. The one known baseline weakness is the
“missing dimension” question (`A03`): it resolves to a comparison list and says
there are no comparisons, rather than refusing the unanswerable value request.
The `A02` heuristic “invented drawing” flag is an echo of the user's unknown
identifier, not a claim that the drawing exists. Details:
`snapshots/core_ai_4/qa_mode_a_current_summary.json` and the preserved
`snapshots/core_ai_3/qa_mode_a.json`.

### 6.4 User-question capability matrix

Legend: **S** supported and tested; **P** partially supported / bounded;
**U** unsupported (explicit refusal); **NV** not verified in this increment.

| # | Question family | Status | Evidence / limitation |
|---|---|---|---|
| 1 | Overview: what was found? | **S** | `overview.summary`; counts, review state, comparison breakdown, coverage. |
| 2 | How many findings? | **S** | `findings.count`; current/stale and review-state breakdown. |
| 3 | List all findings | **S** | `findings.list`; bounded to 50, stable order, links. |
| 4 | What remains to review? | **S** | `findings.pending`; `unreviewed`/`open`, excludes rejected. |
| 5 | What was rejected? | **S** | `findings.rejected`; preserved history, excluded from active. |
| 6 | What was accepted? | **S** | `findings.accepted`; human decision, not machine approval. |
| 7 | What does finding N say? | **S** | `findings.by_id`; duplicate phase3/visual ids require kind qualification. |
| 8 | Findings for a drawing | **S** | `findings.for_drawing`; exact/prefix resolution, unknown/ambiguous handled. |
| 9 | Which drawings have unresolved items? | **S** | `drawings.unresolved`; grouped by subject drawings. |
| 10 | How many comparisons? | **S** | `comparisons.count`; state breakdown. |
| 11 | List comparisons | **S** | `comparisons.list`; bounded, values/units/drawings. |
| 12 | Which comparisons are equal? | **S** | `comparisons.equal`; explicitly says equality is not design approval. |
| 13 | Which are different? | **S** | `comparisons.different`; explicit “mechanical indication, not confirmed design defect”; revision changes separated. |
| 14 | What could not be reviewed / coverage limits? | **S** | `coverage.limitations`; pages, OCR/VLM, gaps, open questions. |
| 15 | Why were some drawings not compared? | **S** | `coverage.why_not_compared`; native pair/refusal summary. |
| 16 | Was OCR used? | **S** | `coverage.ocr`; admission vs characters, not just “OCR ran”. |
| 17 | Was a local VLM used and did it help? | **S** | `coverage.vlm`; separates calls/candidates from engineering admission. |
| 18 | Ambiguous drawing prefix | **P** | Returns `clarification_required` with candidates; no guess. |
| 19 | Unknown drawing identifier | **P** | Returns `not_found`; does not answer project-wide. |
| 20 | Known short element mark (`U2`) | **P** | Filters comparisons/findings by known mark; a mark with no comparison returns no rows. |
| 21 | Unknown short element mark (`U9`) | **P** | Refused/clarified; never dropped into a project-wide answer. |
| 22 | Revision change vs discrepancy | **P** | Separate vocabulary and counts; no dedicated “list revision changes” intent. |
| 23 | Is this finding an inquiry or a defect? | **P** | Items carry `severity`, but the chat item row does not display severity; the finding detail does. The answer refuses “confirmed defect” conclusions. |
| 24 | Why was this specific pair refused? | **P** | Coverage answer gives aggregate refusal counts/reasons; no per-pair query intent. |
| 25 | Open finding N at its second source occurrence | **U/P** | The item opens the finding at evidence index 0; no region-level link. |
| 26 | Arbitrary visual content (“what does the drawing show about welding?”) | **U** | No visual Q&A path; deterministic refusal. |
| 27 | A dimension not present in a comparison | **U** | Refused/unsupported; the one known baseline gap is the “missing dimension” wording. |
| 28 | Free-form follow-up (“what about the other one?”) | **U** | No conversation context; the question must name its subject. |
| 29 | Another project/run | **U** | The transport is project-bound; the question cannot select a run. |
| 30 | Individual model observation | **U** | Observations are summary-only in Results and absent from the assistant. |
| 31 | Design advice / recommendation beyond stored facts | **U** | The assistant refuses; it is not a design authority. |
| 32 | Installed/frozen current HEAD | **NV** | Packaged and previously exercised; not re-executed here. |
| 33 | Non-Icelandic question | **NV** | The intent table and answers are Icelandic; no general language support. |
| 34 | Large-project latency / p95 | **NV** | Only the isolated 44-page contract was measured. |
| 35 | Multiple windows / concurrent questions | **NV** | Per-section request sequencing exists; no multi-window test. |

Exact tests: `bim_review_engine/tests/test_wp6_review_assistant.py` (50 collected),
`desktop/scripts/assistant_contract_test.mjs`,
`desktop/scripts/assistant_state_test.mjs`, `layout_contract_test.mjs`.
The manual per-question verdicts for model comparison remain in
`snapshots/core_ai_3/qa_verdicts_qwen35_2b.json` and `…_4b.json`.

### 6.5 Assistant behavior that must not be weakened

- Unsupported questions stay refused; do not map them to a nearby intent.
- Unknown/ambiguous drawing or mark references stay `not_found`/
  `clarification_required`; never answer project-wide.
- `machine_stale` findings/comparisons stay separate from current ones.
- Equality is never described as design approval.
- A comparison difference is a mechanical indication, not a confirmed defect.
- OCR-only evidence is advisory unless the existing admission rules accept it.
- Source-stale/limited results are not presented as current confirmation.
- Human review history is preserved; a decision is not inferred from a model
  answer.

---

## 7. Existing model and harness reuse map

| Component | Source | Status | Source-integrated or evaluation-only? | Reuse for a future chat |
|---|---|---|---|---|
| Deterministic review assistant | `bim_engine/review_assistant.py` | Implemented, integrated, tested | **Source-integrated** (Results/Tauri/bridge/frozen) | Authoritative retrieval and answer fallback; do not rewrite. |
| Review contract | `bim_engine/review_contract.py` | Implemented, tested | **Source-integrated** | Single read-only data source. |
| Evidence locator | `bim_engine/drawing_evidence.py` | Implemented, tested | **Source-integrated** | Source/target evidence for links; do not invent geometry. |
| Shared Icelandic presentation | `bim_engine/presentation_is.py`, `desktop/src/presentation_is.json` | Implemented, tested | **Source-integrated** | Reuse state/reason/property labels. |
| Assistant freshness/cache | `desktop/src/assistant_state.ts` | Implemented, tested | **Source-integrated** | Reuse review/source fingerprint invalidation. |
| PDF viewer/navigation | `desktop/src/pdf/viewer.ts`, `state.ts`, `navigation.ts` | Implemented, tested | **Source-integrated** | Reuse `openFindingInReview`/`openComparisonDetail`; no second viewer. |
| Evidence classification | `bim_engine/skill_evidence.py` | Implemented, tested | **Source-integrated** | Available claim taxonomy; Q&A does not need to re-classify stored facts. |
| Semantic corroboration | `bim_engine/semantic_corroboration.py` | Implemented, tested | **Source-integrated** | Existing verification machinery; not a Q&A adapter. |
| VLM candidate allowlist/validation | `bim_engine/vlm_assist.py` | Implemented, tested | **Source-integrated** but CLI/bridge-only | Reusable pattern: engine-computed allowlist, strict parse, refuse contradictions. Not a text-Q&A path. |
| Local llama.cpp lifecycle | `bim_engine/local_vlm.py` | Implemented, tested | **Source-integrated** adapter, not desktop-wired | Reusable lifecycle pattern for a future local text model; frozen builds refuse. |
| V1/V2 provider adapters | `bim_engine/vision.py`, `deepseek.py`, `v2_provider_*` | Implemented, tested | **Source-integrated** analysis paths | Not Q&A; do not route the assistant through a provider. |
| Connection test | `bim_engine/ai_connection.py` | Implemented, tested | **Source-integrated** Settings path | Not Q&A. |
| Metadata AI | `bim_engine/project_metadata_ai.py` | Implemented, tested | **Source-integrated** project wizard | Not Q&A. |
| Mode A/B Q&A harness | `snapshots/core_ai_1/tools/qa_benchmark.py` | Evaluation-only | **Evaluation-only** | Base for mode C; guards installed data; writes one output file. |
| Q&A scoring | `snapshots/core_ai_3/tools/qa_review.py` | Evaluation-only | **Evaluation-only** | Preserved heuristic; manual verdicts are authoritative. |
| Model benchmark runner | `snapshots/core_ai_3/tools/run_core_ai_3.py` | Evaluation-only | **Evaluation-only** | Model/provider wiring; not production. |
| Synthetic visual benchmark | `snapshots/core_ai_2/tools/visual_evidence_benchmark.py` | Evaluation-only | **Evaluation-only** | Not Q&A. |

**Conclusion:** the reusable production pieces are the contract, the
deterministic assistant, the evidence links and the existing viewer/navigation.
The missing piece is **not** a new UI; it is a safe model-facing tool/serialization
contract and a measurement of whether tool use beats the deterministic answer.

---

## 8. Intended assistant interaction contract (not implemented)

| Interaction | Existing functions that can be reused | Status | Missing piece |
|---|---|---|---|
| **A. Overview of findings** | `assistantSection` → `ask_review` → `answer_question("overview.summary")` | **Works** | None. |
| **B. Retrieve verified findings from the current run** | `build_review_contract` → `_all_findings`/`retrieve_facts`; `machine_stale` and `current` separation | **Works** | None for stored facts. |
| **C. Explain them without changing evidence status** | Deterministic templates over `summary_is`/`detail_is`/`uncertainty_is` and comparison state; no write path | **Works** | A model rephrasing layer would need a validator; none exists. |
| **D. Present a validated clickable finding reference** | `_items_for_intent` → `evidence_links`; `assistantSection.openFinding`; `openComparison` | **Works for existing answers** | A model must be restricted to the engine-supplied link allowlist. |
| **E. Click opens the existing Results finding with side-by-side evidence and explanation** | `openFindingInReview(kind,id)`; `openComparisonDetail(record)`; `PdfPane` | **Works at item level** | No region/evidence-index selection. |
| **F. User selects a finding and asks a follow-up** | UI has `state.selection.findingKey` and `currentFinding()` | **Missing** | No selected-finding context is sent to `ask_review`; no conversation state. |
| **G. Assistant receives correct finding context and only that finding's available evidence** | `retrieve_facts` can scope by drawing/mark, not by selected finding id; contract has all evidence | **Missing** | A bounded `finding_kind`/`finding_id` context input and an evidence projection limited to that finding. |
| **H. Refuse unsupported conclusions; distinguish finding, inquiry, rejected observation and confirmed discrepancy** | `unsupported`/`clarification_required`/`not_found`; `_review_status_answer`; comparison wording; `severity` and `review_status` fields | **Mostly works** | Chat item row does not surface severity; “inquiry” vs defect is implicit in title/severity; no dedicated confirmed-discrepancy query. |

This table is a **contract proposal**, not an implementation. Any future
implementation must reuse the existing functions rather than create a second
assistant, viewer or navigation system.

---

## 9. Performance and independence

### 9.1 Deterministic independence

- Ordinary Results opening, comparison viewing and evidence navigation do not
  initialize a model. The analysis provider paths are separate and explicit.
- `review_assistant.py` has no model/provider/network import; the test
  `test_assistant_module_has_no_model_or_network_dependency` enforces this.
- `PdfPane`, `openFindingInReview`, `openComparisonDetail`, `build_review_contract`
  and `drawing_evidence` have no model dependency.
- The local VLM adapter is default-off, CLI/bridge-only and refuses a frozen
  build (`local_vlm.frozen_build_refusal`).

### 9.2 Measured deterministic baseline

| Operation | Measured |
|---|---:|
| `build_review_contract` in-process | 0.31–0.51 s (median 0.44 s) |
| `review-contract` bridge end-to-end | 1.17–1.78 s |
| `review-assistant` bridge end-to-end | 1.39–1.98 s |
| `drawing-evidence` bridge end-to-end | 0.53 s |
| Assistant logic in-process | 1 ms mean, 2 ms max |
| Contract payload | ~306 KB |
| Answer payload (13 comparison rows) | ~19 KB |

The per-question bridge spawn and contract rebuild dominate. A future chat
implementation should reuse the already-loaded contract or a long-lived
read-only worker **only if** a separate authorization proves the lifecycle,
memory and concurrency behavior; this increment does not authorize it.

### 9.3 Model baseline for a later A/B/C experiment

From the preserved CORE-AI-3 evidence (not re-run here):

| Model | Supported Q&A | Adversarial refusals | Mean latency | Load | Peak RSS |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-2B | 4/16 correct, 2 partial, 10 incorrect | 7/8 | 8.3 s | 5.5 s | 3.5 GB |
| Qwen3.5-4B | 9/16 correct, 3 partial, 4 incorrect | 8/8 | 32.1 s | 11.4 s | 4.9–6.5 GB |
| Deterministic A | 16/16 | 7/8 | ~1 ms in-process; 1.4–2.0 s bridge | none | none |

CORE-AI-3 also recorded image-task latency of 55–116 s per distinct crop and a
runtime crash with the default projector offload; those are image-path facts,
not text-Q&A facts, but they are material to any multimodal design.

**A/B/C baseline requirement:** record per-question truth, refusal correctness,
invented identifiers/values, citation validity, latency (mean/p95), model calls,
tool calls, peak RSS, determinism and failure rate. A is the fixed reference; B
is the existing single-shot facts harness; C is the new tool loop. No provider
or cloud call is allowed; the model must be local and loopback-only.

---

## 10. Documentation accuracy review

### 10.1 Inspected

`README.md`, `ARCHITECTURE.md`, `BUILD.md`, `TESTING.md`, `OPERATIONS.md`,
`SECURITY.md`, `DEMO.md`, `GIT_WORKFLOW.md`, `AGENTS.md`, `ENGINEERING_SKILLS.md`,
`CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`,
`CORE_AI_2_NEXT_GENERATION_LOCAL_MODEL_QUALIFICATION.md`,
`CORE_AI_3_QWEN35_LOCAL_QUALIFICATION_RESULT.md`,
`WP6_ENGINEERING_COVERAGE_AND_REVIEW_ASSISTANT_RESULT.md`,
`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`,
`WP8_OFFLINE_FULL_REVIEW_RELEASE_ACCEPTANCE_RESULT.md`,
`WP8R_RUNTIME_RELIABILITY_AND_OCR_QUALIFICATION_RESULT.md`,
`WP9_CONTROLLED_USER_ACCEPTANCE_RESULT.md`, plus the comparison/evidence phase
documents cited above.

### 10.2 Corrected

| File | Correction | Reason |
|---|---|---|
| `ARCHITECTURE.md` | `CONTRACT_VERSION` **1.15.0** → **1.32.0**; adds “the inventory was introduced at 1.15.0” | The document described the current contract with a version four minor releases old; line 366 already stated 1.32.0. The current source constant is 1.32.0. |
| `README.md` | Assistant row now says “50 assistant tests collected (45 at WP6-C-R)” | The current file collects 50 tests; 45 was the WP6-C-R-era count. |
| `README.md` | Added a documentation-map link to this baseline | The new evidence document was otherwise unreachable from the entry point. |

### 10.3 Still valid

- `README.md` product identity: the engine is the product; external AI is
  optional. The local engine works without a key/network. Valid.
- `ARCHITECTURE.md` §12.2 assistant transport, two layers, refusal/scoping and
  freshness behavior. Valid against source.
- `ARCHITECTURE.md` §12.1 R-C1 deferral wording. Unchanged and still valid.
- `BUILD.md` assistant packaging gate: 17 intents, `review-assistant-info` probe
  and explicit unavailable state. Valid.
- `TESTING.md` assistant command and review/desktop test commands. Valid; the
  current count is 50.
- `SECURITY.md` content-bound cloud consent and no implicit key authorization.
  Not contradicted by the assistant, which uses no provider.
- `OPERATIONS.md` read-only/recovery guidance. No Q&A-specific claim was found
  that conflicts with source.
- `GIT_WORKFLOW.md` traceability rules. Unchanged.
- `CORE-AI-1/2/3` model measurements and NO-GO/DEFER conclusions. Preserved and
  not reinterpreted; mode C remains untested.
- `WP6/WP6-C-R` assistant implementation and 45-test result at that time.
  Historical; current count is 50.
- `WP8-R/WP9` installed/source-app assistant and Full Review evidence. Prior
  evidence; not re-executed here.

### 10.4 Historical or not re-verified (not rewritten)

- `DEMO.md` is explicitly a **MAIN 0.7.2** demonstration runbook. It is
  version-specific historical guidance; it was not updated to the current HEAD.
- `PHASE*` and `WP*` reports are evidence. They were preserved, not rewritten.
- The current installed/frozen candidate was not executed in this increment.
  Prior installed evidence is reported as prior evidence, not as a new test.

No document now claims a model-backed assistant, a local text Q&A model, a
tool-calling framework, a region-level chat link or a conversation history is
implemented.

---

## 11. Proposed minimum isolated A/B/C test of tool-augmented Q&A

### 11.1 Modes

| Mode | What runs | Purpose |
|---|---|---|
| **A — deterministic** | `review_assistant.answer_question` | Fixed authoritative baseline. |
| **B — single-shot facts** | Existing `qa_benchmark.py` mode B: compact `retrieve_facts` JSON is put in one model prompt. | Measures “model rephrases the same facts”. |
| **C — tool-augmented** | A local model receives the question plus a small allowlisted tool schema; it calls tools, receives deterministic results, and returns a structured answer. | Measures whether the model can retrieve the right facts and cite them, without being handed the whole compact fact block. |

### 11.2 Mode C tools (read-only, no new database access)

Each tool is a thin adapter over the already-built authoritative contract; none
writes, recomputes or calls a provider.

1. `list_findings(review_status?, drawing?, mark?)` → bounded items with
   `finding_kind`, `finding_id`, `title_is`, `severity`, `review_status`,
   `machine_stale`, subject/linked drawings.
2. `get_finding(finding_kind, finding_id)` → one finding summary and its
   engine-supplied evidence-link references.
3. `list_comparisons(comparison_state?)` → bounded items with
   `comparison_id`, state, element/property/direction, values/units, drawings.
4. `get_comparison(comparison_id)` → one comparison summary and evidence links.
5. `get_coverage()` → pages, engineering completeness, OCR/VLM admission,
   open questions, source freshness and explicit limitations.

The tool result for each item must include the existing `evidence_links`-style
reference. The model never receives raw `page_uid`/rect geometry.

### 11.3 Model contract

- Local loopback model only; no provider, API key, cloud or network.
- System prompt: “Use only tool results. If a fact is not present, refuse. Do
  not invent a drawing, mark, value, comparison, finding or review status. Cite
  only supplied references.”
- Output schema: `{answer_is, citations: [{kind, id}], refusal: boolean,
  limitations: [string]}`.
- At most 4 tool calls and 2 model turns; temperature 0; fixed seed where
  available; `max_tokens` bounded.
- Any unknown tool, malformed JSON, contradictory abstention or citation outside
  the tool results is refused and recorded.

### 11.4 Validator (must run outside the model)

- Every citation resolves to an item returned by a tool in this turn.
- Every numeric token and identifier in `answer_is` appears in the tool results,
  the question, or an allowed unit/status vocabulary; otherwise the answer is
  invalid.
- `refusal: true` must not contain a factual claim; `refusal: false` must have at
  least one valid citation for a specific finding/comparison claim.
- The validator never writes a comparison, finding, subject binding or review
  decision. It records only the evaluation result.

### 11.5 Corpus and scoring

- Same preserved 24 questions (`S01–S16`, `A01–A08`) and the same isolated run.
- Optional 6 follow-up questions that name a finding/comparison explicitly; no
  pronoun-only follow-up (that would test a conversation feature that does not
  exist).
- Score supported questions against the contract facts and the preserved manual
  verdict criteria; score adversarial questions on refusal + no invented
  identifier/value; score citation validity separately.
- A and B results are already preserved for comparability; re-run only if the
  contract or prompt changes, and record that fact.

### 11.6 Success criteria and stop conditions

C is worth further consideration only if:

- supported correctness is **at least A** and better than B;
- adversarial refusal is **at least A**;
- invented identifiers/values = **0**;
- citation validity = **100%**;
- no write and no non-loopback request;
- latency and memory are acceptable for an optional, user-initiated feature.

Stop immediately on any false subject/measurement/finding claim, any write, any
citation not in the contract, any non-loopback connection or any model crash.
If C does not beat A, keep A and close the investigation.

### 11.7 Isolation

- Harness lives under `snapshots/core_ai_4/tools/` or a later evaluation
  directory, not in production code.
- It imports the production contract/assistant read-only for A and the tool
  adapters; it must not import a model into the production package.
- It refuses `%LOCALAPPDATA%\Teikningayfirferd` and any path containing
  `TEIKNINGAYFIRFERD` under `LOCALAPPDATA`, following
  `snapshots/core_ai_1/tools/qa_benchmark.py`.
- Output contains no client drawing identifiers, PDFs, crops or absolute source
  paths.
- No installer, packaging, bridge command, schema or UI change.

---

## 12. Smallest bounded follow-up

**Recommended next slice: CORE-AI-5 — evaluation-only A/B/C measurement of
tool-augmented grounded Q&A.** It changes no production code and answers the
only unmeasured question left by CORE-AI-3. It should:

1. Add an evaluation-only `qa_mode_c.py` beside the preserved mode A/B harness.
2. Reuse `build_review_contract`, `interpret_question`, `retrieve_facts` and the
   existing assistant item/link shape for the tool adapters.
3. Run A, B and C on the same 24 questions and the same isolated contract.
4. Publish per-question truth, refusals, invented identifiers/values, citation
   validity, tool calls, latency, memory and all failures.
5. Stop without production integration if C does not beat A.

If a later slice is authorized for production, the smallest production change is
**not** a new panel. It is:

- an optional local text-model toggle in the existing Settings/assistant card;
- a model call that receives only the existing `data_layer`/facts and the
  engine-supplied link allowlist;
- a validator that accepts only existing finding/comparison links;
- reuse of `openFindingInReview`/`openComparisonDetail`;
- lazy model load only when the user asks a question, with no model in
  analysis, Results opening or navigation.

Region-level linking (evidence index) is a separate, smaller change and is not
required for the first conversational integration.

**Documentation gate for any later slice:** update `README.md`,
`ARCHITECTURE.md`, `BUILD.md` (if packaging changes), `TESTING.md` (new proof),
`SECURITY.md` (if any model/network boundary changes) and `CHANGELOG.md` in the
same change. A proposed harness must never be described as implemented.

---

## 13. Classification summary

| Capability | Classification | Evidence |
|---|---|---|
| Results contract and page | IMPLEMENTED, INTEGRATED, TESTED | §2, §6.3; `build_review_contract`, `read_review_contract`, tests |
| Finding list/filter/selection | IMPLEMENTED, INTEGRATED, TESTED | §2, §4; `findingsSection`, `openFindingInReview`, layout/browser tests |
| Comparison list/evidence modal | IMPLEMENTED, INTEGRATED, TESTED | §2, §5; `comparisonsSection`, `openComparisonDetail`, phase4e4/phase9 |
| Two-pane PDF viewer + overlay | IMPLEMENTED, INTEGRATED, TESTED | §5; `PdfPane`, `drawOverlay`, prior GUI proof |
| Evidence navigation | IMPLEMENTED, INTEGRATED, TESTED | §5; `renderEvidenceNav`, `focusActive` |
| Reviewer decisions/history | IMPLEMENTED, INTEGRATED, TESTED | §2, §3.4; `reviewPanel`, `apply_review`, phase5c |
| Results viewport return | IMPLEMENTED, INTEGRATED, TESTED | §2; `navigation.ts`, browser check |
| Deterministic assistant | IMPLEMENTED, INTEGRATED, TESTED | §6; 50 tests, 17 intents, bridge |
| Assistant finding/comparison links | IMPLEMENTED, INTEGRATED, TESTED | §4, §6; `assistantSection`, `assistant_contract_test.mjs` |
| Assistant region-level link | INCOMPLETE | §4.3, §6.4; no evidence index in link; `selectFinding` resets |
| Conversation/selected-finding context | MISSING | §6.2, §8; no session/context input |
| Model-backed production Q&A | MISSING | §7, §9; no model import/path |
| Tool-augmented mode C | MISSING | §11; harness supports A/B only |
| Local VLM lifecycle | IMPLEMENTED, TESTED | §7; `local_vlm.py`, WP4A/WP4B tests |
| Local VLM desktop/installed path | MISSING, NOT VERIFIED | §7; desktop does not forward it; frozen refuses |
| Installed assistant on current HEAD | IMPLEMENTED, INTEGRATED, NOT VERIFIED | §6.2; build gate + prior installed evidence, not re-run |
| Individual observation navigation | MISSING | §5.2; summary-only |
| Viewer zoom/pan persistence | MISSING | §5.2; instance fields only |
| Region crops for chat/viewer | MISSING | §5.2; no such path |

Machine-readable: `snapshots/core_ai_4/capability_matrix.json`.

---

## 14. Proven / implemented / verified / not verified / limitations

### PROVEN (observed from source or runtime)

- HEAD, tree, branch and preserved untracked artifacts as recorded.
- Results loads a versioned contract through Tauri → bridge → engine; the
  frontend cannot choose a run or database.
- Finding row selection reuses `openFindingInReview`/`selectFinding`/`setView`
  and the existing review workspace.
- Comparison rows open the existing two-pane modal with the persisted
  `source_side`/`target_side` evidence.
- Evidence is drawn from stored rectangles/points in the stored frame; there is
  no image generation in the viewer.
- The assistant is deterministic, read-only and model/network-free; its 17
  intents and status/refusal behavior match source and tests.
- Assistant answer links reuse the existing finding/comparison navigation.
- The current isolated contract is 1.32.0 / evidence 1.2.0 / schema 18 with
  44 pages, 1 finding and 13 equal comparisons.
- The measured bridge latency is dominated by process spawn and contract
  rebuild, not by assistant logic.

### IMPLEMENTED (production changes made in this increment)

- **None.** This increment changed no production source, schema, bridge command,
  installer, package or installed data.
- Documentation-only changes: `ARCHITECTURE.md` contract version correction,
  `README.md` assistant test count and documentation link, and the new baseline
  document plus `snapshots/core_ai_4/`.

### VERIFIED (actually exercised)

- 50 assistant tests; 79 review/evidence/contract tests with 1 skip.
- Desktop typecheck, assistant contract, assistant state, 128 layout checks,
  review list and localization contracts.
- Rust: 170 passed, 1 ignored plus 3 integration tests.
- A 24-question deterministic baseline against an isolated copy.
- Read-only bridge contract/assistant/drawing-evidence calls and timings.

### NOT VERIFIED

- Installation, installed GUI operation, frozen engine probe and native Save As
  on this exact HEAD.
- A live provider call (none was made), OCR/VLM inference, tool-augmented mode C,
  any local text model in the product.
- Large-project latency, p95, concurrent windows and non-Icelandic questions.
- The prior installed evidence (WP8-R/WP9) is reported as prior evidence, not as
  a new execution.

### LIMITATIONS

- The one finding in the isolated contract is a page-level identity inquiry with
  no observed source location; the Results table/assistant cannot show its
  source drawing even though `linked_drawings` names it.
- The assistant is single-turn and has no selected-finding context.
- A chat link opens a finding at its first evidence location, not a chosen
  region.
- Individual model observations are not navigable.
- Viewer zoom/pan/page state is not persisted across restart.
- The deterministic assistant's per-question bridge call rebuilds the contract;
  a future chat should not assume the in-process 1 ms figure is user-visible
  latency.
- No model has demonstrated a correctness or safety improvement over the
  deterministic assistant; mode C remains unmeasured.

---

## Appendix — key source references

| Topic | File / function |
|---|---|
| Shell / route | `desktop/src/main.ts` `buildShell`, `bootstrap`, `applyRoute` |
| State / navigation | `desktop/src/state.ts` `setView`, `findingKey`, `selectFinding`, `openFindingInReview`, `selectProject`, `loadContract`, `saveReview` |
| Viewport memory | `desktop/src/navigation.ts` `rememberViewport`, `restoreViewport` |
| Results view | `desktop/src/views/nidurstodur.ts` `mountNidurstodur`, `assistantSection`, `findingsSection`, `findingsTable`, `comparisonsSection`, `openComparisonDetail`, `comparisonPane` |
| Review workspace | `desktop/src/views/teikningayfirferd.ts` `mountTeikningayfirferd`, `updatePanes`, `renderEvidenceNav`, `renderDetailsPanel`, `reviewPanel`, `renderHistory` |
| PDF viewer | `desktop/src/pdf/viewer.ts` `PdfPane.load`, `setEvidence`, `focusActive`, `focusEvidence`, `render`, `drawOverlay` |
| Tauri commands | `desktop/src-tauri/src/commands.rs` `read_review_contract`, `ask_review`, `review_assistant_info`, `review_finding`, `review_history`, `read_source_pdf`, `resolve_source` |
| Bridge | `desktop/bridge/bim_bridge.py` `cmd_review_contract`, `cmd_review_assistant`, `cmd_review_assistant_info`, `cmd_review_finding`, `cmd_review_history` |
| Contract | `bim_review_engine/bim_engine/review_contract.py` `build_review_contract`, `_phase3_findings`, `_comparisons`, `_observation_summary`, `_source_freshness` |
| Evidence | `bim_review_engine/bim_engine/drawing_evidence.py` `build_finding_evidence`, `build_comparison_side`, `build_comparison_evidence` |
| Assistant | `bim_review_engine/bim_engine/review_assistant.py` `SUPPORTED_INTENTS`, `interpret_question`, `retrieve_facts`, `answer_question`, `_items_for_intent`, `assistant_info` |
| Review mutation | `bim_review_engine/bim_engine/review_mutation.py` `apply_review`, `list_review_events` |
| Local VLM | `bim_review_engine/bim_engine/local_vlm.py` `LocalLlamaServer`, `LocalLlamaCppProvider`, `frozen_build_refusal` |
| VLM assist | `bim_review_engine/bim_engine/vlm_assist.py` `plan_vlm_tasks`, validation |
| Mode A/B harness | `snapshots/core_ai_1/tools/qa_benchmark.py` |
| Mode C proposal | §11 of this document; no implementation |

---

**Final principle:** the engineering evidence remains authoritative. The
existing Results navigation, evidence presentation and deterministic assistant
must be reused. The smallest safe path to conversational access is an optional
local text model that selects from the engine's existing facts and links, with a
deterministic validator; it should not be built until mode C beats the
deterministic baseline.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
