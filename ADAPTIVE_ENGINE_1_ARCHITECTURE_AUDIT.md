# ADAPTIVE ENGINE-1 — ARCHITECTURE AUDIT

Date: 2026-11-08
Scope: read-only source and runtime audit of the canonical repository before the
Adaptive Engine-1 implementation.
Repository: the authoritative `Yfirferð teikninga númera sniða` root.
Working state: uncommitted source development; no installer, MAIN upgrade, USB
change, tag, push or distribution.

This document answers Phase 1 of the directive: **is the current application
genuinely adaptive?** It is deliberately source-backed. A capability is called
"present" only when a real module, trigger and persisted output exist. A
capability is called "adaptive" only where the engine actually chooses a method
from the input evidence; having several separate parsers is not, by itself,
adaptation.

## 1. Method

1. Read `AGENTS.md`, `ARCHITECTURE.md`, the G4A–G5A records, the comparison
   contracts, the PILOT-6 acceptance records and the current source.
2. Traced the normal full-review path:
   `ProcessingController.start_run` → `IndexingController.index_run` →
   `DetectionController.detect` (V1) → visual/V2 stage.
3. Inspected the persisted evidence tables (`run_inputs`, `pages`,
   `drawing_identities`, `drawing_views`, `dimension_annotations`,
   `dimension_chains`, `references`, `markers`, `relationship_edges`,
   `ocr_runs`, `rule_evaluations`, `visual_comparisons`, `visual_findings`).
4. Ran the normal detection path read-only on disposable copies of the preserved
   44-sheet and 116-sheet databases and through synthetic production-pipeline
   sheets. No installed database was modified.

## 2. Capability inventory

Legend for "Adaptive?":

* **No** — the method runs on a fixed trigger and does not choose an alternative
  from the input evidence.
* **Partial** — a bounded local choice exists, but there is no cross-capability
  plan or recorded selection reason.
* **Yes** — the engine selects among real alternatives from persisted evidence
  and records the choice.

| # | Capability | Implementation | Trigger / inputs | In normal full review? | Adaptive? | What prevents it / fallback | Engineering-useful? | User visibility |
|---|---|---|---|---|---|---|---|---|
| 1 | PDF classification and input accountability | `discovery.discover`, `controller.ProcessingController`, schema v18 `run_inputs` / `run_input_pages` | Run start; selected source tree; SHA-256 content identity | Yes | Partial (duplicate content, unsupported, corrupt, encrypted, zero-page, disappeared occurrences are dispositioned; no analysis-method choice) | Non-PDF, corrupt, encrypted or zero-page inputs are limited, not analysed | Yes — truthful occurrence accounting | Import wizard, inventory reconciliation, PDF |
| 2 | Native text/vector extraction | `extraction.py`, `pages` / `text_spans` / `page_geometry`, WP2A rotation frame | Every registered page | Yes | Partial (`requires_alternative`, rotated-page handling, text reliability signals) | If native text is absent/unreliable, OCR is required; vector geometry may be absent | Foundational | Coverage card, engine run details |
| 3 | Raster / local OCR | `ocr_policy.py`, `ocr_stage1.py`, `ocr_engine.py`, `ocr_fusion.py`, `ocr_engineering.py`, `offline_review.py` | Pages that require an alternative read, plus explicit OCR-enabled full-review profile | Yes in the offline full-review profile (`apply_full_review_config` sets OCR flags); OFF in a frozen build without the qualification marker | Partial (native-first page/region plan, tiled regions, orientation hint, time/pixel budgets, corroboration requirement) | Frozen builds need the compiled approval/marker; OCR text alone never becomes a comparison; OCR geometry is not raster line detection | Yes for printed text; no raster geometry | Coverage card (OCR pages/regions/limitations), OCR evidence labels |
| 4 | Page and view detection | `drawing_views.py`, `view_segmentation.py`, `cross_view_comparison.py` | Indexing/detection; text headings, scale declarations, vector geometry | Yes | Partial (closed-frame views; open geometry clustering only when a page has multiple spatially distinct printed headings) | Ambiguous boundary, missing scale, single heading or no vector geometry falls back to page scope / unknown | Yes — view identity and scale scope | Coverage, comparison detail, PDFs |
| 5 | Drawing identity | `drawing_identity.py` (Stage 2 adaptive title block), `titleblock_fields`, `drawing_identities` | Indexing; native text, OCR, filename | Yes | Yes locally (title-block discovery, direction-aware grouping, collection-aware grammar, native/OCR/fused authority, competing-title-block ambiguity) | No readable title block → filename suggestion or unresolved; OCR-only identity is not native authority | Yes — names drawings and enables relationships | Results identity, import wizard, PDFs |
| 6 | Discipline / type inference | title-block `discipline`, `drawing_type`, `drawing_category`; no discipline router | Identity extraction | Yes for display/relationship context | No (no strategy selection by discipline) | Unknown discipline is not a reason to skip generic checks, but no discipline-specific check set is selected | Limited — only structural checks exist | Identity fields, PDF |
| 7 | Scale and coordinate qualification | `drawing_views.py` view-local scale; `dimension_annotations.py`; WP2A frame handling | Indexing; printed scale declarations, view headings, geometry | Yes | Partial (explicit vs inferred mm, view-local scale, ambiguity refusal, page vs view assignment) | A drawing with no grounded scale cannot support a geometric comparison; it is recorded as a limitation | Critical | Coverage, comparison evidence, PDFs |
| 8 | Dimension annotation extraction | `dimension_annotations.py`, `dimension_subject_binding.py` (stages A–G) | Indexing; native text, lines, terminations, closed footprints, scale, marks | Yes | Yes locally (stage admission, view/scale, mark/profile/leader rules, refusal reasons) | No closed footprint, competing marks, no scale or no mm unit → observed/ambiguous/refused, not admitted | Yes — printed values, measured spans, locations | Coverage, evidence inspector, PDFs |
| 9 | Geometric subject binding | stage C/D in `dimension_subject_binding.py` | Indexing; dimension boundaries must coincide with a closed native footprint | Yes | Partial (footprint association; competing spans refused) | No closed footprint is the dominant real limiter | Yes | Coverage, DEV inspector |
| 10 | Semantic engineering binding | stage E in `dimension_subject_binding.py`; profile/material designation plus real leader | Indexing; explicit profile size or material/thickness label, native leader, exact footprint boundary | Yes | Narrow (two explicit designation classes only) | Only two real stage-E rows in the 44-sheet corpus; no invented wall/beam/column semantics | Limited | Coverage, DEV inspector |
| 11 | Cross-view / cross-sheet correspondence | `cross_view_comparison.py` (CORE 3A), `view_references.py` (CORE-Q5), `duplicate_submission.py` (G4A), `native_dimension_comparison.py` (CORE 3B, Q5/Q7, G4H) | V1 comparison pass inside detect; persisted relationships, printed identities, views, marks, references | Yes (`native_dimension_comparison_enabled` is set by the full-review profile) | Partial (many evidence-gated admission paths; no planner that chooses among them) | Shared subject, value-independent identity, printed identity authority, current source, view/scale scope; otherwise a persisted refusal | Yes — 13 equal type-level comparisons on the 44-sheet reference, 5 distinct claims; G4A 1445 mm equality | Results comparison detail, coverage, PDFs |
| 12 | Revision handling | CORE 3B cross-revision pass; printed identity/revision/project authority in `native_dimension_comparison.py`; revision guard in `view_references.py` | Same printed base drawing with distinct explicit revisions and a shared subject | Yes (when the evidence exists) | Partial (refuses missing/ambiguous/placeholder/OCR-only revision or project authority) | No revision chronology is invented; no same-base proof → refusal | Yes as advisory revision change, not a defect | Results, PDFs, comparison detail |
| 13 | Discipline-specific engineering checks | `skill_dimension.py`, `skill_evidence.py`, V1 comparison over tagged chains; V2 specialist planner (`specialist_planning.py`) | V1/V2 engineering stage | V2 yes; V1 only the deterministic native comparison | No by discipline; structural cover/level/tagged-dimension families exist, no architecture/plumbing/electrical checks | Only implemented families are claimed; unknown discipline uses generic checks | Limited to structural evidence | Coverage, findings, PDFs |
| 14 | V1 and V2 analysis flows | `detection.py` (V1 rules + comparison); `orchestrator.py`, `visual_controller.py`, `orchestration.py`, `specialist_planning.py` (V2) | Normal full review performs V1 detection then the V2 engineering stage | Yes | V2: partial (`specialist_planning.py` exists but is default-OFF; V2 currently runs a fixed engineering stage). V1: no dynamic rule selection. | V1 runs every deterministic rule in `ALL_RULES` (9 at audit time; R-I1 makes 10); V2 planning is not enabled by default | Yes | Analysis progress, coverage, Results |
| 15 | Analysis planning and orchestration | No cross-capability planner before this slice. V2 `specialist_planning.py` is a specialist-skill plan, default-OFF. | — | No unified plan | **No** | Each check self-selects internally; no versioned plan, no recorded selection/escalation reason | The methods are useful; the orchestration is missing | Nothing before this slice |
| 16 | Failure recovery and fallback | Native text → OCR; title block → adaptive inspection; page scale → view-local scale; view grouping → geometry segmentation; unbound dimension → termination association; missing subject → mark/profile/leader; printed references → view scope; source change → stale/refusal | As above | Yes, but locally | Partial — the routes exist, but nothing centrally decides or records "first method failed, this alternative was selected because X" | Some routes are impossible (no raster line detector); others are refused by evidence authority | Yes where evidence exists | Coverage limitations, engine errors, PDFs |
| 17 | Comparison admission | `native_dimension_comparison.py`, `cross_view_comparison.py`, `cross_revision`, `duplicate_submission`, `view_references` | V1 comparison pass | Yes | Partial (each family has fail-closed gates) | A missing subject, identity, revision, scale or source proof admits nothing; no closest-match invention | Yes — deterministic, advisory, reviewable | Results, PDFs |
| 18 | Coverage reporting | `analysis_coverage.py` `build_coverage_summary`; `review_contract.py` `analysis_coverage` / `analysis_mode`; `report_pdf.py` | After detection/V2 | Yes | Partial (read, identity, engineering, OCR, source freshness are separated; no adaptive-plan disclosure before this slice) | Partial coverage is stated, never promoted to a clean review | Yes | Results coverage card, both PDFs |
| 19 | Report generation | `report_pdf.py` (management and detailed), finding evidence, provenance, limitations | Report request | Yes | Partial (truthful selection/limitations; no plan section before this slice) | Unsupported/uncertain areas are disclosed through coverage/finding limitations | Yes | Both PDF kinds |

## 3. What is genuinely adaptive today

The engine is **adaptive at the method level** in several bounded places:

* OCR is native-first and page/region-planned, with explicit budgets and
  corroboration requirements.
* Title-block identity adapts to layout and OCR, and refuses competing identities.
* View and scale handling is view-local and refuses ambiguous boundaries.
* Dimension annotations move through explicit evidence stages (A–G) and refuse
  what they cannot prove.
* Cross-view, cross-revision, duplicate-submission and printed-reference
  correspondence each have their own evidence-gated admission.
* Source change and interrupted work are durably reflected as stale/limited,
  not silently repaired.

## 4. What prevented the application from being a general adaptive analyst

The audit found one central gap and several capability gaps.

### G1 — No explicit analysis plan (central gap)

There was no single, versioned artefact at run/document/page/view/discipline/
property granularity that answered:

* what evidence is present;
* which supported checks can use it;
* which checks were selected, skipped, deferred or are unsupported;
* why a check could not run;
* which escalation route could recover the missing evidence;
* whether that route was applied, deferred, disabled or unavailable.

Without this, the application could execute several parsers but could not
demonstrate **selection and coordination**.

### G2 — No supported-check registry

The deterministic rules had identifiers and the comparison families had internal
gates, but there was no explicit registry that listed, for every supported check,
its required evidence, supported context, trigger, admission criteria and
alternative evidence route. This made "maximum applicable checks" impossible to
reason about or report.

### G3 — No persisted selection/escalation provenance

`rule_evaluations` records per-rule outcomes, and coverage records limitations,
but there was no recorded answer to "why was this method chosen or not chosen?"
for the run as a whole.

### G4 — Checks self-select internally; the orchestrator does not select them

`DetectionController` runs every rule in `ALL_RULES` (9 at audit time; R-I1 makes 10). The V1 comparison pass
runs whenever the config flag is on and applies its own gates. The V2 specialist
planner exists but is default-OFF. This is safe but not a demonstrated adaptive
orchestration.

### G5 — User-facing disclosure of unsupported checks was indirect

Coverage limitations and finding refusals existed, but the user was not told
which supported checks were skipped/unsupported and why in a single place.

### G6 — Discipline does not route checks

The engine does not claim architecture, plumbing or electrical checks. It should
not invent them. The honest limitation is that only structural cover/level/tagged
dimension families are implemented; an unknown or non-structural discipline gets
generic documentary and deterministic geometry checks only.

### G7 — Raster geometry remains unsupported

Local OCR reads printed text, but there is no deterministic raster
line/termination detector. A scanned sheet therefore cannot supply an independent
geometric comparison. This is a capability limit, not a software defect, and it
must stay explicit.

### G8 — No blind real-world validation corpus was available

The preserved 44-sheet and 116-sheet collections were used to tune previous
slices and are known. No truly untouched real construction-drawing family was
available on this machine. Any validation on them is **non-blind** and is
declared as such. Synthetic production-pipeline families are useful but are not a
substitute for unseen real drawings.

## 5. Gap assessment

| Gap | Severity for "general adaptive review" | Bounded response |
|---|---|---|
| G1 no plan | High | Add a read-only, versioned, persisted analysis plan |
| G2 no registry | High | Add an explicit supported-check registry with required evidence and alternatives |
| G3 no provenance | High | Persist planned and outcome-recorded plan records (append-only `run_events`; no schema change) |
| G4 no plan-driven scope | Medium | Let the planner select the scope of the new evidence-only check; existing checks keep their own gates |
| G5 no user disclosure | Medium | Expose the plan/outcome in the review contract and coverage limitations, rendered by Results and both PDFs |
| G6 no discipline routing | Medium | State it explicitly; do not invent discipline checks |
| G7 no raster geometry | High for scanned sets | Keep OCR/documentary checks; do not fabricate a raster comparison |
| G8 no blind corpus | High for a generality claim | Declare non-blind validation; evaluate on independent synthetic production-shaped families |

## 6. Audit conclusion

The original engine was **not** a general-purpose adaptive drawing-review
application in the sense required by the directive. It contained a mature,
evidence-gated set of methods, but it did not have a single plan that selected,
coordinated, escalated and disclosed those methods based on the actual input.

The smallest coherent extension is therefore not a second analysis engine and not
a new parser. It is:

1. an explicit, versioned, read-only **analysis plan** over the existing evidence;
2. an explicit **supported-check registry**;
3. **persisted planned/outcome-recorded** records with selection and escalation reasons;
4. one new, general, evidence-grounded check that runs where the existing subject
   path cannot (the same measured extent must not carry two different printed
   values);
5. truthful **Results/PDF/contract** disclosure.

That extension is implemented and evaluated in
`ADAPTIVE_ENGINE_1_IMPLEMENTATION.md` and
`ADAPTIVE_ENGINE_1_REAL_WORLD_EVALUATION.md`. The limits above remain
limits; they are not hidden behind a new abstraction.
