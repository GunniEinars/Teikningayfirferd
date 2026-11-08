# ADAPTIVE ENGINE-1 — ACCEPTANCE

Date: 2026-11-08
Status: source implementation; unreleased; not independently reviewed.
No installer, MAIN upgrade, USB change, tag, push or distribution.

## 1. Acceptance criteria from the directive

| Criterion | Assessment |
|---|---|
| Determine whether the current application is genuinely adaptive | **Done.** Source-backed audit in `ADAPTIVE_ENGINE_1_ARCHITECTURE_AUDIT.md`; method-level adaptation existed, cross-capability orchestration did not. |
| Design the smallest extension that selects and coordinates existing capabilities | **Done.** A read-only, versioned plan over existing evidence; no second engine. |
| Structured, versioned, provenance-aware analysis plans | **Done.** `ADAPTIVE_ANALYSIS_VERSION` 1.0.0; planned/outcome-recorded append-only events; per-page evidence and decisions. |
| Distinguish plan from completed check | **Done.** Separate `planned` and `outcome_recorded` records; per-check outcome read from real rule evaluations; a missing plan is reported as absent. |
| Strategy selection from actual evidence (native/raster/mixed/unknown) | **Done** for per-page evidence strategies and for R-I1's selected scope. Existing checks retain their own fail-closed gates. |
| Evidence-driven escalation with reasons | **Done** at plan level: OCR recovery, title-block inspection, view-local scale, termination association, printed references, discipline-specific status. The plan records what was applied/available/disabled/failed/not implemented; it does not claim an escalation ran when it did not. |
| Supported-check registry with required evidence, alternatives, refusals | **Done** in `CHECK_REGISTRY` (15 entries including the existing rules and comparison families). Unsupported checks are explicit. |
| Disciplines: structural vs architecture/plumbing/electrical | **Not implemented** beyond the existing structural families. The plan states this explicitly; it does not claim support that does not exist. |
| Unknown discipline must not skip all checks | **Done.** Generic documentary and deterministic geometry checks still apply; the discipline-specific gap is a recorded limitation. |
| Raster pages still get appropriate text/documentary checks | **Done** where OCR/documentary evidence exists; no raster geometry is invented. |
| Recovery from failed first method | **Partial.** The existing bounded routes are represented and the new geometry-only duplicate check recovers a completed engineering check where subject identity is missing. Four further routes remain capability limits, not software regressions. |
| No blind reruns / budgets / caching / deterministic stopping | **Done for the new paths.** The planner and R-I1 are read-only and deterministic; OCR budgets are unchanged; no repeated inference is introduced. |
| Stop/resume, run identity, project isolation, audit provenance | **Unchanged and preserved.** Plan events are run-scoped and append-only; no resume key or scheduler change. |
| Evaluation on genuinely unfamiliar complete drawing sets | **Not achieved.** No truly untouched real family was available. Real evaluation was non-blind on the preserved 44/116 corpora; independent production-shaped synthetic families were also used. This is stated, not hidden. |
| Independent engineering ground truth | **Done for synthetic families** (the scene is the ground truth). **Not done** for a new real family because none was available. |
| Measure before/after, correctness and coverage together | **Done** for the implemented check: 9 real corroborations, 1 synthetic conflict finding, 0 real false findings, 0 false comparisons. |
| Implement production behaviour change, not only documentation | **Done.** R-I1 runs in the canonical detection path and creates an ordinary finding; the plan changes its scope and is persisted. |
| Full application integration | **Partial.** Detection, review contract, coverage limitations, both PDFs and the bridge are wired; the Results coverage card shows the limitations. A dedicated adaptive-plan UI panel was not added. No developer-only command is needed for the normal full review. |
| Adversarial generalization | **Partially exercised.** Equal/conflict/far/no-scale/no-footprint/unusual-title-block/rotated/raster families were run through the production pipeline. Unexpected producer conventions beyond these remain untested. |
| No fabricated comparisons or discrepancies | **Proven for this slice.** R-I1 requires a closed footprint, same view, same explicit scale, same measured axis and exact boundary coincidence; a far same-coordinate reading was explicitly rejected. |
| Update canonical Markdown | **Done.** This file, the audit, implementation and evaluation documents, `ARCHITECTURE.md`, `CHANGELOG.md` and `AGENTS.md`. |

## 2. PROVEN (observed from code/runtime/tests)

* The original V1 detection ran all 9 deterministic rules (10 after R-I1) unconditionally and
  had no cross-capability plan.
* The normal full review enables extraction, indexing, V1 detection, OCR (in the
  offline full-review profile), native comparison and the V2 stage.
* The 44-sheet and 116-sheet databases contain real persisted dimension
  annotations with closed-footprint associations.
* R-I1 found 1 corroborated duplicate extent in the 44-sheet copy and 8 in the
  116-sheet copy, with 0 conflicts and 0 new findings.
* R-I1 found 1 genuine conflicting duplicate in the synthetic conflict family and
  produced exactly one inquiry.
* The far-coincidence family and the real 20-vs-300 candidate were rejected by the
  proximity guard; neither became a finding.
* Rotated-sheet duplicates are grouped by the measured footprint axis, not the
  displayed orientation.
* The adaptive plan is persisted as `planned` then `outcome_recorded`, and a legacy run
  without a plan reports `available=false`.
* Both report kinds receive the adaptive limitation source; the management report
  now renders it too.
* The desktop typecheck and 146/146 layout checks pass; the focused Python
  contract/report/detection suites pass.

## 3. IMPLEMENTED (production source changes)

* `bim_engine/adaptive_analysis.py` — versioned evidence planner, supported-check
  registry, escalation decisions, persistence, read-back, contract projection.
* `bim_engine/duplicate_dimension.py` — R-I1, geometry-only duplicate/conflict
  check, measured-axis handling, proximity guard, rule integration.
* `bim_engine/rules.py` — R-I1 added to the canonical rule set.
* `bim_engine/detection.py` — plan build/persist, plan-to-rule coordination,
  outcome summary, coverage limitations, fail-closed planning.
* `bim_engine/findings.py` — optional `adaptive_plan` on `RuleContext`.
* `bim_engine/review_contract.py` — `adaptive_analysis` projection and
  `analysis_coverage.adaptive_analysis`.
* `bim_engine/analysis_coverage.py` — coverage version 1.9.0.
* `bim_engine/report_pdf.py` — report version 1.5.12; management report limitation
  disclosure.
* `bim_engine/constants.py` — `RULE_SET_VERSION` 3.3.0.
* `desktop/bridge/bim_bridge.py` — forwards `adaptive_analysis`.
* `desktop/src/i18n.ts` — Icelandic category label.
* Tests and the Phase 5H/5I registry re-baseline.

## 4. VERIFIED (paths actually exercised)

* Canonical detection on disposable copies of both real databases.
* Canonical extract → index → detect on eight independent synthetic families,
  including rotated and raster-only pages.
* Rule persistence through the canonical `FindingsStore` lifecycle.
* Contract projection and both PDF report kinds.
* Desktop typecheck and layout contract.
* Focused Python suites: adaptive/duplicate, detection, contract, report,
  findings, Phase 5H/5I, CORE-Q7, Stage 4B-P1, V2 status/coverage, CORE 3B-P.

## 5. NOT VERIFIED

* Any truly unseen real construction-drawing family. The real evaluation is
  non-blind.
* Blind generalization to unfamiliar title blocks, numbering schemes, producers,
  disciplines or drafting conventions beyond the eight synthetic families.
* Raster geometric comparison (no raster line/termination detector exists).
* Architecture, plumbing or electrical engineering checks (not implemented).
* R-C1 and R-G1 (unsupported, explicitly recorded).
* The installed/frozen Windows GUI, native Save As, installer, MAIN data, USB or
  release path. This slice did not build or install anything.
* A dedicated adaptive-plan screen in Results. The disclosure is carried by the
  existing coverage card and the contract/PDF.
* The V2 specialist planner's default-OFF behaviour and V2 scheduling (unchanged).
* A single-process full Python suite; only focused suites were run.

## 6. LIMITATIONS (intentional, not hidden)

* The plan drives R-I1's scope; it does not yet gate every existing comparison
  pass. Those passes retain their existing fail-closed triggers.
* The plan is descriptive for most existing methods and selective for R-I1. This
  is a first bounded orchestration slice, not a universal planner.
* The supported-check registry lists only real implementations; the absence of
  discipline checks and raster geometry is a product limit.
* A supporting dimension without a closed footprint cannot enter R-I1; this is
  the dominant real coverage limiter.
* The R-I1 finding is advisory by design. It does not choose which printed value
  is correct and does not claim a design defect.
* No schema migration, no new scheduler, no provider/OCR/VLM change and no
  release.

## 7. Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
Adaptive Engine-1 slice: the evidence-driven plan, the supported-check registry,
the persisted planned/outcome-recorded provenance, the new geometry-only R-I1 check, the
truthful contract/Results/PDF disclosure, and the production-pipeline evaluation.

This is **not** a claim that full arbitrary-drawing generality is established.
The audit's G6–G8 limits remain: no discipline-specific architecture/plumbing/
electrical checks, no raster geometry, and no blind unseen real-family validation.
Those are the next genuine development problems; they are not solved by this
slice and are not presented as solved.
