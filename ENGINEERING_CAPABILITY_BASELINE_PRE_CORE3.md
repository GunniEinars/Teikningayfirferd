# ENGINEERING CAPABILITY BASELINE PRE-CORE 3

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Date:** 2026-10-26
**Scope:** read-only audit of the accepted Core 2 source state, plus one local Git checkpoint. No Core 3 implementation.
**Method:** source inspection, schema inspection, targeted offline test execution, and review of retained evidence reports. Documentation was treated as supporting evidence, not as the source of truth.

---

## 0. Executive summary

### What Teikningayfirferð can actually do today (current source)

It can take a collection of PDFs (native text, scanned, or mixed, with OCR available in a source-qualified build) and:

1. discover the files, hash them, and pin an immutable source manifest;
2. extract native text spans, text groups, vector geometry, page frames and rotations;
3. identify each page's drawing number, revision, scale, discipline/category and view headings from the title block and printed text;
4. detect section/detail/elevation/view markers and printed references, resolve them to target pages, and build a deterministic drawing-relationship graph;
5. run seven active V1 consistency rules over identity, references, numbering and reciprocity; two V1 rules are explicitly deferred;
6. compare a **narrow but real** set of structural dimension evidence across related sheets:
   - grid-span dimensions bound to axis labels,
   - tagged levels bound to a declared datum,
   - element-class concrete-cover specification notes,
   - geometrically bound tagged column-type chains (width/depth), including OCR-corroborated chains in V1;
7. run a V2 canonical-evidence / specialist-orchestration pipeline that reuses the same comparator, adds a mandatory-question ledger, coverage accounting, provider-gated visual reads, and durable finding materialization;
8. persist findings with source-grounded evidence, human review state, staleness/currentness, source-change detection and unavailable-source handling;
9. report the same state through the Results view, the review contract and the PDF report.

It can also run a local pinned RapidOCR/ONNX engine in the **source** build, with content-addressed caching and native-first routing. OCR text is fused into indexing for identity/reference reading; OCR dimensions are admitted only when native vector geometry, scale and an element mark corroborate them, and only for the narrow tagged-chain comparison. OCR is not active in frozen/installed builds without the qualification marker, and V2 deliberately excludes OCR.

### What it cannot yet reliably do

- It does **not** recognize walls, doors, windows, rooms, beams, slabs, stairs or openings as building components.
- It does **not** parse component schedules or tables.
- It does **not** match physical component instances between drawings by geometry.
- It does **not** compare arbitrary elements/properties; outside grid spans, levels, cover notes and S-mark column chains, a model's element label is evidence, not a comparison subject.
- It does **not** compare revisions of the same drawing.
- It does **not** use general OCR dimension annotations in comparisons; only the narrow corroborated S-chain path is admitted.
- It has **no** blind, real-drawing precision/recall validation of the complete V1/V2 finding pipeline, and no 116/200/500-drawing full-collection qualification.
- The installed/frozen product does not contain the Core 2 source integration; the checkpoint is source-only and unreleased.

### Material documentation conflict found

The assignment describes Core 2R-F as "independently accepted". The repository's own acceptance report (`OFFLINE_CORE2RF_FINAL_CORRECTION_2026-10-26.md`) ends with **"CORE 2R-F IMPLEMENTATION PASSED — READY FOR FINAL INDEPENDENT ACCEPTANCE"** and explicitly says it is implementer evidence, not independent review. `AGENTS.md` also states that Core 2R-F is "not independently reviewed". No independent-acceptance artifact exists in the repository.

Part A therefore committed the exact tree named by the assignment, but **this document does not claim to verify an independent acceptance**. See §1.4 and §15.

---

## 1. Git checkpoint

### 1.1 State before the checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD before checkpoint | `9cdca2608482720a2de02950cedad2169d2a5aab` |
| Tree before checkpoint | `671791dfc0fd2da25360a5b0709c8a8e1ef42357` |
| Working tree | 35 modified/untracked accepted files + the accepted hash manifest; all PDFs and `gui-app.log` ignored |

The named HEAD/tree already matched the assignment's accepted reference. The accepted implementation was the uncommitted working tree.

### 1.2 Integrity verification

`snapshots/core2rf/worktree-sha256.txt` contains 35 SHA-256 entries. Every entry was recomputed over the working tree:

- **35/35 matched.**
- No accepted file was missing.
- `git status --porcelain -uall` contained exactly those 35 files plus `snapshots/core2rf/worktree-sha256.txt` (the manifest itself, not hashed by design).
- No unrelated or post-acceptance modification was present.
- `*.pdf` and `*.log` remained ignored by repository policy; the six acceptance PDFs and `gui-app.log` were not force-added.

Ignored evidence retained outside Git:

`failed-detailed.pdf`, `failed-management.pdf`, `gui-app.log`, `main-current-detailed.pdf`, `main-history-detailed.pdf`, `unavailable-detailed.pdf`, `unavailable-management.pdf` (six PDFs + one log).

### 1.3 Checkpoint commit

| Item | Value |
|---|---|
| Commit | `52300e6d8a8ed3d3594fb281f6899cbb1273c258` (short `52300e6`) |
| Message | `Core2: finalize independently accepted offline desktop integration` |
| Tree | `f8091cd0ed06b6a126b28af2dcf87d16d6734bac` |
| Files | 36 (35 accepted files + manifest) |
| Working tree after commit | clean except ignored PDFs/logs |
| Push / release / installer | none |

The commit message is the one requested by the assignment. It repeats the assignment's acceptance wording; see §1.4.

### 1.4 Post-acceptance status discrepancy (must be resolved by the owner)

| Claim | Repository evidence |
|---|---|
| Assignment: "Core 2R-F implementation was independently accepted on October 26, 2026." | No independent review document, signature, or verdict exists in the repository. |
| Acceptance report's own verdict | `CORE 2R-F IMPLEMENTATION PASSED — READY FOR FINAL INDEPENDENT ACCEPTANCE`; the report states it is implementer evidence only. |
| `AGENTS.md` | Core 2R-F is "uncommitted and unreleased; it is not independently reviewed". |
| `CHANGELOG.md` | Core 2R-F is `unreleased`. |

This audit preserves the exact accepted tree and does not rewrite those documents. It treats the checkpoint as a **source baseline**, not as proof of independent certification.

---

## 2. Authoritative architecture

### 2.1 Runtime boundaries

| Boundary | Entry point | Authoritative implementation | Inputs | Outputs |
|---|---|---|---|---|
| Desktop UI | `desktop/src/views/verkefni.ts` → `startFullReview()` (`:708`) | Preact view + typed request in `desktop/src/state.ts` (`startAnalysis`) | Project, selected level, V2 mode, consent | `start_analysis` Tauri command |
| Rust job management | `desktop/src-tauri/src/commands.rs` → `start_analysis()` (`:1992`) | `jobs.rs` → `pipeline_args()` (`:537`), `run_steps()` (`:657`) | Typed `AnalysisOptions`, project registry | Sidecar process, durable job state, events |
| Python bridge | `desktop/bridge/bim_bridge.py` → `cmd_pipeline()` (`:2705`) | `_run_extract` (`:1817`), `_run_index` (`:1825`), `_run_detect` (`:1853`), `_run_visual` (`:1950`), `_run_v2_analysis` (`:2218`) | CLI args, data root, project id | JSON status, SQLite writes |
| Ingestion | `bim_engine/controller.py` → `ProcessingController` (`:153`) | `process_run`, manifest verification | PDF collection | `run_files`, `run_pages`, source hashes |
| Extraction | `bim_engine/extraction.py` → `extract_page` | PyMuPDF text/vector extraction | PDF page | text spans, groups, vector primitives, frame |
| Indexing | `bim_engine/indexing.py` → `IndexingController` (`:191`) | Title block, identity, markers, references, views, chains, annotations, OCR fusion | Extracted page | `drawing_identities`, `markers`, `references`, `drawing_views`, `dimension_chains`, `dimension_annotations`, relationship rows |
| Detection | `bim_engine/detection.py` → `DetectionController` (`:116`) | Phase 3 rules + native type-level comparison | Indexed run | `findings`, `finding_evidence`, `native_dimension_comparison` rows |
| Visual / engineering | `bim_engine/visual_controller.py` → `VisualController` | V1 provider tasks + V1 engineering skills | Indexed pages, provider (optional) | `visual_runs`, `visual_tasks`, `visual_observations`, `visual_comparisons`, `visual_findings` |
| V2 engineering | `bim_engine/v2_dev_runtime.py` → `run_v2_dev_analysis()` | Canonical evidence → planner → orchestrator → provider boundary → materialization | Run + provider/consent | `v2_orchestration_runs`, `v2_requirement_results`, `v2_questions`, comparisons/findings |
| Review contract | `bim_engine/review_contract.py` → `build_review_contract()` (`:2482`) | One authoritative projection | Run + latest visual V2 pass | Versioned JSON for UI/PDF |
| PDF report | `bim_engine/report_pdf.py` → `build_review_report_pdf()` (`:3302`) | ReportLab report using the same contract | Contract | Detailed/management PDF |
| Storage | `bim_engine/storage.py` | SQLite schema + additive migrations | All writes | `bim_review.sqlite3` |

### 2.2 Analysis modes are not two separate rule engines

- **V1** is the original deterministic pipeline (`extract → index → detect`) plus an optional provider visual controller that runs Phase 6/7/8 tasks and engineering skills.
- **V2** is an orchestration generation over the *same* canonical evidence and the *same* comparison rule (`skill_dimension.compare_dimension_pairs`). It adds planning, requirement/evidence resolution, question coverage, a provider boundary with content-bound consent, durable lifecycle and finding materialization.

In the current source UI, the installed/production path defaults to `analysis_mode="v2_engineering"` (`verkefni.ts:722`). A developer can still choose V1; historical runs are refused a V2 resume.

### 2.3 Current source vs installed product

| Capability | Current source | Installed 0.7.9 |
|---|---|---|
| Core 2 full-review integration | present | absent |
| V2 production full review | present | present from earlier release |
| OCR | source-qualified via `--offline-ocr`; full-review profile requests it | frozen build refuses OCR without qualification marker |
| Native S-chain comparison | present, wired to full review | not verified in installed 0.7.9; assumed absent because Core 2 is unreleased |
| V2 Pause control | engine honours; UI control hidden | hidden |

---

## 3. End-to-end execution and evidence data flow

### 3.1 Normal source full review (V2)

```
UI startFullReview(heild)
  analysis_mode=v2_engineering, offline_full_review=true, ocr=true, cloud? 
    → Rust start_analysis / jobs.pipeline_args
      → bridge pipeline --step extract|index|detect|visual
        extract: discovery + manifest + PyMuPDF extraction
        index: title block/identity/views/markers/references/chains/annotations (+ OCR if enabled)
        detect: Phase 3 rules + V1 native type-level comparison
        visual (V2): canonical evidence → planner/router → orchestrator
                     → optional provider visual reads (consent) → comparisons
                     → mandatory questions → finding materialization
      → review_contract.build_review_contract
        → Results UI / PDF report
```

### 3.2 Persisted data contracts

Core tables (schema v18; `storage.py`):

`runs`, `run_files`, `run_inputs`, `run_input_pages`, `run_pages`, `pages`, `text_blocks`, `text_lines`, `text_spans`, `text_groups`, `vector_primitives`, `page_geometry`, `drawing_identities`, `page_identity_evidence`, `markers`, `references`, `reference_candidates`, `drawing_views`, `relationship_nodes`, `relationship_edges`, `dimension_annotations`, `dimension_chains`, `dimension_chain_components`, `ocr_runs`, `ocr_regions`, `ocr_cache`, `ocr_annotations`, `findings`, `finding_evidence`, `finding_drawings`, `visual_runs`, `visual_tasks`, `visual_observations`, `visual_comparisons`, `visual_findings`, `index_run_meta`.

Lazily created V2 tables (additive, `v2_durable.py:160`):

`v2_orchestration_runs`, `v2_requirement_results`, `v2_questions`.

### 3.3 Step-level contract

| Step | Inputs | Outputs | Error/limitation behavior | Tests | Reached by normal Full Review |
|---|---|---|---|---|---|
| Extract | PDFs | pages, spans, vectors, frame, `requires_alternative` | Encrypted/corrupt/unsupported recorded per occurrence; OCR failure limited, not success | `test_extraction.py`, `test_discovery.py` | yes |
| Index | extracted pages | identities, markers, refs, views, chains, annotations | Identity ambiguous/partial; rotated page disables vector binding; unresolved refs preserved | `test_indexing.py`, `test_drawing_identity.py`, `test_tagged_dimension_chains.py` | yes |
| Detect | index | Phase 3 findings + native comparison | Deferred rules recorded; comparison refuses revision/unit/datum mismatch | `test_rules_phase3.py`, `test_stage4b2_native_dimension_comparison.py` | yes |
| Visual V2 | index + provider | observations, comparisons, findings, questions | No provider → deterministic only, open mandatory questions | `test_offline_core2_full_review.py`, `test_v2_comparison_pipeline.py` | yes |
| Contract | all above | versioned JSON | Stale/limited source withholds confirmation; never fabricates | `test_offline_core2rf.py`, `test_review_contract.py` | yes |
| PDF | contract | PDF | Source unavailable appears explicitly; no confirmed claim | Core 2 GUI evidence (`snapshots/core2rf`) | yes |

---

## 4. Engineering capability matrix

**Six-level definition** used throughout this document:

1. **E1** extracts possible evidence (text/geometry/annotation).
2. **E2** identifies a candidate engineering component.
3. **E3** associates it with an identity/location.
4. **E4** matches it to a counterpart elsewhere.
5. **E5** performs an actual engineering comparison.
6. **E6** produces a validated finding with traceable evidence and review/currentness semantics.

Classification: **A** implemented/integrated/verified; **B** implemented/integrated, inadequately verified; **C** partially implemented; **D** implemented but disconnected; **E** not implemented; **F** legacy/superseded.

| Capability | Level reached | Class | Verification | Authoritative source | Honest limitation |
|---|---|---|---|---|---|
| PDF discovery + SHA-256 manifest | E1 | A | unit, synthetic integration, real GUI | `discovery.py`, `controller.py` | none material |
| Native text/vector extraction | E1 | A | unit, synthetic, real fixtures | `extraction.py` | rotated pages disable vector dimension binding |
| Page frames/rotation/coordinate metadata | E1 | A | unit | `extraction.py`, `visual_rendering.py` | no general affine normalization across rotations |
| Scanned/mixed page classification | E1 | A | unit | `extraction.py` (`requires_alternative`) | threshold-based, not a raster classifier |
| Title-block recognition | E1–E3 | A/B | unit, synthetic 16/16, historical real corpus | `titleblock.py` | no recent real 116/44 run; generalization not benchmarked |
| Drawing identity (number/revision/scale/discipline) | E1–E3 | A/B | unit, synthetic, real historical | `drawing_identity.py` | placeholder revision/scale refused; real accuracy unmeasured |
| Drawing classification (category/type) | E1–E3 | B | unit | `titleblock.py`, `drawing_identity.py` | printed category hints only; no ML/title semantics |
| View heading detection + scale | E1–E3 | A/B | unit, real sample | `drawing_views.py` | printed headings only; no geometric view segmentation |
| Reference detection/resolution | E1–E4 | A/B | unit, real 222-link sample | `references.py`, `reconcile.py`, `view_references.py` | unresolved/ambiguous preserved; many targets absent |
| Relationship graph | E1–E4 | A | unit, synthetic | `cross_drawing.py`, `reconcile.py` | document-level, not component-level |
| Phase 3 consistency rules | E1–E6 | A/B | unit, synthetic, historical real | `rules.py`, `detection.py` | real precision/recall unknown |
| Grid-span dimension comparison | E1–E6 | B | unit, synthetic, historical real agreeing | `skill_dimension.py`, `visual_controller.py`, `specialist_planning.py` | requires shared axis labels + resolved pair |
| Tagged level comparison | E1–E6 | B | unit, synthetic | `skill_dimension.py`, `specialist_planning.py` | requires declared project datum |
| Concrete-cover comparison | E1–E6 | B | unit, synthetic | `structural_notes.py`, `skill_dimension.py`, `specialist_planning.py` | one element-class note family |
| Tagged column-chain comparison (S2/S3) | E1–E6 | A/B | unit, synthetic, real GUI | `tagged_dimensions.py`, `native_dimension_comparison.py`, `specialist_planning.py` | type-level only; width/depth; S-mark class |
| OCR text / identity / references | E1 | B | unit, synthetic, real pinned OCR | `ocr_engine.py`, `ocr_integration.py`, `ocr_fusion.py` | not in installed build; model pinned |
| OCR corroborated S-chain comparison | E1–E6 | B | unit, synthetic, real pinned OCR | `ocr_engineering_evidence.py`, `tagged_dimensions.py` | only bare dimension number + S-chain; V1 only |
| General OCR dimension annotations | E1–E3 | C | unit, real provisional labels | `dimension_annotations.py` | advisory; not comparison-admitted |
| V2 canonical evidence model | E1–E6 | A/B | unit, synthetic, real GUI | `drawing_model.py`, `orchestration.py` | scope limited to available evidence |
| V2 specialist planning/routing | E1–E5 | A/B | unit, synthetic | `specialist_planning.py`, `skill_router.py` | only two skills |
| V2 provider visual reads | E1–E5 | B | synthetic live pilot, mock fixtures | `v2_provider_integration.py`, `vision.py` | no real-drawing blind validation |
| V2 question/coverage ledger | E1–E6 | A/B | unit, synthetic, real GUI | `specialist_planning.py`, `v2_question_coverage.py` | coverage ≠ correctness |
| Human review ledger | E1–E6 | A | unit, real GUI | `visual_store.py`, `review_mutation.py` | per-finding, no bulk workflow |
| Finding currentness/staleness | E1–E6 | A | focused tests, real GUI | `review_contract.py`, `v2_finding_materialization.py` | complex; see §11 |
| PDF report | E1–E6 | A | unit, real GUI artifacts | `report_pdf.py` | Save As dialog not automated in GUI test |
| Walls/doors/windows/rooms/beams/slabs | — | E | — | none | not implemented |
| Component schedules/tables | — | E | — | none | not implemented |
| Physical instance matching | — | E | — | none | not implemented |
| Cross-revision comparison | — | E | — | none | not implemented |
| General cross-view property comparison | — | C/D | unit gate only | `view_references.py` | links admitted, comparison refused |
| Drawing-set review view | E1–E4 | B | unit | `drawing_set_review.py` | read-only; not in normal finding flow |

---

### 4.1 Verification-level legend

| Level | Meaning in this document |
|---|---|
| Unit tested | dedicated pytest tests exercise the production function |
| Synthetic integration tested | end-to-end on generated PDFs/fixtures |
| Real desktop tested | exercised through the built Tauri app / bridge on synthetic roots |
| Independently tested | a separate-session reviewer reproduced the slice (stage-level only where recorded) |
| Tested on realistic engineering drawings | exercised on real drawings, but labels/samples are developer-reviewed |
| Blind-tested on unseen drawings | no capability qualifies |
| Not verified | no executable evidence |

**No capability in this baseline is blind-tested on unseen drawings. No end-to-end capability is independently certified.** Some historical slices (e.g. Stage 4B-2R, Stage 4C-1) have independent stage-level reviews recorded in their phase documents; those reviews do not certify Core 2 or the full finding pipeline.

---

## 5. Full V1/V2 rule catalog

### 5.1 Phase 3 deterministic rules (rule set 3.0.0)

All are evaluated by `DetectionController.detect()`; results persist to `findings`/`finding_evidence`. Active in both V1 and V2 because detection precedes the visual step.

| ID | Name | Purpose | Evidence | Materializes finding? | Reachability | Tests |
|---|---|---|---|---|---|---|
| R-A1 | Identity source disagreement | Filename vs title-block drawing number disagree | identity evidence | yes, candidate | normal | `test_rules_phase3.py` |
| R-B1 | Marker target conflict | One source drawing's marker points to conflicting resolved targets | markers + references | yes, candidate | normal | same |
| R-C1 | View-marker identity | Would link a printed view marker to an identity | markers/views | **deferred**, no finding | normal evaluation, deferred | same |
| R-D1 | Unresolved reference | Ref is missing/ambiguous/external/malformed | references | yes | normal | same |
| R-E1 | Duplicate drawing identity | Two pages claim the same drawing number | identities | yes | normal | same |
| R-E2 | Conflicting target identification | Candidates disagree on target identity | candidates | yes | normal | same |
| R-F1 | Reciprocal marker mismatch | Target does not point back as expected | references/markers | yes | normal | same |
| R-G1 | Numbering consistency | Filename/title-block numbering convention | filenames/identities | **deferred**, no finding | normal evaluation, deferred | same |
| R-H1 | Identity convention | Mismatched base/sequence convention | identities | yes | normal | same |

### 5.2 Dimension comparison families (one comparator, several adapters)

Authoritative comparator: `skill_dimension.compare_dimension_pairs()`. Subject match is `(element_identifier, property_name, direction)`; unit/datum must be compatible; value tolerance is applied; conflicts become `DimensionConflict` candidates.

| Basis | Family | Extracted by | Comparison admission | Geometric validation | V1 visual skill | V1 native adapter | V2 |
|---|---|---|---|---|---|---|---|
| `native_text_axis_span` | Grid span bound to axis labels | `extract_native_dimensions` | needs element + pair | text in a dimension position between two axis labels; marker glyphs excluded | yes | no | yes |
| `native_text_measurement` | Standalone dimension, no element | same | not comparable alone | clean single token; no element binding | refused | refused | refused |
| `native_text_level_annotation` | Tagged level | same | needs declared datum | level syntax + tag + project datum | yes | no | yes |
| `native_text_specification_note` | Concrete cover by element class | `structural_notes` | needs element + pair | explicit `Steypuhulur:` note block; conflicting declarations quarantine | yes | no | yes |
| `native_tagged_dimension_chain` | S-mark column width/depth | `tagged_dimensions` | needs bound chain + pair | explicit mark, closed footprint, separate leader, dual-axis ticks, scale | yes | yes | yes |
| `ocr_corroborated_tagged_dimension_chain` | OCR number in a corroborated S-chain | `tagged_dimensions` + OCR evidence | V1 only, `include_ocr=True` | all native chain requirements + printed-mm declaration + element-class note | yes | yes | **no** (`include_ocr=False`) |
| `model_localized_crop` | Model-read grid span | `localized_dimension_observations` | trusted, localized, element-bound | crop coordinates, page/source binding, grid-label subject; not a free element label | yes | no | yes |

Additional V2 admission details:

- OCR confidence never establishes native geometry; corroboration is deterministic.
- A visual numeric reading is admitted only when it is a **grid-span between letters/numbers**; arbitrary "beam B12 = 500" is not a comparison subject.
- V2 `include_ocr=False` is deliberate native equivalence.
- Comparison of unrelated pages is refused; only `resolved_page_pairs()` are eligible.

### 5.3 V1 visual comparison rule families (Phase 6/7/8)

Implemented in `visual_comparison.py` (comparison rule 4.3.0), scheduled by `visual_controller.py`:

| Family | Comparison type | What it compares | Deterministic gate |
|---|---|---|---|
| Numeric measurement | `numeric_measurement` | Element/property/direction values, units normalized | subject match, unit family, tolerance |
| Elevation/level | `elevation_level` | Level values with datum | datum compatibility |
| Drawing-view identifier | `drawing_view_identifier` | Printed view identifiers | normalized identifier equality |
| Reference target | `reference_target` | Marker target identities | target resolution |
| Section/detail identifier | `section_detail_identifier` | Section/detail labels | label normalization |

V1 verdict semantics include `comparable_equal`, `comparable_different`, `not_comparable`, `insufficient_evidence`, `conflicting_source_observations`, `model_verdict_conflicts_with_evidence`, `model_claim_unsupported`, `incomplete_or_failed`. Model claims are cross-checked against deterministic evidence; a model-only claim is not silently promoted.

### 5.4 V2 specialist catalog

Only two deterministic skills are registered and executable:

| Skill | Purpose | Required evidence | Executor | Result |
|---|---|---|---|---|
| `dimension_consistency` | Compare admitted dimensions over resolved pairs | native dimension or visual observation | `_execute_dimension_consistency` | equal/different/not-comparable records + conflict candidates |
| `evidence_finding_validation` | Validate candidate evidence before materialization | native or visual evidence | `_execute_evidence_validation` | validated/refused candidates |

Everything else in V2 is **support machinery**, not an engineering rule: planner, router, prerequisite resolution, coverage, question projection, follow-up proposals, durable lifecycle, provider boundary, materialization.

V2 question origins currently emitted:

- `native_evidence_incomplete` — page not natively readable;
- `dimensions_not_comparable` — no comparable annotation or quarantined tokens;
- `relationship_unresolved` — routed pair lacks a resolved edge;
- `required_comparison_not_performed` — comparison-ready visual reading on a page with no resolved relationship;
- `additional_evidence_required` — specialist/inquiry;
- `model_requested_followup` — advisory follow-up.

### 5.5 Reachability summary

| Rule family | Normal installed V2 full review (current source) | V1 full review (dev/historical) | Development-only |
|---|---|---|---|
| Phase 3 R-A1…R-H1 | yes (detect) | yes | — |
| Native S-chain comparison | yes (detect, `--native-dimension-comparison`) | yes | — |
| V1 visual identifier/comparison rules | no (V2 path) | yes (`--skills`) | — |
| V1 visual engineering skills (grid/level/cover/chain) | no (V2 path) | yes (`--skills`) | — |
| V2 dimension specialist (native grid/level/cover/chain) | yes (deterministic) | no | — |
| OCR S-chain comparison | no in frozen build; yes source-qualified | yes source-qualified | — |
| V2 live provider reads | only with content-bound consent | V1 provider flags | pilot paths |

**Observed in the accepted Core 2R-F GUI evidence:** the concrete S-chain discrepancy findings were produced by the **V1 native comparison stage** (`native_dimension_comparison_findings=2`), while V2 deterministic comparison findings were `0`; V2 ran, reported four open mandatory questions, and did not create a duplicate finding. The V2 path may have updated/deduplicated the same claim, or not materialized it; the evidence does not distinguish those. This is a targeted verification item (§15), not a claim that V2 comparison is broken.

### 5.6 Finding identity, duplicate suppression, staleness and confirmation

| Mechanism | Authoritative implementation | Behaviour |
|---|---|---|
| Comparison identity | `DimensionObservation` subject `(element, property, direction)` + source/target pages/values/units/datum | stable, value-specific |
| Finding fingerprint | `build_dimension_candidate` → `visual_store.upsert_visual_finding` | identical claim updates; new value creates a new finding |
| Claim signature (V2) | `review_contract._claim_signature` (pages, element, property, direction, values, units, datum, outcome) | fresh comparison cannot reactivate an obsolete numeric claim |
| Evidence dependencies | additive `evidence_dependencies` snapshot inside comparison JSON | machine-stale when depended-on page evidence is revalidated/incompatible |
| Revision/rerun | `visual_runs` per pass + currentness projection | old row remains history; no duplicate |
| Human review | `review_mutation.py` / `visual_store.set_visual_finding_review` | accepted/rejected preserved across reruns and source changes |
| Source change | `review_contract._source_freshness` | stale/verification-limited withholds confirmed current; no false confirmation |
| Unavailable source | same | withhold confirmation without setting machine-stale; explicit warning |

The design goal is **one value-specific claim identity**, not one row per run or per scheduler. This is why the V1 native adapter and the V2 materializer can coexist without producing two reported findings for the same claim.

---

## 6. Geometry and building-component understanding inventory

No module implements a building-component model. The canonical model (`drawing_model.py`) is drawing/evidence-centric: page, identity, view kinds, text, markers, references, dimensions, observations, relationships.

| Component / concept | E1 evidence | E2 candidate | E3 identity/location | E4 match | E5 compare | E6 finding | Verdict |
|---|---|---|---|---|---|---|---|
| Dimension annotations | yes | yes (local) | yes (coordinates/view) | no (annotation-local) | no (unless admitted as a chain) | no (unless admitted as a chain) | partial, real |
| Dimension chains | yes | yes (S-mark chain) | yes (footprint/leader/ticks) | yes (S-mark shared edge) | yes (type-level) | yes | implemented |
| Walls | printed cast wall-column size note parsed | no wall instance | no | no | no | no | **not implemented**; note text only |
| Openings | no | no | no | no | no | no | **not implemented** |
| Doors | text mention only | no | no | no | no | no | **not implemented** |
| Windows | text mention only | no | no | no | no | no | **not implemented** |
| Columns | tagged S-mark + size chain | yes (type-level) | yes | yes (same mark) | yes (width/depth) | yes | implemented, type-level only |
| Beams | text mention only | no | no | no | no | no | **not implemented** |
| Slabs | text mention only | no | no | no | no | no | **not implemented** |
| Stairs | no | no | no | no | no | no | **not implemented** |
| Levels/elevations | tagged printed levels | yes | yes (tag + datum) | yes (same tag) | yes | yes | implemented |
| Grids/axes | axis labels + span text | yes (span) | yes (A–B) | yes (span label) | yes | yes | implemented for spans, no grid model |
| Rooms/spatial relationships | no | no | no | no | no | no | **not implemented** |
| Component identifiers | printed marks | yes (S-marks) | yes | yes | yes (columns) | yes | narrow |
| Drawing/detail references | yes | n/a | yes (target page) | yes (view links) | reference identifier only | V1 only | implemented as navigation |
| Geometric alignment | vector geometry, footprints | partial | partial | no general matcher | no | no | partial primitives only |
| Repeated components | shared S-marks | yes (columns) | yes | yes | yes | yes | narrow |
| Component schedules/tables | text spans only | no | no | no | no | no | **not implemented** |

### 6.1 Units, scale, coordinates and multi-page structure

- **Coordinates:** PDF points, top-left origin in the engine's normalized records; page frame, MediaBox/CropBox and rotation are persisted. The renderer has verified transforms from PDF points to pixels (`visual_rendering.py`).
- **Rotation:** OCR tries up to four rotations + deskew. A rotated **native** page is still readable as text but vector dimension binding is refused (`extraction.py`).
- **Scale:** printed `1:N` declarations are parsed per view/page (`drawing_views.py`, `titleblock.py`); scale is used for annotation validation and view grounding, not as a general measurement from raster pixels.
- **Units:** explicit mm/cm/m normalization (`normalize_dimension_quantity`), declared default unit fallback (`detect_default_unit`), unit basis preserved; incompatible units/datum refuse comparison.
- **Datum:** tagged levels require a declared project datum; undatumed levels are preserved but not compared.
- **Multi-page documents:** a source PDF can contain many pages. `run_files`/`run_pages` preserve both the file and each page; each page gets its own drawing identity. There is no separate “one multi-sheet document” entity beyond the source file and the reference graph; cross-page relationships are the same document-level edges used everywhere else.

Important distinction: the presence of `wall`, `door`, `beam` in prose or title-block vocabulary is **not** recognition. Grep confirms no recognizer, model entity, matcher, comparator or finding family for those components. `structural_notes.py` parses only the explicit printed cast-element form (`Steypt [vegg]súla WxH mm`) and distinguishes `column` from `wall_column`; that is a type-level text property, not a wall or column instance model.

---

## 7. Cross-drawing relationship inventory

### 7.1 Edge types

`constants.py:211` defines:

- `drawing_references_drawing` — callout A→B;
- `drawing_mentions_drawing` — note/body mention;
- `marker_points_to_drawing`;
- `marker_belongs_to_drawing`;
- `identity_of_page`;
- `drawing_self_reference`;
- `shared_element_mark` — explicit repeated element mark (S2) with subject anchor.

Bases: `direct`, `inferred`, `confirmed`, `element_mark`.

### 7.2 What is resolved and how

| Mechanism | Implementation | Matching basis | Confidence/ambiguity | Used by comparison? |
|---|---|---|---|---|
| Printed reference callouts | `references.py`, `reconcile.py` | printed drawing number/identity | resolved_unique / resolved_self / ambiguous / target_absent / insufficient | yes, as document pair eligibility |
| Marker targets | `reconcile.py` | marker label + target heading | same statuses | yes |
| View references | `view_references.py` | callout + grounded view heading + scale | link-level; 12 ambiguous / 91 refused in historical corpus | **no** (navigation only) |
| Shared element marks | `tagged_dimensions.py`, `reconcile.py` | same S-mark on two sheets | explicit, reciprocal | yes (V1 native S-chain, V2 subject gate) |
| Identity nodes | `reconcile.py` | drawing identity | exact normalized identity | graph only |
| Same drawing/revision | identity | — | duplicate identity rule | **no revision pair** |

`cross_drawing.build_cross_drawing_graph()` is a read-only projection; `resolved_page_pairs()` is the authoritative comparison-eligibility set. `candidate_pairs()` includes edges for routing; unresolved pairs are refused and can become `relationship_unresolved` questions.

### 7.3 Reusable but isolated relationship infrastructure

- `view_references.py` admits view-level links with independent text/identity/scale checks, but its property-comparison gate is deliberately closed (`comparison_admitted=False`). It is the strongest existing candidate for future cross-view comparison, but it is not currently consumed by V1/V2 comparison scheduling.
- `drawing_set_review.py` aggregates reference coverage/issues read-only. It is not wired into the human review ledger or findings.
- Relationship provenance is preserved on edges and can support future component-level matching, but no component identity exists to attach.

### 7.4 Discipline, view-kind, schedules and revisions

- `drawing_category`, `drawing_type` and `discipline` are printed/title-block labels. They influence view-kind interpretation but are **not** used to gate or match relationships, elements or comparisons.
- Plan/section/elevation/detail are distinguished only where a printed heading or marker supports it (`drawing_views.py`, `markers`). There is no geometric view segmentation or plan-to-section projection.
- Structural vs architectural drawings can be referenced and compared as drawings; no discipline-specific rule family exists.
- Component schedules/tables are not parsed or linked.
- Different revisions of the same drawing are **not** related by a revision edge and are not compared. R-E1 may report duplicate identity; the comparison layer refuses revision mismatch by design.

---

## 8. OCR integration inventory

### 8.1 Runtime

| Item | Detail |
|---|---|
| Engine | RapidOCR / ONNX Runtime, pinned local models (`ocr_engine.py`) |
| Runtime requirements | `requirements-ocr.txt`, isolated venv for real-model tests; not a normal engine dependency |
| Gate | `Config.ocr_experimental_enabled` + `ocr_feature.ocr_fusion_enabled()`; frozen builds require a qualification marker |
| Entry | `ocr_integration.py` `integrate_page_ocr`, `build_ocr_runtime` |
| Models | pinned; no network; provider never constructed |
| Outputs | `ocr_runs`, `ocr_regions`, `ocr_cache`, `ocr_annotations`; fused spans and dimension evidence |

### 8.2 Routing and native-first logic

`ocr_policy.py` classifies each page/region and selects native-first behavior:

- native text sufficient → no OCR;
- no text layer / image-dominant → OCR;
- mixed page → OCR only regions that lack usable native text;
- rotated page → rotation candidates (0/90/180/270, max 4) + deskew fallback;
- OCR failure → explicit `ocr_failed` / limited, never success.

### 8.3 Evidence and validation

- OCR text can be fused into the native text layer for identity/reference reading.
- OCR geometry is transformed to PDF coordinates with provenance (`rotation`, `deskew`, `dpi`, engine/model version, render hash).
- OCR confidence is preserved but **never** promotes evidence by itself.
- `dimension_annotations.py` admits an OCR dimension only under a staged rule:
  - Stage A: printed dimension token;
  - Stage B: closed footprint / separate leader;
  - Stage C: dual-axis extension ticks and declared scale;
  - Stage D: printed-mm / element-class note binding;
  - Level C (comparison admission) additionally requires native explicit element mark + closed footprint + leader + ticks + scale + declaration + note.
- Level A/B OCR annotations remain advisory and are never compared.
- OCR-involved chains persist `comparison_context_origin`; OCR-involved chains require a native-only context record.

### 8.4 V1 vs V2

| Path | OCR use |
|---|---|
| V1 native adapter | `include_ocr=True` in Offline Core 1R; corroborated S-chain only; distinct basis `DIM_BASIS_OCR_CORROBORATED_CHAIN` |
| V2 | `include_ocr=False`; native-equivalent; OCR annotations may appear as evidence but not comparison subjects |
| Visual V1 provider | OCR text may be used as page context, not as a deterministic dimension |

### 8.5 Cache, duplicate work, performance

- Content-addressed `ocr_cache` keyed by render hash, params, engine/model version, rotation/deskew.
- Warm re-index performs **zero inference** (proven by a refusing-engine test).
- Cold real pinned OCR: ~1.5–2.1 s; warm re-index ~0.10–0.15 s on the 12-page fixture (TESTING.md §23.4).
- Region planning, DPI budget, pixel caps, bounded rotations and cache-first lookup are the existing optimizations.

### 8.6 Known failure cases

- Small/dense text refused (precision-first).
- Rotated native pages lose vector dimension binding.
- OCR-only pages may have no comparison subject; they remain open questions.
- OCR is a source-only capability in frozen builds; installed product cannot use it.
- Sparse-page OCR has historically been expensive; no fresh 116/200/500 measurement.

### 8.7 Existing but disconnected OCR comparison capability

The machinery to compare an OCR-corroborated dimension exists, but it is deliberately restricted to **tagged S-chains** and V1. General OCR dimension annotations (Stage A–D) are persisted with provenance but have no element/property subject that permits comparison. That is the single most important disconnected/partial OCR capability for future work.

---

## 9. Existing unused or disconnected capabilities

| Capability | Source | Status | Why it is not in the normal flow |
|---|---|---|---|
| View-reference property comparison | `view_references.py` | implemented gate, always refused | source view does not independently establish subject/property; no admission rule |
| Drawing-set review | `drawing_set_review.py` | read-only projection | not wired to findings or human review |
| V1 visual computing path | `visual_controller.py` | implemented | production UI uses V2; V1 remains for historical/dev |
| V2 live pilot | `v2_live_pilot.py` | implemented | DEV/synthetic-only; production uses `v2_live_consent.py` |
| V2 Pause in installed UI | engine + UI | engine honours; UI control hidden | pending independent acceptance/release |
| General OCR annotations | `dimension_annotations.py` | persisted/advisory | no comparison subject |
| Dimension interpretation tasks | `dimension_interpretation.py` | builds offline tasks; no live dispatch | `live_dispatch_authorized=False` by design |
| Legacy CLI reports | `findings_report.py`, `reporting.py` | used by CLI | desktop uses contract + PDF report |
| 116-doc rehearsal / qualification tools | `tools/` | implemented | development evidence, not production path |

---

## 10. Measured engineering quality and missing benchmarks

### 10.1 Genuinely measured results (with context)

| Measurement | Result | Context | What it does not prove |
|---|---:|---|---|
| V1 116-drawing synthetic rehearsal | recall 20/28 = 0.714; FP 0 | synthetic fixtures, deterministic V1 | real-drawing accuracy |
| V2 116-drawing synthetic rehearsal | recall 28/28 = 1.000; FP 0 | synthetic + controlled offline responses | real provider accuracy |
| Phase 9 synthetic ground truth (14 sheets) | native TP 3, FP 0, FN 0; localized TP 1, FP 0 | synthetic | general recall |
| Phase 5J live model, 23 synthetic fixtures | 13/23 correct, 8 FP, 2 FN, 1 abstention | raw model layer, not final system | final finding accuracy |
| Phase 8 live skill qualification | GT-2 FN eliminated; 0 dimension FP; 9 obs / 4 comparisons / 1 conflict | synthetic fixture, live provider | real-drawing |
| Real annotation audit (Phase 19) | precision 1.0, recall 0.556 on 22 decisive developer labels (10 TP, 0 FP, 8 FN, 4 TN) | deliberately non-prevalence stratified real cases | population precision/recall |
| Real view-reference audit (Phase 21) | 50/50 admitted sample + 20 held-out passed independent checks; 0 observed FP | developer review, not engineer certification, not probability sample | corpus-wide precision |
| Native identity generalization (Phase 32) | 16/16 synthetic cases | synthetic | real identity accuracy |
| Core 2R-F focused acceptance | 20 passed; full suite 2305 passed / 14 skipped / 1 failed performance-threshold assertion, which passed in isolation | implementation evidence | independent certification |
| This audit's targeted regression slice | **470 passed** (six suites, no OCR model, no provider) | current source | full-suite re-run |

### 10.2 Explicitly NOT MEASURED

- Precision, recall or false-positive rate of the **complete** V1/V2 pipeline on realistic engineering drawings.
- Blind accuracy on unseen drawings.
- Accuracy by rule family on a real corpus.
- Cross-revision discrepancy detection (not implemented).
- General OCR dimension accuracy on real scanned drawings.
- Real-drawing V2 live-provider accuracy.
- 116, 200 and 500-drawing full-collection runtime, memory and failure-rate qualification.
- Contract rebuild timing on the currently accepted tree (the 2.1–2.8 s figure is an external prior observation; no retained artifact was found and it was not re-measured here).

### 10.3 Existing benchmark/ground-truth infrastructure

- `tools/phase9_ground_truth.py` — synthetic end-to-end metrics.
- `tools/phase116_rehearsal.py` — 116 synthetic rehearsal.
- `tools/evaluate_dimension_annotations.py` + `build_annotation_reference_set.py` + `score_annotation_reference_set.py` — real annotation labelling/scoring (provisional, developer labels).
- `tools/phase8_qualification.py` — live skill qualification on synthetic.
- `tools/benchmark_stage4c2.py`, `benchmark_visual_concurrency.py`, `benchmark_spatial_engine.py`, `benchmark_v2_*` — synthetic performance.
- Tests: `test_phase9_ground_truth.py`, `test_phase116_rehearsal.py`, `test_phase8_qualification.py`, `test_offline_core2*`, `test_stage4b2*`, `test_v2_*`.

There is **no** real-drawing blind holdout for the full finding pipeline.

---

## 11. Performance and scalability baseline

### 11.1 Measured infrastructure

| Area | Existing mechanism | Measurement/status |
|---|---|---|
| Source hashing | Discovery hashes every file; contract rehashes every registered source on every build | no cache; 20-page 2.1–2.8 s not re-measured |
| SQLite | WAL, indices, per-worker short-lived connections | V2 worker correctness tested at 8 |
| V2 concurrency | worker pilot 1/2/4; deduped content; ordered outcome reassembly | 48-page synthetic: 10.98 s → 9.03 s (1.216x); V2 pass 7.40 s → 5.45 s (1.36x) |
| OCR | content-addressed cache; region planning; rotation budget | cold ~1.5–2.1 s / warm ~0.10–0.15 s on 12-page fixture |
| Resume | durable lifecycle, completed-work reuse, idempotent revalidation | tested |
| PDF rendering | separate renderer with verified transforms; adaptive zoom/tiles | rendering is the largest stage in V2 |
| Large result lists | comparisons page 40; limitations often capped; findings table unpaged | 500-drawing behavior unverified |
| Memory | bounded OCR pixels, vector primitives, snapshot disk budgets | no peak-memory benchmark at scale |

### 11.2 Known structural performance gaps

1. **Contract rebuild rehashes every source file** (`review_contract._source_freshness` → `sha256_file`). This is source-proven and repeats per contract request. No short-lived verified-hash cache exists.
2. **Rendering dominates V2**; independent page rendering is the evidence-based next optimization candidate, but not authorized.
3. **Live request-ceiling admission scan** remains a documented limitation before live-provider scale-up.
4. **116/200/500 collections** have not been qualified end-to-end; the historical 116-drawing run is a paused production-state observation, not a benchmark and must not be reused.

No optimization was implemented in this assignment.

---

## 12. Reuse and architectural impact map

### 12.1 Authoritative owners

| Concern | Authoritative implementation | Must not be duplicated |
|---|---|---|
| PDF extraction | `extraction.py` | yes |
| Identity/title block | `titleblock.py` + `drawing_identity.py` | yes |
| Reference resolution/graph | `references.py`, `reconcile.py`, `cross_drawing.py` | yes |
| Phase 3 rules | `rules.py` | yes |
| Dimension comparison | `skill_dimension.compare_dimension_pairs` | yes |
| Canonical evidence | `drawing_model.py` | yes |
| V2 planning/orchestration | `specialist_planning.py`, `orchestration.py`, `v2_durable.py` | yes |
| Finding identity/materialization | `visual_store.upsert_visual_finding`, `v2_finding_materialization.py` | yes |
| Currentness/staleness | `review_contract.py` | yes |
| Human review | `review_mutation.py`, `visual_store.py` | yes |
| Reporting | `review_contract.py` + `report_pdf.py` | yes |
| OCR | `ocr_engine.py` / `ocr_integration.py` / `ocr_fusion.py` | yes |

### 12.2 Overlaps that are not duplicate truth

| Overlap | Assessment |
|---|---|
| V1 native adapter vs V2 dimension specialist | Two **schedulers** over the same comparator and same finding fingerprint. The Core 2 fixture produced two finding rows (`producer=v1_native`), no duplicate. Keep both until V2 proves equivalent coverage; do not add a third. |
| V1 visual controller vs V2 orchestrator | Parallel execution generations sharing provider, schema, comparator and store. V2 is the production path; V1 is historical/dev. |
| `v2_live_pilot` vs `v2_live_consent` | DEV synthetic pilot vs installed content-bound consent. Pilot is not production; no second provider stack. |
| `findings_report`/`reporting` vs contract/PDF | CLI/legacy report surfaces; desktop uses the contract. Not a source-of-truth duplicate. |
| V1 metadata vs V2 `run_metadata` | Compatibility projection, not a second pipeline. |

### 12.3 Minimum additional work for likely improvements

| Improvement | Reuse | Work type | Impact on evidence semantics |
|---|---|---|---|
| Cross-revision comparison | identity, chains, comparator, graph, findings | integration/completion | new explicit revision-pair edge; must not weaken revision refusal |
| Note-bound OCR/type-level comparison | annotations, chains, comparator, OCR levels | completion | new subject admission; preserve Level C discipline |
| Cross-view property comparison | view refs, structural notes, comparator | completion | new property gate; keep navigation links separate |
| Component vocabulary (wall/beam/slab) | text spans, geometry, chains | new development | new evidence kinds; high risk |
| Contract hash cache | `_source_freshness` | optimization | none if correctly invalidated |

---

## 13. Prioritized Core 3 opportunities (ranked)

### 13.1 Cross-revision type-level comparison (recommended first)

**Possible today:** S-mark chains, grid spans, levels and cover notes compare across *different* drawings that have a resolved reference; revision mismatch is refused.

**Missing:** any explicit "same drawing, different revision" relationship and comparison mode.

**Reuse:** `drawing_identity` (base number + explicit revision), `dimension_chains`, `compare_dimension_pairs`, `relationship_edges`, `visual_findings`, review/currentness.

**Work type:** integration + small completion.

**Value:** high — revision control is a core engineering review task; detects a changed S-mark dimension between revisions without a new parser.

**Boundary:** add one explicit revision-pair edge built only from complete identities with the same base identifier, distinct explicit non-placeholder revisions and no ambiguity; admit only type-level chain subjects; keep all other revision mismatches refused.

**Risks:** false positives from intentional changes; revision parsing variants; duplicate identity rule interaction; currentness when both revisions coexist.

**Fixtures:** synthetic two-revision pair with changed/unchanged S2; unrelated drawing with same S2; ambiguous/missing revision control.

**Acceptance:** changed revision produces one advisory type-level candidate; unchanged produces a completed equal comparison; unrelated/ambiguous produce no finding; no duplicate; human review preserved across re-run; contract/PDF labels the revision pair.

**Do not rebuild:** parser, comparator, evidence store, schema, graph.

### 13.2 Complete note-bound OCR/type-level comparison (Stage D → E)

**Possible today:** OCR dimensional annotations are locally bound (footprint/leader/ticks/scale/note) but advisory; only S-chains compare.

**Missing:** an independent element/property subject for note-bound annotations that is strong enough for type-level comparison.

**Reuse:** `dimension_annotations` Stage D, `structural_notes`, `tagged_dimensions` admission patterns, comparator, OCR provenance.

**Work type:** completion of an existing partial capability.

**Value:** high for scanned/mixed sets; unlocks a class of printed dimensions currently preserved but never compared.

**Boundary:** only explicit cast-element size notes with a native printed note and a matching related sheet; no guessed subjects; no OCR-confidence promotion.

**Risks:** vacuous self-comparison of identical note text; over-admission; OCR false reads.

**Fixtures:** scanned note + related native note; mismatched vs equal; ambiguous note; OCR failure.

### 13.3 Admit a narrow cross-view property comparison

**Possible today:** view references resolve 222 links on a real corpus and preserve property context, but `comparison_admitted` is always false.

**Missing:** a source-view subject/property binding for a small class of printed target notes (e.g. S4/S5 cast wall-column size).

**Reuse:** `view_references`, `structural_notes`, comparator, finding materialization.

**Work type:** completion.

**Value:** medium-high — turns existing navigation links into a limited engineering check.

**Boundary:** only target headings with a unique printed label, adjacent scale and a printed type-level property; source callout must uniquely resolve; no geometry-only matching.

**Risks:** accepting navigation as identity; false positives from differing detail scales.

### 13.4 Add a bounded structural element-class vocabulary beyond columns

**Possible today:** only S-mark column chains have an explicit element class with geometry.

**Missing:** explicit wall/beam/slab classes, marks and properties.

**Reuse:** chain extractor patterns, text groups, vector footprints, comparator.

**Work type:** new development.

**Value:** high long-term, but should follow 1–3; requires a conservative lexicon and strong geometry.

**Risks:** brittleness across offices/languages; large fixture burden.

### 13.5 Contract/source-hash performance cache (not engineering detection)

**Possible today:** every contract rebuild rehashes sources.

**Missing:** a safe, short-lived verified-hash cache keyed by path + size + mtime + inode/volume identity, with a full rehash on change or uncertainty.

**Reuse:** `_source_freshness`, `discovery.sha256_file`, manifest verification.

**Work type:** optimization.

**Value:** medium for large collections; not a Core 3 engineering priority.

**Risks:** stale cache must fail closed; never weaken source-change detection.

### 13.6 Opportunity matrix (all five)

| # | Current possibility | Genuine gap | Reuse | Work type | Engineering value | Main regression risk | Required fixtures | Objective acceptance |
|---|---|---|---|---|---|---|---|---|
| 1 | S-chain/span/level/cover comparison across referenced drawings | same-drawing revision pair absent | identity, chains, comparator, graph, findings | integration + completion | high (revision control) | revision parsing; intentional changes; duplicate identity | changed/unchanged/unrelated/ambiguous revision PDFs | one advisory claim only for changed; equal/no finding otherwise; review preserved |
| 2 | OCR Stage D local annotation binding | no comparison subject for general OCR dimensions | annotations, structural notes, chain admission, comparator | completion | high (scanned sets) | vacuous self-comparison; over-admission | scanned+native note pairs, mismatch, ambiguous, OCR failure | admit only explicit printed note; mismatch detected; ambiguous refused |
| 3 | 222 admitted view links with property context | property comparison gate always closed | view refs, structural notes, comparator | completion | medium-high | navigation treated as identity | real-like plan/detail pair; wrong-scale control | unique source/target subject; wrong scale refused; no false current claim |
| 4 | S-mark column chains only | wall/beam/slab classes | chain extractor, geometry, comparator | new development | high long-term | lexicon brittle; geometry false positives | per-class native fixtures + controls | E1–E6 demonstrated per class; no unsupported class |
| 5 | Rehash-per-contract | safe incremental hash cache | `_source_freshness`, discovery | optimization | medium (scale) | stale cache hides source change | large synthetic source; change/mtime/inode cases | change always detected; no false current |

---

## 14. Proposed first Core 3 implementation slice

### 14.1 Slice name

**Core 3A — explicit cross-revision type-level dimension comparison.**

### 14.2 Scope

Add a deterministic relationship between two pages that are the **same drawing at different explicit revisions**, and admit that pair to the existing type-level chain comparison. Nothing else.

### 14.3 Reuse map

| Need | Existing source |
|---|---|
| Base drawing number + revision | `drawing_identity.py`, `titleblock.py` |
| Column-type chains | `tagged_dimensions.py`, `dimension_chains` |
| Pair comparison | `skill_dimension.compare_dimension_pairs` |
| Relationship graph | `relationship_nodes` / `relationship_edges`, `reconcile.py` |
| Finding identity | `build_dimension_candidate`, `visual_store.upsert_visual_finding` |
| Currentness/review | `review_contract.py`, `review_mutation.py` |
| Contract/PDF | `review_contract.py`, `report_pdf.py` |

### 14.4 Implementation boundary

1. Build a `drawing_revision_of` edge only when:
   - both identities are complete and normalized;
   - the base identifier is equal;
   - both revisions are explicit, non-placeholder and distinct;
   - neither page is ambiguous/duplicate;
   - same project/run.
2. Admit that edge to the **type-level chain comparison only**; do not relax the general revision refusal.
3. Record correspondence basis as `explicit_element_mark + revision_pair`.
4. Keep finding authority advisory (`possible` / inquiry), scope `type_level`, and preserve existing review/currentness semantics.
5. No schema migration; edges and comparison JSON are already generic.
6. No UI redesign; surface the revision-pair basis in the existing finding detail and report.

### 14.5 Explicit non-goals

- No new parser, comparator, evidence store, graph, schema, scheduler, provider or OCR path.
- No component recognition.
- No change to same-revision, unrelated-drawing or ambiguous-revision behavior.
- No release, push or installed-build claim.

### 14.6 Required fixtures and acceptance

**Synthetic fixtures**

1. Same drawing number, revisions A and B, S2 width 500 → 550, depth unchanged.
2. Same number, revisions A and B, S2 unchanged.
3. Different drawing numbers, same S2 500 vs 550.
4. Same number, one revision missing/placeholder.
5. Same number, duplicate pages / ambiguous identity.
6. Human review on the old finding, then re-run; review must remain with the old claim and the new claim must be distinct.

**Expected**

- Case 1: one new advisory type-level finding for width; depth equal comparison; no duplicate.
- Case 2: equal comparison, no finding.
- Case 3: no revision pair; no finding.
- Case 4–5: fail closed, no comparison, explicit question/limitation.
- Case 6: old finding stays historical with review; new claim current; no duplicate.
- Contract/PDF: revision-pair basis visible; no “confirmed” claim without human review.

**Objective gates**

- Deterministic replay produces byte-identical comparison keys.
- No schema version change.
- Existing 470-test targeted slice and the Core 2R-F focused suite remain green.
- No provider or network call.

### 14.7 Regression risks

- Revision parsing variants (e.g. `A`, `A1`, `Rev A`, dates).
- Interaction with R-E1 duplicate identity.
- Currentness when both revisions are in the same collection.
- Accidental admission of a revision pair to non-chain subjects.
- Report/UI wording implying a design error rather than a revision difference.

---

## 15. Known uncertainties requiring targeted verification

1. **Independent acceptance of Core 2R-F** — repository evidence does not support the assignment's wording. Owner must supply the external acceptance artifact or record the status accurately.
2. **Why V2 produced 0 deterministic comparison findings in the Core 2R-F fixture** while V1 native produced 2 — deduplication vs non-materialization is not established. Verify on a fixture where V1 native is disabled.
3. **V1/V2 equivalence on the same evidence** — same comparator, different schedulers; confirm no coverage gap or duplicate claim on realistic pairs.
4. **Real-drawing accuracy** — no blind precision/recall; the 116/44 real collections have not been re-run with current rules.
5. **Identity generalization** — Stage 2 did not run the real 116/44 collections; real-world identity accuracy remains unverified.
6. **OCR in installed builds** — frozen build refuses OCR; whether a future release can package it is a release decision, not an engine fact.
7. **Contract rebuild timing** — the 2.1–2.8 s 20-page observation is unverified here; source-proven rehash remains.
8. **116/200/500 scale** — no qualified runtime/memory/failure baseline.
9. **Cross-revision semantics** — no existing implementation to validate against; the proposed slice needs adversarial review of revision parsing and intentional-change handling.
10. **View-reference comparison** — existing links are navigation, not identity; any future admission needs independent source-side subject evidence.
11. **Schedules/tables** — no implementation; any future work is new development, not completion.
12. **PDF report Save As** — Core 2R-F evidence verified rendering/loaded state; the native Save As dialog was not automated.

---

## Appendix A — Targeted verification performed in this audit

Command (from `bim_review_engine`):

```
python -m pytest tests/test_offline_core2rf.py tests/test_rules_phase3.py \
  tests/test_tagged_dimension_chains.py tests/test_spatial_dimension_engine.py \
  tests/test_dimension_annotations.py tests/test_stage4b2_native_dimension_comparison.py -q
python -m pytest tests/test_phase9_cross_drawing.py tests/test_view_references.py \
  tests/test_drawing_set_review.py tests/test_reconcile.py tests/test_references.py \
  tests/test_phase8_engineering_skills.py -q
python -m pytest tests/test_ocr_policy.py tests/test_ocr_fusion.py \
  tests/test_offline_core1.py tests/test_offline_core1r.py tests/test_offline_core1rd.py \
  tests/test_offline_core1re.py tests/test_offline_core1rf.py tests/test_offline_core1rg.py -q
python -m pytest tests/test_v2_specialist_planning.py tests/test_v2_comparison_pipeline.py \
  tests/test_phase9_question_coverage.py tests/test_v2_native_level_comparison.py \
  tests/test_v2_native_specification_comparison.py tests/test_v2_visual_element_binding.py \
  tests/test_v2_corrective_findings_durability.py -q
python -m pytest tests/test_extraction.py tests/test_discovery.py \
  tests/test_drawing_identity.py tests/test_native_generalization.py \
  tests/test_drawing_views.py tests/test_textgroups.py -q
python -m pytest tests/test_offline_core2_accountability.py \
  tests/test_offline_core2_full_review.py -q
```

Result: **470 passed**, no provider, no OCR model, no production data.

## Appendix B — Core source reference index

| Concern | File |
|---|---|
| UI full review | `desktop/src/views/verkefni.ts` |
| Rust command/job | `desktop/src-tauri/src/commands.rs`, `jobs.rs` |
| Bridge | `desktop/bridge/bim_bridge.py` |
| Ingestion | `bim_review_engine/bim_engine/controller.py`, `discovery.py` |
| Extraction | `extraction.py`, `textgroups.py`, `drawing_views.py` |
| Identity/title block | `titleblock.py`, `drawing_identity.py` |
| References/graph | `references.py`, `reconcile.py`, `cross_drawing.py`, `view_references.py` |
| Phase 3 rules | `rules.py`, `detection.py` |
| Dimensions | `skill_dimension.py`, `tagged_dimensions.py`, `dimension_annotations.py`, `structural_notes.py`, `native_dimension_comparison.py` |
| OCR | `ocr_engine.py`, `ocr_policy.py`, `ocr_integration.py`, `ocr_fusion.py`, `ocr_engineering_evidence.py` |
| V2 | `drawing_model.py`, `specialist_planning.py`, `skill_router.py`, `orchestration.py`, `v2_dev_runtime.py`, `v2_durable.py`, `v2_finding_materialization.py` |
| Evidence/currentness | `review_contract.py`, `analysis_coverage.py`, `evidence_envelope.py` |
| Human review | `visual_store.py`, `review_mutation.py` |
| Reporting | `report_pdf.py`, `findings_report.py`, `reporting.py` |
| Schema | `storage.py` |
