# CONSTRUCTION REVIEW-8 — Scope decision

**Date:** 2026-11-09
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**HEAD at start:** `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No commit, push, tag, installer or release was made.

## 1. Phase 0 — source state preserved

The working tree contained the accumulated AE-2A and CR1–CR7 work. It was not
reset, stashed, reformatted or discarded. The external CR7 checkpoint
`C:\Users\goe\Build\_checkpoints\cr7-source-20261109` was verified against its
manifest:

- 44 file hashes checked, 0 missing, 1 pre-existing mismatch
  (`ADAPTIVE_ENGINE_2A_ACCEPTANCE.md`, last written 2026-11-08, before this
  slice) and 5 directory entries that cannot be hashed as files;
- `HEAD.txt` matches the repository HEAD;
- the CR7 snapshot and tooling are present.

Versions observed at the start of CR8 (unchanged by this slice unless stated):

| Version | Value |
|---|---|
| `SCHEMA_VERSION` | 18 |
| `INDEX_RULE_VERSION` | 2.9.12 |
| `RULE_SET_VERSION` | 3.6.0 → **3.7.0** |
| `TAGGED_DIMENSION_EXTRACTOR_VERSION` | 2.2.0 |
| `DIMENSION_ANNOTATION_VERSION` | 2.15.0 |
| `SPATIAL_GEOMETRY_VERSION` | 2.1.0 |
| `CONTRACT_VERSION` | 1.45.0 → **1.46.0** |
| `COVERAGE_VERSION` | 1.14.0 → **1.15.0** |
| `REPORT_VERSION` | 1.5.19 → **1.5.20** |
| `ASSISTANT_VERSION` | 1.3.7 → **1.3.8** |
| `FOUNDATION_PAD_VERSION` | — → **1.0.0** |

## 2. Phase 1 — targeted CR7 review

### 2.1 R-J1 discrepancy sensitivity

A controlled production-path probe
(`snapshots/construction_review_8/tools/phase1_cr7_sensitivity.py`,
results in `phase1_cr7_sensitivity.json`) drew exact 300 + 200 + 300 mm
geometry and varied only the printed overall value:

| Case | Overall printed | Dimension status | R-J1 outcome |
|---|---:|---|---|
| exact | 800 | supported, scale error 0.0 % | consistent exact |
| rounding | 801 | supported, 0.12 % | consistent within rounding |
| beyond rounding | 803 | supported, 0.37 % | one arithmetic inquiry (−3 mm) |
| moderate | 810 | supported, 1.23 % | one arithmetic inquiry (−10 mm) |
| large | 840 | **ambiguous**, 4.76 %, scale agreement 0 | **no chain** — refused `no_parallel_overall_dimension` |
| huge | 1000 | **ambiguous**, 20 %, scale agreement 0 | **no chain** — refused |
| geometric gap | 800 | supported | refused `no_parallel_overall_dimension` |
| segment printed 600 | 800 | segment **ambiguous** | no chain |
| segment printed 305 | 800 | segment supported (1.67 %) | one arithmetic inquiry (+5 mm) |

**Findings.** A printed error up to the existing 2 % dimension-admission
tolerance is visible to R-J1. An error larger than 2 % makes the affected
dimension `ambiguous` and it is excluded before R-J1, so the chain is refused
rather than reported. This is a real **false-negative boundary**, not a defect
in R-J1: the upstream dimension is not qualified, and weakening that gate would
make every unqualified dimension chain-eligible.

A separate lower-authority investigation candidate would require:
one supported/ambiguous native dimension, a real line and both terminations,
one grounded view with an explicit scale and mm unit, and an independently
supported drawn span between the same terminations. If the printed value
disagrees with that drawn span beyond tolerance, the dimension is
**"printed value disagrees with drawn geometry"**. It must not reuse the chain
arithmetic claim, must not call the dimension fully qualified, and must remain
advisory. That candidate was **not implemented** in CR8; it is recorded as the
exact follow-up contract.

### 2.2 Real-source qualification sample

A stratified read-only sample
(`snapshots/construction_review_8/tools/phase1_cr7_chain_sample.py`,
`phase1_cr7_chain_sample.json`) re-derived 164 structurally coherent candidate
chains from the preserved 116-sheet run (2,561 supported readings, 25 sheets,
93 views, scales 1:10/1:20/1:50, 2–8 segments) and sampled 25 across scale and
segment count. All 25 sampled chains are contiguous (boundary tolerance
0.15 pt) and arithmetically coherent. R-J1 qualified 114 of the 164 candidates
after its competing-partition and same-extent-conflict gates.

**Findings.** No incorrect association was observed in the sampled set. This
is not a claim of zero false associations in the population; the 50 candidates
not qualified by R-J1 were not classified as wrong or correct, merely excluded.

### 2.3 The 1,032 duplicate-identifier findings

Evidence: `snapshots/construction_review_8/phase1_duplicate_findings.json`.

- `R-E1` (duplicate identifier): 12 findings.
- `R-E2` (one reference resolving to several exact targets): **1,020** findings.
- The 1,020 R-E2 findings collapse to **11 distinct `(identifier, exact target
  set)` groups**. Twelve identifiers appear in R-E1, all with the same two-page
  pattern.
- Every group pairs an individual sheet PDF with
  `Itarleg-greinargerd-PILOT 0_9_0 44-sheet disposable.pdf`, a 47-page combined
  report containing those same drawing pages. `C50.341` appears on three pages
  (the combined PDF twice and the individual sheet), producing 291 repeated
  R-E2 rows.

**Conclusion.** The volume is one underlying duplicate-submission condition
(a combined pack plus its constituent sheets) repeated per reference occurrence,
not 1,020 independent drawing defects. No rule defect was found and nothing was
suppressed. Follow-up (not CR8): group findings by
`(rule_id, identifier, exact target set)` for presentation while preserving every
source page/anchor and the underlying rows. That is a findings-presentation
change, not a CR8 element capability.

## 3. Phase 2 — real construction-element evidence

The authorized real collections are:

- `C:\Users\goe\TeikningayfirferdAcceptance\SLN21-Full-116-20261017\pdfs`
  (116 native structural sheets, one project SLN21 / 21031);
- `C:\Users\goe\TEIKNINGAYFIRFERD_REAL_WORLD_TEST_SUITE\02_17184_NATIVE`
  and the preserved archive run (structural steel/concrete detailing);
- `C:\Users\goe\Build\drawing-corpus\generalization-1\originals` (19 families,
  mixed native/raster, architectural/structural/plumbing/electrical).

The engine already contains: native text/vector extraction; spatial footprint and
rectangle reconstruction; view segmentation and explicit-scale qualification;
tagged element chains; A–G subject stages; grid-axis classification; printed
callouts; source-pointer localization; cross-drawing references; project-property
consistency; OCR documentary evidence; and R-J1 dimension chains.

### 3.1 Candidate assessment

| Candidate | Real evidence | Decision |
|---|---|---|
| Opening geometry (doors/windows) | The 44-sheet structural set has `D1–D3`/`V1–V6` marks, but the inspected context is a detail/view callout or view-label role and no opening schedule or admitted opening-width evidence was found. The 19-family corpus has no native opening marks at the required level. | Rejected — insufficient evidence. |
| Wall/face relationships | No value-independent wall class or wall-face identity in the available native plans; a generic parallel-line span would overclaim a wall. | Rejected — semantic identity missing. |
| Building levels/datums | 74 bare level spans exist in the 116 collection, but none sits on a drawn level line within 6 pt; they occur in notes/schedules. CR3 already handles tagged levels with a printed identifier. | Rejected — no independent geometry. |
| Construction-detail components | Existing G4D–G4F leader/footprint/designation rules already cover this; G4G/G4H found no real same-component cross-view pair. | Rejected — duplicate of existing capability. |
| **Foundation/footing type (Undirstaða)** | **Strong real evidence**: a native class note `Undirstöður U1 til U9 eru sýndar á teikningum…`; dedicated `Undirstaða Ux` plan views on S1-001–S1-006 at 1:20/1:50; closed solid native pad footprints corroborated by printed plan dimensions on both axes; standalone `Ux` marks adjacent to pads on foundation plans B41/B42/B43/B44/A41/A42/A43/A44; one shared native project number `21031` on every page. | **Selected.** |

### 3.2 Selected capability

**Foundation type vs foundation-plan occurrence consistency.**

- **Element class:** cast foundation/footing type (`Undirstaða`), established by
  the printed type heading and class note, not by a letter-shape heuristic.
- **Type identity (value-independent):** `(project number, printed type mark)`.
  The type definition is the dedicated type view; its plan extents come from a
  closed native footprint corroborated by supported native dimensions at the
  view's explicit scale.
- **Occurrence property:** the measured plan footprint of one pad-like closed
  native rectangle adjacent to one standalone printed type mark on a
  single-scale page-scope plan view.
- **Check:** every qualified occurrence of the same type in the same project
  must match the type definition's plan extents (rotation-invariant, 1 % / 15 mm
  drafting tolerance). Agreement is a completed check with no finding; a
  difference is one advisory `foundation_type_consistency` inquiry with both
  source footprints and the exact mm difference.
- **Authority:** `advisory_type_level_foundation_drawing_coordination`. It is
  **not** a physical-instance identity, not a confirmed design defect, and it
  does not decide which size is correct.

### 3.3 Why this is not a duplicate or a fabricated generalisation

- It is not a grid span, OCR reference, title-block rule or dimension chain.
- It does not reuse the tagged-element chain extractor: the subject is a type
  definition and its layout occurrences, not a dimension chain.
- It is not a physical-instance match: the type mark is a **type** identity and
  the finding says explicitly that a physical-instance claim is not made.
- It reuses only existing persisted evidence (`drawing_views`,
  `dimension_annotations` associations, `text_spans`, `titleblock_fields`,
  `page_geometry`) and the existing rule/finding lifecycle.

### 3.4 Data-insufficiency boundary

The capability is established on one real structural producer's foundation
sheets. Other tested real cases either have no foundation type drawings
(the 44-sheet archive; the plumbing/electrical and structural/plumbing corpus
cases) or only `U1`/`U2` marks that are not foundation type headings. No
attempt was made to reinterpret those marks. Gate G is therefore **PARTIAL**, and
the supported category is stated in Results, both PDFs and the assistant.

### 3.5 Rejected implementation shortcuts

- No nearest-pad guess: competing footprints, competing marks, marks inside the
  footprint, non-pad shapes, missing project authority and ambiguous type
  definitions all refuse.
- No printed-value identity: the occurrence is selected by mark + closed
  geometry; the printed values are not used to find or pair it.
- No cross-project merge: the native project number must agree.
- No rotation reinterpretation: a rotated page is currently not admitted as a
  named plan view, so it is refused rather than silently re-coordinated.

## 4. Production scope

One new module (`bim_engine/foundation_pads.py`), one new rule `R-J2`, one new
finding category `foundation_type_consistency`, additive coverage/contract/
report/assistant/desktop projection. No schema migration, no new parser, no new
geometry database, no model, no provider, no OCR/VLM, no scheduler, no second
planner and no second findings system.
