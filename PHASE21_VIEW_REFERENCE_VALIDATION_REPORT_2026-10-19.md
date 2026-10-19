# Phase 21 — Trustworthy cross-view intelligence and actionable detail evidence

Status: DEV qualification evidence. This report is not a production release
certificate. All review labels below are provisional developer/software-review
labels unless a qualified engineer is explicitly named.

## 1. Starting state

- Starting HEAD: `a4fb7d3` (`feat/element-bound-column-dimensions`).
- Final code HEAD used for the installer: `0d10d58`; documentation HEAD at the
  installed acceptance:
  `0d10d58`. The branch was pushed to `origin/feat/element-bound-column-dimensions`;
  no merge to MAIN and no production deployment.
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

The persisted Phase 20 projection was rebuilt read-only with the Phase 21 code.
It is explicitly **stale historical evidence** (`stale_evidence = true`):
`index_run_meta.rule_version = 2.4.0`, `drawing_views.detection_version =
1.0.0`, `dimension_annotations.extractor_version = 2.0.0`. It is retained here
only to validate the Phase 20 222-link set, which is the object of Phase 21 §1.
The installed acceptance and current-rule metrics use the fresh project below
(`INDEX_RULE_VERSION 2.5.0`, detection 1.1.0, annotations 2.1.0; 771 source
views grounded, 222 links).

| measure | value |
|---|---:|
| references evaluated | 970 |
| printed callout references | 608 |
| target drawing pages resolved | 889 |
| source views grounded | 772 (historical Phase 20 detection) |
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
when two candidates share the same boundaries, both have two terminations, both
already agree with the assigned scale, the printed value is placed immediately
beside exactly one line by a real margin (2 pt), and that line is not a footprint
edge. The rule does not create a scale match, does not lower termination
requirements, and does not apply when the margin is small. Across the full
116-document corpus this resolved **13** previously ambiguous
duplicate-parallel-line annotations (all with the same boundaries and exact scale
agreement), including case-006; six other duplicate-line cases remain ambiguous
because not every candidate has two terminations. Visual inspection of A41 2000,
ZZ-001 306 and ZZ-020 150 confirmed the printed value sits beside the selected
line; 20-005 1250 and XX-005 130 remain ambiguous after the conservative
two-termination requirement.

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
- `graph_signature`, `count_derived`, replay/reconcile and the comparison
  planners read the persisted edges. Reconcile clears and rewrites them in the
  same transaction as the page-level graph.
- The read-only inspector deliberately **recomputes** the projection from
  persisted references, views, annotations and markers; it does not consume the
  `relationship_edges` table. Before returning links it now checks
  `index_run_meta.rule_version`, every `drawing_views.detection_version`, every
  `dimension_annotations.extractor_version`, every reference `rule_version` and
  every marker `rule_version` against the current constants (missing/empty
  versions fail closed).
  A stale completed project returns `available: false` with the exact version
  reasons and is not presented as Phase 21 evidence. Reconcile likewise skips
  writing view edges from stale evidence and records
  `view_reference_skipped_reason`. This keeps the inspector independent of a stale
  reconcile, but means the inspector and the persisted edge set can differ until
  reconcile runs. The Phase 21 fresh project was reconciled, so both agreed
  (222 admitted links, 222 edges).
- The generic semantic-corroboration verifier now rejects a claimed edge type
  outside `RELATIONSHIP_EDGE_TYPES`, so a `view_references_view` edge cannot be
  verified as a comparison relationship.
- View-link admission now refuses an explicit source/target revision mismatch
  (`source_target_revision_mismatch`) and keeps a bare target marker bubble
  ambiguous (`bare_target_marker_bubble`) unless the same view also carries a
  printed title/size-note observation. A marker bubble with a note (S4/S5/S1-2)
  remains admitted.
- Subject context is reported as type-level only when at least one target
  subject has `identity_scope = type_level_local_detail`; an instance-scoped
  subject is not counted as type-level context. A marker-bubble heading is a
  local detail label only when a subject note is in the same printed band; a
  far note from the same view does not qualify.
- No schema change or migration was introduced. Schema remains v13. Rule
  versions were bumped: `INDEX_RULE_VERSION` 2.5.0, `VIEW_DETECTION_VERSION`
  1.1.0, `DIMENSION_ANNOTATION_VERSION` 2.1.0. Existing pages are therefore
  pending and must be reindexed (or a fresh project used) for Phase 21 heading
  and annotation evidence; a Phase 19/20 index is not silently presented as
  Phase 21 evidence.

## 7. Installed DEV GUI acceptance

The Phase 20 inspector was not visually exercised with a populated DEV project.
Phase 21 closes that gap.

### 7.1 Artifact and isolation

- Qualification artifact:
  `dist\qualification\qual-phase21-20261019-0d10d58\Teikningayfirferd-Setup-0.5.3-qual-qual-phase21-20261019-0d10d58-x64.exe`
- Source commit: `0d10d58216230dbf60821c2d749e2c637b8fb1a4`.
- Installer SHA-256:
  `A8023444A4208635BF4C2909C31CDBC68D1696F38051CD8ACBB5873CD5A3B32D`.
- Installed identity: `Teikningayfirferð DEV` (`TeikningayfirferdDEV.exe`),
  installed side-by-side and launched with an isolated `LOCALAPPDATA` under
  `C:\Users\goe\AppData\Local\Temp\kilo\phase21-gui\LocalAppData`.
- Fresh disposable project: `prj-21final000000001`, run
  `run-20261019-022332-14aaa57a`, database
  `...\engine\prj-21final000000001\bim_review.sqlite3` (61,480,960 bytes).
- The project was created and processed through the installed engine sidecar
  (the same `bim_bridge.exe` the GUI invokes): `scan`, `extract`, `index`,
  `reconcile`, `detect`. It indexed 116 PDFs and produced 970 references,
  222 admitted view links, 222 persisted `view_references_view` edges and
  186 view nodes. It wrote **0** comparison records.
- Production data, installed MAIN 0.6.16 and all historical projects were not
  opened for writing.

### 7.2 What was observed in the real installed GUI

- Inspector header: **222** admitted links, **12** ambiguous, **91** refused,
  **624** unresolved, **147** target views, **3** engineering subjects,
  **0** admissible comparisons.
- Subject-bearing groups are rendered first, so S1-2, S5 and S4 are visible
  without paging past the 219-link no-subject group. Each row shows the printed
  reference, source view, target drawing/view, type-level subject, properties
  and `refused` comparison status.
- S4 detail (`Teikningatengsl · S4`):
  - source callout bbox `413.0, 965.9, 429.2, 980.7` (marker,
    `callout_marker_above`);
  - source reference text bbox `354.9, 987.7, 487.2, 998.3`;
  - target heading bbox `1369.3, 1177.9, 1385.5, 1195.7`;
  - target note bbox `1405.8, 1177.9, 1576.3, 1195.7`;
  - target heading kind: `section_marker_bubble`;
  - target scale: `1:20`;
  - subject: `wall_column · Steypt veggsúla 300x300mm`;
  - properties: width 300 mm, depth 300 mm;
  - identity scope: `type_level_local_detail`;
  - missing evidence: source engineering subject identity; independent source
    property observation;
  - comparison: `refused`, with the reason that the callout is only a view
    reference and the source view does not independently identify a property.
- The source PDF pane focuses the S4 callout bubble plus the printed target
  drawing number at 187%; the target pane focuses the S4 bubble plus
  `Steypt veggsúla 300x300mm` and `1:20` at 119%. The printed evidence is
  legible without manual page hunting.
- The ambiguous list renders all 12 references with their competing target
  drawings; the refused list renders 20 of 91 with the explicit reason
  "the source callout could not be assigned to a grounded source view without
  guessing". The list header says `20 / 91`.
- The application was closed and relaunched; the same counts and subject groups
  loaded from the persisted project database. No comparison was fabricated.
- A read-only bridge call against the preserved Phase 20 project now returns
  `available: false` with
  `index rule 2.4.0 != current 2.5.0; view detection 1.0.0 != current 1.1.0;
  dimension annotations 2.0.0 != current 2.1.0`. The stale project is therefore
  not presented as Phase 21 evidence. The fresh project returns
  `available: true`, 222 links and its current versions.
- Screenshots (outside Git):
  `C:\Users\goe\AppData\Local\Temp\kilo\phase21-gui\screen-final-s4.png`,
  `...\screen-final-inspector.png`, `...\screen-issues-final.png`,
  `...\screen-issues-final2.png`.

### 7.3 Timing (developer-only, not a professional time-saving claim)

Three fixed real-source tasks were measured on the installed build by the
developer/automation harness (CDP instrumentation). The application path starts
at the click on the admitted reference row and ends when both PDF panes have
rendered and focused the evidence:

| task | application path | scripted manual-equivalent lookup |
|---|---:|---:|
| S4 | 1.009 s | 0.103 s |
| S5 | 0.947 s | 0.092 s |
| S1-2 | 0.872 s | 0.058 s |

The "manual-equivalent" column is a **scripted PyMuPDF file-open + text-search**
measurement, not a human reviewer. It is a perfect text search with no visual
search, no file-dialog navigation and no human reading time. It is faster than
the GUI path because the GUI also renders two PDF pages and assembles the
evidence. Therefore:

- **No professional time saving is claimed.**
- The measured GUI value is navigation/evidence-assembly latency (~1 s for two
  focused panes), not a human-factors study.
- A qualified-engineer timing study remains required before claiming workflow
  speed benefits.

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
- existing 330 comparisons: preserved in the Phase 20 evidence database
  (`visual_comparisons = 330`, all `comparable_equal`; file mtime
  2026-10-18 23:13:15, SHA-256
  `823877D5C903C68CA44053D6806CBB6359FA04F1504678C05C946D85B5804BE3`). The
  fresh Phase 21 project wrote 0 comparison records; no historical comparison
  was written, migrated or rewritten.
- installed GUI latency (developer-only): 1.009 s / 0.947 s / 0.872 s for the
  S4/S5/S1-2 click-to-focused-panes paths; no human or professional time
  saving is claimed.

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
- GUI acceptance is developer-only; no qualified engineer reviewed the installed
  screens or timings.

## 12. Independent adversarial review (software)

A separate adversarial software reviewer examined `a4fb7d3..HEAD` and the
surrounding admission/graph/viewer code. It confirmed three blockers and they
were fixed before the final build:

1. A bare cross-drawing callout balloon could be treated as a target view
   heading and feed type-level property context. Fixed by
   `bare_target_marker_bubble`: a pure marker heading without a same-view
   printed title/size-note observation is ambiguous, not admitted. S4/S5/S1-2
   have notes and remain admitted.
2. A source/target revision mismatch was not checked at view-link admission.
   Fixed by `source_target_revision_mismatch` (explicit mismatch refuses).
   A blank revision on one side remains navigation-only and never enables a
   comparison (the property gate still requires both revisions).
3. Rule/detector versions were unchanged despite changed rules, so a stale
   Phase 19/20 index could be presented as Phase 21 evidence. Fixed by bumping
   `INDEX_RULE_VERSION` 2.5.0, `VIEW_DETECTION_VERSION` 1.1.0 and
   `DIMENSION_ANNOTATION_VERSION` 2.1.0; existing pages become pending.

The reviewer also identified and the implementation addressed:

- the generic semantic verifier now rejects claimed edge types outside
  `RELATIONSHIP_EDGE_TYPES`;
- type-level subject context is no longer reported for instance-scoped
  subjects;
- `store_view_reference_edges` reports persisted (not merely attempted) edges;
- competing declarations are now recorded on all ambiguous view-assignment
  paths;
- the text-placement tie-break requires two terminations on every pool
  candidate, with a small-margin negative test;
- NULL marker coordinates cannot crash heading matching;
- the GUI evidence-focus path catches page/render failures and does not union a
  distant note into an unusable highlight.

A second review pass then confirmed two remaining blockers and they were fixed
before the final build: (a) the bare-marker gate was bypassed by any same-view
subject, including a note 550 pt away; the gate now requires a printed
title/size note in the heading's own band (<= 260 pt right, <= 24 pt vertical),
and far notes are dropped from the marker-bubble subject set; (b) version bumps
were not enforced on the read/reconcile path; the inspector and reconcile now
detect stale index/view/annotation versions and refuse to present or persist
them. The second review also noted the `view_edges` count is inserted-now (an
idempotent second call reports 0); `view_edges_attempted` is retained and the
reconcile path clears first, so the persisted total is correct.

A third review pass confirmed no blockers for the recorded scenario and found
residual fail-open cases; these were also closed: marker/heading bbox
similarity now tolerates a 5 pt extraction offset (a small marker inside a
wider `3 SNIÐ` label is still not a pure marker heading), a target view without
a heading bbox is ambiguous, missing/empty reference and marker rule versions
are stale, `store_view_reference_edges` itself refuses a stale projection, and
reconcile reports zero admitted view links with a
`view_reference_stale_links_suppressed` count when it suppresses stale edges.

The reviewer also corrected the report's claim that the inspector reads the
persisted edge table: it recomputes the projection by design. This is a software
review, not a qualified-engineer certification.

Because the Phase 5H code-registry manifest freezes `constants.py`, the
`INDEX_RULE_VERSION` bump required an explicit rebaseline entry in
`snapshots/phase5h/phase5h-baseline-manifest.json` and the Phase 5I integrity
record, with the superseded/replacement hashes and reason. The frozen Phase
5F/5G evaluation artifacts and the 11/16 result were not modified.

## 13. Next high-value engineering milestone

Add a **hold-out-validated cross-view comparison admission** for a real drawing
pair where both sides independently carry the same type-level subject and an
explicit property, with revision and unit authority, and no instance-identity
claim. The B41/ZZ-020 S4 case is the natural candidate, but it cannot proceed
until the source plan independently identifies the S4 property; until then, the
correct next step is to improve view-membership evidence for bottom-titled
details, not to infer a source property.

## 14. Final verdict

**VERIFIED CROSS-VIEW ENGINEERING EVIDENCE — PRACTICAL REVIEW VALUE
DEMONSTRATED**

This verdict is limited to what was proven:

- 70 admitted links were reviewed against original PDFs (50 stratified + 20
  held-out); no admitted false positive was observed in that developer/software
  review, and the review is not a corpus-wide precision estimate.
- The B41 S4 → ZZ-020 S4 pathway resolves to an exact printed target detail and
  retrieves the printed type-level property `300x300mm` with explicit unit and
  provenance. S5 and S1-2 provide the same one-sided retrieval.
- The installed DEV GUI navigates from the callout to both focused PDF evidence
  bands in about one second (developer-only measurement).
- No two-sided property comparison, physical-instance identity, revision
  authority or professional time saving is claimed.
- The 43 scale-membership conflicts remain explicit ambiguities, not silent
  promotions; the seven unresolved 20/25 provisional false negatives remain
  refused/ambiguous rather than admitted by weakened rules.

A qualified-engineer review and a human timing study are still required before
any production or professional-efficiency claim.
