# CONSTRUCTION REVIEW-24 — IMPLEMENTATION, BENCHMARK AND TESTING

Date: 2026-11-10
Status: source only, uncommitted, unreleased, not independently reviewed.

## 1. Production change

One production admission correction in
`bim_review_engine/bim_engine/native_dimension_comparison.py`:

- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.19.0 → **1.20.0**.
- New constant
  `CROSS_DRAWING_REVISION_BASIS =
  "different_sheet_identifiers_explicit_cross_drawing_reference"`.
- New helper `_cross_drawing_revision_evidence()` — the gate described in
  `CONSTRUCTION_REVIEW_24_CORRESPONDENCE_GAP.md`.
- New helper `_orient_cross_drawing_revision()` — orients the evidence to the
  comparator's actual source/target side order; never guesses an unverified
  orientation.
- The existing `REVISION_MISMATCH` branch now tries the bounded cross-drawing
  exemption before the CORE 3B same-base revision path. The shared-section
  exemption and the CORE 3B path are unchanged.
- `_comparison_record()` gains `cross_drawing_revision` and persists
  `revision_basis` and `cross_drawing_revision` in the existing
  `deterministic_json`; no schema change.
- `_enrich_candidate()` copies `revision_basis`, `cross_drawing_reference` and
  `cross_drawing_revision` into the persisted visual finding's
  `comparison_json`, so the human review item carries the same provenance as the
  comparison row.
- Equal and different records use a truthful cross-drawing reason string that
  explicitly says it is not a revision claim.

`bim_review_engine/bim_engine/review_contract.py`:

- `CONTRACT_VERSION` 1.54.1 → **1.55.0**.
- Comparison items expose `revision_basis` and `cross_drawing_revision`.

No comparator, evidence-store, finding-generation, schema, provider, OCR/VLM,
scheduler, bridge, installer, report or installed-data change. The existing
comparison/finding lifecycle and issue grouping are reused.

## 2. Tests added

`bim_review_engine/tests/test_construction_review_24_cross_drawing_revision.py`
(14 tests) uses the production extract → index → detect path and direct gate
tests:

- same revision + printed reference is unchanged;
- distinct drawings with different revisions are admitted;
- persisted/contract cross-drawing evidence and no revision claim;
- changed value reaches the existing advisory inquiry path;
- no reference produces no comparison;
- same printed base is never admitted by the cross-drawing path;
- project mismatch is refused without cross-drawing evidence;
- different mark produces no comparison;
- unrelated equal value does not add a second comparison;
- ambiguous revision is refused;
- same printed base gate returns no evidence;
- non-native revision evidence returns no evidence;
- bare/manual reference type returns no evidence;
- reference to a third page returns no evidence;
- positive gate evidence has the expected basis and revisions.

All 14 pass.

## 3. Focused regression

| Suite | Result |
|---|---|
| CR24 new tests | 14 passed |
| general-annotation, CR20, CORE-Q5, Q6, Q7, Stage 4B-P1 | 77 passed |
| contracts, reports, assistant, CR22, CR23, reporting | 138 passed, 1 skipped |
| Rust unit tests | 179 passed, 1 ignored |
| Rust integration | 3 passed |
| frontend typecheck | passed |
| frontend layout contract | 146/146 passed |
| frontend analysis / copy / assistant-context | passed |
| packaging `release_publish`, `qualification`, `toolchain` | passed |
| packaging `workspace_paths` | 1 pre-existing environment failure (`Yfirferð teikninga númera snúa` stale sibling); recorded, not caused by CR24 |
| full isolated Python suite | see §8 |

## 4. Controlled clinic benchmark

The benchmark is described in
`CONSTRUCTION_REVIEW_24_SOURCE_ACQUISITION.md`. It is **model-derived
controlled**, not professional. Results are in
`snapshots/construction_review_24/clinic-benchmark-results.json`.

### Equal and changed cross-drawing subject

| Variant | K1 source/target | Outcome | Finding |
|---|---:|---|---|
| `equal` | 204 / 204 | `comparable_equal`, `revision_basis` set | none |
| `changed` | 204 / 190 (orientation may swap) | `comparable_different`, `revision_basis` set | 1 visual `conflicting_dimension` inquiry, `unreviewed` |
| `different_mark` | K2 / K1 | no K1 comparison | none |
| `unrelated_equal` | K1 204 / K1 204 plus Z9 204 | exactly one K1 comparison | none |
| `no_reference` | K1 / K1 | no K1 comparison | none |
| `same_base` | same printed A-101 on both | no cross-drawing K1 comparison; 2 administrative identity findings | not a design finding |
| `wrong_project` | 204 / 204, projects differ | `not_comparable` refusal | none |

Every variant also produces the three model-derived section-level comparisons
(`ST1`, `ST2`, `ST3` at 0, 4.570 and 9.250 m). These are the existing
project-property consistency path, not CR24. They demonstrate that the acquired
architectural/structural storeys produce real cross-discipline level checks.

### Discrepancy sensitivity

The `changed` variant keeps the same subject identity (printed mark `K1`,
`marked_element_extent`, horizontal) and changes only the architectural printed
value. The comparison reaches the existing comparator, is persisted as
`comparable_different`, and creates one advisory `conflicting_dimension` inquiry.
It is **not** a confirmed design defect, not a physical-instance claim and not a
revision claim. The finding title/summary and the assistant say it requires human
review.

### False associations and missed eligible relationships

- False associations introduced by CR24 on the controlled set: **0**.
- The different-mark, unrelated-equal, no-reference, same-base and
  wrong-project controls produced no cross-drawing K1 comparison.
- Missed eligible relationship in the controlled positive cases: **0**.
- The real 44-sheet set produced **0** new cross-drawing admissions; no new
  comparison or finding was introduced.

## 5. Real professional regression

| Collection | Before | After CR24 |
|---|---|---|
| Real 44-sheet structural V1 pass | 13 type-level + 5 grid = 18 equal | 18 equal (13 + 5), 0 different, 0 cross-drawing, 0 new findings |
| Real WCU imperial | 1,073 annotations / 244 supported / 0 comparisons | unchanged; 0 comparisons |
| Real Icelandic mixed | 252 annotations / 43 supported / 0 comparisons | unchanged; 0 comparisons |

The real 44-sheet pass was run on a disposable copy of the preserved
`cr23_44copy` database; the original was not opened for writing. The V1 version
bump creates new rows and leaves the older rows as history; the new pass itself is
18 current V1 comparisons. The preserved V2 rows were not rewritten. Evidence:
`snapshots/construction_review_24/real-regression.json` records the current-pass
rows by state/scope: 13 `type_level` + 5 `cross_page_grid_system`, 0
cross-drawing, 0 new findings; WCU and Icelandic are index-compatible and produce
0 new-pass rows.

The WCU and Icelandic runs are not used to claim cross-drawing generalization:
they contain no pair that meets the new gates.

## 6. Full-product boundary

On the `changed` clinic run:

- `build_review_contract` reports **4 current comparisons / 3 distinct claims**:
  1 type-level cross-drawing different + 3 project-scoped equal level checks.
- The cross-drawing item carries `revision_basis` and
  `cross_drawing_revision` (both identifiers, both revisions, project, edge type,
  reference type, no physical-instance/value/revision claim).
- The persisted visual finding's own `comparison_json` also carries
  `revision_basis`, `cross_drawing_reference` and the same
  `cross_drawing_revision` payload. The exact changed inquiry is recorded in
  `snapshots/construction_review_24/clinic-finding-evidence.json`; it is
  `conflicting_dimension` / `inquiry` / `unreviewed`, with 190 on A-101 and 204 on
  S-101.
- The management PDF is 5 pages and the detailed PDF is 9 pages; the detailed
  report contains `K1`, `204`, `190`, `A-101` and `S-101`; the management report
  is concise by design and does not print the raw comparison values.
- The deterministic assistant answers three supported questions truthfully:
  - 4 comparisons (3 equal, 1 different);
  - the different item is a mechanical advisory suggestion requiring review, not
    a confirmed design defect;
  - 1 finding in the current review state.

Evidence: `snapshots/construction_review_24/clinic-product-verification.json`.
The actual Tauri/WebView2 GUI, native Save As and the installed/frozen shell were
**not** exercised for CR24. Those claims remain NOT VERIFIED.

## 7. Performance

The five-page clinic variants completed in approximately:

- extract 0.055–0.090 s;
- index 0.072–0.120 s;
- detect 0.040–0.068 s.

The new gate is called only on a revision mismatch and operates on the already
persisted contexts, observations and relationship edges; it performs no new I/O,
model call, OCR inference or geometry pass. The real 44-sheet V1 comparison pass
retained its 18 comparisons with no additional cross-drawing work. Memory was not
separately measured.

## 8. Full isolated Python suite

The full suite is run with
`bim_review_engine/tools/run_suite_isolated.py` (one file per fresh process) to
avoid the known long-lived CPython access-violation risk. Result:
`snapshots/construction_review_24/suite-isolated.json`.

**Final result (282 files): 3,343 passed, 15 skipped, 4 failed, 0 errors,
0 crashed files, 0 timeouts, 2,208.0 s.** The four failures are the documented
historical baselines:

- `test_detection.py::test_package_has_no_network_or_ai_imports` — the known
  `run_liveness.py: socket` audit baseline;
- `test_real_drawing_verkis_regression.py::test_merged_ocr_verkis_label_recovers_project_metadata`
  and `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` — the two known
  OCR title-block identity baselines;
- `test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
  — the known Stage 4B2R coverage expectation.

The CR24 test file passed 14/14 in the same run. `test_phase7_benchmark` passed
in this run (CR23 recorded it as a timing baseline); no new failure was
introduced by CR24. The runner's JSON is
`snapshots/construction_review_24/suite-isolated.json`.

## 9. Known limits

- Model-derived controlled drawings are not professional drawing generalization.
- The architectural column enclosure is a synthetic representation of the
  structural column.
- The clinic title-block project number is a declared synthetic common number;
  the source models have different/placeholder project identities.
- MEP models were acquired but not used for a comparison.
- Cross-discipline grid-system correspondence remains deliberate-refused by
  CORE-Q12; CR24 does not weaken it.
- Physical-instance identity across disciplines remains not established.
- Native GUI, native Save As, installed/frozen acceptance, stop/resume and clean
  installation remain NOT VERIFIED.
- The packaging `workspace_paths` failure is a pre-existing environment artifact
  (the accented `snúa` sibling), not a CR24 assertion failure.
- The unresolved long-lived CPython access violation is not fixed; the isolated
  per-file suite is not a single-process suite pass.
- The isolated suite's four failures are documented historical baselines, not
  CR24 failures: the `run_liveness.py: socket` audit, the two OCR title-block
  identity tests and the Stage 4B2R coverage expectation. The single-process
  suite was not run.
