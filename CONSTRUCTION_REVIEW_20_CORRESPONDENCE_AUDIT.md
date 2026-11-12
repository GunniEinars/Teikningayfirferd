# CONSTRUCTION REVIEW-20 — CORRESPONDENCE AUDIT

Status: evidence audit and one bounded provenance integration. Uncommitted,
unreleased; not independently reviewed.

## 1. CR18/CR19 candidate accounting

The CR17, CR18 and CR19 numbers are all counts of persisted
`measurement_subject` payloads (one candidate per annotation). The single
marked-element general-annotation subject on the WCU set is a different
population and is not included.

| Slice | Admitted | Withheld | Total | Value-dependent withheld |
|---|---:|---:|---:|---:|
| CR17 | 132 | 72 | 204 | — |
| CR18 | 111 | 94 | 205 | 26 |
| CR19 | 129 | 84 | 213 | 8 |

The CR18 and CR19 denominators are therefore **not** the same population. The
reconciliation is exact:

- 18 candidates moved from value-dependent withheld to admitted (26 → 8).
- 8 newly generated candidates were added and withheld by a boundary or
  competing-feature gate, so the other-withheld group moved 68 → 76.
- Admitted: 111 + 18 = **129**. Withheld: 94 − 18 + 8 = **84**. Population:
  205 + 8 = **213**.
- No admitted subject was lost and no previously counted candidate was removed.

The fresh CR20 WCU run (49 pages, `INDEX_RULE_VERSION` 2.9.17) reproduces
**1,073 annotations / 244 supported / 331 ambiguous / 346 observed / 151
refused / 1 partial**, **130** annotations with a subject scope (129 feature
spans + 1 marked element), **84** withheld measurement-subject observations (8
value-dependent), **129** distinct identities, **38** geometry-first applied,
**9** scale contradictions, **0** comparisons and **0** comparator findings.
The CR18 111/94 figures are taken from the preserved CR18 A/B evidence, not from
the earlier `cr18_wcu` database inspected in this session; that database is an
intermediate iteration and was not used as the CR18 baseline.

## 2. The nine real geometry/print disagreements

Source: real WCU Upper Campus, 49 native pages, fresh run
`run-20261110-013744-30bff1e9`. Page numbers are the engine's 0-based PDF page
index, matching CR19's convention. Full rows are in
`snapshots/construction_review_20/real-wcu-nine.json`.

| # | Page | Printed | Measured | Rel. | Status | Subject | Classification |
|---:|---:|---|---:|---:|---|---|---|
| 1 | 7 | `2'-1"` | 705.104 mm | 11.04 % | ambiguous | withheld: competing boundary | competing termination; the printed extent is not proven |
| 2 | 18 | `6"` | 475.489 mm | 212.0 % | ambiguous | withheld: no unique boundary | property/line mismatch; the selected line is not a 6-inch extent |
| 3 | 24 | `1"` | 50.8 mm | 100.0 % | ambiguous | **admitted** | exactly 2× the printed value; a geometry-corroborated 50.8 mm span, not a confirmed defect |
| 4 | 27 | `5'-0"` | 1485.392 mm | 2.53 % | ambiguous | withheld: stage D not qualified | just above the 2 % measurement tolerance; likely line-end precision |
| 5 | 28 | `2'-0"` | 648.208 mm | 6.33 % | ambiguous | **admitted** | selected 76.56 pt extent at 1:24; the printed 609.6 mm is not that extent |
| 6 | 28 | `3'-0"` | 978.408 mm | 7.00 % | ambiguous | withheld: no unique boundary | no unique native feature line at either boundary |
| 7 | 30 | `3'-5 1/2"` | 1103.377 mm | 4.67 % | ambiguous | withheld: competing boundary | competing feature at one boundary |
| 8 | 39 | `70` | 457.2 mm | 553.1 % | ambiguous | withheld: no unique boundary | printed note of a different property; the long line is not a 70 mm dimension |
| 9 | 39 | `1450` | 241.3 mm | 83.36 % | ambiguous | withheld: no boundary feature | the selected 28.5 pt line is not a 1450 mm extent |

Findings:

- **No confirmed construction defect** is justified by these nine. The geometry
  and the print disagree; the source meaning is not established.
- The nine include **the two recovered subjects with contradictory geometry**
  from CR19 (page 24 `1"` and page 28 `2'-0"`). The other seven are separate
  withheld candidates, not a second contradictory population.
- A source-backed advisory inquiry is justified for the two admitted
  contradictions as reviewer-facing geometry-versus-print evidence. CR20 does
  **not** add a new finding rule, because the existing
  `measurement_corroboration` record and the coverage limitation already carry
  the fact truthfully; a new rule would turn an unresolved property/scale
  question into a candidate defect.
- The page 24 exact 2× and the page 28 6.33 % difference must not be explained
  away by a universal tolerance. They are recorded as unresolved and the
  page-scoped geometric subject is never compared across drawings.

## 3. Existing cross-drawing correspondence paths

The actual code has four distinct mechanisms; they are not interchangeable:

1. **Shared printed element mark** (`EDGE_SHARED_ELEMENT_MARK` from tagged
   dimension chains, consumed by `_edge_subjects` and
   `skill_dimension.compare_dimension_pairs`). This is the path that produces
   the 13 real type-level comparisons on the 44-sheet structural set.
2. **General printed annotation mark** (`_general_annotation_subjects` plus
   `general_annotation_dimensions`). It requires the same printed mark,
   property and direction on both pages and an existing graph relationship or a
   shared section/detail context. This is the path proven by the CR20 benchmark.
3. **Printed view reference / callout** (`view_references.py`,
   `printed_callouts.py`, `source_pointer.py`, CORE-Q5/Q6/Q7/Q12). It is
   navigation evidence; `subject_binding_admitted` and `comparison_admitted`
   remain the native comparison report's authority.
4. **Grid-system correspondence** (`grid_correspondence.py`,
   `grid_subject_comparison.py`). It compares a value-independent canonical axis
   pair only inside a CORE-Q12 confirmed grid system.

The source `native_dimension_comparison.run_native_dimension_comparison` is the
single comparison owner. It builds the cross-drawing graph, plans subject pairs,
runs the unchanged comparator and persists the existing comparison/finding
lifecycle.

## 4. What actually blocks cross-drawing comparison on the real corpora

### Real WCU 49-page set

- 140 printed references, 132 target pages resolved, 67 source-view grounded,
  **0 admitted view links** in the view-reference projection (139 unresolved,
  1 refused). The 13 "navigation links" reported by CR19 are graph/drawing-set
  navigation, not admitted view references.
- 1 marked-element general-annotation subject; 129 page-scoped feature spans.
  There is no second page carrying the same marked subject.
- Result: 0 admitted subject pairs and 0 comparisons. The earliest missing
  authority is **a target engineering subject in a related view/drawing**, not a
  broken comparator and not an incorrect source identity.

### Real 44-sheet structural set

- Fresh CLI run: 25 pairs considered, 13 admitted, **13 equal, 0 different**,
  18 comparison records inserted (13 type-level + 5 grid), 4 project-identity
  inquiries, 2 confirmed grid systems and 5 grid pairs.
- The actual V2 local UI full review with `BIM_V2_DEV=1` produces the same 18
  comparisons (the V2-disabled project fell back to `grunn` with 0). The V1
  `heild` job-flag branch is unit-verified, not UI-run.
- This is a real, source-qualified, type-level cross-drawing check. It is not a
  physical-instance identity and it does not compare a view-to-view feature.

### Model-derived BIM4LCA pair

- Existing general-annotation path, no new comparator: 1 equal type-level
  comparison `TYPELEVEL:K1 / marked_element_extent`, 495 = 495, both sides
  model-derived, printed reciprocal reference retained as `page_relationship`.
- Controlled mutations: changed value → 1 advisory inquiry; different mark,
  unrelated equal value and no reference → 0 comparisons; an extra unrelated
  equal object produced no second match.
- Classification: **controlled benchmark demonstration**, not real-professional
  generalization.

## 5. Root-cause verdict

The current cross-drawing path is **not** blocked by source identity, missing
target drawing lookup, an incorrect type/instance distinction, an overly
restrictive comparator or a non-executed integration path in the engine. It is
blocked by the **absence of a value-independent target subject** on the real WCU
case, and by the ordinary UI not invoking the existing V1 comparison pass on the
44-sheet case. The latter is corrected; the former is genuine source evidence
absence and is not filled by a heuristic.
