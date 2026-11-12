# CONSTRUCTION REVIEW-22 — SCOPE AND CURRENT STATE

Date: 2026-11-10
Repository root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
Branch: `review/stage3-source-freeze-2026-10-23`
HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
Working tree: **229 modified/untracked entries at CR22 start** from the
accumulated AE-2A/CR1–CR21 source work, plus the CR22 files. Nothing was
committed, pushed, tagged, released or installed.

## 1. Protection before editing

- The canonical repository root was confirmed with `git rev-parse --show-toplevel`.
  No file was created or edited in the historical accented sibling leaf.
- The CR19 pre-change checkpoint was re-hashed read-only:
  `cr19-source-prechange-20261109T2330Z` — **1,871 entries, 0 missing, 0 mismatch**.
- The broader CR17 checkpoint was re-hashed read-only:
  `cr17-source-checkpoint-20261109T2005Z` — **5,074 entries, 0 missing, 0 mismatch**
  (manifest read with a BOM-aware reader, as recorded by CR9/CR18).
- MAIN (`%LOCALAPPDATA%\Teikningayfirferd`), PILOT, the USB artifact, installed
  databases, client drawings and the `DEMO21` projects were not read, written,
  resumed, migrated or deleted.
- No source bytes, licensed drawing, production database or real PDF was added to
  Git. The CR22 evidence snapshot contains counts, hashes, page aliases and
  printed subject marks only.

## 2. Current source versions before CR22

| Contract | Version |
|---|---|
| `DRAWING_MODEL_VERSION` | 1.3.0 |
| `SPECIALIST_PLANNER_VERSION` | 1.8.0 |
| `V2_COMPARISON_VERSION` | 1.1.0 |
| `V2_DEV_RUNTIME_VERSION` | 1.2.0 |
| `CONTRACT_VERSION` | 1.53.0 |
| `COVERAGE_VERSION` | 1.20.0 |
| `REPORT_VERSION` | 1.5.27 |
| `ASSISTANT_VERSION` | 1.3.13 |
| `RULE_SET_VERSION` | 3.11.0 |
| `INDEX_RULE_VERSION` | 2.9.18 |
| `SCHEMA_VERSION` | 18 |

CR21's stated regression baseline was 279 isolated Python test files / 3,318
passed / 15 skipped / 4 documented historical failures. CR22 re-runs the isolated
suite from the current tree; the result is recorded in
`CONSTRUCTION_REVIEW_22_IMPLEMENTATION_AND_TESTING.md`, not assumed from CR21.

## 3. What CR21 established, and what CR22 must not repeat

CR21 proved that the preserved CR20 GUI run was a **V1** run: no
`analysis_mode_selected` event, no V2 durable row and no V2 comparison row. Its
18 comparison rows are 13 V1 type-level + 5 V1 grid-system equal comparisons,
10 distinct value claims. A read-only V2 planner over the same evidence produced
88 page-scope requirements and **0 relationship-scope requirements**, because
the V2 drawing model did not project the admitted general-annotation subjects
and the router did not admit the shared-section sibling relation. Those two facts
are the integration gap CR22 addresses.

CR22 does **not**:

- change `native_tagged_dimension_chain` or any corroboration gate;
- create a comparison from equal values, page proximity or an unqualified mark;
- add a provider, OCR/VLM path, scheduler, schema migration or second evidence
  store;
- treat the planner's 88 requirements as 88 completed engineering checks;
- treat a controlled synthetic discrepancy as a real construction defect.

## 4. Current capability and integration map

| # | Capability | Primary owner(s) | CR22 classification |
|---|---|---|---|
| 1 | Folder ingestion / project registration | `desktop/src-tauri/src/commands.rs`, `registry.rs`, `desktop/bridge/bim_bridge.py` (`list-folder`, import) | Existing and working; unchanged |
| 2 | Document/project/revision/source-hash authority | `bim_engine/index_store.py`, title-block identity modules, `source_freshness` projection in `review_contract.py` | Existing and working; unchanged |
| 3 | Native PDF text/vector extraction | `bim_engine/extraction.py`, `spatial_geometry.py`, `drawing_model.py` | Existing and working; drawing model extended additively |
| 4 | OCR / raster limits | `bim_engine/ocr_integration.py`, `ocr_documentary_evidence.py` | Existing; not activated by CR22 |
| 5 | Title block / sheet / view / scale / discipline | `titleblock.py`, `drawing_views.py`, `scale_convention.py`, `profiles.py` | Existing and working; farmhouse audit below |
| 6 | Metric / imperial engineering quantity | `engineering_quantity.py`, `skill_dimension.py` | Existing and working; unchanged |
| 7 | Dimension apparatus and geometry-first subjects | `dimension_annotations.py`, `dimension_subject_binding.py`, `skill_dimension.general_annotation_dimensions` | Existing and working; now also projected into V2 |
| 8 | Grid / level / foundation / opening / schedule subjects | `grid_axes.py`, `foundation_pads.py`, `opening_schedule.py`, `opening_property_consistency.py`, `tagged_dimensions.py` | Existing; V2 consumes the projection, not a second implementation |
| 9 | Drawing references / page relationships / source pointers | `references.py`, `view_references.py`, `source_pointer.py`, `cross_drawing.py` | Existing and working; unchanged |
| 10 | Correspondence admission / evidence contracts | `correspondence_contract.py`, `grid_correspondence.py`, `native_dimension_comparison._shared_section_context_pairs` | Existing; the shared-section relation is now exposed read-only to V2 |
| 11 | Deterministic R-A … R-J4 | `detection.py`, `dimension_chain.py`, `duplicate_dimension.py`, `project_property_consistency.py`, `opening_property_consistency.py`, `bulk_review.py` | Existing and working; unchanged |
| 12 | V1 native comparisons / V1 visual stage | `native_dimension_comparison.py`, `visual_controller.py`, `visual_store.py` | Existing and working; unchanged |
| 13 | V2 planner / drawing model / router / orchestrator | `drawing_model.py`, `specialist_planning.py`, `skill_router.py`, `orchestrator.py`, `v2_dev_runtime.py`, `v2_comparison.py` | Existing but incorrectly integrated for general-annotation subjects; corrected |
| 14 | Comparison persistence and current/stale handling | `visual_store.record_comparison_once`, `review_contract._comparisons`, `_dedupe_v2_duplicate_comparisons` | Existing and working; preserved; V2 duplicate provenance verified |
| 15 | Analysis coverage / distinct issue grouping | `analysis_coverage.py`, `bulk_review.py` | Existing; wording corrected where it overclaimed engineering coverage |
| 16 | Results / PDFs / assistant / review history | `desktop/src/views/nidurstodur.ts`, `verkefni.ts`, `report_pdf.py`, `review_assistant.py`, review service | Existing; two truthful presentation corrections |
| 17 | Tauri / WebView2 workflow and consent | `desktop/src-tauri/src/jobs.rs`, `v2_consent.rs` | Existing; unchanged (V2 DEV authorization remains enforced) |

## 5. Initial classification of the CR22 candidate deficiencies

| Candidate | Classification | Finding |
|---|---|---|
| V2 drawing model omits admitted general-annotation subjects | Existing but incorrectly integrated | The model used `extract_native_dimensions` only; the V1 comparison consumes `general_annotation_dimensions`, which the model never projected |
| V2 router omits shared-section sibling pairs | Existing but not executed | The relation is computed and used by V1, but the V2 graph has no direct edge for sibling plan quadrants |
| V2 planner reports 88/0 requirements | Existing but not executed | Those are plans, not completed checks; the missing subjects explain the 0 relationship requirements |
| V2 corroboration policy | Existing and working | `native_tagged_dimension_chain` remains non-corroborating for a V2 finding; CR22 does not weaken it |
| V2 comparison persistence | Existing and working | Equal V2 rows dedupe against the V1 canonical claim; CR22 verified this on the real 44-sheet run |
| V1 `Full lesþekja; engar tillögur` wording | Existing but misleading in the PDF | It described reading coverage, while the PDF label said full **engineering** coverage; corrected |
| `V2 Á ekki við` for a V1 run | Existing but misleading | A V1 run is not a V2 "not applicable" determination; corrected to "V2 ekki keyrð (V1 greining)" |
| V3 follow-up planning cost | Existing but inefficient | Every open question rebuilt the whole collection's envelope list; measured 43.1 s and fixed to 1.03 s |

## 6. Evidence sources inspected

- `AGENTS.md`, `ARCHITECTURE.md`, `ARCHITECTURE_V2.md`, `TESTING.md`,
  `README.md`, `CHANGELOG.md`.
- `CONSTRUCTION_REVIEW_20_*` and `CONSTRUCTION_REVIEW_21_*`.
- The preserved CR21 evidence snapshot and the disposable CR21 database copies.
- The actual V2 planner/executor/router/orchestrator/durable runtime source.
- The preserved 44-sheet structural run (disposable copy) and the farmhouse run
  (disposable isolated app root).

No claim in this document depends on a document taking precedence over the
source or runtime; where CR21 and the persisted records disagreed, the persisted
records and the current source were treated as authoritative.

## 7. Path-incident disclosure

The historical accented sibling folder `Yfirferð teikninga númera sníða` still
exists beside the canonical `Yfirferð teikninga númera sniða`. During CR22 one new
document
(`CONSTRUCTION_REVIEW_22_IMPLEMENTATION_AND_TESTING.md`) was briefly written to
that stale sibling by mistake. It was immediately copied byte-for-byte to the
canonical root and removed from the stale sibling. No existing historical file in
the stale sibling was modified, moved or deleted. All CR22 code, tests, evidence
and documentation are in the canonical root.

