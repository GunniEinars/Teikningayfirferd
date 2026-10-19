# Phase 21 — Trustworthy cross-view intelligence and actionable detail evidence

Status: DEV qualification evidence. This report is not a production release
certificate. All review labels below are provisional developer/software-review
labels unless a qualified engineer is explicitly named.

## 1. Starting state

- Starting HEAD: `a4fb7d3` (`feat/element-bound-column-dimensions`).
- Canonical repository:
  `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
- Working tree was clean when Phase 21 began.
- The Phase 20 evidence database was treated as read-only:
  `C:\Users\goe\AppData\Local\Temp\kilo\phase20\reconcile.sqlite3`
  (schema v13, run `run-20261018-175235-8e25314f`).
- Production data, installed MAIN 0.6.16, historical SLN21/DEMO21 runs, review
  decisions, consent and provider ledgers were not opened for writing.
- No provider dispatch was performed.

## 2. What was actually proven from the Phase 20 corpus

The persisted Phase 20 projection was rebuilt read-only with the Phase 21 code:

| measure | value |
|---|---:|
| references evaluated | 970 |
| printed callout references | 608 |
| target drawing pages resolved | 889 |
| source views grounded | 772 |
| admitted view links | 222 |
| distinct view pairs | 219 |
| distinct target drawings | 37 |
| ambiguous links | 12 |
| refused links (source view not grounded) | 91 |
| self references | 21 |
| unresolved references (including non-callouts) | 624 |
| target drawings named but not present in the collection | 59 |
| target type-level subjects | 3 |
| target type-level properties | 6 |
| property comparisons admitted/written | 0 |

The admitted links are **navigation/context evidence**, not proof that two
views depict the same physical component.

## 3. Stratified validation of admitted links

A reproducible review pack was generated outside Git at
`C:\Users\goe\AppData\Local\Temp\kilo\phase21\` from original PDFs, with exact
source/target coordinates and crops. The pack contains:

- 50 admitted links, stratified by the S4/S5/S1-2 plan-to-detail cases,
  plan-to-detail, detail-to-detail, same-page references, reciprocal view
  evidence, absent reciprocal evidence, dense callout clusters, repeated
  reference numbers, marker-like headings, scale variation, and target-side
  property context;
- 14 controls: ambiguous target drawings, refused source views, self
  references, and target drawings absent from the collection.

Independent-PDF checks used PyMuPDF directly and did not call the production
matcher:

- source printed text contains the resolved target drawing identifier;
- source marker text equals the printed callout label;
- target heading text contains the printed callout label;
- target drawing identity is present on the target page;
- the target heading is adjacent to a printed `1:N` declaration;
- the target heading label is unique among the page's grounded views;
- source/target revision fields are explicit and equal.

Result for the 50 admitted sample: **50/50 passed every text/identity/scale-band
check; 0 observed false positives; 0 observed ambiguous accepted links under
these checks.** The 14 controls remained rejected with their recorded reasons.

A separate held-out subset of 20 admitted links (not used for any rule tuning)
was selected deterministically by SHA-256 of the reference id. All 20 passed the
same independent checks. Visual review of the target heading crops found the
expected printed detail label and scale in all 20.

This is **not** a corpus-wide precision estimate. The sample is stratified and
emphasizes difficult cases, but it is not a probability sample and the labels
are developer/software review, not qualified-engineer certification.

### Highest-information cases

- **S4 (reference 9712), plan B41 → ZZ-020:** the source callout is a printed
  `S4` section bubble with the target drawing number below it. The target page
  has exactly one printed `S4` heading, immediately followed by
  `Steypt veggsúla 300x300mm` and `1:20`. The link is navigationally correct and
  the target note is a printed type-level wall-column property.
- **S5 (10404):** the same pattern yields `Steypt veggsúla 300x150mm`.
- **S1-2 (10485):** the same pattern yields `Steypt súla 1000x1000mm`.
- These are the only three admitted links whose target heading is a pure printed
  marker bubble rather than a detail label containing `SNIÐ`; all three have an
  adjacent printed title/note and scale. No broad balloon-versus-heading
  confusion was observed in the sample.
- No admitted sample link relies on a cross-reference-list mention or a
  duplicate target heading. All target headings were unique on their pages.

## 4. View heading and scale authority

### 4.1 Corrected heading recognition

`S1-005` previously produced the heading `550 Undirstaða U5`. The `550` is a
separate dimension label printed 55 pt to the left on almost the same baseline,
not part of the view title. The heading join now accepts only a short marker
token immediately adjacent to the keyword (<= 32 pt). The corrected heading is
`Undirstaða U5`. A regression test covers this case.

### 4.2 The 43 disputed scale assignments

All 43 Phase 19 demotions remain **ambiguous**. None was promoted by using the
alternative scale's agreement with the drawn span. Recomputing the annotations
with the Phase 21 code keeps all 43 at `ambiguous`.

The root cause is **view membership / detail-title placement**, not a missing
scale declaration:

- `S1-005`, `00-007`, `S1-010` and `ZZ-003` contain large details whose printed
  scale/heading is at the bottom or far edge of the view. The nearest
  declaration anchor can belong to a different, higher view (for example the
  1:50 foundation section above a 1:20 detail).
- `00-002` and `ZZ-020` have annotations for which no local declaration was
  grounded.
- Some of the 43 may be rebar spacing or another graphic measurement rather than
  a dimension line; this is preserved as a possible cause.
- The previous refusal text incorrectly implied that no other scale on the sheet
  agreed. Each ambiguous row now records the competing printed declarations
  (denominator, heading, anchor bbox and distance) and states explicitly that
  they were **not substituted without independent view membership**.
- No annotation status changed because of the competing-declaration evidence;
  the ambiguity is retained rather than resolved by circular scale agreement.

Resolution status of the 43: **0 promoted, 43 retained ambiguous with precise
view-membership conflict evidence.** This is a deliberate correctness outcome,
not a count regression to be optimized away.

### 4.3 The 8 provisional false negatives

All eight were re-tested against original PDF geometry.

| case | value | previous | Phase 21 result | reason |
|---|---:|---|---|---|
| case-006 | 2000 | ambiguous | **supported** | Two parallel lines had identical 2000 boundaries; the printed value is immediately beside one line, which is the overall 2000 dimension (the other is the 1000+1000 chain). |
| case-001 | 20 | refused | refused | the detected candidate spans 12.66 pt and has only one termination; it is not the 20 mm chain |
| case-016 | 20 | ambiguous | ambiguous | the detected span is 31.18 pt, inconsistent with 20 mm at the assigned 1:10 |
| case-019 | 2000 | ambiguous | ambiguous | the detected span (439.53 pt) agrees with neither 1:20 nor 1:50 |
| case-005 | 25 | refused | refused | 12.66 pt candidate, one termination, no scale agreement |
| case-027 | 200 | ambiguous | ambiguous | the candidate is a closed-footprint side, not a dimension line |
| case-025 | 1500 | ambiguous | ambiguous | 291.97 pt agrees with neither 1:20 nor 1:50 |
| case-008 | 20 | refused | refused | 12.66 pt candidate, one termination, no scale agreement |

The 2000 case was corrected by a narrow **printed-text placement** tie-break:
when two candidates share the same boundaries and both already agree with the
assigned scale, the printed value is placed immediately beside exactly one line
by a real margin (2 pt), and that line is not a footprint edge. The rule does not
create a scale match, does not lower termination requirements, and does not
apply when the margin is small. Across the full 116-document corpus this resolved
19 previously ambiguous duplicate-parallel-line annotations (all with the same
boundaries and exact scale agreement), including case-006. Visual inspection of
five promotions (A41 2000, ZZ-001 306, 20-005 1250, ZZ-020 150, XX-005 130)
confirmed the printed value sits beside the selected line.

The small 20/25 cases were **not** indiscriminately promoted. The current
termination rules still refuse the incorrect 12.66 pt candidates rather than
weakening the minimum geometry.

## 5. Linked detail properties

The S4 pathway is verified:

```
B41 printed S4 callout + target drawing number 21031-TC-902-20000-3-ZZ-020
  → ZZ-020 printed S4 heading (section marker bubble)
  → same-band printed note "Steypt veggsúla 300x300mm" and scale 1:20
  → target-side type-level property:
       cross_section_width = 300 mm (explicit note notation)
       cross_section_depth = 300 mm (explicit note notation)
       identity_scope = type_level_local_detail
       value_source = printed_size_note
       note_binding_supported = false
```

There is no independently supported source-side property for S4 in the B41
plan. Therefore no equality comparison is manufactured. The link is reported as
**verified referenced detail with an associated target-side property**, not as a
cross-drawing equality.

The same target-side retrieval works for S5 (`300x150mm`) and S1-2
(`1000x1000mm`). In the Phase 20 projection the comparison gate admits no new
comparison; `property_comparisons_admissible = 0` and
`property_comparisons_written = 0`.

## 6. Graph and evidence-model audit

- `view_references_view` remains outside `RELATIONSHIP_EDGE_TYPES`.
  `build_cross_drawing_graph` therefore cannot consume view edges, and the
  page-level comparison scheduler is unchanged.
- The edge payload now carries the source marker bbox, marker method/confidence,
  target heading kind and target heading marker bbox, in addition to the
  existing source reference text bbox, target heading bbox, subjects,
  properties, identity scope, evidence status and refusal reason.
- `IndexStore.write_view_reference_edges` is idempotent; the edge key includes
  the reference id, so the 222 links produce 219 distinct view pairs without
  collapsing distinct printed references.
- `graph_signature`, `count_derived`, replay/reconcile and the read-only
  inspector all read the same persisted edges. Reconcile clears and rewrites
  them in the same transaction as the page-level graph.
- No schema change or migration was introduced. Schema remains v13.

## 7. GUI (to be completed by installed DEV acceptance)

The Phase 20 inspector was not visually exercised with a populated DEV project.
Phase 21 closes that gap with a fresh disposable DEV project. See the final
section of this report for the installed artifact, project id, screenshots and
review timings.

## 8. Engineering benefit

Distinct metrics (no double counting):

- admitted view links: 222;
- independently reviewed view links: 50 stratified + 20 held-out = 70;
- confirmed incorrect/ambiguous admitted links in that review: 0 observed
  (not a corpus precision estimate);
- verified target-view resolutions: 50/50 sample and 20/20 held-out passed the
  text/identity/scale-band checks;
- verified referenced engineering subjects: 3 type-level target subjects
  (S4, S5, S1-2);
- target-side properties retrieved: 6 (width/depth for each of three notes);
- source-side independently supported properties: 0 for those three;
- new two-sided comparisons: 0;
- unresolved engineering questions: the 43 scale-membership conflicts and the
  7 remaining provisional false negatives remain explicit;
- existing 330 comparisons: preserved; no comparison record was written or
  rewritten.

A target-side property is not a comparison. A navigation shortcut is not a
structural consistency check.

## 9. Multidiscipline readiness

The link/property representation is discipline-neutral at the reference and
evidence layer: source view, target view, printed reference, subject/type,
property/value, unit authority, evidence, identity scope, eligibility and
refusal reason. Structural note parsing remains a specialization behind the note
provider; it is not part of the general graph contract.

No HVAC, plumbing, electrical or architectural finding is claimed from this
structural-only corpus. A future authentic MEP/electrical/architectural
validation requires drawing packs from those disciplines, with independently
checkable printed headings, scales, notes and revisions.

## 10. DeepSeek V4.1 Flash 1017

The `deepseek-flash` identifier and offline fixture remain unchanged. No live
dispatch was authorized or performed. The model may propose an interpretation of
an ambiguous view/reference/subject association, but cannot establish a
property comparison, revision authority or physical-instance identity by
assertion. No generic page-level readings were added.

## 11. Limitations

- The review sample is stratified, not a random probability sample; no
  corpus-wide precision estimate is claimed.
- All labels are developer/software review, not qualified-engineer
  certification.
- The 43 scale-membership conflicts remain unresolved by design; the evidence
  now names the competing declarations.
- The 20/25 small-dimension chains remain refused/ambiguous because the detected
  candidate geometry is not the printed chain; termination rules were not
  weakened.
- The three retrieved properties are type-level local-detail context. They do
  not establish that the B41 S4 object and the ZZ-020 S4 detail are the same
  physical instance.
- The corpus has a single revision (`T01`) for the evaluated drawings; revision
  ambiguity was therefore not exercised by a real conflicting revision.
- The GUI section is completed only after the installed DEV acceptance below.

## 12. Next high-value engineering milestone

Add a **hold-out-validated cross-view comparison admission** for a real drawing
pair where both sides independently carry the same type-level subject and an
explicit property, with revision and unit authority, and no instance-identity
claim. The B41/ZZ-020 S4 case is the natural candidate, but it cannot proceed
until the source plan independently identifies the S4 property; until then, the
correct next step is to improve view-membership evidence for bottom-titled
details, not to infer a source property.
