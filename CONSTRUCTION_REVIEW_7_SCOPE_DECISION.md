# CONSTRUCTION REVIEW-7 — SCOPE DECISION

**Date:** 2026-11-09
**Status:** Implemented in source; unreleased; not independently reviewed.
**Selected capability:** Consecutive dimension-chain arithmetic integrity (R-J1).

## 1. Source baseline and preservation

| Item | Value |
|---|---|
| Canonical repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Working tree before CR7 | 46 modified tracked files + 49 untracked paths (accumulated AE-2A and CR1–CR6 work) |
| External source-only checkpoint | `C:\Users\goe\Build\_checkpoints\cr7-source-20261109\` |
| Checkpoint contents | `tracked.diff` (UTF-16 from PowerShell redirection), `status.txt`, `HEAD.txt`, `untracked/` (49 paths) and `untracked-sha256.txt` |
| Installed data touched | **None** (all real-source evaluation used isolated temp data roots) |

The checkpoint is outside the repository and excludes client drawing bytes,
credentials, production databases and installed artifacts. No stage, commit,
push, reset, stash or discard was performed.

## 2. Existing capabilities inspected

The following were read before choosing a capability:

- `TECHNOLOGY_CAPABILITY_AUDIT_1.md` (capability catalog, §5 blockers, §6 priorities).
- `CONSTRUCTION_REVIEW_3_IMPLEMENTATION.md` through
  `CONSTRUCTION_REVIEW_6_ACCEPTANCE.md` and the CR6 records.
- `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`.
- `extraction.py`, `spatial_geometry.py`, `drawing_views.py`,
  `view_segmentation.py`, `dimension_annotations.py`,
  `dimension_subject_binding.py`, `measurement_subject.py`,
  `tagged_dimensions.py`, `grid_axes.py`, `native_dimension_comparison.py`,
  `skill_dimension.py`, `cross_drawing.py`, `view_references.py`,
  `source_pointer.py`, `specialist_planning.py`, `adaptive_analysis.py`,
  `duplicate_dimension.py`, the rule/finding lifecycle, coverage, review contract
  and both PDF builders.

The engine already provides native vector/text extraction, real dimension lines
and terminations, explicit view-local scale, millimetre unit establishment,
subject evidence stages A–G, deterministic rules R-A1…R-I1/R-D2, grid
correspondence, project-property consistency, documentary references and OCR
advisory evidence. CR7 did not rebuild any of them.

## 3. Candidates considered

### A. Plan/section/detail property consistency

Real evidence exists for project-scoped structural properties (CR3: tagged
levels and concrete cover) and for a type-level grid subject (CR1/CR2). A new
property comparison would either repeat CR3 or require an unavailable
value-independent physical-instance identity. **Not selected.**

### B. Construction-element geometry and annotation consistency

Opening/wall/member extents are present, but the real collections mostly lack a
value-independent element identity (CORE-Q8/Q9, G4D–G4H found 0 admitted
same-subject cross-view pairs). A further semantic subject rule without new
independent evidence would risk invented identity. **Not selected.**

### C. General dimension-chain integrity

A consecutive dimension string plus a parallel overall dimension is a classic,
multi-discipline construction-drawing relationship. The chain can be established
from native lines, terminations, view and scale **without using the printed
values**. Only then are the printed segment values summed and compared with the
printed overall value. This directly satisfies the "must be able to detect
disagreement" requirement and reuses the existing dimension evidence, rule
lifecycle, findings store, coverage, reports and assistant. **Selected.**

### D. Other geometry check

No stronger candidate was supported by independent real evidence at a lower
false-positive risk.

### Why not another documentary/OCR/grid rule

CR7 explicitly must not be another reference extractor, title-block rule, grid
comparison or narrow structural-property check. R-J1 is a non-grid,
non-documentary, arithmetic/geometric check.

## 4. Real evidence proving the opportunity

A read-only prototype over the persisted 116-sheet structural collection found:

- 2,561 supported native linear dimensions;
- 158 geometrically matched chain/overall extents at a 1 pt endpoint tolerance;
- 156 exact sums, 1 within integer-millimetre rounding and 1 apparent mismatch
  that was in fact a 3 mm geometric non-coverage (0.85 pt at 1:10) and must be
  refused, not reported.

Tightening the overall endpoint tolerance to 0.25 pt and refusing competing
chain partitions produced **114 qualified chains across 25 sheets and 85
distinct views**, with segment counts 2–6 and scales 1:10, 1:20 and 1:50.
The independent 44-sheet archive folder produced **20 qualified chains across 6
sheets and four scales** (1:5, 1:10, 1:20, 1:50).

The opportunity is real and reusable, not an artifact of one sheet.

## 5. Engineering statement

> On one page, in one grounded view, at one explicit scale and one displayed
> orientation, a run of consecutive termination-bounded printed dimensions
> covers exactly the same extent as a parallel overall dimension. The sum of the
> printed segment values should equal the printed overall value within the
> documented printed-value rounding allowance.

The check verifies the printed arithmetic of a real dimension string. It does
not verify the physical design, the correctness of either printed value, a
member size, an opening schedule or any cross-drawing correspondence.

## 6. Qualification rules (value-independent)

A chain is qualified only when:

1. every segment is a `supported` native `linear_dimension` with a real line,
   two terminations and an explicit view-local scale;
2. the printed unit is established as millimetres;
3. all segments share page, grounded view, displayed orientation and declared
   scale denominator;
4. all segments share one dimension-line coordinate within 0.5 pt;
5. consecutive segments share a termination within 0.15 pt and do not overlap;
6. at least two segments form the run;
7. exactly one distinct overall value exists on a **different** dimension line
   whose two endpoints match the chain union within 0.25 pt;
8. exactly one distinct chain partition covers that extent; a second partition
   with a different signature is refused;
9. duplicate annotations over the same extent with different printed values are
   refused;
10. OCR-origin, non-mm, unresolved-view, non-explicit-scale and unsupported
    readings are excluded.

The chain geometry is established before the printed values are used. A
different overall value is therefore never discarded by the equality test it is
meant to expose.

## 7. Outcome semantics

| Outcome | Meaning | Finding? |
|---|---|---|
| `consistent_exact` | sum equals overall exactly | no |
| `consistent_within_rounding` | difference is inside the integer-mm rounding allowance | no |
| `arithmetic_disagreement` | difference exceeds the allowance | one advisory inquiry |
| refused: no overall | no parallel overall covers the chain exactly | no |
| refused: competing chain | more than one distinct partition covers the extent | no |
| refused: same-extent conflict | two printed values over one extent | no |
| refused: ambiguous overall | more than one overall value | no |

The rounding allowance is
`max(precision, 0.5 × (segments + 1) × precision)` where `precision` is 1 mm for
integer printed text and 0.1 mm for one printed decimal. It is a documented
drafting allowance, not a defect threshold. Small differences do not become
findings.

## 8. Non-goals

- No schema change, no new index field, no `INDEX_RULE_VERSION` change.
- No provider, OCR-model, VLM, scheduler or comparison-pipeline change.
- No cross-drawing or physical-instance identity claim.
- No geometry-to-text defect claim from scale disagreement; scale disagreement
  is an individual dimension qualification gate, not a defect.
- No native Windows GUI journey in this slice (explicitly NOT VERIFIED).

## 9. Decision

Implement R-J1 through the existing deterministic rule, finding, coverage,
contract, report and assistant architecture. Measure it on the real 116-sheet
and 44-sheet collections. Do not force it through `compare_dimension_pairs`; it
is an arithmetic chain check, not a pairwise dimension comparison.
