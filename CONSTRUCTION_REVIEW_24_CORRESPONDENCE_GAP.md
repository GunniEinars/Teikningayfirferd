# CONSTRUCTION REVIEW-24 — CORRESPONDENCE GAP AND SELECTED CORRECTION

Date: 2026-11-10
Status: one bounded production admission correction.

## 1. The demonstrated gap

The existing V1 type-level comparison already requires more than a page
reference: it uses an explicit printed element mark, a native dimension-line
association and a value-independent `(mark, property, direction)` subject. When
the two pages carry different printed drawing numbers, the engine can compare the
same subject — but `_PageContext.refusal_for_pair()` returns
`REVISION_MISMATCH` because the revision strings differ.

That rule is correct for **two revisions of one base drawing** (CORE 3B owns that
case). It is wrong for **two distinct drawings with independent revision
histories**, which is the normal cross-drawing situation.

The existing `shared_section_reference_context` exemption already accepted
different sheet numbers for sibling views/sections of the same discipline. It did
not cover a direct printed cross-drawing reference (for example
`SJÁ TEIKNINGU S-101`) between different disciplines or different drawing series.

### Reproduced probe (before the change)

A production-path probe created two A1 1:50 sheets with:

- different complete printed drawing numbers (`…-1-01`, `…-1-02`);
- the same project number (`77031`);
- a resolved reciprocal printed reference (`SJÁ TEIKNINGU …`);
- the same native printed mark `Z1` and the same closed footprint/204 mm value;
- different revision letters (`C` and `B`).

Result: one persisted `not_comparable` row with
`reason=refused:revision_mismatch`; no equal comparison. The same pair with the
same revision letter produced one `comparable_equal` comparison. This is the
defect selected for CR24.

The probe is preserved at
`snapshots/construction_review_24/tools/probe_revision_gap.py`.

## 2. What the correction must not do

The correction must not:

- use the printed value to select or identify the subject;
- treat a page mention alone as subject identity;
- admit two revisions of the same base drawing as a revision comparison;
- claim a physical-instance identity;
- claim a revision chronology;
- bypass project, source, identity, revision-ambiguity or native-evidence gates;
- admit OCR-only or filename-only identity;
- create a second comparator, evidence store or finding pipeline.

## 3. The bounded admission

`native_dimension_comparison.py` gains one helper,
`_cross_drawing_revision_evidence()`, called only when the existing pair refusal
is `REVISION_MISMATCH` and the existing shared-section exemption did not apply.

It returns evidence only when **all** of the following hold:

1. a resolved `relationship_edges` row joins exactly the two compared pages;
2. the edge is a printed reference or note mention
   (`drawing_references_drawing` / `drawing_mentions_drawing`);
3. the reference type is an explicit printed callout or note
   (`callout_target` / `note_reference`); a bare body number, title-block
   identity or manually inferred edge is refused;
4. the edge's target identifier names the other compared page;
5. both pages carry a complete printed title-block identifier and the identifiers
   differ;
6. `_same_printed_base_identifier()` is false and no printed-identity refusal
   applies;
7. both pages carry the same native project number;
8. both revisions are present, distinct, unambiguous, and backed by a native
   origin; OCR-only title-block identity is refused;
9. both observations are native and validation-OK:
   `native_general_annotation` or `native_tagged_chain`;
10. the subject is a native type-level mark subject
    (`TYPELEVEL:*`) with a mark property:
    `marked_element_extent`, `cross_section_width`, `cross_section_depth` or
    `member_transverse_extent`; levels, grid spans, OCR readings and other
    properties are refused;
11. for a tagged chain, the matching basis includes `explicit_element_mark`.

When admitted, the comparison record receives:

- `revision_basis =
  different_sheet_identifiers_explicit_cross_drawing_reference`;
- `cross_drawing_revision` with both page UIDs, both identifiers, both revisions,
  both (optional) disciplines, the project, the edge type/reference type/resolution
  and confidence;
- `revision_order_known=false`;
- `same_base_revision_pair=false`;
- `physical_instance_correspondence=false`;
- `value_used_for_correspondence=false`.

The existing comparator, equal/different lifecycle, finding category
(`conflicting_dimension`, severity `inquiry`), issue grouping, evidence anchors,
current/stale logic and V1/V2 persistence are reused unchanged.

## 4. Why this is not a value-derived identity

The identity is the native printed element mark plus property and direction. The
printed value is never read by the admission helper; the helper only checks
subject bases and page evidence. The 204 mm and 190 mm variants therefore use the
same subject and reach the comparator as an equal or different comparison. The
negative `different_mark` and `unrelated_equal` variants prove that an equal
value does not create a correspondence.

## 5. Negative controls

The CR24 tests and the controlled clinic benchmark cover:

- no explicit reference → no comparison;
- same printed base, different revisions → refused;
- project mismatch → `not_comparable` refusal, no cross-drawing evidence;
- different marks with equal values → no comparison;
- unrelated equal-valued object on the same sheet → no second comparison;
- ambiguous revision → refused;
- non-native revision evidence → refused;
- bare/manual reference type → refused;
- reference to a third page → refused;
- same-base printed identifiers → refused even with a resolved reference.

## 6. Alternative candidates rejected

| Candidate | Reason not selected |
|---|---|
| Relax CORE-Q12 to admit cross-discipline grid systems without a shared-section relationship | It would weaken an established correspondence gate and had a large false-correspondence surface. |
| New grid-node physical-instance subject | No real source-grounded pair with independent identity; would need a new object graph. |
| New MEP engineering rule | The acquired MEP models are not unit- or project-aligned with the A/S pair; no independent PDF property pair was established. |
| Raster line/termination detector | CR5 already recorded DEFER; no new evidence in CR24 justified a new image-processing stack. |
| Reuse `shared_section_reference_context` only | It requires same-discipline sibling context and does not cover direct cross-drawing references. |

See `CONSTRUCTION_REVIEW_24_IMPLEMENTATION_AND_TESTING.md` for the code, tests,
benchmark results and product-boundary verification.
