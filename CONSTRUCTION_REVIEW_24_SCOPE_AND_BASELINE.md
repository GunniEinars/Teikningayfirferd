# CONSTRUCTION REVIEW-24 — SCOPE, SOURCE PROTECTION AND BASELINE

Date: 2026-11-10
Status: implemented in source, uncommitted, unreleased, not independently reviewed.
Scope owner: the project owner's CR24 directive (Powerful Engineering BETA).

## 1. What CR24 is and is not

CR24 continues the bounded engineering-development programme. It is **not** a
release, installer, packaging or installation phase. It does not replace the
existing parsers, geometry, comparator, evidence store, scheduler, provider
routing, reports or UI.

CR24 does three things:

1. It preserves the accumulated CR1–CR23 working tree in an external SHA-256
   checkpoint.
2. It audits the existing engineering-subject and correspondence capabilities and
   selects the smallest demonstrated integration gap.
3. It acquires and evaluates a new **open model-derived** multidisciplinary
   reference, implements one bounded production admission correction, and proves
   it through the production extract → index → detect → contract → report →
   assistant path on controlled datasets plus the preserved real collections.

The central CR23 blocker remains: value-independent engineering subject
correspondence across unfamiliar drawings. CR24 does not claim to solve the whole
blocker. It closes one concrete, reproducible part of it.

## 2. Source protection

The repository root is the canonical
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (the accented
historical sibling is not used).

Before any production edit, a full external checkpoint was created:

| Checkpoint | Destination | Entries | Bytes |
|---|---|---|---:|---:|
| `cr24-source-prechange-20261110T113806Z` | `C:\Users\goe\Build\_archive\teikningayfirferd\` | 2,447 | 270,484,236 |
| `cr24-source-prechange-full-20261110T114052Z` | same | 2,449 | 270,493,625 |
| `cr24-source-postchange-final2-20261110T125152Z` | same | 2,466 | 270,779,495 |

The second checkpoint includes the CR24 benchmark/checkpoint tooling created
during the audit. The post-change checkpoint includes the final production,
test, documentation and evidence files and the isolated-suite result; the exact
name and hash count are recorded in
`snapshots/construction_review_24/source-checkpoint.json`. All are outside Git.
No reset, stash, checkout, commit, push, tag, package, install or publication
was performed.

The working tree was already dirty with the accumulated CR1–CR23 work (CR23
recorded 258 porcelain entries). CR24 did not clean or stage it. The final
report records the exact working-tree state; a post-change checkpoint is made
after the documentation is complete.

## 3. Preserved engineering baseline

The accepted CR23 baseline is:

- real 44-sheet structural set: **18 current V1 comparisons / 10 distinct value
  claims**, 13 type-level + 5 grid-system equal comparisons;
- V2: 13 corroborating provenance rows, not 13 additional discoveries;
- real WCU imperial set: 1,073 annotations / 244 supported / 0 comparisons;
- real Icelandic mixed set: 252 annotations / 43 supported / 0 comparisons;
- existing R-J1–R-J4, CORE 3A/3B, R-I1, project-property and opening checks;
- honest coverage, provider and issue-group accounting.

CR24 re-ran the preserved 44-sheet V1 comparison path after the change on a
disposable copy:

| Measure | Before (CR23 baseline) | After CR24 |
|---|---:|---:|
| V1 comparison rows, new version | 18 | 18 |
| type-level equal | 13 | 13 |
| cross-page grid-system equal | 5 | 5 |
| different | 0 | 0 |
| cross-drawing CR24 admissions | — | 0 |

The 13 existing type-level and 5 grid comparisons are unchanged. The real
44-sheet set contains no pair that meets the new cross-drawing gates, so CR24
introduces no new comparison or finding on it. The preserved V2 rows are not
rewritten. Evidence: `snapshots/construction_review_24/real-regression.json`
(18 new-pass rows, 0 cross-drawing, 0 new findings; WCU/Icelandic 0 and
index-compatible).

## 4. Capability inventory used for the decision

The audit classified the existing capabilities rather than adding a parallel
system:

| Capability | Classification |
|---|---|
| Native text/vector extraction, `dimension_annotations` A–G evidence | implemented and working |
| Printed element-mark subject binding | implemented and working |
| Native tagged-chain comparison | implemented and working |
| General-annotation type-level comparison | implemented and working |
| CORE 3A same-sheet cross-view comparison | implemented and working |
| CORE 3B same-base cross-revision comparison | implemented and working |
| Printed view-reference / callout navigation | implemented and working |
| CORE-Q5 / G4G cross-drawing printed-reference navigation | implemented and working |
| Grid-axis classification and CORE-Q12 correspondence | implemented and working |
| Grid-subject comparison (value-independent tier) | implemented and working |
| Foundation type/occurrence (R-J2) | implemented and working |
| Opening schedule/property (R-J3/R-J4) | implemented and working |
| Dimension chain / duplicate extent (R-J1/R-I1) | implemented and working |
| Project-property consistency (levels, cover) | implemented and working |
| Cross-drawing type-level comparison with **different sheet revisions** | **missing integration** |
| Raster line/termination engineering evidence | genuinely missing; deferred |
| Physical-instance identity across disciplines | not established |

The selected deficiency is the missing integration: two distinct drawings that
are explicitly cross-referenced, have independent revision histories, and carry
the same native value-independent type-level subject were refused solely because
their revision strings differed.

## 5. Why other candidates were not selected

- **Cross-discipline grid correspondence**: CORE-Q12 deliberately requires a
  shared-section relationship and the same discipline. Relaxing that would be a
  safety-boundary change with a large false-correspondence surface; not justified
  by a bounded CR24 demonstration.
- **New grid-node/physical-instance subject**: no independent real source pair
  with the required authority was available; it would have required a new object
  graph.
- **Raster engineering**: the CR5 probe already recorded DEFER; no new evidence
  justified adding a raster stack in this slice.
- **A new MEP rule**: the clinic MEP models are available, but no source-grounded
  PDF property pair with independent identity was established; implementing a
  rule would be speculative.

## 6. Versions in this slice

- `NATIVE_DIMENSION_COMPARISON_VERSION` **1.20.0**
- `CONTRACT_VERSION` **1.55.0**
- `REPORT_VERSION` unchanged (1.5.29)
- `INDEX_RULE_VERSION` 2.9.18, `RULE_SET_VERSION` 3.11.0, schema v18 unchanged
- `COVERAGE_VERSION` 1.20.0, `ASSISTANT_VERSION` 1.3.13 unchanged

No schema migration, comparator, provider, OCR/VLM, scheduler, bridge/installer,
release or installed-data change was made.

See `CONSTRUCTION_REVIEW_24_SOURCE_ACQUISITION.md`,
`CONSTRUCTION_REVIEW_24_CORRESPONDENCE_GAP.md`,
`CONSTRUCTION_REVIEW_24_IMPLEMENTATION_AND_TESTING.md` and
`CONSTRUCTION_REVIEW_24_ACCEPTANCE.md`.
