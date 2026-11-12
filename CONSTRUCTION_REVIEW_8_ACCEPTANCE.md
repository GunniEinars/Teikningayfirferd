# CONSTRUCTION REVIEW-8 — Acceptance

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No commit, push, tag, installer or release was made. This record is an
implementer's self-assessment; it is not independent certification.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| **A — New element intelligence** | **PASS** | One new non-grid, non-documentary element class: foundation/footing type (`Undirstaða`). Type identity is a printed mark + native project scope; the property is a closed native plan footprint corroborated by printed dimensions. 6 real type definitions. |
| **B — Genuine engineering check** | **PASS** | 34 completed type-vs-plan comparisons on real sources, not an extraction counter. Agreement produces no finding; a different footprint reaches the check and produces one advisory inquiry. |
| **C — Real source usefulness** | **PASS** | 34 qualified real occurrences across 12 pages (9 foundation-plan sheets + 3 type sheets), all consistent. Two real crops visually inspected. |
| **D — Discrepancy sensitivity** | **PASS** | Production-path synthetic 1800 × 1800 occurrence against a 2000 × 2000 U7 type produces one advisory inquiry (−200 mm). The pair is selected by mark + geometry, never by value equality. |
| **E — Correctness** | **PASS (bounded)** | Competing footprints, competing marks, marks inside footprints, non-pad shapes, ambiguous type definitions, wrong printed type dimensions, missing/mismatched project authority and rotated sheets all fail closed. No physical-instance identity is claimed; `physical_instance_identity=false` and `printed_value_used_for_identity=false`. |
| **F — Bulk execution** | **PASS** | Full detection on the normal 116-page run executed R-J2 automatically: 4.7–5.3 s total, R-J2 direct 1.3–1.8 s (~1.8 s incremental). No standalone/manual-pair path. |
| **G — Breadth and adaptability** | **PARTIAL** | Supported on structural foundation type/detail sheets and foundation plans of one real producer. Not applicable to the 44-sheet archive, plumbing/electrical or structural/plumbing corpus cases; no architectural/element breadth claim. Rotated foundation sheets are refused. |
| **H — Professional integration** | **PASS (backend), PARTIAL (native GUI)** | Contract carries `foundation_pad_coverage`; Results renders the new rows; management and detailed PDFs include the Icelandic sentence and category label; assistant names the 34 checks and the authority. Native Tauri/WebView2 Results was **NOT VERIFIED**. |
| **I — Preservation** | **PASS** | Existing 116 findings preserved (R-B1 20, R-D1 18); 44 archive findings preserved (R-D1 1, R-E1 12, R-E2 1,020, R-H1 1); no schema, comparator, provider, OCR/VLM, scheduler, installer or installed-data change. |
| **J — Test integrity** | **PASS (focused)** | 19 CR8 production-path tests pass after the last edit; 149 focused neighbouring tests passed with only the known `run_liveness.py: socket` baseline failure; version-affected tests re-passed (86); Phase 5H/5I integrity passed. See the test table. |
| **K — Product usability** | **PARTIAL** | Results/PDF/assistant text verified from real data; the native Results screen was not exercised. Finding-volume concerns are assessed and documented; no suppression. |

**Overall engineering outcome:** **ACCEPTABLE for the bounded capability**
(foundation type/plan consistency), with Gate G breadth **PARTIAL** and native
GUI **NOT VERIFIED**. This is not a claim of broad multi-discipline element
intelligence.

## Tests

### CR8 production-path tests

`cd bim_review_engine; python -m pytest tests/test_construction_review_8_foundation.py -q`

**19 passed.** Cases: matching occurrence; 1800 vs 2000 inquiry; ambiguous
competing pad; mark inside footprint; non-pad strip type; project mismatch; no
type; repeat idempotence; rule registration; adaptive selection; coverage and
contract; assistant; JSON; rotated refusal; ambiguous type definitions; wrong
printed type dimension; one mismatch among two occurrences; the same mark in
two projects is kept as two type identities; the review contract exposes both
source and target footprint evidence and the detailed PDF contains the finding.

The fixtures are real PDFs driven through the canonical `extract → index` path
(`tests/_construction_review_8_fixture.py`); no hand-written evidence rows.

### Focused regressions

- CR7 dimension-chain suite: 17 passed.
- Adaptive, detection, rules, contract, assistant, report, CR1 consistency,
  report terminology/honesty: **207 passed, 1 skipped**, with the known
  pre-existing `run_liveness.py: socket` audit failure.
- Version-affected suites after the version bump: **86 passed**.
- Phase 5H/5I frozen-artifact integrity: **4 passed** (after the logged hash
  re-baseline for `constants.py` and the dependent baseline manifest).
- Desktop: `npm run typecheck` passed; `npm run test:layout` **146/146 passed**.
- Isolated full Python suite: started with
  `python tools/run_suite_isolated.py --json ..\snapshots\construction_review_8\suite-isolated.json`.
  At the time of this record, 101 of the collected files had completed; the only
  failure was the known pre-existing `test_detection.py` `run_liveness.py:
  socket` audit baseline, and OCR/installer real-source files reported no
  collected tests in this non-OCR environment. The run was still in progress, so
  no unexecuted file is counted as passing; the JSON is authoritative when it
  completes.

### Real-source checks

- Real 116-sheet fresh R-J2: 6 types, 34 occurrences, 34 consistent, 0 different,
  0 findings.
- Real 116-sheet full detection: existing 38 findings preserved; R-J2 clean.
- Real 44-sheet archive: R-J2 not applicable; existing 1,034 findings preserved.
- Contract `1.46.0`; coverage `1.15.0`; assistant answered; management and
  detailed PDFs built with `REPORT_VERSION` `1.5.20` and contained the
  foundation sentence.

## Native GUI acceptance procedure (NOT VERIFIED here)

1. Use the isolated source app with `BIM_APP_ROOT` and `BIM_ENGINE_DATA_ROOT`
   pointing at a disposable copy of the 116-sheet run; never attach an arbitrary
   browser tab.
2. Select the project and open **Niðurstöður**.
3. Under coverage details verify: `Undirstöðugerðir skilgreindar = 6`,
   `Undirstöður á grunnmynd = 34`, `Samanburðir undirstöðugerðar = 34`,
   `Undirstöður sem samræmast gerð = 34`, no “different” row, and the rejected
   type count 7.
4. Ask the assistant “Hvað fannst í yfirferðinni?” and verify the reply names
   the 34 foundation comparisons and does not say no comparisons were made.
5. Export both report kinds and verify the foundation sentence in each.
6. With a disposable synthetic mismatch run, open the inquiry, verify the type
   and occurrence evidence boxes and the advisory wording.

## Remaining blockers / limitations

1. **Breadth:** no second real producer/category with the required foundation
   type evidence. Gate G is PARTIAL.
2. **No real discrepancy:** the inquiry path is proven synthetically, not found
   in the authorized real sources.
3. **Rotation:** rotated foundation sheets are currently not admitted as named
   plan views; R-J2 refuses them. No rotated success is claimed.
4. **Native GUI:** the Results screen and native Save As were not exercised for
   this slice.
5. **Non-blind evaluation:** the 116 collection is known development material;
   no untouched real family was available.
6. **R-J1 false-negative boundary:** a printed dimension error above the 2 %
   admission tolerance is refused upstream and cannot reach R-J1; the separate
   lower-authority investigation contract is documented but not implemented.
7. **Finding volume:** 1,020 R-E2 rows are 11 underlying duplicate-submission
   groups; presentation grouping is a documented follow-up, no suppression.
8. **CR6 cold OCR cost** is unchanged and out of scope.
9. **V1 scope:** R-J2 is part of the V1 deterministic detection pass; it is not
   wired into the V2 specialist orchestrator, and no V2 run was used for this
   acceptance.

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
foundation type/plan consistency capability, with the breadth and native-GUI
limitations above disclosed. This is not independent review, not a release, and
not a claim that the product now understands arbitrary construction elements.
