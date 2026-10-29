# Engineering association and cross-drawing comparison — implementation result

Date: 2026-10-29
Scope: `ENGINEERING_VISUAL_ANALYSIS_NEXT_STEP.md`
Status: implemented in source; unreleased, not pushed and not independently reviewed.
No installer was built and nothing was installed during this task.

## 1. Verdict

**B — PARTIAL ENGINEERING IMPROVEMENT; SPECIFIC CASES REMAIN**

The extraction defect is corrected on the real 17184 set, a deterministic
annotation→subject adapter now exists inside the existing comparator, and the
complete evidence chain (both drawings → comparison → finding → both PDF
locations) works on a controlled derivative of real sheets. The original 17184
collection still produces **zero genuine cross-drawing comparisons**, and the
exact reason is now measured rather than hidden: no related page pair in the
existing 108-pair graph shares a mark-associated admitted reading.

## 2. Exact source changes

| File | Functions / constants | Change |
|---|---|---|
| `bim_engine/dimension_annotations.py` | `NATIVE_ANNOTATION_MIN_SIZE_PT`, `NATIVE_ANNOTATION_MAX_SIZE_PT`, `classify_page_role`, `_mark_labels`, `_mark_association`, `detect_dimension_annotations`, `DIMENSION_ANNOTATION_VERSION` | Replaced the hard `4.0 <= size < 10.0` gate with the named 4.0–14.0 band; recorded schedule/notes page role; added conservative printed-element-mark association and an ambiguity guard. |
| `bim_engine/indexing.py` | annotation detection call | Passes the resolved drawing title so schedule/notes sheets are classified. |
| `bim_engine/skill_dimension.py` | `DIM_BASIS_NATIVE_GENERAL_ANNOTATION`, `general_annotation_dimensions`, `build_dimension_candidate` | Added a value adapter from persisted admitted annotations to the existing `DimensionObservation`/`compare_dimension_pairs` contract; annotated the candidate authority and reviewer text. No second comparator. |
| `bim_engine/native_dimension_comparison.py` | `_admitted_observations`, `_general_annotation_subjects`, `_comparison_record`, `_enrich_candidate`, `NativeComparisonReport`, `NATIVE_DIMENSION_COMPARISON_VERSION` | General annotations can enter the existing V1 pass as type-level advisory subjects; related page pairs are required; comparison records distinguish `v1_general_annotation`; report exposes related-pair counts and a missing-subject reason. Version 1.9.0. |
| `bim_engine/detection.py` | coverage assembly and status | A completed comparison pass with related page pairs but zero comparable subjects is not reported as complete engineering coverage; an explicit Icelandic limitation is emitted. |
| `bim_engine/review_contract.py` | coverage projection, `CONTRACT_VERSION` | Projects the truthful gap reason and related-pair counts; version 1.25.0. |
| `bim_engine/specialist_planning.py` | `_non_comparable_questions` | Each mandatory question now names the drawing identifier, sheet and recorded source locations, and states what evidence would resolve it. |
| `bim_engine/drawing_evidence.py` | `build_visual_finding_evidence`, `_comparison_anchor_side` | Builds a real target evidence anchor from the recorded target page/coordinates instead of a sheet-only reference. |
| `bim_engine/report_pdf.py` | comparison evidence rendering, `REPORT_VERSION` | Renders **both** comparison sides; version 1.5.6. |

Schema is unchanged (v18). `INDEX_RULE_VERSION` remains 2.6.0. No provider,
OCR engine, scheduler, bridge, Tauri/Rust or installed-shell change.

## 3. Corrected annotation coverage (real 17184, 44 sheets)

Measured from a fresh full extraction/index on the unmodified source folder
(`TEIKNINGAYFIRFERD_REAL_WORLD_TEST_SUITE/02_17184_NATIVE/src`):

| Metric | Before (0.8.2 corrected baseline) | After |
|---|---:|---:|
| Drawing identities | 44/44 | 44/44 |
| Sheets with located annotations | 4 | 44 |
| Located native values | 442 | **2,982** |
| Admitted `supported` annotations | 0 | **131** |
| `partial` | 0 | **9** |
| `ambiguous` | 0 | **554** |
| `refused` | 0 | **278** |
| Stage A observations | 442 | **2,010** |
| Values with plausible dimension-line geometry | 0 admitted; 123 pre-existing anonymous grid-span comparable readings | **973 line candidates, 131 supported, 9 partial** |

The 2,982 figure matches the independent 4–14 pt diagnostic (±2), not a
broad “every number” filter. The old gate discarded the production producer’s
exact 10.0 pt and 10.001 pt upright text; rotated text was already outside the
old band for the same reason.

### Valid versus rejected evidence on 17184

- **131 `supported`**: real line, two terminations, an agreeing declared scale.
- **9 `partial`**: line/termination evidence without a fully agreeing scale.
- **554 `ambiguous`**: competing parallel/edge candidates; not admitted.
- **278 `refused`**: geometry found but the declared scale/value did not agree.
- **2,010 `observed`**: located values with no defensible dimension geometry.
- **1 printed-mark association**: `U2` / printed value `1500` on the foundation
  wall plan (C50.131 series). This is retained as a type-level **association**,
  not a comparison, because no related sheet carries the same subject.
- **Schedule/notes**: `C50.090` (Járnaskrá) and `C50.030` (Almennar skýringar)
  keep their values as visible evidence but are excluded from mark association.
- **Rebar guard**: a token that is part of a rebar designation (`2K12`,
  `K10c150`) is never treated as an element/type mark.
- **Ambiguity guard**: an early controlled-derivative attempt put one mark
  against two admitted dimensions (2000 and 2200). The guard marked both
  associations `ambiguous` and prevented a fabricated subject. The final
  derivative places one admitted dimension per mark.

Coordinates are recorded as the dimension-line midpoint plus the text and mark
bounding boxes. They are point-only (`approximate` in the evidence contract),
not a verified native bbox; the PDF anchor marks the recorded point. Example
from the controlled derivative: source `(1439.53, 1530.00)`, target
`(1436.69, 1530.00)`, with text boxes and mark boxes persisted in
`evidence_geometry`.

## 4. Why the general annotation layer was not consumed

The existing V1 pass (`native_dimension_comparison._admitted_observations`)
admitted only `native_tagged_chain` observations built from explicit S-mark
column chains, and its candidate subjects came only from persisted
`shared_element_mark` edges. The general `dimension_annotations` layer was
intentionally non-comparable (`comparison_eligible = 0`) and had no projection
into `DimensionObservation`, so 2,982 readings could exist without a single
comparator input. The adapter closes that gap; it does not create a second
evidence store or comparator.

## 5. New supported subject associations and actual comparisons

**Real 17184:** one new persisted type-level association (`U2`, value 1500,
horizontal) and **zero** admitted cross-drawing comparisons.

The reason is measured, not inferred:

- the existing graph has **108 related page pairs**;
- **108** of them have no shared comparable subject;
- `pairs_considered = 0`, `pairs_admitted = 0`,
  `engineering_complete = false`, `engineering_gap_reason =
  no_comparable_subjects`;
- `analysis_coverage.engineering_rules = partial` with an explicit limitation.

The eligible `U2` reading is on one plan family; the related section sheets
carry `U1/U2` labels but no admitted dimension against them, so there is no
second reading to compare. A coincidentally equal number on an unrelated sheet
is never paired.

**Controlled derivative (test only):** two copies of real sheets C50.135 and
C50.137 (same revision F, already related through the real reference graph) were
given one visible synthetic view, mark `Z9`, and one dimension. C50.135 prints
2000; C50.137 prints 2100; the line length was scaled so the declared 1:50
scale still agrees. The originals were read-only and unchanged. The production
pipeline produced:

- 1 admitted comparison, `pipeline = v1_general_annotation`,
  `scope = type_level`, `element = TYPELEVEL:Z9`,
  `property = marked_element_extent`, `direction = horizontal`;
- 1 advisory inquiry finding (`native_mark_association_candidate`), not a
  design defect;
- both source locations: C50.137 at `(1439.53, 1530.00)` pt and C50.135 at
  `(1436.69, 1530.00)` pt;
- both PDF reports render both sides; the detailed report shows both values
  (2100 and 2000) and both drawing numbers.

Derivative location:
`TEIKNINGAYFIRFERD_REAL_WORLD_TEST_SUITE/09_DERIVATIVE_ASSOCIATION_TEST/src`.
It is external test evidence and is not committed.

## 6. Correctness against manually inspected evidence

The derivative was manually inspected at the source level: the two prints are
copies of the real sheets, the added view is clearly labelled, the values are
readable, and the recorded anchors sit on the dimension lines. The result is a
deliberate test discrepancy, not a claim about the original project. Equality
was also exercised in the focused test (`2000` vs `2000` → no finding).

The real 17184 `U2` association was checked against the visible plan content;
it is an advisory type-level association, not a confirmed element identity, and
is reported that way.

## 7. Historical regression

Fresh full run over the 116-drawing historical suite:

| Metric | Baseline | Result |
|---|---:|---:|
| Identities | 116/116 | **116/116** |
| V2 comparisons | 330 | **330** equal |
| Current V1 comparisons | 4 | **4** equal (version 1.9.0) |
| Findings | 38 | **38** inquiry |

Four superseded 1.8.0 V1 rows remain in the database as preserved history; the
current-version V1 result is 4. Project metadata, native/OCR/mixed routing and
identity behavior were not changed by this slice. No external provider request
was made.

## 8. Results / PDF evidence behavior

- The review contract now exposes `related_page_pairs`,
  `related_page_pairs_without_subject`, `engineering_gap_reason` and the
  comparison sides with both anchor points.
- The detailed PDF renders `Heimild:` and `Viðmið:` for both sides of the
  controlled comparison and prints both values and drawing identifiers.
- The management PDF renders both `Uppruni:` and `Viðmið:` sides.
- Persisted comparison records keep source and target `page_uid`, `pdf_x`,
  `pdf_y`, element, property, direction, unit basis and the full annotation
  evidence geometry.
- The installed Tauri/WebView2 GUI was **not** exercised in this slice. The
  contract and PDF builders were exercised in the source engine; installed-GUI
  Results review remains a deployment check.

## 9. Truthful V2 questions

The 43 remaining mandatory questions are retained because 43 sheets still have
no comparable subject; they are not stale. Their text and evidence now include
the drawing identifier, sheet number and up to three recorded source
coordinates. No status label was changed to hide a limitation.

## 10. Remaining unsupported cases

- Real 17184 cross-drawing element comparison: no related pair currently
  carries the same admitted mark-associated subject.
- In-drawing grid/axis detection remains limited (6 sheets with usable axes);
  grid spans are not yet a reliable cross-sheet subject on this set.
- Untagged levels (for example `34.200m`) remain refused because the element /
  datum they belong to is not deterministically identified.
- Section/detail identifiers are not used as subject identity; a profile or
  mark label alone is not treated as an element identity.
- OCR and VLM association are unchanged; no VLM is added to the default path.
- A full re-index is required for an existing run to gain the 2.2.0 annotations.
  `INDEX_RULE_VERSION` remains 2.6.0, so old annotation rows are not
  automatically invalidated.

## 11. Concrete next deployment requirement

1. Run a **fresh full extract/index/detect** (not an incremental reuse) on a
   disposable copy of the target collection so the 2.2.0 annotation band is
   applied; do not reinterpret an old run as containing the new readings.
2. Obtain independent adversarial review of this slice.
3. Only then build a new installer and validate the installed Windows GUI,
   including Results two-sided review and native Save As. No installer was
   built here.

## 12. Verification ledger

**PROVEN** (observed directly):
- 442 → 2,982 located values; 131 supported; 44/44 identities on real 17184.
- 108 related page pairs, 0 comparable subjects, 0 comparisons; partial
  coverage with `no_comparable_subjects`.
- Legacy 116: 116 identities, 330 V2 + 4 current V1, 38 findings.
- Controlled derivative: 1 different type-level comparison, 1 inquiry finding,
  both anchors, both PDF sides.

**IMPLEMENTED:** the source changes in §2.

**VERIFIED:** focused adapter tests (6), core/report regression (153), lifecycle
and offline suites (144), stage-3 remediation (21), plus the full Python suite
re-run recorded below.

**NOT VERIFIED:** installed Windows GUI, native Save As, installer behavior,
independent review, and any genuine 17184 cross-drawing comparison.

**LIMITATIONS:** the real set's subject scarcity, grid/level limits, old-run
re-index requirement, and the fact that the mark association is an inference,
not a verified physical-instance identity.

## Full-suite result

Final full Python suite after all source edits:

`2503 passed, 30 skipped in 1680.25s (0:28:00)`

The earlier full run (before the final two small evidence/unit adjustments) was
`2503 passed, 30 skipped in 1658.09s`; the final run above is the authoritative
one. No test was skipped to hide a failure. The 30 skips are the pre-existing
optional OCR/model/packaging skips.
