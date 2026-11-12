# CONSTRUCTION REVIEW-3 — Acceptance

**Date:** 2026-11-08
**Scope:** one bounded non-grid capability — project-scoped explicit-property
consistency, including printed project identity coherence and native tagged-level /
concrete-cover comparison.
**Review status:** self-assessed; **not** independently reviewed or certified.

---

## Gate A — Product breadth

**PASS (bounded).** The slice adds a non-grid drawing-set capability:

- documentary printed-project-number coherence across a coherent drawing series;
- cross-sheet comparison of explicit native tagged levels and concrete-cover
  declarations inside a resolved project scope.

It does not add or optimise a grid comparison. The existing grid work is preserved
as a regression baseline.

## Gate B — Engineering usefulness

**PASS (bounded, with one real documentary outcome and one newly completed
engineering check).**

- Real 44-sheet set: 4 new advisory `conflicting_project_identity` inquiries for
  `C50.001`, `C50.101`, `C50.102`, `C50.103` (printed project `03076` vs the `C50`
  series majority `17184`), plus the existing R-H1 inquiry preserved.
- Real 116-sheet set: a previously unavailable normal-offline V1 check executes on
  **20 explicit printed property identities**, **775 native readings**, and
  completes **20 equal comparisons** (12 level + 8 cover), 0 different, 0 findings.
- A different-value result is proven with real production-pipeline PDFs and
  persisted as an advisory inquiry, not a confirmed defect.

The real collections contained no different-value property pair, so real-world
discrepancy discovery is **not demonstrated**; the check's real-world agreement
value is demonstrated.

## Gate C — Correctness

**PASS.**

- Project identity is established only from a native printed title-block field and
  a single distinct value per page; OCR/fused/filename-only authority is refused.
- A minority project number requires a strict majority in the same drawing series;
  a 1:1 tie or two-page disagreement is refused (`project_identity_unresolved`).
- Pages with a conflicting/unresolved project identity are excluded from the
  property comparison; they are never mixed with another project.
- Correspondence uses the printed property identity, not the compared value.
- A same-page value conflict is a separate inquiry and is excluded from cross-sheet
  comparison.
- No physical-instance identity is claimed. The payload explicitly records
  `physical_instance_identity=false` and `printed_value_used_for_identity=false`.
- No finding is manufactured for a zero-difference collection.

## Gate D — Bulk behavior

**PASS.** The new pass runs inside the normal `Detect -> V1 comparison` path on a
real 116-file/116-page project folder. No manual pair selection, filename knowledge
or per-project configuration was used. The 116-page run completed the pass in the
same detect stage (3.93 s including the existing V1 comparison); total
extract+index+plan+detect+contract was 63.24 s.

## Gate E — Adaptive applicability

**PASS.** The adaptive plan selects the capability by evidence:

| Check | 44-sheet | 116-sheet |
|---|---:|---:|
| `v1_project_identity_coherence` eligible | 44 / 44 | 116 / 116 |
| `v1_project_property_consistency` eligible | 0 / 44 | 111 / 116 |
| Pages with explicit property evidence | 0 | 111 |

The property comparison is not applied indiscriminately to every sheet; it is not
applicable where the native printed identity evidence is absent. The documentary
identity check remains available on identified pages.

## Gate F — Production integration

**PASS (source path).**

- Persisted through the existing `visual_comparisons` / `visual_findings` tables.
- Exposed in the review contract as `native_dimension_comparison`
  `project_property_*` fields.
- Detailed PDF coverage rows and a management narrative sentence; new category
  labels are Icelandic.
- Deterministic assistant comparison counts name the project-scoped explicit
  properties and their type-level scope; limitation answers name the new gap in
  Icelandic; evidence links point at the persisted comparisons.
- Results types and “why” rows are wired; desktop typecheck and 146/146 layout
  contracts pass.

**Not verified:** the actual native Tauri/WebView2 Results screen was not exercised
in this slice; no native Save As, installed/frozen GUI or release build was tested.

## Gate G — Preservation

**PASS.**

- The unchanged comparator is reused.
- The 44-sheet reference still produces **13 equal type-level comparisons** and
  the stored R-H1 inquiry.
- The preserved CR2 full-review database still carries its 13 type-level and 5
  grid comparisons; the new pass did not remove them.
- No schema/migration, provider/consent, OCR model, VLM, scheduler, installer or
  installed-data change.
- MAIN 0.9.5, PILOT 0.5.3, the USB artifacts and installed user databases were not
  touched.

## Gate H — Generalization evidence

**PARTIAL.**

- Reusable implementation: yes — the same pass handles two explicit property
  classes (levels and cover), arbitrary project numbers and drawing-series formats,
  and refuses unresolved identity.
- Genuine cross-family validation: the documentary check is exercised on the real
  44-sheet family; the property comparison is exercised on the real 116-sheet
  structural family. There is no second real property family and no
  cross-discipline (plumbing/HVAC/electrical) evidence.
- Blind validation: none. Both collections are known development material.
- Different-value real-world prevalence: not established.

This is not broad construction engineering generalization.

---

## Automated verification

- New tests: `tests/test_construction_review_3_project_property.py` — 7 passed.
  They cover equal/different level and cover values, same-page conflict, minority
  project identity and exclusion, 1:1 tie refusal, production-pass persistence,
  review-contract exposure, and adaptive selection.
- Focused regressions: 215 passed / 2 skipped across CR1, CR2, CR3, adaptive
  analysis, CORE-Q12, Q5, Q6, Q7, report consistency, assistant and Stage 4B-P1.
- Affected-comparison regression: 120 passed and one **pre-existing** failure
  across Stage 4B2, Stage 4B2R, CORE 3B, CORE 3AF and CORE 3BP. The pre-existing
  failure is `test_inapplicable_pairs_do_not_downgrade_completed_coverage`: its
  synthetic pages have no printed discipline, so the pre-existing adaptive-plan
  limitation downgrades `analysis_coverage.overall_status` to
  `partially_analyzed`. This was reproduced with the CR3 pass disabled and is not
  caused by this slice.
- Desktop: `npm run typecheck` pass; `npm run test:layout` 146/146 pass.
- Full Python suite after the test scoping: **3,143 passed / 22 skipped / 4
  failed** (15 min 9 s). The four failures are pre-existing and proven unrelated:
  - `run_liveness.py: socket` (known baseline audit failure);
  - two OCR title-block identity cases (`test_real_drawing_verkis_regression.py`);
  - `test_inapplicable_pairs_do_not_downgrade_completed_coverage`, whose
    synthetic pages have no printed discipline. Its `partially_analyzed` status
    was reproduced with the CR3 pass disabled and comes from the pre-existing
    adaptive-plan limitation, not from this slice.
  The first run had 17 failures; 13 were tests that counted every comparison in a
  run and now also see the additive project-property comparison. They were scoped
  to their own subject (`revision_pair`, `scope=type_level`, or a pipeline filter),
  not weakened; the affected group then passed 120/121 (the one exception is the
  pre-existing coverage failure above).

### Test scoping note

The new pass persists a legitimate additional comparison in the same native
comparison container. Existing acceptance tests for CORE 3B, CORE 3AF, CORE 3BP
and Stage 4B2/4B2R assert the count of **their own** comparison class. They now
select that class explicitly instead of assuming the container has no other
comparison. Their equality/different/refusal/provenance assertions are unchanged.

## Final classification

| Dimension | Result |
|---|---|
| Implementation gates | **PASSED — READY FOR ADVERSARIAL REVIEW** |
| Bounded project-property / project-identity scope | **ACCEPTABLE** |
| Broad construction drawing-set generalization | **PARTIAL** |
| Native installed UI / release | **NOT VERIFIED** |
| Independent review | **NOT PERFORMED** |

`IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW`
