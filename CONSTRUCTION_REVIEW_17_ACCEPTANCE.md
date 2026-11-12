# CONSTRUCTION REVIEW-17 — ACCEPTANCE

Date: 2026-11-09
Status: implemented in source, **uncommitted, unreleased, not independently reviewed**

## Gate verdicts

**A — Source recovery: ACCEPTABLE.** Canonical root, branch and HEAD confirmed;
external checkpoint `cr17-source-checkpoint-20261109T2005Z` with a SHA-256 manifest
(5,074 files). No reset/stash/stage/commit/push/tag/installer/release; MAIN, PILOT,
USB and installed databases untouched. Evaluation used disposable DB copies.

**B — CR16 evidence truth: ACCEPTABLE.** 244 supported = 178 none/D + 16 none/C +
10 ambiguous/D + 1 ambiguous/C + 38 associated/D + 1 associated/E. 39 associations
= 38 D + 1 E. All 244 have `comparison_eligible = 0`.

**C — Independent geometric association: ACCEPTABLE.** The feature subject is
built from boundary coordinates and native strokes; the printed value is absent
from the identity. Adversarial distractor and two-value tests pass. Limitation: the
upstream candidate-line choice still uses the value; the new check is independent
given that choice.

**D — Building-element understanding: PARTIAL.** A value-independent *geometric
subject* and property (`feature_to_feature_spacing`) are independently qualified on
real drawings (132 admitted). No building-element class (wall/opening/duct) is
claimed or proven; that remains unimplemented by design.

**E — Engineering correctness: ACCEPTABLE.** 0 comparisons and 0 findings written
by feature subjects; 132/132 admitted rows are scale-consistent with exact boundary
anchors; competing/missing evidence refused; withheld reasons persisted.

**F — False-negative awareness: ACCEPTABLE.** 72 withheld candidates measured with
explicit reasons; 17 of them are stage-C rows that cannot be admitted.

**G — Technical improvement: ACCEPTABLE.** Subject-grounded supported rows
39 → 171 (16.0 % → 70.1 %) on WCU, 0 new false associations observed, 0 new
comparisons/findings.

**H — Engineering usefulness: ACCEPTABLE (equal checks).** 8 real imperial R-J1
chains complete consistently on WCU and 2 on the metric corpus; no real discrepancy
was found. The feature-span advance itself creates no comparison and is reported as
a prerequisite.

**I — Generalization: PARTIAL.** The same method is exercised on imperial (WCU) and
metric (case-USK24030047), horizontal and vertical, multiple scales. No independent
untouched professional project or different producer was available; evaluation is
non-blind.

**J — Performance: ACCEPTABLE.** Shared spatial index per page; WCU re-index
55.14 s, detect 0.66 s; no all-pairs comparison.

**K — Professional integration: PARTIAL.** Coverage, review contract, both PDFs
and the deterministic assistant consume the same coverage; the Results row and
i18n were updated; the feature subject is backend evidence. The native
Tauri/WebView2 GUI was **not** re-exercised on this exact final tree, so the
Results-row rendering is typechecked (146/146 layout, typecheck clean) but not
visually accepted in this slice.

**L — Regression: ACCEPTABLE.** See test results below; only the four documented
historical baselines remain.

**M — Documentation: ACCEPTABLE.** This record set plus AGENTS/ARCHITECTURE/README/
TESTING/CHANGELOG updated and re-read; UTF-8 without BOM verified.

**N — Release protection: ACCEPTABLE.** No commit, push, tag, installer,
distribution or installed-data modification.

## Separate verdicts

1. **Geometry association reliability: ACCEPTABLE** (132/132 audited anchors exact;
   0 observed false associations; explicit refusals).
2. **Building-element subject intelligence: PARTIAL** (geometric subject only; no
   element class).
3. **Real engineering-analysis advancement: ACCEPTABLE** (8 real imperial chains +
   2 metric chains complete; equal, no discrepancy found).
4. **Cross-project generalization: PARTIAL** (metric + imperial, horizontal +
   vertical, multiple scales; no independent untouched holdout).
5. **Product integration/preservation: PARTIAL** (backend + contract + PDF +
   assistant verified; native GUI rendering of the new row not re-exercised).

## Test results (after the last code edit)

- New CR17 production-path suite: **11 passed**
  (`tests/test_construction_review_17_feature_span.py`).
- Focused regression: measurement subject, grid, Q10/Q12, dimension annotations,
  CR7 chain, CR12 opening independence, CR1/CR3/CR8/CR9/CR10/CR11: **all passing**.
- Version/contract pins updated for the intentional bumps; CORE-Q4 and AE-2A helper
  scoping updated to the new subject class without weakening the original
  assertions.
- Phase 5H/5I: re-baselined through the logged generators; **49 passed**.
- Frontend: `npm run typecheck` clean; `test:layout` **146/146**; `test:analysis`,
  `test:analysis-copy`, `test:assistant-context` pass.
- Rust: **177 unit + 3 integration passed, 1 ignored**.
- Packaging guards: workspace-paths, release-publish, qualification and toolchain
  scenarios pass (one environment symlink skip).
- Isolated full Python suite (one fresh process per file): **275 files, 3,274
  passed, 14 skipped, 5 failed, 0 errors, 0 crashes, 0 timeouts**. The 5 failures
  are the four documented historical baselines (the `run_liveness.py: socket` audit
  and two OCR title-block identity tests and the Stage 4B2R coverage expectation)
  plus the Phase 5H/5I hash that was then re-baselined through the logged mechanism
  (that file now passes 49/49). No new failure category was introduced.
- The single-process full suite was not run (the known CPython access-violation
  limitation is unchanged and is not claimed fixed).
- Native Tauri/WebView2 GUI and native Save As were not re-exercised for this exact
  tree; they remain **NOT VERIFIED** for CR17.

## Known limitations

- The feature subject is a **geometric** subject, not a building-element identity.
- A feature line may be a leader or a short collinear segment; the class is not
  asserted.
- The upstream candidate-line selection still uses the printed value.
- Cross-view/cross-page feature correspondence is not established.
- 72 feature candidates were conservatively withheld.
- Evaluation is non-blind; no independent untouched professional holdout exists.

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

The bounded subject-binding advance is implemented and evidenced; the
building-element-class and independent-holdout gates remain PARTIAL by their own
definitions, not hidden.
