# CORE-Q11 — Grid-Axis Evidence Review and Engineering Admission Readiness

**Status:** read-only evidence and qualification increment. No production source,
schema, comparator, comparison admission, finding, Results UI, PDF report,
provider, OCR/VLM, installer or installed-data change.

**Date:** 2026-11-02

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

**Baseline:** branch `review/stage3-source-freeze-2026-10-23`, HEAD
`6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` (CORE-Q10 evidence commit), tree
`b8b0dd90e8b37ae667f472a9f799f1996a96db0a`. The working tree already contained
59 modified/untracked paths from later uncommitted CORE-AI/Results/report work;
they were preserved. No reset, clean, checkout, push, tag, package or
distribution was performed.

**Evidence:** `snapshots/core_q11/`; machine-readable package
`snapshots/core_q11/engineer-review-package.json`.

---

## 1. Scope and final answer

CORE-Q10 established a page-scoped, read-only grid-axis classifier. CORE-Q11 asks
a narrower question:

> Which existing grid-axis classifications have enough independent evidence to
> justify eventual admission as comparable engineering subjects?

The answer is:

- **Classification is reproducible.** A fresh 44-sheet native run reproduces the
  CORE-Q10 classification row-for-row.
- **Seven page-pair relationships are ready for engineer sign-off.** Four are on
  SHEET-010↔012 and three are on SHEET-011↔013; all were source-inspected in this
  increment.
- **356 page-pair relationships require more source evidence.** Their page-level
  classifications are confirmed, but the cross-page grid-system identity, the
  exact page relationship, or the source inspection is missing.
- **28 page-pair relationships are blocked by page-wide unresolved axis
  identity.** SHEET-016 carries an ambiguous axis-identity observation with no
  resolved pair; every relationship involving that page is conservatively
  `AMBIGUOUS_OR_COMPETING_EVIDENCE` because the tool cannot prove the ambiguity
  is unrelated.
- **No relationship is admitted.** The classifier still reports
  `cross_page_identity=not_established`; no engineer has signed off; no
  comparison, finding, subject identity or review decision was created.
- **Ten historical CORE-Q9-selected readings remain unconfirmed.** Eight are
  ambiguous axis identity/geometry, one needs more scale evidence and one is a
  near-tolerance refusal that is not a true inset.
- **Results/PDF are structurally compatible but presentation-incomplete.**
  A grid-span comparison can use the existing generic comparison shape, but
  `grid_span_length` and `grid_axis_span` labels and a grid-axis evidence
  projection do not exist. No schema change is required.

---

## 2. Reused capabilities and their actual status

| Capability | Existing owner | Status |
|---|---|---|
| CORE-Q10 page classifier | `bim_engine/grid_axes.py::classify_page_grid_axes`, `classify_run_grid_axes` | IMPLEMENTED, INTEGRATED into the diagnostic CLI, TESTED by `tests/test_core_q10_grid_axes.py` |
| Canonical axis label parsing | `bim_engine/v2_element_binding.py::canonical_axis_label` | IMPLEMENTED; additive; V2 span parser unchanged |
| Native grid-line geometry | `grid_axes._build_grid_lines` over persisted `page_geometry` / `SpatialIndex` | IMPLEMENTED, TESTED |
| Dimension annotation evidence | `dimension_annotations` rows; `skill_dimension.general_annotation_dimensions` | IMPLEMENTED; grid classification reads it, does not rewrite it |
| PDF source locations | `annotation_key`, `view_key`, text bbox, dimension line, boundaries, axis bboxes | IMPLEMENTED and preserved in the package |
| Scale/orientation validation | `grid_axes` declared-scale, frame and crossing checks | IMPLEMENTED, TESTED |
| Grid-system scoping | `grid_system_id = stable_hash("grid-system-page-v1", run_id, page_uid)` | IMPLEMENTED; explicitly page-scoped |
| Existing subject identity | `native_dimension_comparison` / `skill_dimension.compare_dimension_pairs` | IMPLEMENTED; grid classification does **not** write a subject |
| Existing comparison records | `visual_comparisons` / `native_dimension_comparison.build_comparison_side` | IMPLEMENTED; not used by CORE-Q11 |
| Results evidence presentation | `review_contract` comparison projection | IMPLEMENTED; no grid-specific fields |
| PDF reports | `report_pdf` + `presentation_is` | IMPLEMENTED; no grid-specific labels/projection |
| Cross-page grid identity | none | **MISSING**; this is the admission blocker |
| Grid-span subject adapter | none | **MISSING**; no `grid_span_length` property |
| Grid-axis evidence projection in Results/PDF | none | **MISSING**; only the generic comparison shape exists |

The CORE-Q11 tools reuse the production classifier directly; they do not create a
second extractor, grid parser, subject model or comparator:

- `snapshots/core_q10/tools/classify_run.py` calls
  `grid_axes.classify_run_grid_axes`.
- `snapshots/core_q8/tools/reference_run.py` builds a disposable 44-sheet run
  through the production extract → index → detect path.
- `snapshots/core_q11/tools/build_review_package.py` reads that projection, the
  disposable SQLite database (`mode=ro`) and the preserved CORE-Q9 inventory.
- `snapshots/core_q11/tools/verify_package.py` checks engineering invariants and
  read-only preservation.

---

## 3. Verified baseline and reproduction

### 3.1 Repository truth

- Current HEAD is `6a6af04` (CORE-Q10 evidence), not an earlier Q10
  implementation or Q9 commit.
- Current working-tree contract/report versions are `CONTRACT_VERSION` **1.32.1**
  and `REPORT_VERSION` **1.5.8** (verified from source, not assumed from an
  earlier phase).
- Current classifier/index versions are `GRID_AXIS_CLASSIFICATION_VERSION`
  **1.0.0**, `DIMENSION_ANNOTATION_VERSION` **2.10.0**,
  `SPATIAL_GEOMETRY_VERSION` **2.1.0**, `INDEX_RULE_VERSION` **2.7.4** and schema
  **18**.
- The working tree had 59 pre-existing modified/untracked paths. CORE-Q11 added
  only documentation and `snapshots/core_q11/`; it changed no production source.

### 3.2 Fresh 44-sheet run

A fresh disposable run was produced from the local, non-Git 44-sheet native
collection (`02_17184_NATIVE`) with `snapshots/core_q8/tools/reference_run.py`:

| Metric | Value |
|---|---|
| Pages | 44 |
| Annotations | 2,983 |
| Supported | 1,602 |
| Subject observations | 55 |
| Distinct subject identities | 6 |
| Existing comparisons | 13, all `comparable_equal` |
| Existing findings | 0 |
| Extract / index / detect / total | 4.89 s / 10.25 s / 0.36 s / 15.49 s |

The fresh run used a disposable database under `%TEMP%`; no installed data was
read or written. There were **0 provider requests and 0 OCR/VLM inference
calls**; the run is native-only.

### 3.3 Row-level reconciliation with the preserved CORE-Q9 run

The preserved CORE-Q9 database and the fresh run contain the same 44 source
SHA-256 values (identical set, source manifest digest
`286a464a0a366e710e2edd19ad644960`). Comparing all 1,602 annotation
classification rows after removing run-dependent identity/hash fields:

- rows compared: **1,602**
- rows equal: **1,602**
- only preserved: **0**
- only fresh: **0**

This is recorded in `snapshots/core_q11/data/reconciliation.json`, and the
checked-in sanitised rows in `data/reconciliation-inputs.json` let a reviewer
recompute the comparison without the drawings:
`python snapshots/core_q11/tools/reconcile_runs.py --inputs
snapshots/core_q11/data/reconciliation-inputs.json --out <result>`. The result
proves the current classifier is reproducible and the source evidence was not
stale between the preserved Q9 run and this increment.

---

## 4. Real grid-classification reconciliation

### 4.1 Current classification counts

| Status | Count |
|---|---:|
| `grid_axis_span_confirmed` | 108 |
| `inset_or_face_dimension` | 9 |
| `ambiguous_geometry` | 10 |
| `ambiguous_axis_identity` | 8 |
| `insufficient_scale_evidence` | 1 |
| `non_grid_dimension` | 1,466 |
| **Total** | **1,602** |

The 108 confirmed observations are:

- **98 primary** observations;
- **10 duplicate** chain-level observations of the same page/pair/value;
- **98 unique primary axis pairs**;
- **13 repeated families** after grouping by orientation, border, canonical axis
  pair and printed value.

The 10 duplicate observations are not new identities. They occur on SHEET-009,
SHEET-010, SHEET-012 and SHEET-030 for the A8–A9 and A9–A10 pairs; each repeats a
primary observation on the same sheet and axis pair.

### 4.2 Reconciliation with CORE-Q9

CORE-Q9 selected 108 outermost observations. Current production classification
reconciles them as:

| Result | Count |
|---|---:|
| Confirmed one-to-one | 98 |
| Unconfirmed | 10 |
| Unmatched | 0 |

The 10 unconfirmed readings are:

| Sheet | Axis pair | Printed value | Current status | Readiness |
|---|---|---:|---|---|
| SHEET-016 | A11–A12 | 7580 | `ambiguous_axis_identity` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-017 | A12–A13 | 7580 | `ambiguous_axis_identity` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-017 | A13–A14 | 7400 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-017 | A14–A15 | 8549 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-036 | A8–A9 | 7380 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-036 | A9–A10 | 5820 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-036 | A10–A11 | 7400 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-036 | A11–A12 | 7580 | `ambiguous_geometry` | `AMBIGUOUS_OR_COMPETING_EVIDENCE` |
| SHEET-037 | A9–A10 | 5820 | `insufficient_scale_evidence` | `REQUIRES_MORE_SOURCE_EVIDENCE` |
| SHEET-037 | A8–A9 | 7380 | `inset_or_face_dimension` | `UNSUPPORTED` as a grid span |

The historical statement “108 confirmed observations are all in the Q9-selected
set” is imprecise if “all 108” is read one-to-one: 98 selected rows are confirmed
and 10 confirmed rows are additional duplicate observations on the same
selected page/pair/value. The current package makes that distinction explicit.

### 4.3 Why the ten failed

The refusal reasons are specific:

- **Ambiguous axis identity** on SHEET-016/017: more than one printed axis is
  compatible with a measured endpoint, or the endpoints do not resolve to two
  distinct labels of one family/one border.
- **Ambiguous geometry** on SHEET-017/036: an associated axis label has no unique
  native grid line. The classifier refuses rather than choosing a nearest line.
- **Insufficient scale** on SHEET-037 A9–A10: the printed 5820 value is longer
  than the native 5810.623 mm grid separation by 0.161 %, just outside the 0.1 %
  tolerance.
- **Inset/face** on SHEET-037 A8–A9: the printed 7380 value is shorter than the
  native 7390.792 mm grid separation by 0.146 %.

The last two are **near-tolerance refusals**, not convincing true insets. They
must be re-examined by an engineer; the classifier is conservative and the
tolerance was not weakened. In the readiness table, `UNSUPPORTED` for the 7380
row means “not supported as a confirmed grid span by the current classifier”,
not “proven not to be a grid span”.

---

## 5. Engineer-review evidence package

### 5.1 Seven source-inspected relationships

Four source pages were rendered with the production PyMuPDF path at 110 dpi into
a temporary directory (not committed) and visually inspected:

| Sheet | Source SHA-256 prefix | Visible content |
|---|---|---|
| SHEET-010 | `d4952c160315e823` | foundation plan quadrant 1/4, top axes A8–A12 |
| SHEET-011 | `5f04020a14c202cd` | foundation plan quadrant 2/4, top axes A12–A15 |
| SHEET-012 | `f30ad10ead58bd3f` | foundation plan quadrant 3/4, top axes A8–A12 |
| SHEET-013 | `ebeb0c13304fb6ae` | foundation plan quadrant 4/4, top axes A12–A15 |

All four are the same project and discipline, with distinct printed title-block
drawing identifiers and a shared section/detail context group. The inspection
record is `snapshots/core_q11/data/source-inspection.json`: it separates the
manual readings (axis pair, printed value, visual text, page ROI) from the
classifier cross-check (annotation/view keys), records the source SHA-256 prefix
and the deterministic 110 dpi PNG render SHA-256 for each page, and states
`not_engineer_approved: true`. The render hash is deterministic for the recorded
PyMuPDF version; a different engine version may change the PNG hash and must be
treated as a provenance mismatch until explained. No confidential image is
stored. All seven are
horizontal, top-border, page-scoped grid spans at 1:50. The relevant
relationships are:

| # | Source | Target | Axis pair | Printed mm | Scale | Native grid span mm (source / target) | Relative error (source / target) | Readiness |
|---:|---|---|---|---:|---:|---|---|---|
| 1 | SHEET-010 | SHEET-012 | A8–A9 | 7380 | 1:50 | 7380.792 / 7380.791 | 0.010731 % / 0.010716 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 2 | SHEET-010 | SHEET-012 | A9–A10 | 5820 | 1:50 | 5820.622 / 5820.624 | 0.010693 % / 0.010730 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 3 | SHEET-010 | SHEET-012 | A10–A11 | 7400 | 1:50 | 7400.793 / 7400.793 | 0.010715 % / 0.010715 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 4 | SHEET-010 | SHEET-012 | A11–A12 | 7580 | 1:50 | 7580.812 / 7580.812 | 0.010713 % / 0.010713 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 5 | SHEET-011 | SHEET-013 | A12–A13 | 7580 | 1:50 | 7580.812 / 7580.812 | 0.010713 % / 0.010713 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 6 | SHEET-011 | SHEET-013 | A13–A14 | 7400 | 1:50 | 7400.795 / 7400.794 | 0.010744 % / 0.010729 % | `READY_FOR_ENGINEER_SIGNOFF` |
| 7 | SHEET-011 | SHEET-013 | A14–A15 | 8549 | 1:50 | 8549.892 / 8549.892 | 0.010429 % / 0.010429 % | `READY_FOR_ENGINEER_SIGNOFF` |

Full evidence for each relationship is in
`engineer-review-package.json → relationship_candidates`. Each record contains:

- source/target page and opaque drawing-identity token;
- canonical axis pair, orientation and border;
- printed value, declared scale and scale agreement;
- native grid-line span in points and millimetres, and relative error;
- source/target annotation keys, view keys, dimension line and boundaries;
- axis-label bboxes, line coordinates, extents and segment counts;
- shared-section-context and source-inspection flags;
- the readiness classification and missing-evidence list.

`READY_FOR_ENGINEER_SIGNOFF` means the **evidence package** is ready for a human
engineer. It does not mean that an engineer has approved it, that the cross-page
grid system is admitted, or that a comparison may be created.

### 5.2 Repeated-family summary

| Orientation | Axis pair | Printed mm | Sheets | Scales | Observations (primary / duplicate) | Page pairs | Ready | Ambiguous | Need more evidence |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| H | A8–A9 | 7380 | 10 | 1:50, 1:100 | 14 (10 / 4) | 45 | 1 | 9 | 35 |
| H | A9–A10 | 5820 | 10 | 1:50, 1:100 | 16 (10 / 6) | 45 | 1 | 9 | 35 |
| H | A10–A11 | 7400 | 11 | 1:50, 1:100 | 11 (11 / 0) | 55 | 1 | 10 | 44 |
| H | A11–A12 | 7580 | 10 | 1:50, 1:100 | 10 (10 / 0) | 45 | 1 | 0 | 44 |
| H | A12–A13 | 7580 | 11 | 1:50, 1:100 | 11 (11 / 0) | 55 | 1 | 0 | 54 |
| H | A13–A14 | 7400 | 11 | 1:50, 1:100 | 11 (11 / 0) | 55 | 1 | 0 | 54 |
| H | A14–A15 | 8549 | 11 | 1:50, 1:100 | 11 (11 / 0) | 55 | 1 | 0 | 54 |
| V | A1–A2 | 5500 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| V | A2–A3 | 7345 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| V | A3–A4 | 7345 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| V | A4–A5 | 7345 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| V | A5–A6 | 7345 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| V | A6–A7 | 5500 | 4 | 1:100 | 4 (4 / 0) | 6 | 0 | 0 | 6 |
| **Total** | | | | | **108 (98 / 10)** | **391** | **7** | **28** | **356** |

The vertical families are the same four pages (SHEET-008, SHEET-009, SHEET-030,
SHEET-036) at 1:100. They have no existing comparison relationship and were not
source-inspected in this increment, so all 36 vertical page pairs require more
evidence.

The horizontal families also include 1:100 sheets (SHEET-008/009/030/031/032/
033/034/036/037/038/039/040) alongside the 1:50 inspected pages. A 1:100 and a
1:50 sheet can carry the same physical millimetre value, but the current
classifier proves only each page's own scale; it does not prove that two pages
belong to one grid system. Scale agreement across pages is therefore part of the
missing evidence, not an admitted fact.

### 5.3 Explicit refusals an engineer must see

The 9 inset/face observations are:

| Sheet | Axis pair | Printed mm | Grid span mm | Relative error | Result |
|---|---|---:|---:|---:|---|
| SHEET-008 | A9–A10 | 5670 | 5820.624 | 2.657 % | true inset/face |
| SHEET-008 | A9–A10 | 5670 | 5820.624 | 2.657 % | duplicate observation |
| SHEET-008 | A9–A10 | 5520 | 5820.624 | 5.446 % | true inset/face |
| SHEET-010 | A9–A10 | 5670 | 5820.622 | 2.656 % | true inset/face |
| SHEET-012 | A9–A10 | 5670 | 5820.624 | 2.657 % | true inset/face |
| SHEET-030 | A14–A15 | 8520 | 8549.892 | 0.351 % | inset/face (Q10-recorded) |
| SHEET-030 | A3–A5 | 14290 | 14691.575 | 2.810 % | compound/secondary reading (not source-inspected) |
| SHEET-036 | A14–A15 | 8520 | 8549.892 | 0.351 % | inset/face (Q10-recorded) |
| SHEET-037 | A8–A9 | 7380 | 7390.792 | 0.146 % | **near-tolerance refusal, not clearly an inset** |

The last row is the important new observation. The package does not reclassify
it as confirmed and does not weaken the 0.1 % tolerance; it records that the
current binary “shorter than grid → inset” reason is not sufficient for this row.
The same applies to the SHEET-037 5820 / 5810.623 row at 0.161 %, classified as
`insufficient_scale_evidence`. Both need engineer/source review before any future
admission decision.

The 8 ambiguous-axis-identity and 10 ambiguous-geometry observations are listed
with exact reasons in `adversarial-checks.json` and
`engineer-review-package.json → refusal_observations`. They are not converted
into findings.

---

## 6. Candidate-by-candidate readiness

### 6.1 Readiness definitions used

| Category | Meaning in CORE-Q11 |
|---|---|
| `READY_FOR_ENGINEER_SIGNOFF` | Both sides have confirmed native classifications for the same axis pair/value, the source pages were visually inspected, and the evidence package is complete enough for a human engineer to review the cross-page relationship. **Not admitted.** |
| `REQUIRES_MORE_SOURCE_EVIDENCE` | Classification is confirmed on both sides, but cross-page grid identity, an existing engineering page relationship, or source inspection is missing. |
| `AMBIGUOUS_OR_COMPETING_EVIDENCE` | A page carries an unresolved same-pair reading (ambiguous geometry/identity or unresolved scale), or a page-wide unresolved axis-identity observation that cannot be proven unrelated to the pair. |
| `UNSUPPORTED` | The reading is not a grid-span candidate under the current rules (for example a true inset/face or a different property). |
| `NOT VERIFIED` | No confirmed classification exists on one side, or the candidate was not evaluated. |

### 6.2 Relationship-level result

Of **391** page-pair candidates:

- `READY_FOR_ENGINEER_SIGNOFF`: **7**
- `REQUIRES_MORE_SOURCE_EVIDENCE`: **356**
- `AMBIGUOUS_OR_COMPETING_EVIDENCE`: **28** (every relationship involving
  SHEET-016, which carries an unresolved axis-identity observation with no
  resolved pair)
- `UNSUPPORTED`: **0**
- `NOT VERIFIED`: **0**

The 7 ready pairs are exactly:

- SHEET-010↔012: A8–A9, A9–A10, A10–A11, A11–A12;
- SHEET-011↔013: A12–A13, A13–A14, A14–A15.

### 6.3 Observation-level result

The 28 explicit refusal observations are:

- `AMBIGUOUS_OR_COMPETING_EVIDENCE`: **18** (10 ambiguous geometry + 8 ambiguous
  axis identity);
- `REQUIRES_MORE_SOURCE_EVIDENCE`: **1** (SHEET-037 A9–A10 scale/precision);
- `UNSUPPORTED`: **9** (the inset/face observations, including the SHEET-037
  near-tolerance row).

The 10 CORE-Q9-selected unconfirmed rows have the readiness shown in §4.2.

### 6.4 What is still missing for every ready pair

Even the 7 ready pairs are not comparable yet:

1. **Cross-page grid-system identity** is not established. The classifier's
   `grid_system_id` is page-scoped and `cross_page_identity` is
   `not_established`. The package proves that each page independently has the
   same printed axis labels and an agreeing native grid span; it does not prove
   that the two pages' grid lines are the same engineering grid system.
2. **Engineering sign-off** is absent. A human engineer must confirm that
   SHEET-010↔012 and SHEET-011↔013 are the intended same-grid relationships and
   that the four-quadrant context is correctly understood.
3. **A subject/admission rule** is absent. No persisted subject identity, no
   `grid_span_length` property and no comparison writer were added.

The 356 other pairs additionally lack a source inspection or an existing page
relationship; some may be unrelated building areas that happen to print the same
axis labels and values. The 28 ambiguous pairs are blocked outright because
SHEET-016 cannot prove which axis identity is intended.

---

## 7. Adversarial review results

### 7.1 Existing test coverage

`bim_review_engine/tests/test_core_q10_grid_axes.py` passed **24/24** tests. The
cases map to the required adversarial set:

| Adversarial case | Test |
|---|---|
| Equal repeated grid span | `test_verified_positive_spans_are_confirmed` |
| Different-value same pair | `test_a9_a10_inset_and_nested_chain_are_not_promoted`, `test_a14_a15_face_inset_is_not_promoted`, `test_same_pair_different_values_keep_one_axis_identity` |
| Same short labels in different grid systems | `test_two_grid_systems_with_identical_labels_are_refused` |
| Inset/face reading | two tests above |
| Missing axis label | `test_missing_axis_label_is_non_grid` |
| Competing/multiple candidate lines | `test_multiple_candidate_grid_lines_are_refused` |
| Missing native grid line under a label | `test_label_without_native_grid_line_is_insufficient_scope` |
| Native line without label | `test_native_grid_line_without_label_is_non_grid` |
| Fragmented grid lines | `test_fragmented_grid_lines_are_recovered` |
| Incorrect scale | `test_invalid_declared_scale_is_not_confirmed` |
| Incorrect/rotated orientation | `test_rotated_page_uses_the_display_frame_or_refuses_truthfully` |
| Reversed axis order | `test_reversed_axis_order_the_axis_pair_is_canonical` |
| Duplicate strategies/identities | `test_equal_values_on_different_axis_pairs_have_distinct_identities` |
| Incompatible property | `test_member_dimension_is_not_reclassified_as_grid` |
| OCR-only axis label | `test_ocr_only_axis_labels_are_refused` |
| No writes | `test_classification_never_writes_comparisons_or_findings` |
| Deterministic/storage-order independence | `test_classification_is_deterministic_across_repeated_and_shuffled_storage` |
| Canonical multi-character vocabulary | `test_canonical_multi_character_axis_vocabulary` |
| V2 parser unchanged | `test_v2_declared_span_parser_is_unchanged` |
| Single-letter/numeric grids | `test_single_letter_and_numeric_grids_are_supported` |

### 7.2 Package invariant checks

`snapshots/core_q11/tools/verify_package.py` passed with **0 failures**. It
checked, on the 108 confirmed rows:

- native value, `mm` unit, declared scale and scale agreement;
- two distinct axes of one family on one border;
- two native grid lines and a dimension line crossing both;
- endpoint offsets ≤ 6 pt;
- relative error ≤ 0.1 %;
- `cross_page_identity=not_established`;
- axis-pair identity independent of the measured value (the real A9–A10 rows
  store the reversed `["A10","A9"]` order and canonicalise to one family);
- duplicate role always has a primary on the same sheet/pair;
- inset values shorter than the native grid span;
- 98/10/10/0 Q9 reconciliation;
- confirmed annotation keys persist with `identity_scope=None` and no
  mark association;
- persisted counts unchanged: 13 comparisons, 0 findings, 2,983 annotations;
- all seven ready relationships carry a validated inspection record: matching
  source hash, render hash, ROI, manual reading, annotation key, declared scale
  and shared context; `inspection_validation.errors` is empty;
- no ready relationship exists outside the two inspected page pairs;
- every relationship involving SHEET-016 is `AMBIGUOUS_OR_COMPETING_EVIDENCE`
  (28 relationships);
- the reconciliation tool reproduces **1,602/1,602** equal rows, **0** only-
  preserved, **0** only-fresh, **44** equal source hashes and the checked-in
  `inputs_sha256`.

### 7.3 Fail-closed regression tests

`snapshots/core_q11/tests/test_review_package.py` passed **17/17**. It proves:

- a valid inspection record becomes ready;
- a stale source hash, changed page hash, missing render hash, missing ROI,
  missing annotation key, missing/conflicting manual reading or a declared-scale
  mismatch invalidates the relationship;
- an inspection record without explicit `not_engineer_approved: true` is
  rejected;
- an ambiguous axis-identity row with no resolved pair blocks the whole page;
- an unresolved exact-pair reading blocks only that pair;
- conflicting source/target relationship values become ambiguous;
- a missing inspection record can never become ready;
- a ready relationship without shared context is downgraded;
- reconciliation reproduces equality and detects a changed row.

### 7.4 Stale-source and incompatible-property checks

- Source SHA-256 set is identical between the preserved CORE-Q9 run and the fresh
  run (44 files, same set). No stale-source condition was present.
- All 108 confirmed grid annotations have `identity_scope=None`,
  `mark_association` absent and a view key. They do not collide with the existing
  `marked_element_extent`/`member_transverse_extent` subjects.
- The CORE-Q10 test `test_member_dimension_is_not_reclassified_as_grid` protects
  the existing member-profile property from grid reclassification.

### 7.5 Not weakened

- `GRID_SPAN_VALUE_TOLERANCE` remains **0.001** (0.1 %).
- No nearest-wins fallback was added for ambiguous axes/lines.
- No value was admitted from a text bbox centre, proximity, OCR confidence or a
  “longest/outermost” heuristic alone.
- No comparison, finding or human-review decision was created or modified.

---

## 8. Results and reporting compatibility

### 8.1 What already works

The persisted comparison shape can carry a grid-span claim generically:

- `native_dimension_comparison.build_comparison_side` and the comparison payload
  already carry `element_identifier`, `property_name`, `direction`, `value`,
  `unit`, `comparison_state`, `scope` and deterministic evidence.
- `review_contract` projects comparison items with `element_identifier`,
  `property_name`, `direction`, values and comparison state.
- `report_pdf` renders a comparison row using
  `presentation_is.property_label(property_name)` and the generic state/authority
  labels.
- `deterministic_json` is additive and can carry grid-axis provenance without a
  schema migration.

### 8.2 What is genuinely missing

1. `desktop/src/presentation_is.json → properties` has no
   `grid_span_length` label.
2. `element_types` has no `grid_axis_span` label.
3. `comparison_types` has no grid-specific type; `numeric_measurement` or
   `dimension_consistency` would be a lossy fallback.
4. Neither Results nor the PDF has a grid-axis evidence projection (axis labels,
   line coordinates, border, scale, source view, competing/inset readings).
5. `native_dimension_comparison` has no `grid_span_length` property gate or grid
   adapter; adding one would be a new admission decision, not a presentation
   change.

The first three are additive presentation changes. The fourth is a read-only
evidence projection. The fifth is explicitly **not** authorized by CORE-Q11.

No database schema change is required for any of them.

---

## 9. Regression, runtime and limitations

### 9.1 Tests run

| Suite | Result |
|---|---|
| `tests/test_core_q10_grid_axes.py` | 24 passed |
| Neighbouring CORE-Q1..Q8 + dimension/spatial/tagged suites | 164 passed |
| `tests/test_core_reports_1_consistency.py` | 7 passed |
| `snapshots/core_q11/tests/test_review_package.py` | 17 passed |
| **Total focused** | **212 passed** |

The full single-process Python suite was not run; this increment changed no
production code. The known long-lived CPython native-access limitation remains
outside this increment.

### 9.2 Runtime

| Operation | Time |
|---|---:|
| Fresh 44-sheet extract → index → detect | 15.49 s |
| CORE-Q10 classification of the 44-sheet run | 9.612 s |
| CORE-Q11 package build | 0.383 s |
| CORE-Q11 invariant verification | 0.336 s |
| CORE-Q11 reconciliation from checked-in inputs | 0.381 s |

### 9.3 UI/DevTools

The four inspected source pages were rendered directly with PyMuPDF into a
temporary directory and visually inspected. The inspection record stores the
110 dpi render SHA-256, page ROI, manual readings, source hash and annotation
identity separately from the classifier cross-check. The Tauri/WebView2 Results UI was not
exercised because the grid classifier is not wired to Results and no UI change
was made. No installed/frozen GUI, native Save As, provider, OCR/VLM or packaging
path was exercised. Results/PDF display of a grid-span comparison is therefore
**NOT VERIFIED**.

### 9.4 Remaining limitations

1. **Page-scoped grid system.** No cross-page grid identity is established.
2. **No engineer sign-off.** The 7 ready relationships are ready for review, not
   approved.
3. **Only four source pages inspected.** The other 356 relationships have not
   been visually inspected for grid geometry; 28 are blocked by page-wide
   ambiguity on SHEET-016.
4. **Near-tolerance refusals.** SHEET-037 A8–A9 (0.146 %) and A9–A10 (0.161 %) are
   outside the 0.1 % tolerance. They may be real grid spans with a precision
   issue, or a drawing discrepancy; the classifier cannot decide.
5. **Ten unconfirmed Q9 readings.** Eight are ambiguous axis identity/geometry;
   one is scale/precision; one is a near-tolerance inset refusal.
6. **Scale cohorts.** The same printed millimetre value appears on 1:50 and 1:100
   sheets. Equality of printed mm is not proof of the same physical grid.
7. **Duplicate observations.** 10 confirmed rows are chain-level duplicates, not
   independent evidence.
8. **No subject adapter.** No `grid_span_length` subject, property gate,
   comparison writer or coverage accounting exists.
9. **Presentation gap.** Results/PDF lack grid labels and grid-axis evidence.
10. **Not independently reviewed.** This is a self-review; it is not an
    independent adversarial acceptance.

---

## 10. Documentation maintenance

Updated in this increment:

- `AGENTS.md`: added the CORE-Q11 read-only record, counts, readiness, limits and
  the “do not begin CORE-Q12 automatically” instruction.
- `ARCHITECTURE.md`: added the CORE-Q11 evidence flow, reconciliation, readiness,
  refusal limitation, presentation gap and no-write statement.
- `CHANGELOG.md`: added the CORE-Q11 entry with counts, Q9 reconciliation,
  readiness, near-tolerance limitation, compatibility and verification.
- `snapshots/core_q11/README.md`: documented the inspection-provenance rule, the
  reconciliation tool and inputs, the fail-closed behavior and the new tests.
- `TESTING.md`: added the CORE-Q11 package/provenance/reconciliation test row.
- `CORE_Q11_GRID_AXIS_ENGINEERING_REVIEW_RESULT.md`: updated to the corrected
  7 / 356 / 28 readiness counts and the validated inspection/reconciliation
  evidence.

No production documentation was changed to claim an admitted grid comparison,
a Results grid panel, a PDF grid section or an engineering sign-off. Historical
CORE-Q9/CORE-Q10 records were preserved; the Q10 108-confirmed / seven-named-
negative summary is clarified, not rewritten.

---

## 11. One bounded next implementation recommendation

**CORE-Q12 — read-only cross-page grid-system correspondence evidence.**

The admission blocker is not the per-page classification; it is the absent proof
that two pages' printed axes and native grid lines belong to one engineering grid
system. The next bounded change should add a read-only correspondence projection,
not an admission path.

Suggested scope:

- Add `bim_engine/grid_correspondence.py` (or a function in `grid_axes.py`) with
  `GRID_CORRESPONDENCE_VERSION = "1.0.0"`.
- Reuse `classify_page_grid_axes` for both pages, `canonical_axis_label` for
  identity, the existing `page_geometry`/`SpatialIndex` lines, the existing page
  relationship evidence (`shared_section_reference_context` / drawing
  references), and project/discipline identity.
- For an existing page pair, require the same axis family and border, a
  contiguous overlapping label interval, a value-independent one-to-one axis
  correspondence, scale-normalised spacing agreement within a declared
  tolerance, and no ambiguous/duplicate/missing axis on either side.
- Emit `confirmed`, `refused` or `insufficient` with per-axis correspondence,
  scale-normalised deltas, the page relationship basis and
  `authority=read_only_correspondence_not_admitted`.
- Write no `visual_comparison`, `visual_finding`, subject identity or review row.
- Add synthetic tests for equal grids, identical short labels in different grid
  systems, reversed order, 1:50 vs 1:100, missing/fragmented/competing lines,
  rotation, missing relationship, duplicate labels and stale source.
- Do not add `grid_span_length`, a comparator, a Results panel or a PDF section in
  that slice. Those remain a later, separately authorized admission slice after
  engineer sign-off.

Impact: new read-only module/version and tests; no schema, comparator, contract,
PDF, Results, provider, OCR/VLM, installer or installed-data change. This is the
smallest change that converts the current page-scoped evidence into evidence an
engineer can actually sign off.

---

## Final verdict

The deterministic engineering capability already built by CORE-Q10 is
reproducible and conservative. CORE-Q11 found **7 relationships ready for
engineer sign-off**, **356 relationships that need more source evidence**,
**28 relationships blocked by page-wide ambiguity**, and **no relationship safe
to admit**. The package does not increase comparison
counts at the expense of engineering correctness.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

Caveat: this is a self-review. It is not independent adversarial acceptance,
human engineering sign-off, production certification or authorization to create
grid-span comparisons.
