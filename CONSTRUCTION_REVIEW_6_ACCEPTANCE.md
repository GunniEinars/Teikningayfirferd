# CONSTRUCTION REVIEW-6 — Acceptance

**Status:** source-level acceptance by the implementer. This is **not** an
independent adversarial review, not human certification, not an installed
release and not a production-data change. Evidence:
`CONSTRUCTION_REVIEW_6_REAL_WORLD_EVALUATION.md`,
`snapshots/construction_review_6/`.

## Decision summary

| Gate | Result | Classification |
|---|---|---|
| A — Bulk OCR performance | Cold index 696.51 s → 518.43 s (−25.6%; 29.2% vs CR5's 732.75 s); warm 3.77 s / 0 inferences; 50% not reached | **PASS for meaningful improvement; ambition not met** |
| B — Real documentary usefulness | One qualified OCR documentary reference and one actionable reviewer inquiry on real raster pages | **PASS (reviewer workflow, not an admitted relationship)** |
| C — Evidence correctness | OCR-tier preserved; no native mislabel; no missing-drawing finding; no physical-instance or comparison claim | **PASS** |
| D — Multi-discipline generality | 20-page mixed structural/plumbing + 39-page plumbing/electrical native | **PASS with the documented native-only limitation of the second collection** |
| E — Adaptive execution | `R-D2` selected only on OCR body pages; `not_applicable` on native-only collection; native text reused | **PASS** |
| F — Production integration | Contract, coverage, both PDFs, assistant, desktop typecheck/layout verified; native Tauri/WebView2 GUI not exercised | **PARTIAL (GUI NOT VERIFIED)** |
| G — Reliability | Warm cache, page budget, resume, per-region failure and cache identity preserved | **PASS** |
| H — Regression | Native references, CR1–CR5 findings/comparisons, 39-page R-D1, 20-page R-D1 preserved; 0 comparisons | **PASS** |
| I — Engineering honesty | Documentary coordination only; no engineering check or comparison enabled | **PASS** |

**CR6 overall: ACCEPTABLE at source level.** The performance ambition (50%) was
not reached and the native GUI is not verified; neither is hidden. The product
gains a measured, material performance improvement and a genuine, inspectable
documentary reviewer action without weakening any authority boundary.

## Gate A — Bulk OCR performance

Method: `snapshots/construction_review_6/tools/profile_ocr.py`, same source
bytes, same pinned runtime, same machine, isolated root. Cold and warm measured
separately; engine initialisation measured once.

| Measure | Baseline | Optimized | Change |
|---|---|---|---|
| Cold index | 696.51 s | 518.43 s | −178.08 s (−25.6%) |
| Recogniser inference | 671.98 s | 492.86 s | −179.12 s (−26.7%) |
| Inferences | 291 | 201 | −90 (−30.9%) |
| Warm index | 2.88 s | 3.77 s | 0 inferences |
| Rendering + precheck + cache + persistence | 20.58 s | 21.20 s | small |

The dominant cost remains recogniser inference on large raster crops
(~280 s body, ~213 s title block in the optimized run). The measured reduction
does not come from skipping a page, region, candidate or fallback: the full
fallback candidates remain in the plan, the page time budget is unchanged, and
recognition counts are preserved.

**Why 50% was not reached:** each remaining inference is a real detection +
recognition call. Further savings require reconstructing title-block identity
from already-processed body tiles (removing the 4-million-pixel priors) or a
different execution path that shares detection/batches recognition. Both are
larger than this slice. This is the documented remaining blocker, not a
suppression of work.

## Gate B — Real documentary usefulness

Real 20-page mixed collection, fresh cold OCR run:

- 2 CR5 advisory candidates, both the same explicit printed code on two distinct
  raster pages (`A2 003`, `A2 002`), confidence 0.9924/0.9987.
- CR6 qualified **1** repeat-observed documentary reference to the imported
  target `A2 007` (target identity authority `ocr`).
- The full pipeline produced **1** `R-D2` advisory inquiry with:
  - two source entries, each with exact page, bbox, printed code and confidence;
  - one target identity entry for `A2 007`;
  - OCR-tier uncertainty and a reviewer action to confirm the printed reference;
  - no reference, relationship, comparison, defect or missing-drawing claim.
- The existing `R-D1` `B2011` inquiry is preserved; comparisons remain 0.

This is a genuinely new, source-grounded, inspectable documentary reviewer item
on real raster pages. It is documentary coordination, not an engineering check.

## Gate C — Evidence correctness

- The target identity is reported as `ocr`, never native.
- The review contract labels the source locations `approximate`, reason
  "bbox recorded from an OCR observation, not a native PDF text layer",
  `evidence_origin="ocr"`, `native_span_verified=false`.
- A not-present code is never qualified as a missing drawing.
- No OCR annotation was promoted to Stage D, no physical-instance identity was
  created, and no comparison was written.
- The qualification is conservative: two distinct pages, explicit cue,
  confidence ≥ 0.90, one imported target, native/OCR target authority, no self
  reference.

## Gate D — Multi-discipline generality

- **20-page mixed structural/plumbing** (`case-USK24030047`): 10 native + 10
  raster pages, 15 OCR-required pages, 2,213 OCR lines, 19 printed identities,
  15 native references, 1 R-D1, 1 R-D2, 0 comparisons.
- **39-page plumbing/electrical** (`case-USK23020107`): 39 native pages, 3,313
  text spans, 44 body references, 4 R-D1 inquiries (`P0000`, `P0001`, `P2013`,
  `R0000`), `R-D2` not applicable, 0 comparisons.

The second collection is native-only, so it does not exercise OCR; it does prove
that the new method is not forced onto a native-complete set and that the
existing non-structural documentary references are preserved. No tuning was
performed against the 35-page held-out family.

## Gate E — Adaptive execution

- `R-D2` is in the existing adaptive plan registry and is selected only on pages
  with completed OCR body/documentary text.
- On the 39-page native collection it is explicitly `not_applicable`; the report
  lists it among deferred/unsupported checks.
- Native text is reused in the native-only run; OCR is run only where native
  evidence is insufficient.
- Attempted, completed, refused and unsupported checks remain distinct in the
  plan/coverage. No third planner and no special development helper is required;
  the ordinary `full`/offline OCR pipeline runs it.

## Gate F — Production integration

Verified:

- Review contract v1.44.0 exposes `ocr_documentary_qualification` (1 qualified,
  2 observations) and the `R-D2` finding with approximate OCR evidence.
- Coverage v1.13.0 exposes the nested qualification summary; it does not enter
  the engineering-gap list or change the coverage status.
- Both PDF kinds built from the production report builder: management 5 pages,
  detailed 11 pages, 2 current findings, 0 stale, evidence images rendered for
  the R-D2 finding. Both contain the category, the finding, the target and the
  qualification sentence.
- Deterministic assistant: "Hvaða niðurstöður eru óyfirfarnar?" → 2 current
  findings; overview reports 2 current, 0 stale; OCR coverage answer remains
  truthfully advisory.
- Desktop: `npm run typecheck`, `test:layout` (146/146), `test:analysis`,
  `test:analysis-copy`, `test:assistant-context` passed.
- Rust: 177 unit + 3 integration passed, 1 ignored.

**NOT VERIFIED:** the native Tauri/WebView2 GUI was not exercised for this slice.
Results rendering is verified at the contract level and through the desktop
layout/analysis contracts, not through an installed or source-app journey.
Native Save As and installed data were not touched.

## Gate G — Reliability

- Warm re-index: 3.77 s, 94 regions served from cache, 0 inferences.
- Cold run: 94 renders, 94 prechecks, 94 persisted results; 83 completed regions,
  11 inspected-no-text, matching the baseline region status exactly.
- Page time budget, partial coverage, resume and retry behaviour are unchanged;
  the existing `test_ocr_integration.py` budget test and controller/detection
  resume tests pass.
- Cache identity includes the OCR integration version (1.4.0), source hash,
  page uid, engine/model identity and plan parameters; an upgraded re-index
  invalidates the affected OCR cache entries rather than silently mixing plans.
- No installed database, MAIN/PILOT data or USB content was touched.

## Gate H — Regression

- The 20-page run preserves all 15 native references (10 body + 5 callout), all
  19 printed identities, the one `R-D1` `B2011` inquiry and 0 comparisons.
- The 39-page run preserves its 44 body references and 4 `R-D1` inquiries.
- Title-block OCR lines are identical (918); OCR lines differ by 2 (one body,
  one other short/noise token); dimension annotations increased 460 → 463.
- CR1–CR5 focused suites and the surrounding adaptive/detection/report/assistant
  suites pass. The isolated full suite found two CR6-introduced failures
  (Phase 5H/5I registry hash and Stage 3 sparse-fallback coverage); both were
  fixed and verified by targeted re-runs. The remaining 16 failures are
  pre-existing baseline failures (see the test-results section), not CR6
  regressions.
- The new qualification/rule adds no reference, relationship, comparison,
  subject identity or finding of a defect beyond the one advisory `R-D2` inquiry.

## Gate I — Engineering honesty

The new capability is **documentary coordination only**. It does not enable a
discipline-specific engineering check, does not create an engineering subject or
comparison, does not promote OCR to native geometry and does not turn a
reference into a confirmed defect. Raster geometry remains **DEFER** and is not
used in engineering comparison.

## Test results

### Focused Python

| Command | Result |
|---|---|
| CR6 tests (`test_construction_review_6_ocr_documentary.py`) | **10 passed** |
| OCR integration/engine/policy + CR6 | **61 passed** |
| CR5 + CR4 + adaptive + detection + report/contract/assistant batch | **125 passed, 1 known pre-existing failure** (`test_detection.py::test_package_has_no_network_or_ai_imports`: `run_liveness.py: socket`) |
| CR6 contract/report/assistant version-pin tests | passed after additive version updates |

### Isolated full Python suite

Run with `.venv-ocr` and `bim_review_engine/tools/run_suite_isolated.py`
(one file per fresh process, the supported containment for the unresolved
long-lived CPython access-violation risk). Result: **3,113 passed, 6 skipped,
18 failed, 0 errors, 0 crashes, 0 timeouts, 266 files, 2,061 s**. The run
predates the two CR6 fixes; each was fixed and verified by targeted re-runs
(Phase 5H/5I registry: 21 passed; Stage 3 remediation file: no failure; OCR
integration and CR6: 61 passed). The expected post-fix suite is 3,115 passed /
6 skipped / 16 failed; the full suite was not re-run after the fixes.

The 16 remaining failures are pre-existing baseline failures, classified by
cause:

| File | Failures | Cause |
|---|---|---|
| `test_detection.py` | 1 | known `run_liveness.py: socket` audit (pre-existing). |
| `test_ocr_stage3_real.py` | 12 | the synthetic raster fixture places the title block at 62% of page width; the committed 65% title-block prior truncates it; body-tile OCR is intentionally excluded from identity authority. The prior boundary and identity filter are identical at HEAD (`git show HEAD:...`), so this is a historical fixture/policy mismatch newly exposed by running the file with `.venv-ocr`, not a CR6 regression. The 11 other tests in the file pass. |
| `test_real_drawing_verkis_regression.py` | 2 | known pre-existing OCR title-block identity-authority failures (`labelled_field`, `single_admitted_candidate`, `field_context`), part of the CR5 baseline. |
| `test_stage4b2r_remediation.py` | 1 | a pre-existing adaptive-plan limitation ("2 studdar athuganir...") downgrades `overall_status` to `partially_analyzed`; the test expectation predates Adaptive Engine-1. |

The single-process suite was not run and is not claimed.

### Desktop

- `npm run typecheck`: passed.
- `npm run test:layout`: **146/146**.
- `npm run test:analysis`, `test:analysis-copy`, `test:assistant-context`:
  passed.

### Rust

- `cargo test`: **177 unit + 3 integration passed, 1 ignored**.

### Packaging

- `workspace_paths.tests.ps1`: passed.
- `release_publish.tests.ps1`: passed (one symbolic-link scenario skipped by the
  host policy).
- `qualification.tests.ps1`: passed (one historical-artifact duplicate scenario
  skipped because no historical artifact is present).
- `toolchain.tests.ps1`: passed.

### Markdown / encoding

All modified and new Markdown is UTF-8. The test evidence includes Icelandic
text in the PDFs and tests; no mojibake was introduced. The pre-existing
`workspace_paths.tests.ps1` mojibake-sibling issue did not reproduce in this
run.

## Known limitations and unverified items

1. The 50% cold-index ambition was not reached (−25.6% same-harness / −29.2% vs
   CR5). The remaining cost is recogniser inference on large raster crops.
2. The native Tauri/WebView2 GUI, installed/frozen GUI, native Save As and a
   real installed-data upgrade were **NOT VERIFIED**.
3. The 35-page held-out family was not used; the 20-page evaluation remains
   non-blind.
4. A not-present OCR documentary code is not qualified as a missing drawing in
   this slice. It remains advisory. This is deliberate because the evidence
   cannot distinguish an omitted drawing, an external package, a misread and a
   separately delivered set.
5. A single OCR recognition pass is not treated as independent native
   corroboration; the qualification basis is explicitly repeat OCR observation.
6. The second collection is native-only; it does not exercise raster OCR on a
   plumbing/electrical producer.
7. The existing long-lived CPython access-violation risk is unchanged; the
   isolated per-file suite is the supported test containment.
8. The isolated full suite was run once (3,113/6/18). The two CR6-introduced
   failures were fixed and verified by targeted re-runs, but the full suite was
   not re-run; the remaining 16 failures are pre-existing baseline failures with
   the exact causes listed above.
9. The synthetic real-OCR fixture in `test_ocr_stage3_real.py` places its title
   block at 62% of page width. The committed title-block prior starts at 65%, so
   the prior sees a truncated value and the identity cannot resolve; the body
   tile does read the full value but body-tile OCR is intentionally excluded from
   identity authority. This is a pre-existing identity-coverage limitation for a
   title block left of the prior boundary, not a CR6 regression. The real
   20-page collection's right-edge title blocks resolve normally (19 identities,
   9 OCR-supported).
10. No independent adversarial review has been performed.

## Git / release state

- No commit, push, tag, installer, release or packaging of this slice was made.
- No installed data (`%LOCALAPPDATA%\Teikningayfirferd`), MAIN/PILOT data or USB
  content was modified.
- The working tree contains the accumulated AE-2A/CR1–CR5 development plus the
  CR6 changes; unrelated work was preserved.
