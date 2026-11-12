# CONSTRUCTION REVIEW-18 — Scope and Existing Capabilities

**Date:** 2026-11-09
**Source HEAD:** `dab60c9` (committed AE-1 baseline) plus the uncommitted CR1–CR18
working tree. CR18 is uncommitted, unreleased, not pushed and not independently
reviewed.
**Slice status:** one bounded integrity correction implemented in source and
verified; new metric multi-discipline acquisition is **BLOCKED** (see
`CONSTRUCTION_REVIEW_18_METRIC_MULTIDISCIPLINE_SOURCES.md`).

---

## 1. Source and checkpoint verification

The CR17 checkpoint
`C:\Users\goe\Build\_archive\teikningayfirferd\cr17-source-checkpoint-20261109T2005Z`
was hashed file-by-file against its own `_checkpoint-manifest.json`:

- 5,074 manifest entries
- 0 missing files
- 0 SHA-256 mismatches

The checkpoint was read only. It was not modified, moved or used as a source of
new work. Snapshot artefacts for CR15–CR17 are not all present in the working
tree; the checkpoint remains the preserved evidence.

The working tree contains the accumulated CR1–CR17 source and reports. CR18 does
not reset, stash, discard, stage, commit, push, tag or install anything.

---

## 2. Mandatory existing-capability assessment

The actual source was inspected. Status vocabulary:

- **EXISTING AND WORKING** — implemented and reached by the normal pipeline.
- **EXISTING BUT NOT INTEGRATED** — implemented but not reached, or not projected.
- **EXISTING BUT INCORRECT** — implemented with a demonstrated defect.
- **EXISTING BUT INSUFFICIENT** — implemented but cannot answer the question.
- **GENUINELY MISSING** — not implemented.

| # | Capability | Status | Actual owner / evidence |
|---|---|---|---|
| 1 | Project-folder intake and source registration | EXISTING AND WORKING | `controller.ProcessingController`, `discovery`, `run_inputs` / `run_input_pages` (Core 2) |
| 2 | Sheet identity and revision handling | EXISTING AND WORKING | `drawing_identity`, native/fused/OCR field authority, CORE 3B cross-revision identity gates |
| 3 | Discipline / view classification | EXISTING BUT PARTIAL | `drawing_views`, `view_segmentation`; no discipline-specific classifier |
| 4 | Native text/vector extraction and indexed geometry | EXISTING AND WORKING | `extraction`, `spatial_geometry.SpatialIndex`, `page_geometry` |
| 5 | Metric and imperial quantity interpretation | EXISTING AND WORKING | `engineering_quantity` (CR16), exact normalisation, non-length refusal |
| 6 | Scale/view qualification | EXISTING AND WORKING | `drawing_views`, `scale_convention`, local declaration authority |
| 7 | Dimension lines, terminations and measurement subjects | EXISTING AND WORKING | `dimension_annotations`, `_candidate_lines`, `_termination` |
| 8 | Feature-span and closed-footprint subjects | EXISTING AND WORKING | `measurement_subject.feature_span_subject` (CR17), closed footprint stage D |
| 9 | Grid, level and view-reference evidence | EXISTING AND WORKING | `grid_axes`, `grid_correspondence`, `view_references`, `printed_callouts` |
| 10 | Drawing and element relationships | EXISTING AND WORKING | `references`, `reconcile`, `relationship_edges`, `drawing_views` |
| 11 | V1/V2 comparison engine | EXISTING AND WORKING | `native_dimension_comparison`, `skill_dimension.compare_dimension_pairs`, V2 ledger/materialisation |
| 12 | Engineering checks R-A–R-J4 | EXISTING AND WORKING | `rules.py` (R-A1…R-H1), `duplicate_dimension` (R-I1), `dimension_chain` (R-J1), `foundation_pads` (R-J2), `opening_schedule` (R-J3), `opening_property_consistency` (R-J4) |
| 13 | Correspondence contracts | EXISTING AND WORKING | `correspondence_contract`, `duplicate_submission`, `grid_subject_comparison`, `project_property_consistency` |
| 14 | Adaptive full-review execution | EXISTING AND WORKING | `adaptive_analysis` plan, normal offline full-review profile |
| 15 | Results, CR9 grouping and human review | EXISTING AND WORKING | review contract, `bulk_review`, review service, Results projections |
| 16 | Evidence marking, PDFs and Icelandic assistant | EXISTING AND WORKING | evidence anchors, `report_pdf`, `review_assistant` |
| 17 | Native Tauri/WebView2 application and persistence | EXISTING AND WORKING | Rust commands, isolated roots, SQLite schema 18 |

---

## 3. Existing Element Intelligence Map

This is what the product already recognises. It is deliberately not replaced by
CR18.

| Rule / owner | Recognised class or property | Identity | Permitted context | Consumer | Invoked by normal full review | Refusal / evidence |
|---|---|---|---|---|---|---|
| R-J3 `opening_schedule` | printed door/window type `H`/`G` | printed type mark + project drawing series | architectural plan/elevation/section + positively identified schedule | existing findings lifecycle | yes, when schedule evidence exists | undefined mark = advisory inquiry; `D`/`V`/`W` refused |
| R-J4 `opening_property_consistency` | clear/fabricated opening property | same printed type mark + closed opening rectangle + two dimension texts | same measurement basis only | `compare_dimension_pairs` | yes, when opening geometry and scale exist | incompatible basis (fabrication vs hole) refused; same-page disagreement refused |
| R-J2 `foundation_pads` | foundation type `Undirstaða` / `Ux` | type mark + native class note + closed plan footprint | dedicated type view and single-scale foundation plan | existing findings lifecycle | yes, when foundation evidence exists | U1/U4/U5/U10 and competing/ambiguous cases refused |
| R-J1 `dimension_chain` | consecutive termination-bounded chain | geometric chain, not printed values | one grounded view + explicit scale + mm | existing findings lifecycle | yes, when a chain qualifies | competing partition/overall, inexact endpoint, overlap refused |
| R-I1 `duplicate_dimension` | same measured closed-footprint extent | geometry + printed values | admitted stage-D closed footprint | existing findings lifecycle | yes | two different values on one extent = advisory inquiry; equal = completed check |
| CR1/CR2 `grid_subject_comparison` | grid-axis span | canonical axis pair inside a confirmed Q12 correspondence | confirmed cross-page grid system | `compare_dimension_pairs` | yes (first-pass corrected in CR13) | ambiguous axis, non-mm, missing scale, competing reading refused |
| CR3 `project_property_consistency` | tagged level / printed cover declaration | printed project scope + printed identity | coherent project number series | `compare_dimension_pairs` | yes, pages with explicit property evidence | tie/absent authority refused |
| G4A `duplicate_submission` | duplicate submission of the same sheet | native project/title/scale + page-structure Jaccard + exact native dimension match | two different source documents | `compare_dimension_pairs` | yes, when evidence exists | equal drawing number is corroboration only; absent is recorded |
| G4C/G4D/G4E/G4F/G4G | stage E component / view / callout relationships | printed designation, footprint, callout, view relationship | only with validated leaders/views/authority | read-only evidence; no comparison by itself | yes (evidence projection) | leader/region/view ambiguity refused |
| CORE 3A/3B | cross-view / cross-revision type-level dimension comparison | explicit printed mark + property + direction; printed title-block identity | same sheet different view / same printed base different revision | `compare_dimension_pairs` | yes | boundary-crossing, ambiguity, OCR-only identity refused |
| CR17 `feature_span` | generic native feature-to-feature spacing | page/view/orientation/boundaries/feature extents/scale; **no printed value** | one page, one grounded view | evidence only; no comparison | yes | missing/competing feature line refused; **CR18 adds value-selection withholding** |

**Conclusion.** The product already has substantial element and property
intelligence. CR17's `feature_span` is a generic geometric spacing and must not
be promoted to a wall, opening, column, beam or physical instance. No new
element classifier is justified by the available source evidence.

---

## 4. Selected CR18 change

The mandatory priority order selects **Priority 1 — a correctness/integrity
defect**:

> The printed value can influence which parallel dimension line and measured
> extent is selected before the feature-span subject identity is built. The
> final identity excludes the value, but that does not make the upstream
> selection value-independent.

CR18 therefore changes evidence qualification, not the comparator, not the
schema, not the planner and not a new geometry engine. The exact audit and the
rejected alternative are in
`CONSTRUCTION_REVIEW_18_VALUE_INDEPENDENCE_AUDIT.md`.

No new engineering rule, element class, provider, OCR/VLM path, scheduler,
bridge command, installer or installed data is included.
