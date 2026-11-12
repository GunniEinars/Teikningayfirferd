# CONSTRUCTION REVIEW-31 — Finding precision (R-B1, R-D1, R-E1)

**State:** implemented in source, uncommitted, unreleased, not independently
reviewed.

## Why

CR30-R1 showed that some findings were technically generated but not meaningful
engineering discrepancies: 20 R-B1 rows with `marker_kind=unknown`, 13 R-D1 rows
pointing at sheets absent from an incomplete supplied subset, and eight R-E1
duplicate-identifier warnings in overlapping plumbing submissions.

## R-B1 — marker/detail reuse

- A detail number can legitimately repeat on different drawing sheets.
- An unidentified marker (`marker_kind=unknown`) has no established marker
  system. The same label on two targets is therefore **not** evidence of a
  contradiction.
- CR31 records `EVAL_INSUFFICIENT` with
  `disposition=insufficient_marker_kind_evidence` and emits **no finding**.
- A known section/detail/elevation/view marker with the same label on two
  resolved target sheets keeps the existing advisory warning.

## R-D1 — absent vs malformed vs foreign

- `missing` → `disposition=document_completeness`,
  `document_completeness=true`. The text says the target is not in the supplied
  collection, that this is not an engineering defect, and that the supplied
  package may be a subset. It is **not** suppressed.
- `malformed` → `disposition=reference_quality`.
- `foreign_typo` → `disposition=reference_quality`.
- `external` and resolved references remain clean; they are not defects.
- Coverage exposes `document_completeness_references`,
  `reference_quality_questions` and the per-disposition counts.
- In the issue projection, all absent targets in one rule/series group are one
  `document_completeness` issue; malformed identifiers stay individually visible.

## R-E1 — overlapping submissions

A repeated identifier is classified as `duplicate_submission_context` only when:

1. the pages come from at least two distinct source hashes;
2. their printed title/scale/revision signature agrees and at least one field is
   present;
3. at least one source document is a `compiled_or_repeated_candidate` (existing
   `build_document_roles`).

Two independent single-sheet documents with the same printed number remain an
`identifier_conflict` warning. A changed revision, a changed title/scale or
all-empty evidence fails closed.

Document-context findings are inquiry severity and group by the source-document
set, so a compiled PDF plus individual sheets is one document/issue context, not
one defect per identifier.

## SET-A before/after (same 116 immutable PDFs)

| Metric | Before | After |
|---|---:|---:|
| Raw R-B1 findings | 20 | 20 retained as **stale history**; 0 current |
| Raw R-D1 findings | 18 | 18 current |
| R-D1 document completeness | not classified | 13 (2 issue groups) |
| R-D1 reference quality | implicit | 5 (4 malformed + 1 foreign typo) |
| Current actionable engineering groups | — | 0 |
| Current issue groups | ~38 raw/group candidates | 7 |

No finding is deleted. `last_seen_detection_id` preserves the 20 superseded
R-B1 rows as stale history; accepted human reviews are untouched.

## SET-C R-E1

- 8 duplicate-identifier findings → 8 `duplicate_submission_context` inquiry
  findings grouped into 4 document-context groups (distinct overlapping source
  document sets).
- 0 remaining actionable identifier warnings on this set.
- The 3 R-J6 level checks and the 20 mm advisory are preserved.

## Tests

`tests/test_construction_review_31_finding_precision.py` uses real PDFs through
the production extract/index/detect path:

- absent target → document completeness, not a defect;
- malformed identifier → reference quality;
- compiled submission → one document context;
- two independent single-sheet documents → identifier conflict warning.

`test_rules_phase3` covers the R-B1 unknown-kind suppression and the preserved
known-kind warning. `test_detection` covers convergence with the new behaviour.
