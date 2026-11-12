# CONSTRUCTION REVIEW-25 — Implementation and Testing

Status: source only, uncommitted, unreleased, not pushed and not independently
reviewed.

## Production change

`bim_review_engine/bim_engine/native_dimension_comparison.py`

- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.20.0 → **1.21.0**.
- `_cross_drawing_revision_evidence(..., subject_local_admitted)` now refuses
  unless the caller has admitted the exact `(subject, page-pair)` through the
  existing CORE-Q5 view-reference binding.
- Added `CROSS_DRAWING_RELATIONSHIP_AUTHORITY =
  "subject_local_admitted_view_reference"` and
  `CROSS_DRAWING_REFUSAL_SUBJECT_LOCAL_UNPROVEN`.
- The evidence records `relationship_authority`, `revision_claim=false` and
  `revision_semantics="independent_drawing_revision_histories_no_order"` in
  addition to the existing order/instance/value flags.
- A page-level reference that would otherwise pass every other gate is refused
  with `cross_drawing_subject_local_reference_unproven` instead of a generic
  revision mismatch. The page relationship remains available as provenance.
- The CORE 3B same-base proof and every comparator/candidate/geometry rule are
  untouched.

`bim_review_engine/bim_engine/review_contract.py`

- `CONTRACT_VERSION` 1.55.0 → **1.56.0**; the existing `revision_pair_refusal`
  projection already carries the precise reasons.

`bim_review_engine/bim_engine/report_pdf.py`

- `REPORT_VERSION` 1.5.29 → **1.5.30**.
- Both report kinds state the new refusal reason in Icelandic and explain that a
  page-level printed reference alone is not subject identity and cannot admit a
  comparison.

`desktop/src/i18n.ts`, `desktop/src/views/nidurstodur.ts`

- The comparison detail shows an explicit Icelandic warning for the new reason
  and exposes `revision_pair_refusal` in the expanded technical record. No
  engineering authority or new frontend action was added.

## Tests

New `bim_review_engine/tests/test_construction_review_25_subject_local_correlation.py`
(9 tests):

- subject-local equal across independent revisions (admitted, type-level, no
  instance claim);
- subject-local changed value → one advisory inquiry;
- page note + target subject outside the referenced view → refused with the
  precise reason and no finding;
- callout to another view → refused;
- equal value, different mark → no pair;
- missing reference → no pair;
- ambiguous target view → refused;
- repeat detection keeps one current claim and zero duplicates;
- the declared scene ground truth is explicit.

`test_construction_review_24_cross_drawing_revision.py` was **reclassified, not
weakened**: the two former page-note positives now assert the CR25 refusal and
the precise reason, the direct helper tests pass `subject_local_admitted=True`
for the other gates, and a new direct test proves the default refusal. The
same-revision CR20 path and every negative control remain covered.

Neighbouring suites that assert the version were updated:
`test_core_q5_cross_drawing_binding.py`, `test_core_q6_view_reference_consistency.py`,
`test_core_q7_comparison_relationship_truth.py`, `test_stage4b_p1_provenance.py`.
Report version assertions in `test_construction_review_8_foundation.py` and
`test_core_reports_1_consistency.py` were updated to 1.5.30.

## Focused verification (VERIFIED AT RUNTIME)

| Suite | Result |
|---|---|
| CR24 + CR25 + Q5 + Q6 + Q7 + Stage 4B-P1 | 79 passed |
| CR1 grid, CR2, CR3, CR8, CR9, CR20, CR23, reports, assistant | passed |
| CR17/CR18/CR19, Q10/Q12, CORE 3A/3B and dimension suites (via isolated full suite) | passed |
| `test_detection` / real-Verkis / Stage 4B2R | four documented historical failures only |
| Full isolated per-file Python suite | **283 files, 3,353 passed, 15 skipped, 4 failed, 0 crashes, 0 timeouts, 2,399.0 s** |
| Rust | **179 unit + 3 integration passed, 1 ignored** |
| Frontend | typecheck, 146/146 layout, analysis status 5 states, copy contract 11 exact strings, assistant context |
| Packaging | `release_publish`, `qualification`, `toolchain` pass; `workspace_paths` has one environment-only failure (see below) |

Known historical failures, exactly classified:

1. `test_detection.py::test_package_has_no_network_or_ai_imports` — the existing
   package-import audit.
2. `test_real_drawing_verkis_regression.py` — the two pre-existing OCR
   title-block identity cases.
3. `test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
   — the documented Stage 4B2R coverage expectation.

No new CR25 failure was found. Tests were not weakened to obtain a pass.

## Packaging guard investigation

`desktop/packaging/workspace_paths.tests.ps1` fails one assertion:

```
FAIL: pinned stale list matches real sibling 'Yfirferð teikninga númera snúa'
ok:   refuses real sibling 'Yfirferð teikninga númera snúa'
```

Classification: **environmental, not a product safety defect**. A third
accented sibling directory (`…snúa`, created outside this slice) sits beside the
canonical repository and the two pinned stale names. The guard still refuses it
(the `ok: refuses` line), so no build can proceed from it; only the test's
"every real sibling is in the pinned list" assertion fails. Cleaning or deleting
the sibling was not authorized and was not done. The CR25 source work is not
blocked; a release build remains gated until the sibling is archived/removed by
the owner or the guard's pinned list is deliberately extended.

## Performance

The correction is admission-only: it performs no new extraction, all-pairs
matching or provider/OCR work. The preserved 44-sheet detect-only measurement
completed with the same 18 new comparison rows (13 type-level + 5 grid) and the
same 4 findings. No measurable runtime regression was observed in the focused
runs.
