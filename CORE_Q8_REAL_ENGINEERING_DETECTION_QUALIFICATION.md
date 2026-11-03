# CORE-Q8 — Real Engineering Cross-Drawing Detection Qualification

Date: 2026-11-01
Repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
Branch: `review/stage3-source-freeze-2026-10-23`

| Item | Value |
|---|---|
| Starting HEAD | `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` |
| Starting tree | `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62` |
| Ending HEAD | `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` (no production change) |
| Ending tree | `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62` |
| Worktree | clean at the start; only additive CORE-Q8 test/report/snapshot files at the end |
| Schema | 18 |
| Native comparison | 1.14.0 |
| Contract | 1.32.0 |
| View-reference binding | 1.0.0 |
| Index rule | 2.7.4 |
| Analysis mode | native-only, offline, no provider, no network, no OCR |
| Installed data | not touched |
| Defender-flagged binary | not executed |

## Executive summary

The 44-sheet collection produces 13 confirmed comparisons because **only 55 of
1,602 supported native dimensions ever acquire an engineering subject**, and
those 55 observations resolve to only **6 type-level subject identities**. The
relationship stage is not the limiting factor: all 25 subject-bearing sibling
pairs (plan parts that call out the same section/detail sheet) are admitted, 0
are refused, and 12 further pairs are redundant anchor duplicates. The 108
graph-resolved page pairs carry no shared subject at all. The 13 comparisons are
all legitimate type-level equalities.

No independently justified, safely admissible missed comparison was established.
Two real plan↔section relationships are genuine engineering candidates, but
admitting them would require crossing the deliberate CORE-Q1 property boundary
(`view_overall_extent` vs `marked_element_extent`) or accepting a section
dimension whose drawn span disagrees with the declared scale by 2.7 %. Both are
recorded as `PENDING_ENGINEER_REVIEW`. **The production result is NO-CHANGE.**

The earliest proven coverage bottleneck is **closed-footprint subject geometry**
(1,334 supported dimensions have no closed footprint at all), followed by
**target-view subject evidence** (13 admitted view links but 0 target subjects).

## A. Verified repository baseline

The checkout, tree, branch and worktree match the task report exactly. All six
reported versions are confirmed in source (`snapshots/core_q8/baseline.json`).

Verified code locations:

| Version | Location |
|---|---|
| `SCHEMA_VERSION = 18` | `bim_engine/constants.py:84` |
| `INDEX_RULE_VERSION = 2.7.4` | `bim_engine/constants.py:131` |
| `NATIVE_DIMENSION_COMPARISON_VERSION = 1.14.0` | `bim_engine/native_dimension_comparison.py:177` |
| `CONTRACT_VERSION = 1.32.0` | `bim_engine/review_contract.py:99` |
| `VIEW_REFERENCE_BINDING_VERSION = 1.0.0` | `bim_engine/native_dimension_comparison.py:182` |
| `VIEW_REFERENCE_VERSION = view-reference/1.1.0` | `bim_engine/view_references.py:45` |

No reset, clean, force-push, push, tag, package or distribution was performed.

## B. Focused engineering capability inventory

Full structured inventory: `snapshots/core_q8/capability-inventory.json`.

| # | Capability | Status | Primary evidence |
|---|---|---|---|
| 1 | Sheet and revision identity | IMPLEMENTED / INTEGRATED / TESTED | `drawing_identity.build_identity` (:1649), `extract_titleblock` (:1517), `classify_identity_applicability` (:2152) |
| 2 | Native dimension extraction | IMPLEMENTED / INTEGRATED / TESTED | `dimension_annotations.detect_dimension_annotations` (:2150), `_local_rectangles` (:1893), `_associate_geometry` (:1949) |
| 3 | General annotation subject association | IMPLEMENTED / INTEGRATED / TESTED | `_mark_association` (:909), `_member_profile_association` (:1112), `_view_heading_association` (:1357), `skill_dimension.general_annotation_dimensions` (:1684) |
| 4 | Grid and member mark association | IMPLEMENTED / INCOMPLETE | member profile is active; `v2_element_binding.parse_grid_span` (:144) / `verify_span_binding` (:278) exist only in the V2 path; the V1 general-annotation path has no grid-span subject class |
| 5 | View-region identification | IMPLEMENTED / INTEGRATED / TESTED | `drawing_views.detect_drawing_views` (:817), `_closed_view_frames` (:706), `store_drawing_views` (:1386) |
| 6 | Section/detail callout extraction | IMPLEMENTED / INCOMPLETE | `references.extract_markers_and_references` (:211), `_glyph_kind` (:98); letter `DEILI` markers remain `marker_kind=unknown` |
| 7 | Source-to-target view resolution | IMPLEMENTED / INTEGRATED / TESTED | `view_references.resolve_target_view` (:664), `build_view_reference_graph` (:1912) |
| 8 | Cross-drawing reference relationships | IMPLEMENTED / INTEGRATED / TESTED | `cross_drawing.build_cross_drawing_graph` (:392), `_shared_section_context_pairs` (:1778) |
| 9 | Cross-view physical subject association | IMPLEMENTED / INCOMPLETE | `cross_view_comparison.compare_cross_view` (:1018), `build_cross_view_inputs` (:592); requires tagged chains |
| 10 | Type-level comparison | IMPLEMENTED / INTEGRATED / TESTED | `skill_dimension.compare_dimension_pairs` (:2327), `dimension_subject` (:2281), `run_native_dimension_comparison` (:3602) |
| 11 | Instance-level comparison | MISSING (intentional) | persisted authority is `scope=type_level` / `deterministic_native_advisory`; `comparison_eligible=False` on mark associations |
| 12 | Cross-revision comparison | IMPLEMENTED / INTEGRATED / TESTED | `_revision_pair_proof` (:1069), `_proven_revision_page_pairs` (:1228); not applicable to this collection |
| 13 | Property compatibility | IMPLEMENTED / INTEGRATED / TESTED | `dimension_subject` (:2281), `visual_comparison.assess_compatibility` (:519), `compare_observations` (:640) |
| 14 | Evidence admission and refusal | IMPLEMENTED / INTEGRATED / TESTED | `_admit_dimension` (:1917), `_view_reference_subject_gate` (:1969), `_admitted_observations` (:1689) |
| 15 | Comparison materialization | IMPLEMENTED / INTEGRATED / TESTED | `_persist_record` (:2782), `_ensure_visual_run` (:2735) |
| 16 | Discrepancy classification | IMPLEMENTED / INTEGRATED / TESTED | `DimensionConsistencySkill` (:2947), `_comparison_state` (:2727), `finding_provenance.merge_producer_finding` (:442) |

No second pipeline was created or considered.

## C. Full real detection funnel

Source: the persisted CORE-Q7 disposable run (`run-20261101-211223-110957dc`),
reproduced at HEAD in `run-20261101-233216-70262b00`. Sanitized evidence:
`snapshots/core_q8/real-funnel.json` and `snapshots/core_q8/regression.json`.
Sheet labels are snapshot-local discovery ranks; no client drawing number,
title, file name or project identifier is recorded.

### Stage counts

| Stage | Entering | Progressing | Refused / lost | Exact reason |
|---|---:|---:|---:|---|
| Sheets identified | 44 | 44 | 0 | — |
| Dimension annotations | 2,983 | 1,602 supported | 1,381 | 997 ambiguous scale/duplicate, 217 observed, 162 refused, 5 partial |
| Supported → engineering subject | 1,602 | **55** | **1,547** | 1,334 no closed footprint; 210 closed footprint but no admitted printed subject; 3 ambiguous geometry |
| Subject identities | 55 observations | **6 identities / 3 marks** | — | U1, U2, HEB160; the U2 view-overall identity has one sheet and no pair |
| Relationship graph | 744 references | 494 callouts, 619 source-view grounded | 435 unresolved, 292 refused, 4 self | target view unresolved (441 evidence instances); no source-grounded target subject (290) |
| View links admitted | 744 | **13** (10 target views, 2 target drawings) | 0 target engineering subjects | target views carry no admitted subject |
| View-scoped subject bindings | 13 links | 0 | 0 | 0 native target subject candidates |
| Graph-resolved page pairs | 108 | 0 with a shared subject | — | the 108 resolved pairs share no printed subject |
| Section/detail sibling pairs | 25 | 25 subject-bearing | 0 refused; 12 redundant | 4 plan parts × 4 subject-directions + 1 profile pair; 12 suppressed by the anchor |
| Comparisons admitted | 25 | **13** | 0 | all type-level |
| Discrepancies / findings | 13 | **0 different, 0 findings** | — | all 13 equal |

Two distinctions matter for interpreting this funnel:

- The 292 refused and 435 unresolved entries are **view-link resolutions**, not
  comparator refusals. The comparator itself refused 0 of the 25 subject-bearing
  sibling pairs.
- None of the 13 admitted comparisons is a view-scoped plan→section comparison.
  All 13 come from the additive sibling rule (plan parts that call out the same
  section/detail sheet). The 13 admitted view links point at section/detail views
  that carry no admitted element-extent subject, so they produce 0 comparisons.

### Subject distribution

| Subject | Property | Direction | Observations | Sheets |
|---|---|---|---:|---|
| `TYPELEVEL:U1` | `marked_element_extent` | horizontal | 8 | SHEET-010..013 |
| `TYPELEVEL:U1` | `marked_element_extent` | vertical | 8 | SHEET-010..013 |
| `TYPELEVEL:U2` | `marked_element_extent` | horizontal | 12 | SHEET-010..013 |
| `TYPELEVEL:U2` | `marked_element_extent` | vertical | 4 | SHEET-010..013 |
| `TYPELEVEL:HEB160` | `member_transverse_extent` | horizontal | 22 | SHEET-016..017 |
| `TYPELEVEL:U2` | `view_overall_extent` | horizontal | 1 | SHEET-018 |

For every subject the persisted mark association reports
`comparison_eligible=False`; that flag belongs to the V2 evidence path. The V1
type-level comparator admits these observations under
`evidence_authority=native_mark_association_candidate` and
`provenance_class=deterministic_native_advisory`, which is the established
authority for this path.

### Why the counts are not "2,983 possible comparisons"

The 1,547 unassociated supported dimensions are not silently dropped comparison
candidates. For 1,334 the producer never yields a closed footprint around the
measured boundaries, so no element identity can be bound without inventing one.
For 210 a footprint exists but no admitted printed mark/profile lies inside it.
Only 3 are ambiguous geometry. This reproduces and refines the CORE-Q2
classification at the current HEAD.

## D. Independent real ground-truth qualification set

Full evidence: `snapshots/core_q8/ground-truth.json`.

The printed values were read from native text spans and checked against locally
rendered crops. The expected comparability was stated before consulting the
comparison output. **This is developer verification, not independent human
engineering certification.** Exact source file names are withheld under the
repository confidentiality rule; each `SHEET-nnn` label is a deterministic
discovery-rank mapping that is reproducible from the isolated run (see
`snapshots/core_q8/README.md`).

| ID | Sheets | Subject / property | Expected | Engine outcome | Status |
|---|---|---|---|---|---|
| REAL-01 | 010–013 | U1 / marked extent, 2000×2000 | equal | 3 H + 3 V equal comparisons | admitted; printed value confirmed |
| REAL-02 | 010–013 | U2 / marked extent, 1500×1500 | equal | 3 H + 3 V equal comparisons | admitted; printed value confirmed |
| REAL-03 | 016–017 | HEB160 / transverse extent, 190 | equal | 1 equal comparison | admitted; printed value confirmed |
| REAL-04 | 010→018 | U1 plan 2000 vs U1 section overall 2000 | human would consider comparable | refused: `view_overall_extent` ≠ `marked_element_extent` | `PENDING_ENGINEER_REVIEW` |
| REAL-05 | 010→018 | U2 plan 1500 vs U2 section overall 1500 | tentatively equal | refused: printed section 1500 is not an admitted measurement (drawn span 1541 mm at 1:20, 2.7 % error) | `PENDING_ENGINEER_REVIEW` |
| REAL-06 | 018 | U2 / `view_overall_extent` 550 | view overall is printed 1500; 550 is a component | 550 persisted as view overall; no comparison | `PENDING_ENGINEER_REVIEW` |
| REAL-07 | 009 | overview plan U1/U2 labels, no pad dimension | no comparison | 0 subjects, 0 comparisons | correct negative |
| REAL-08 | 024 | letter `DEILI` details with profile labels | no comparison (no transverse dimension) | 0 subjects, 0 comparisons | correct negative |
| REAL-09 | 010–013→018 | plan callouts to foundation section | view-scoped binding only if target has a subject | 0 admitted links, 0 target subjects | correct refusal with documented marker gap |

### What is *not* proven

- No real discrepancy was labelled. The real set has zero confirmed
  discrepancies, so real-discrepancy recall cannot be claimed.
- REAL-04/05 are candidate missed comparisons, not admissible ground truth. A
  qualified engineer must decide whether a section view's overall width is the
  same engineering property as a plan footprint extent.
- REAL-06 is a classification limitation, not a false comparison: it produces no
  counterpart and therefore no finding.

## E. Audit of the existing 13 comparisons

All 13 records were checked individually (`snapshots/core_q8/real-funnel.json`).

| # | Subject / property / direction | Value | Pair | Revision claim | Basis |
|---|---|---|---:|---|---|
| 1 | HEB160 / member transverse / H | 190 = 190 | 016→017 | none | shared section reference context |
| 2–4 | U1 / marked extent / H | 2000 = 2000 | 010→011, 010→012, 010→013 | none | shared section reference context |
| 5–7 | U1 / marked extent / V | 2000 = 2000 | 010→011, 010→012, 010→013 | none | shared section reference context |
| 8–10 | U2 / marked extent / H | 1500 = 1500 | 010→011, 010→012, 010→013 | none | shared section reference context |
| 11–13 | U2 / marked extent / V | 1500 = 1500 | 010→011, 010→012, 010→013 | none | shared section reference context |

Audit findings:

- **Scope:** all 13 are `type_level`; none claims physical-instance identity.
- **Authority:** all 13 are `deterministic_native_advisory` /
  `native_mark_association_candidate`; none is a confirmed design defect.
- **Evidence completeness:** all 13 carry both source and target coordinates,
  page identity, mm unit basis, declared scale 1:50, and per-side
  `evidence_geometry`. Recomputed equality agrees with the persisted outcome.
- **Revision handling:** the pairs include distinct printed issues (E/F/G/H) on
  *different* sheet numbers. The engine correctly makes no revision claim. This
  is a type-level consistency check between related sheets, not a revision
  difference.
- **Independence:** the 12 U1/U2 records are 3 non-overlapping target sheets ×
  2 subjects × 2 directions, anchored to SHEET-010. They are not duplicates.
- **Topology:** the four foundation-plan sheets share the same section/detail
  reference context; the two wall-plan sheets do too. No relationship edge or
  revision chronology is invented.
- **Decision:** equality is justified for all 13. No incorrect subject binding,
  no incorrect property comparison and no false discrepancy was found. No
  comparison silently disappeared or changed meaning in the regression.

## F. Synthetic adversarial fixtures

The new suite `tests/test_core_q8_detection_qualification.py` drives 15 real
PDFs through extraction → indexing → references → view detection → native
comparison. `snapshots/core_q8/fixture-results.json` records expected vs
observed; all 15 pass. The established CORE-Q5 builders are reused unchanged
rather than duplicated.

| Requirement | Case | Expected | Observed | Refusal path |
|---|---|---|---|---|
| 1. same subject equal, plan/section | `plan_section_equal` | admit equal | 1 equal, view-scoped | — |
| 2. same subject different | `plan_section_different` | admit different | 1 different, 1 finding | — |
| 3/4. section/detail relationship | same view-scoped `SNIÐ` class as 1/2 | admit/refuse per value | as above | letter `DEILI` targets are refused as unresolved (documented gap) |
| 5. valid reference, no subject continuity | `no_subject_continuity` | refuse | 0 comparisons | different printed mark |
| 6. two different elements, same mark | `same_mark_two_values` | refuse | 0 comparisons | same-mark disagreement on one sheet |
| 7. equal values, different properties | `different_properties` | refuse | 0 comparisons | U1 vs HEB160 is not a shared subject |
| 8. ambiguous reference | `ambiguous_reference` | refuse | 0 comparisons | `view_reference_ambiguous` |
| 9. adjacent plan regions | `adjacent_equal_values` | admit only the shared subject | 1 equal U1; U2 absent | U2 never borrowed |
| 10. relationship, missing target subject | `missing_target_subject` | refuse | 0 comparisons | target view has no subject |
| 11. revision change | `revision_relationship` | no general-annotation comparison | 0 comparisons | CORE 3B owns revision semantics |
| 12. body-text page-level context | `body_text_context` | type-level only | 1 equal, `cross_view=None` | relationship object empty (limitation) |
| 13. OCR-only source | `ocr_only_reference` | refuse | 0 comparisons | no native reference |
| 14a. incompatible scale | `incompatible_scale` | refuse | 0 comparisons | target annotation ambiguous (1:100 declared, 1:50 drawn) |
| 14b. incompatible direction | `incompatible_direction` | refuse | 0 comparisons | target vertical only; no shared direction |
| 15a. conflicting identity | `conflicting_identity` | refuse | 0 comparisons | repeated target number |
| 15b. missing identity | `missing_identity` | refuse | 0 comparisons | referenced drawing absent |

Value independence is proved separately: `plan_section_equal` and
`plan_section_different` have the same `element_identifier`, `property_name`,
`direction` and `subject_key`; only the target value (2000 vs 2100) changes.
The equality case creates no finding; the difference case creates exactly one
advisory finding with two-sided evidence.

Most negative cases are refused **before** the comparator, because the pair never
becomes subject-bearing (for example the target has no admitted subject or the
only relation is a body note). Only `ambiguous_reference` reaches the view-link
gate and records `view_reference_ambiguous`. In every negative case the safety
property is the same: no comparison record and no finding is invented, and the
upstream reason is named in the table.

## G. Root-cause ranking of missed valid comparisons

No safely admissible missed comparison was established. The ranking below is by
*engineering relevance and generalizability*, not by raw record count.

| Rank | Earliest proven bottleneck | Real impact | Risk | Complexity | Assessment |
|---|---|---|---|---|---|
| 1 | Closed-footprint subject geometry | 1,334 supported dimensions have no closed footprint | Low if conservative; high if loosened | High (new footprint model for walls/slabs/open sections) | Largest coverage bottleneck; not one bounded correction |
| 2 | Target-view subject evidence | 13 admitted view links → 0 target subjects; 0 view-scoped comparisons | Medium | Medium-high | The referenced section/detail views carry no admitted element extent |
| 3 | Section overall-extent vs element-extent property boundary | 2 candidate relationships (REAL-04/05) | High (would weaken CORE-Q1) | Medium | Must remain refused without a separate authorized property rule |
| 4 | Letter `DEILI` callout/marker classification | Letter detail views exist; none become callout references | Medium (letters are also grid axes) | Low-medium | Bounded, but still yields 0 comparisons because the target details have no admitted transverse subjects |
| 5 | V1 grid-span subject association | Many grid dimensions remain unassociated | Medium (axes repeat across quadrants) | Medium | Best next coverage candidate **after** a read-only repeat-span inventory |
| 6 | Missing section overall dimensions (scale disagreement) | REAL-05's 1500 is not admitted | Medium | Low | Admitting a 2.7 % scale disagreement is not safe |
| 7 | Cross-view requires tagged chains | 0 chains in this collection | Low | — | Not a defect; prerequisite absent |
| 8 | Body-mention relationship provenance | 1 synthetic comparison has `relationship={}` | Low | Low | Evidence-completeness gap, not a missed comparison |

Earliest blocking stages for the candidates:

- REAL-04: stage 6/7 (subject property + property compatibility).
- REAL-05: stage 4/6 (the measurement is not admitted; then property).
- View-scoped path generally: stage 6 (target-view subject evidence).
- Detail letter callouts: stage 4 (reference/marker extraction).
- General coverage: stage 4 (closed-footprint geometry).

## H. NO-CHANGE result

Conditions for implementing a correction were not all met:

1. **A genuine missed comparison or incorrect classification is independently
   established?** No safely admissible missed comparison. REAL-04/05 are
   candidates pending engineer review; REAL-06 is a limitation with no
   comparison effect.
2. **Is the precise root cause reproduced?** Yes for all candidate losses, but
   the root causes are deliberate boundaries or a broad geometry gap.
3. **Is a small generalizable correction available?** Not within the existing
   safe boundaries. The only value-producing fix would relax the CORE-Q1
   `view_overall_extent`/`marked_element_extent` distinction, which the task
   explicitly forbids.
4. **Do identity and property admission rules remain safe?** Only if no change is
   made.
5. **Do negative controls demonstrate no new unsafe bindings?** The new suite
   confirms the current rules refuse every negative control.

**NO production source change was made.** No version bump, no schema change, no
bridge/desktop/installer change, no re-index of any installed project.

## I. Before/after engineering measurements

Because the production behaviour is unchanged, before and after are identical.
Measurements are kept separate for the real collection and the synthetic
fixtures; no combined accuracy percentage is computed.
Files: `snapshots/core_q8/before-after.json`.

### Real collection

| Metric | Before | After |
|---|---:|---:|
| Verified comparable relationships | 13 | 13 |
| Correct comparisons admitted | 13 | 13 |
| Valid comparisons missed | 0 safely admissible | 0 safely admissible |
| Correct equality confirmations | 13 | 13 |
| True discrepancies detected | 0 | 0 |
| False discrepancies | 0 | 0 |
| Incorrect subject bindings | 0 | 0 |
| Incorrect property comparisons | 0 | 0 |
| Correct refusals | 3 | 3 |
| Incorrect refusals | 0 | 0 |
| Findings with complete two-sided evidence | 0 | 0 |
| Processing time (extract / index / detect) | 9.12 s / 20.36 s / 0.58 s | 9.12 s / 20.36 s / 0.58 s |

### Synthetic fixtures

| Metric | Before | After |
|---|---:|---:|
| Fixture cases | 15 | 15 |
| Cases passing the independent expectation | 15 | 15 |
| Correct admissions | 4 | 4 |
| Correct refusals | 11 | 11 |
| True discrepancies detected | 1 | 1 |
| False discrepancies | 0 | 0 |
| Incorrect subject bindings | 0 | 0 |
| Incorrect property comparisons | 0 | 0 |
| Findings with complete two-sided evidence | 1 | 1 |

Precision/recall are **not** computed for real discrepancy detection: the real
labelled population contains 0 confirmed discrepancies and 13 confirmed equal
comparisons. A ratio would be meaningless.

## J. 44-sheet regression

The real collection was re-run at HEAD into a fresh disposable directory
(`snapshots/core_q8/regression.json`). Every engineering figure is identical to
the CORE-Q7 baseline:

| Metric | Baseline | HEAD re-run |
|---|---:|---:|
| Sheets / identities | 44 / 44 | 44 / 44 |
| Annotations total | 2,983 | 2,983 |
| Supported | 1,602 | 1,602 |
| Ambiguous / observed / refused / partial | 997 / 217 / 162 / 5 | 997 / 217 / 162 / 5 |
| Subject observations | 55 | 55 |
| Distinct subject identities | 6 | 6 |
| Comparisons | 13 | 13 |
| Equal / different | 13 / 0 | 13 / 0 |
| Findings | 0 | 0 |
| Pairs considered / admitted / refused / redundant | 25 / 13 / 0 / 12 | 25 / 13 / 0 / 12 |
| Related page pairs | 108 | 108 |
| Cross-view distinct views | 267 | 267 |
| Cross-view admitted pairs | 0 | 0 |
| View-reference status | not_applicable | not_applicable |
| Cross-revision status | not_applicable | not_applicable |

Comparison identity: the 13 `(subject, property, direction, source value, target
value, source sheet, target sheet, state)` keys are identical; 0 only-before, 0
only-after, 0 engineering-field mismatches. No accepted review, finding or
comparison changed meaning.

CORE-Q1–Q7 preservation is additionally covered by the focused suites:
termination measurement, footprint recovery, conflicting-mark refusal, V-family
view-heading semantics, value-independent identity, target-view resolution,
CORE-Q5 callout scoping, CORE-Q6 read-only projection and CORE-Q7 relationship
semantics all pass.

## K. Automated tests and limitations

| Suite | Result |
|---|---|
| `tests/test_core_q8_detection_qualification.py` | 17 passed |
| Focused CORE-Q1..Q8 + CORE 3B/3B-P/3B-F | 179 passed |
| Isolated full Python suite | **partial**: 47 of 236 files completed; 44 passed; 1 documented failure; 2 environment-gated modules skipped. Full-suite pass not claimed. See `snapshots/core_q8/suite-isolated.json` and `.log`. |
| Real collection re-run | 44/44 pages, 30.06 s total, deterministic engineering result |
| Fixture matrix | 15/15 cases pass |

The partial isolated run included every CORE-Q1..Q8, CORE 3A/3B/3B-P/3B-F,
dimension-annotation, drawing-view, engineering-subject and member-profile file,
all passing. The one failure is the documented `test_detection.py` →
`run_liveness.py: socket` import audit; the two installer files are skipped
without the frozen qualification build environment (direct run: `1 skipped`).
The complete 236-file run was stopped after 47 files for the bounded window, so
this is **not** a single-process or full-suite pass.

Known limitations, unchanged:

- `tests/run_liveness.py` socket-import audit failure is a known environment
  issue; offline-security rules were not weakened to make it pass.
- The single-process long-lived CPython access violation (`0xc0000005` in
  `python312.dll`) remains unresolved; the isolated runner is not evidence that a
  long-lived production analysis process is safe.
- No provider, network or OCR inference occurred. The previously Defender-flagged
  frozen executable was not executed.
- No installed user data (`%LOCALAPPDATA%\Teikningayfirferd`) was read or written.
- Fixtures are synthetic and prove admission/refusal, not real-project accuracy.
- Letter `DEILI` callouts are not admitted as callout references; this is a
  documented reference-class gap, not exercised as a positive case.
- A body-mention type-level comparison persists an empty `relationship` object.
  This is an evidence-completeness gap, recorded here and not corrected because
  the task forbids adding a reporting-only feature as the primary change.
- The real ground-truth set has no confirmed discrepancy; real-discrepancy recall
  is therefore not claimable.

## L. Recommended next bounded engineering improvement

**Grid-span subject association in the V1 general-annotation path, after a
read-only repeat-span inventory.**

Why this is the single highest-value next task:

- It is the only large unassociated class that already has a deterministic,
  value-independent identity vocabulary in the repository
  (`v2_element_binding.parse_grid_span`, `direction_for_element`,
  `verify_span_binding`).
- It generalizes to nearly every structural plan/elevation and does not require a
  new geometry model, provider, OCR or schema.
- It can be admitted fail-closed: a dimension is a grid-span candidate only when
  both termination ends coincide with printed axis bubbles on the same view, the
  two axis labels are unambiguous, the local scale agrees, and the page is in an
  existing admitted relationship. The subject is `GRID:<axisA>-<axisB>` and
  remains type-level/advisory.
- Its principal risk is real: axis labels repeat across quadrants and elevations,
  so a span must be scoped to the same view/scale and the exact axis pair. The
  read-only inventory must first prove that the same axis pair is dimensioned on
  at least two related sheets in this collection; otherwise the change adds no
  comparison and should not be implemented.

Do **not** implement the property-boundary change for REAL-04/05, the letter
`DEILI` callout classifier, or a footprint-model expansion under this report.
Each requires separate authorization and its own adversarial review.

## Final response checklist

1. **Starting/ending HEAD and tree:** `1c97bcaf…` / `bb48f495…` both, no
   production change.
2. **Branch/worktree:** `review/stage3-source-freeze-2026-10-23`; clean at start;
   only additive CORE-Q8 test/report/snapshot files at the end.
3. **Real engineering qualification coverage:** 44/44 sheets, 2,983 annotations,
   1,602 supported, 55 subjects, 6 identities, 13 comparisons, 13 equal, 0
   different, 0 findings.
4. **Independently validated real comparison opportunities:** 13 admitted and
   printed-value-confirmed; 2 candidate plan↔section relationships are
   `PENDING_ENGINEER_REVIEW`, not validated as admissible.
5. **Audit of the 13:** all legitimate type-level equalities with complete
   two-sided evidence; no false discrepancy, incorrect binding or property
   comparison.
6. **Genuine missed comparisons:** 0 safely admissible. 2 candidates are blocked
   by deliberate rules; 1 printed section value is not an admitted measurement.
7. **Earliest proven bottlenecks:** closed-footprint subject geometry (1,334
   supported dimensions); target-view subject evidence (13 admitted view links, 0
   target subjects).
8. **Production correction:** none (NO-CHANGE).
9. **Before/after true and false detection:** identical — 13 correct equalities,
   0 true discrepancies, 0 false discrepancies on the real set; 1 true synthetic
   discrepancy, 0 false synthetic discrepancies.
10. **Real 44-sheet impact:** none; all engineering fields and 13 comparison keys
    are unchanged.
11. **Focused and isolated suites:** 179 focused passed; 17 CORE-Q8 passed; 15/15
    fixture matrix passed; isolated fresh-process run reached 47/236 files with
    44 passing, 1 documented `run_liveness.py` audit failure and 2
    environment-gated installer skips (full-suite pass not claimed).
12. **Security/environment limitations:** native-only, offline, no provider, no
    network, no OCR, no installed data, no Defender-flagged binary; known
    `run_liveness.py` audit failure and the unresolved single-process native
    crash risk remain.
13. **Artifact paths:** `CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md`,
    `snapshots/core_q8/`.
14. **Local commits:** none (no production change; additive artifacts left
    uncommitted).
15. **Single highest-value next task:** bounded V1 grid-span subject association,
    gated by a read-only repeat-span inventory.

## Status distinctions

- **PROVEN:** 44/44 identities; 2,983/1,602/55/6/13/13/0 counts; 1,334
  no-closed-footprint supported dimensions; 13 admitted view links with 0 target
  subjects; 13 comparisons are type-level equalities with complete evidence.
- **IMPLEMENTED:** nothing in production. Additive qualification fixtures, tests,
  tools and reports only.
- **VERIFIED:** focused suites (179 + 17 tests), fixture matrix (15/15), real
  re-run with identical engineering fields, native-only/no-network conditions.
- **NOT VERIFIED:** installed GUI, any real discrepancy, engineer certification
  of REAL-04/05/06, letter `DEILI` positive admission, and a complete isolated
  full-suite pass (47/236 files completed, no new failure found).
- **BLOCKED:** a safe comparison-coverage correction. The only value-producing
  path would weaken the CORE-Q1 property boundary; a safe correction is not
  available under the current authorization.

## Final verdict

**NO-CHANGE — QUALIFICATION COMPLETE.** No production implementation was made, so
no implementation gate is claimed. The real collection's 13 comparisons are
accurate and complete for the subjects the engine can currently identify; the
constraint is engineering subject geometry and target-view evidence, not the
comparator.
