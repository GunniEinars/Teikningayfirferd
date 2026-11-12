# CONSTRUCTION REVIEW-21 — ACCEPTANCE

Date: 2026-11-10
Status: **UNRELEASED, NOT PUSHED, NOT INDEPENDENTLY REVIEWED**

## 1. What was proven, implemented and verified

**PROVEN FROM SOURCE**

- The preserved CR20 GUI run (`run-20261110-020650-f47ac4a5`) is a **V1** run:
  no `analysis_mode` event, no `v2_*` table, contract `analysis_mode.v2 = null`.
- Its exact finding total is **7** (3 rule + 4 visual), with 6 unreviewed and 1
  accepted; the distinct-issue-group total is **7**. The “six” in CR20 is the
  unreviewed count, not a group count.
- Its current annotation total is **3 040**, not the older reference figure
  2 983.
- On the same evidence the read-only V2 planner produces **88 page-scope**
  requirements and **0 relationship-scope** requirements, because only 6 page
  contexts carry a comparison subject (page-scoped grid-axis spans) and no
  resolved page pair shares one.
- The unauthorized V2 runtime refusal is
  `v2_dev_unauthorized_data_dir`; it occurs before mode selection and leaves no
  durable mode record. This reproduces the state of the preserved CR20 run.

**IMPLEMENTED**

- One shared-parser correction in `scale_convention.py` (explicit scale cue and
  hyphenated mixed inch), with the view/annotation/index versions advanced and
  the Phase 5H/5I registry regenerated.
- No comparator, subject, finding, schema, provider, OCR/VLM, scheduler,
  bridge/installer or installed-data change.
- One required persistence/currentness correction in `visual_store.py`: a V1
  native claim re-admitted under a new comparison run is current under that
  run; a same-run replay deduplicates and V2/provider dedupe is unchanged.

**VERIFIED AT RUNTIME**

- Real 25-page CC BY-SA 3.0 farmhouse set: 25 → 50 views, 45 explicit,
  **0 → 9** scale-corroborated dimensions, 0 comparisons/0 findings.
- 44-sheet metric regression row-identical: 3 040 annotations, 293 views. On a
  fresh copy, the first pass after re-index inserts 18 comparisons and the repeat
  inserts 0 / deduplicates 18; the contract reports **18 current / 0 stale / 10
  distinct claims**.
- Production-path contradiction test: a cue-prefixed but wrong scale does not
  admit the same measured value.
- Native isolated Tauri/WebView2 source app: farmhouse project loaded, Results
  rendered 25/25 pages, 0 findings/comparisons, V2 `Á ekki við`, 10
  limitations, truthful input and drawing-package accounting.

**PARTIAL / NOT VERIFIED / UNSUPPORTED**

- V2 comparison **materialization** was not exercised (no eligible shared
  subject on this evidence); the V2 integration repair was not authorized.
- Native PDF Save As for this farmhouse project, a mid-analysis cancel, V2
  task/pause/resume and the installed/frozen GUI were not exercised.
- No real cross-discipline professional correspondence was found; the SUNY set
  is rights-unverified metadata, UMD was not acquired, and WCU remains a
  professional imperial set with no value-independent subject.
- The farmhouse set has no engineering element/type subject family; the 9
  supported dimensions are measurements, not comparisons.

## 2. Independent acceptance gates

| Gate | Verdict | Evidence |
|---|---|---|
| A — existing architecture preservation | **ACCEPTABLE** | One shared parser owner extended; no duplicate parser/subject/comparator/scheduler/store. Capability map in the scope record. |
| B — full-review execution integrity | **PARTIAL** | V1 execution and V2 applicability established accurately; the CR20 misattribution is corrected; the V2 attempt-refusal truth gap is documented. V2 comparison materialization not demonstrated. |
| C — real source acquisition | **ACCEPTABLE** | One expressly licensed (CC BY-SA 3.0) unfamiliar source acquired, SHA-1 verified, bytes outside Git; SUNY metadata-only; UMD not acquired. |
| D — genuine engineering subject authority | **ACCEPTABLE** | No subject admitted from project/page/value alone; 0 comparisons on the farmhouse; the 44-sheet subjects and comparisons are unchanged. |
| E — real engineering usefulness | **PARTIAL** | 9 genuine scale-corroborated measurements on a new real producer; 0 completed comparisons. The scale is a prerequisite, not a cross-drawing check. |
| F — contradiction sensitivity | **ACCEPTABLE** | Controlled production-path wrong-scale case refuses; the existing different-value comparison sensitivity is unchanged from CR19/CR20. No new comparison path. |
| G — cross-project generalization | **PARTIAL** | One new independent architectural source; not multi-discipline and not a professional office set. The 44-sheet metric set is the unchanged regression. |
| H — product-wide capability truth | **PARTIAL** | The audit states the true state (no discipline identified; 10 limitations; 0 findings ≠ clean). The product still has no discipline-specific architecture checks beyond the existing opening/foundation rules. |
| I — reviewer integration | **PARTIAL** | Native Results/coverage/assistant presence truthful; no findings to review on this source; both PDFs not re-exported for this project. |
| J — native Windows workflow | **PARTIAL** | Source Tauri/WebView2 app loaded the project and Results from isolated roots; a full folder-to-completion UI review, Save As, cancel/resume and installed GUI were not run. |
| K — performance | **ACCEPTABLE** | Farmhouse 25-page native re-index 3.98 s; 44-sheet re-index 28.28 s; one regex per text span; no new repeated extraction, unbounded matching or extra I/O. |
| L — regression | **ACCEPTABLE** | 44-sheet annotations/views row-identical. The re-index first exposed 13 current / 5 stale; the generation-scoped, newest-first currentness correction now gives, on a fresh copy, first pass 18 inserted and repeat 0 inserted / 18 deduplicated → 18 current / 0 stale / 10 claims, covered by `test_visual_store.py`. Focused Python 138 + 98 + 85 + 103 + 54, Phase 5H/5I 52, Rust 179+3, frontend contracts, packaging guards pass. Isolated suite **279 files / 3 318 passed / 15 skipped / 4 failed / 0 errors / 0 crashes / 0 timeouts**; the 4 failures are the documented socket, two OCR title-block and Stage 4B2R baselines. |
| M — documentation | **ACCEPTABLE** | `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md` and seven CR21 records updated; UTF-8 reviewed. |
| N — source/release protection | **ACCEPTABLE** | No reset/stage/commit/push/tag/installer/release; no MAIN/PILOT/USB or installed-data mutation; source bytes outside Git. |

## 3. Deterministic acceptance criteria

| Criterion | Result |
|---|---|
| The real source correspondence is independently supported | The printed scale and the drawn span are independent; the span corroborates the value. **Yes.** |
| The same property is genuinely comparable | Not applicable — the source supplies no shared engineering subject. **Not claimed.** |
| A real engineering check completes | 9 scale-dependent measurements validate. A cross-drawing check does not. **Partial.** |
| Controlled disagreement sensitivity is proven | Wrong-scale case refuses; existing different-value comparison tests unchanged. **Yes.** |
| Invalid subject matches are refused | No subject match is attempted; the refused cases are recorded. **Yes (vacuous on this source).** |
| Normal folder-based execution works | CLI extract/index + production detect; native project load. Full UI folder-to-completion not run. **Partial.** |
| User-facing reporting is correct | Native Results shows 25/25, 0 findings/comparisons, V2 `Á ekki við`, 10 limitations, zero-not-clean caveat. **Yes.** |

## 4. Honest limitations

1. **V2 is not product-usable on this evidence.** V2 comparison materialization
   remains unproven; the next bounded candidate is to project the existing
   general-annotation subjects into the V2 drawing model and to admit the
   existing shared-section sibling pairs into the V2 router, **without** changing
   the documented `native_tagged_dimension_chain` corroboration policy. That is
   a multi-file integration and should be separately authorized.
2. **The farmhouse is architectural only.** It is not evidence of
   multi-discipline capability and is never presented as such.
3. **The site-plan scale `1"=100'` is out of the supported range.** It remains
   unresolved by design; expanding the range is a separate policy decision.
4. **Findings are advisory.** The 7 preserved findings are inquiries; none is a
   confirmed design defect. The 9 new measurements do not create findings.
5. **Installed release not touched.** Source-app acceptance is not installed
   acceptance; native Save As and a full folder-to-completion UI run remain for
   a later slice.
6. **Single-process Python suite not run.** The isolated per-file runner is the
   documented containment for the unresolved CPython access-violation history.

## 5. Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW.**

The implementation is bounded, reuse-first and truthful about what it does not
prove. The independent reviewer should focus on: (a) whether a cue-prefixed
label can ever be admitted as a scale when it is not a complete printed label;
(b) whether the hyphenated mixed inch can be confused with a range; (c) the
version/reindex rationale; and (d) the V1/V2 audit conclusion that V2 is not
applicable on this evidence because no resolved pair shares a subject, not
because the planner found candidate tasks and dropped them.
