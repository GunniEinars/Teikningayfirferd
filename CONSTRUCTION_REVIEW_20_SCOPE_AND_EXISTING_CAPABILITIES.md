# CONSTRUCTION REVIEW-20 — SCOPE AND EXISTING CAPABILITIES

Status: source implemented in the existing working tree, uncommitted, unreleased,
not pushed and not independently reviewed. This record describes what CR20
actually inspected and changed. It does not certify the product.

## 1. Repository and checkpoint state

- Canonical root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
- Branch: `review/stage3-source-freeze-2026-10-23`.
- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` (tree
  `04744a2110ca7bed0542d62213b4b43970958d41`).
- The accumulated AE-2A and CR1–CR20 work is uncommitted in this working tree;
  no CR20 commit, push, tag, release or installer was created.
- Pre-change CR19 source checkpoint
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr19-source-prechange-20261109T2330Z`:
  **1,871 entries / 47,021,660 bytes / 0 missing / 0 SHA-256 mismatch**. It is a
  `source-only-read-only-copy` containing 937 snapshot files, 512 engine files,
  351 root documents, 66 desktop files and 5 architecture_v2 files.
- The broader CR17 checkpoint
  `cr17-source-checkpoint-20261109T2005Z` verifies **5,074 entries / 0 missing /
  0 mismatch** with a BOM-aware reader. Its scope is broader than CR19's
  source-only 1,871-file copy; the 5,074-entry manifest is stored with backslash
  paths and includes additional workspace/snapshot material. Neither checkpoint
  was modified.

## 2. Versions confirmed from source

| Constant | CR19 | CR20 |
|---|---|---|
| `GEOMETRY_CORRESPONDENCE_VERSION` | 1.0.0 | 1.0.0 |
| `DIMENSION_ANNOTATION_VERSION` | 2.20.0 | 2.20.0 |
| `INDEX_RULE_VERSION` | 2.9.17 | 2.9.17 |
| `FEATURE_SPAN_SUBJECT_VERSION` | 1.2.0 | 1.2.0 |
| `MEASUREMENT_SUBJECT_VERSION` | 1.3.0 | 1.3.0 |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.18.0 | **1.19.0** |
| `COVERAGE_VERSION` | 1.20.0 | 1.20.0 |
| `CONTRACT_VERSION` | 1.52.0 | **1.53.0** |
| `REPORT_VERSION` | 1.5.27 | 1.5.27 |
| `RULE_SET_VERSION` | 3.11.0 | 3.11.0 |
| `ASSISTANT_VERSION` | 1.3.13 | 1.3.13 |
| SQLite schema | 18 | 18 |

The two version bumps are tied to real changed behaviour: the comparison record
now persists page-level relationship provenance, and the review contract exposes
it. No other version was changed.

## 3. Existing capability and integration map

| Capability | Actual owner | State at CR20 start |
|---|---|---|
| Folder intake and project registration | `desktop/src/views/verkefni.ts`, Rust `commands.rs` (`inspect_folder`, `draft_project`), native folder picker | Implemented; the wizard did create a project from a folder in this session |
| Source identity, SHA-256, freshness | `source_files`, `run_files`, `run_inputs`, source-freshness contract | Implemented; source bytes hashed and reused |
| Sheet / view / discipline classification | `drawing_identity.py`, `titleblock.py`, `profiles.py`, `drawing_views.py` | Implemented; native title-block fields and views are used by the comparison paths |
| Native vector/text extraction | `extraction.py`, PyMuPDF | Implemented; 44/44 pages native in the measured run |
| OCR boundary | `ocr_integration.py`, `ocr_documentary_evidence.py` | Implemented but **unavailable in this source environment** (rapidocr/onnxruntime absent); four pages were marked OCR-limited, not silently read |
| Metric/imperial quantity parsing | `engineering_quantity.py`, `dimension_annotations.py` | Implemented; bare mm and explicit imperial values are normalised |
| View and scale authority | `drawing_views.py`, `scale_convention.py`, `grid_axes.py` | Implemented; view/page declarations are distinct |
| Dimension apparatus, endpoints, feature spans | `dimension_annotations.py`, `measurement_subject.py` | Implemented; 1,073 annotations and 244 supported on the real WCU set |
| Closed-footprint and other subject classes | `dimension_annotations.py`, `measurement_subject.py` | Implemented; closed footprint, feature span, grid-axis span |
| Grid / level / reference relationships | `grid_axes.py`, `grid_correspondence.py`, `cross_drawing.py`, `view_references.py` | Implemented; CORE-Q12 confirmed 2 grid systems on the 44-sheet set |
| `view_references`, `printed_callouts`, `source_pointer` | `view_references.py`, `printed_callouts.py`, `source_pointer.py` | Implemented read-only projections; navigation evidence only |
| Foundation, opening, schedule, property evidence | `foundation_pads.py`, `opening_schedule.py`, `opening_property_consistency.py`, `project_property_consistency.py` | Implemented; R-J2/R-J3/R-J4 active |
| Engineering rules R-J1..R-J4 and others | `dimension_chain.py`, `foundation_pads.py`, `opening_schedule.py`, `opening_property_consistency.py`, `duplicate_dimension.py`, detection | Implemented; 3 rule findings on the 44-sheet run |
| V1/V2 correspondence and comparison execution | `native_dimension_comparison.py`, `skill_dimension.py`, `grid_subject_comparison.py`, V2 materialization | V1 **implemented but not invoked by the ordinary UI detect step**; V1 is invoked by the engine CLI and the offline-full-review profile. This is the integration defect corrected in CR20 |
| Adaptive plan and coverage | `adaptive_analysis.py`, `analysis_coverage.py` | Implemented; coverage 1.20.0 |
| Findings, CR9 issue grouping, review history | `visual_findings`, `bulk_review.py`, review contract | Implemented; 7 findings, accepted review persisted |
| Results / management PDF / detailed PDF / assistant | `desktop/src/views/nidurstodur.ts`, `report_pdf.py`, `review_assistant.py` | Implemented; exercised in this session |
| Tauri/WebView2 full analysis and persistence | `desktop/src-tauri/src/jobs.rs`, `commands.rs`, `paths.rs` | Implemented; fresh folder-to-review exercised in this session |

## 4. Integration decision

CR20 did **not** add a second comparison engine, subject database, parser,
scheduler or AI system. The investigation found two concrete integration gaps:

1. The **V1 `heild`** detect step (the cloud/visual path) did not forward
   `--native-dimension-comparison`; the V2 local offline-full-review path already
   did. The first UI project in this session was a **grunn** run because
   `BIM_V2_DEV` was unset; it produced 3 findings and **0** comparisons, which is
   expected for the basic reading path, not a full review. With `BIM_V2_DEV=1`,
   the V2 local full review produced **18** comparisons. `jobs.rs` now also
   forwards the flag for a non-V2 `detect` step; this V1 branch is verified by
   Rust unit tests, **not** by a UI run (the V1 `heild` action is the
   cloud/AI-authorised path and was not executed). No rule, comparator, provider
   or OCR path changed.
2. A comparison joined by a printed drawing reference kept that reference only in
   `references`/`relationship_edges`; the persisted comparison record did not
   state why the two drawings were related. The comparison now carries a separate
   `page_relationship` block (printed reference type, resolution, target
   identifier, edge type) while the CORE-Q7 `relationship` block stays empty.
   This is page-level provenance, not a view relationship, not a physical
   instance and not a value-derived match.

The existing `general_annotation` comparison, `skill_dimension`, CORE-Q7
relationship semantics, CORE-Q12 grid correspondence and V1/V2 lifecycle were
reused unchanged.

## 5. Capability classifications

- **Already implemented and working:** native extraction, title-block/identity,
  dimension annotations, measurement subjects, R-J1..R-J4, CR9 grouping, V1
  comparison, grid correspondence, review persistence, both PDF builders,
  deterministic assistant.
- **Implemented but not invoked in the V1 `heild` local path:** the V1 comparison
  flag on a V1 `heild` detect step (corrected here; unit-verified, not UI-run);
  the V2 local offline-full-review path already invoked it and produced 18
  comparisons. The V2 materialization of native tagged chains is still not
  admitted by the V2 evidence policy.
- **Implemented but incompletely connected:** page-level relationship provenance
  on a comparison record (corrected here as `page_relationship`).
- **Implemented but incorrectly qualified:** the earlier CR18 candidate geometry
  (CR19 corrected it; CR20 preserves CR19).
- **Implemented but insufficient:** real cross-drawing comparison on the WCU set
  (no admitted view link and no target engineering subject); V2 comparison on
  this native-only set (0 planned tasks).
- **Genuinely missing:** a source-qualified, value-independent physical-instance
  correspondence for non-grid building elements on real professional drawings;
  a real multi-discipline project with coherent native architectural + structural
  + MEP drawings.

## 6. Preservation

No installed MAIN/PILOT/USB data, production database, source drawing or release
artifact was modified. The real WCU and 44-sheet sets were read from disposable
copies under `%TEMP%`. The model-derived benchmark and its oracle were kept
outside Git. All runs used isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` roots.
