# CONSTRUCTION REVIEW-32 — Real-subject adjudication (SET-A)

**State:** read-only evidence; no production engineering logic changed for this
record. Uncommitted, unreleased and not independently reviewed.

## Dataset and baseline

- Authorized Verkís 116-sheet structural collection (`Greiningartest`, project
  `21031`), read locally only.
- Preserved CR31 run `run-20261111-140500-6cc0df77`.
- 3 279 annotations (2 551 supported), 2 557 qualified geometric spans, 958
  qualified semantic subjects (954 generic feature spans, 4 leader-bound
  component extents), 0 comparison-admitted subjects, 0 cross-view
  correspondences.
- 208 `view_references_view` navigation edges; 304 related page pairs.

## Adjudicated relationship classes

| Class | Finding |
|---|---|
| Plan → section/detail callouts | valid navigation; the pointer reaches a region or a section, not a proven component |
| Foundation type sheets U1–U9 | R-J2 owns the type/occurrence comparison; no new cross-drawing pair |
| Repeated column schedules | the type label and the section drawing are separate declaration-anchor views with no region |
| Supplied-sheet references | resolve uniquely; not same-subject evidence |
| Absent-sheet references | document completeness, not a defect |
| Generic feature spans | geometric spacing; equal geometry is not correspondence |

## The exact barrier

The column-schedule sheet (`21031-TC-902-20000-3-ZZ-020`) has section views
`1 SNIÐ` … `8 SNIÐ` carrying cross-section dimensions, and separate printed type
labels (`S1-2`, `S4`, `S5`, `Steypt súla 500x500mm`). The engine cannot prove
which label belongs to which section without a layout/similarity inference. The
admitted callouts into that sheet (`S1-2`, `S4`, `S5`) resolve to the label views,
which have no admitted subject; the dimensions live in different section views.

A value-independent binding would require the type label to be inside the same
admitted view region as its section (or a subject-local callout to a uniquely
identified component). That evidence is not present. Matching a shared label, a
similar shape, proximity or an equal value is explicitly refused.

## Existing checks preserved

- 24 current comparison records / 22 distinct claims: 4 type-level records
  (`COLUMN TYPE S2`, 500 mm depth/width) collapsing to 2 distinct claims because
  two chain rows per property produce identical records, plus 20 distinct
  project-property checks (tagged levels and concrete cover).
- The 4 type-level records are equal and produce no finding.
- No comparison or finding was created from equal generic geometry.

## Result

**0 new same-subject cross-drawing comparisons.** The measured gap is a source-
evidence limitation, not a clean engineering result. The next technical step is
explicit: find a real view with a printed type label inside the same admitted
region as its section, or a subject-local callout to a uniquely identified
component. Do not build a speculative layout matcher to raise the count.

Evidence: `snapshots/construction_review_32/seta-adjudication-summary.json`.
