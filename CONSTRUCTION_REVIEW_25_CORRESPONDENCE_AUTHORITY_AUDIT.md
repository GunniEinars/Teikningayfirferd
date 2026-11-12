# CONSTRUCTION REVIEW-25 — Correspondence Authority Audit

Status: source only, uncommitted, unreleased, not independently reviewed.

## Question

A resolved printed reference to another drawing and a matching printed mark are
useful evidence. The CR25 question is whether that evidence establishes the
**same engineering type or physical instance and compatible property**, or only
that two drawings are related.

## Production path traced

`printed reference → reference resolution → source/target page → view assignment
→ native printed-mark subject → candidate page pair → revision compatibility →
property identity → comparator → finding`

The V1 native pass builds page-scoped subject observations from native text and
geometry, forms candidate pairs from the reconciled relationship graph, and sends
the two readings through `skill_dimension.compare_dimension_pairs`. Before CR25,
`_cross_drawing_revision_evidence` accepted any resolved `note_reference` or
`callout_target` between the two pages as sufficient to unlock a revision
difference. The CORE-Q5 view-reference gate was consulted for view links but was
not required for the subject comparison.

## Reproduced false admission (PROVEN)

A six-page CR25 fixture was built with the production extract → index → detect
path. In the reproduced case:

- source `C50.904` (issue C) carries a native `U3` dimension inside the
  `1 SNIÐ` view and a **general body note** `SJÁ TEIKNINGU C50.905`;
- target `C50.905` (issue B) has `U3` inside the `2 SNIÐ` view while the
  referenced `1 SNIÐ` view contains a different subject;
- project, identifiers and native revision fields are all valid and different.

Before the correction this produced a `TYPELEVEL:U3` `comparable_different`
claim (2100 vs 2000) and an advisory inquiry. That is a false subject
correspondence: the page note proves a drawing relationship, not that the two
`U3` marks are the same engineering type or property.

The same failure was reproduced with the CR24 model-derived clinic A-101/S-101
pair: its equal and changed values are page-note-only and are now correctly
refused.

## Correction

`_cross_drawing_revision_evidence` now takes
`subject_local_admitted: bool`. The only production caller passes `True` only
when the existing CORE-Q5 `view_reference_pairs[(subject, pair)]` binding is
admitted. Q5 requires:

- a native printed callout whose label resolves to exactly one target view;
- the source view to contain the callout and the marked dimension;
- the target subject to lie inside the referenced view;
- an explicit-scope admission, not a page-wide fallback.

A page note, a mention, a reference to a drawing whose referenced view carries a
different subject, and same-mark reuse between unrelated elements are refused
with `cross_drawing_subject_local_reference_unproven`.

The correction is deliberately narrow: same-revision page-note pairs keep the
older CR20 page-relationship path documented as a separate limitation. CR25
changes only the CR24 revision-compatibility override.

## Adversarial case results (PROVEN AT RUNTIME)

All cases use the production pipeline. The ground truth was declared before the
engine run and never derived from engine output. Full data:
`snapshots/construction_review_25/subject-local-benchmark-results.json` and
`snapshots/construction_review_25/cr24-clinic-reclassification.json`.

| Case | Ground truth | Before | After |
|---|---|---|---|
| Subject-local callout, equal 2000/2000, revisions C/B | admitted, equal | admitted | **admitted, equal** |
| Subject-local callout, changed 1900/2000, revisions C/B | admitted, one advisory inquiry | admitted | **admitted, one advisory inquiry** |
| Page note + target subject outside referenced view | refused | **false `comparable_different`** | **refused, precise reason** |
| Callout to a view that carries another subject | refused | refused by Q5 | **refused by Q5** |
| Equal value, different mark | not a correspondence | no pair | **no pair** |
| Missing reference | not a correspondence | no pair | **no pair** |
| Ambiguous target view heading | refused | refused/ambiguous | **refused/ambiguous** |
| CR24 clinic equal (page note) | page-note only, not subject authority | equal | **refused** |
| CR24 clinic changed (page note) | page-note only, not subject authority | different + inquiry | **refused, no finding** |

The clinic reclassification shows `cross_drawing` rows = 0 for the equal,
changed, unrelated-equal and wrong-project variants; the same-base case keeps its
two pre-existing documentary findings and no comparison.

## Positive controls: type vs instance

- The admitted positive is **type-level** (`scope=type_level`,
  `TYPELEVEL:U1`/`U2`), with `physical_instance_correspondence=false`,
  `revision_claim=false`, `revision_order_known=false` and
  `value_used_for_correspondence=false`.
- No physical-instance identity is claimed. The view-reference block records the
  source/target view keys, headings, drawing identifiers and link keys.
- A type-level comparison is not promoted to instance coordination.

## Revision and issue semantics

Different revision letters on two different sheet numbers mean independent
revision histories. They do not establish a chronological order, a mismatch, or
that the sheets were issued together. The CR25 evidence records:

- `revision_claim=false`;
- `revision_semantics="independent_drawing_revision_histories_no_order"`;
- `revision_order_known=false`;
- `same_base_revision_pair=false`.

The historical evidence key remains `cross_drawing_revision` for compatibility,
but it is a container for cross-drawing revision-compatibility evidence, not a
revision relationship. The same-base path (CORE 3B) remains the only owner of
"revision N of drawing X" and is unchanged.

Issue/stage compatibility is not separately established by the engine. A
different issue stage with the same printed number would still be a source
authority gap; CR25 does not invent an issue chronology. This is recorded as a
limitation, not as a claim.

## Precise missing evidence

When a page-level reference exists and every other gate passes but the
subject-local Q5 binding does not, the refusal is persisted as:

```
revision_pair_refusal.reason =
  "cross_drawing_subject_local_reference_unproven"
```

Results and both PDFs surface this as an explicit missing-authority limitation,
not as a confirmation of agreement or a confirmed defect.
