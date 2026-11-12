# CONSTRUCTION REVIEW-22 — IMPLEMENTATION AND TESTING

Date: 2026-11-10

## 1. Production changes

| File | Change | Why it is the narrow owner |
|---|---|---|
| `bim_engine/drawing_model.py` | `_dimensions` now projects admitted general printed-dimension annotations from the existing `skill_dimension.general_annotation_dimensions` adapter; repeat page/subject/value readings are collapsed. `DRAWING_MODEL_VERSION` 1.3.0 → **1.4.0** | The drawing model is the canonical V2 projection; the adapter is the existing V1 evidence owner |
| `bim_engine/native_dimension_comparison.py` | Public read-only `shared_section_context_pairs(db, run_id, graph=None)` wrapper around the existing private relation; exported | The V1 module owns the relation; V2 reuses it instead of reimplementing it |
| `bim_engine/specialist_planning.py` | `shared_section_annotation_pair_subjects()` and `comparison_connected_pairs()`; `plan_specialist_work`/`run_deterministic_specialists` accept the bounded pair set; `_comparison_record` persists `scope=type_level` for `TYPELEVEL:` subjects. `SPECIALIST_PLANNER_VERSION` 1.8.0 → **1.9.0** | The planner owns which evidence and pairs a specialist may consume |
| `bim_engine/skill_router.py` | `route(..., additional_pair_subjects=…)`; subject allow-list is mandatory for the extra pairs; stored-relationship behaviour unchanged | The router owns pair eligibility and the shared-subject gate |
| `bim_engine/orchestrator.py` | `run_from_plan`/`execute_specialists` accept the same `connected_pairs`; `plan_follow_ups_v3` builds the envelope projection once | The orchestrator owns execution and follow-up planning |
| `bim_engine/v2_dev_runtime.py` | Computes the pair set once per pass and passes it to planning and execution; `_DurableRequirement` now persists `scope`/`page_uid`/`target_page_uid` (previously NULL, which forced the contract's legacy pair fallback); `V2_DEV_RUNTIME_VERSION` 1.2.0 → **1.3.0** | The durable V2 runtime is the owner of one pass's evidence derivation and task identity |
| `bim_engine/v2_comparison.py` | `V2_COMPARISON_VERSION` 1.1.0 → **1.2.0** (type-level scope persisted); comparison key/dedupe unchanged | The V2 comparison persistence owner |
| `bim_engine/review_contract.py` | Exposes `analysis_mode.v2.comparisons`; pair coverage derives from every persisted row before V2 dedupe and includes the V2 planned pairs; `CONTRACT_VERSION` 1.53.0 → **1.54.0** | The review contract is the single read model |
| `bim_engine/report_pdf.py` | Coverage labels no longer say “full engineering coverage” for an ordinary V1 completion; `REPORT_VERSION` 1.5.27 → **1.5.28** | The report builder owns report wording |
| `desktop/src/views/nidurstodur.ts` | A V1 run says “V2 ekki keyrð (þessi greining er V1-greining)” instead of “Á ekki við” | The Results status owner |
| `desktop/src/views/verkefni.ts` | The V2 comparison card uses the V2 pass's own record count and outcome summary when available, falling back to the combined projection for legacy runs | The V2 coverage card owner |
| `desktop/src/types.ts`, `desktop/src/i18n.ts` | Add the V2 comparison summary type and the truthful labels | Contract/copy owners |
| `snapshots/phase9-*/*-manifest.json` | Regenerated through the existing logged manifest tools after the planner version change; only version strings changed | The manifests are content-bound proposals, not authorizations |

## 2. Regression tests added

`bim_review_engine/tests/test_construction_review_22_v2_integration.py` — **7
tests**:

1. the canonical drawing model projects the admitted general-annotation subject;
2. the V2 planner creates a relationship requirement and the executor returns a
   real equal type-level record;
3. a changed value reaches the checker as a `different_comparable` record and one
   advisory candidate;
4. a different mark with an equal value creates no correspondence;
5. the shared-section relation admits only the exact shared subject;
6. a shared-section relation without a shared subject is not admitted;
7. a persisted V2 equal record is provenance on the V1 canonical claim, the
   contract stays at one current claim, and the V2 accounting is exposed
   separately.

`bim_review_engine/tests/test_planning_envelope_cache.py` gained one test proving
`plan_follow_ups_v3` projects the envelope list once. The existing cached/uncached
equality test remains.

The existing CR8/CR20/CORE-Q7/Stage 4B-P1 version expectations were updated for
the new contract/report versions; no assertion was weakened.

## 3. Test results in this session

All commands were run from the authoritative repository.

| Suite | Result |
|---|---|
| CR22 integration tests | **7 passed** |
| Planning envelope cache | **3 passed** |
| V2 drawing model / comparison pipeline / native PDF evidence / native level / planner cache | **50 passed** |
| Stage 4B2/4B2R and offline Core 2 full review/accountability | **60 passed, 1 failed** — the documented pre-existing Stage 4B2R `overall_status` expectation |
| CR1–CR22 focused construction tests | **171 passed, 6 skipped** (after updating the CR8 report-version expectation) |
| Manifest currency tests (corrective, model-dependent, schema escalation, relationship, binding) | **5 passed** after regenerating the proposed manifests |
| Report, assistant, store, general-annotation tests | **139 passed** |
| Rust | **179 unit + 3 integration passed, 1 ignored** |
| Frontend typecheck | **passed** |
| Frontend layout contract | **146/146 passed** |
| Frontend localization | **passed** (9 states, 46 reasons, 10 dimension clauses) |
| Frontend analysis/analysis-copy/assistant-context/analysis-view/review-status | **passed** |
| Packaging guards (`workspace_paths`, `release_publish`, `qualification`, `toolchain`) | **passed** |
| Full isolated Python suite | **280 files: 3,298 passed, 15 skipped, 10 failed, 0 errors, 0 crashes, 0 timeouts (2,565.2 s)** — see `snapshots/construction_review_22/suite-isolated.json` |
| Single-process full Python suite | **NOT RUN** (the historical 0xc0000005 risk remains; per-file isolation is the documented mode) |

The isolated suite started before the final two bounded code edits
(`_DurableRequirement` scope persistence and the pair-coverage union). All
directly affected files were rerun on the final tree:
`test_construction_review_22_v2_integration.py` 7 passed,
`test_planning_envelope_cache.py` 3 passed, `test_v2_drawing_model.py` and the V2
comparison/PDF/level files 50 passed, durable/orchestrator/desktop tests 71
passed, contract/report/assistant tests 139 passed, and the report/contract set
36 passed. No affected file failed.

Classification of the 10 suite failures:

- **5 were stale PDF label assertions** caused by the intended CR22 coverage
  wording change (`test_core3bp_pdf_truth.py` 1, `test_core3af_failure_propagation.py`
  4). Both files were updated to assert the new truthful label and now pass
  **17/17** and **10/10**;
- **2 are the known OCR title-block identity baselines**
  (`test_real_drawing_verkis_regression.py`);
- **1 is the known Stage 4B2R coverage expectation**
  (`test_stage4b2r_remediation.py`);
- **1 is the known `run_liveness.py: socket` audit baseline**, reported by
  `test_detection.py::test_package_has_no_network_or_ai_imports`;
- **1 is a non-reproduced `test_phase7_benchmark.py` suite-order flake**; the file
  passes 3/3 when run alone (including twice consecutively after the suite).

No production-code failure was found. The affected test files were rerun after
the assertion updates; the full suite was not restarted after those test-only
changes.

## 4. Runtime evidence

The production V2 path was run on a disposable copy of the preserved 44-sheet
database (no source PDFs copied). See
`snapshots/construction_review_22/v2_execution_evidence.json`.

- first pass: 92 requirements, 4 relationship, 13 V2 comparisons inserted, 13
  equal, 0 different, 0 findings, 0 provider requests; durable scopes are
  88 page + 4 relationship;
- repeat pass: 0 inserted, 13 deduplicated, 92 durable results reused;
- contract: 18 current comparisons, 10 distinct claims, 13 V2 rows as provenance;
  combined pair coverage 136 candidate / 5 planned / 5 compared / 0 refused /
  0 unexamined / 131 not eligible;
- V2 mode: `completed`, `engineering_complete=false` with 89 unresolved
  mandatory questions (truthful partial coverage).

The application-level V2 card uses the V2 pass's own 4 pairs / 13 records, not the
combined 5 pairs / 18 records.

The controlled changed-value test is synthetic and is not a real construction
defect.

## 5. Performance

| Measurement | Before | After |
|---|---|---|
| `run_from_plan` (cProfile, 44 sheets) | 43.1 s | **1.03 s** |
| V2 `orchestrate` | 17.13 s | **0.58–0.79 s** |
| V2 pass (first) | 19.6 s | **3.46–4.52 s** |
| V2 pass (repeat) | — | **4.9 s**, 92 reused, 0 inserted |

The drawing-model projection adds 18 readings to 3,375 on the reference run. The
pair derivation reuses the existing relation and is bounded by the admitted
subjects; no global all-pairs comparison was added. Peak memory was not measured
in this slice.

## 6. Scope and release protection

- No commit, push, tag, release, installer or install.
- No MAIN/PILOT/USB or installed database mutation.
- No provider, OCR, VLM or network call.
- No schema migration, `INDEX_RULE_VERSION` change or `RULE_SET_VERSION` change.
- The proposed Phase 9 manifests remain `PROPOSED` and authorize nothing.

## 7. Documentation

Updated/created:

- `CONSTRUCTION_REVIEW_22_SCOPE_AND_CURRENT_STATE.md`
- `CONSTRUCTION_REVIEW_22_V2_EXECUTION_AND_INTEGRATION.md`
- `CONSTRUCTION_REVIEW_22_CORRESPONDENCE_AUTHORITY.md`
- `CONSTRUCTION_REVIEW_22_BENCHMARK_AND_GENERALIZATION.md`
- `CONSTRUCTION_REVIEW_22_PRODUCT_COVERAGE.md`
- `CONSTRUCTION_REVIEW_22_IMPLEMENTATION_AND_TESTING.md`
- `CONSTRUCTION_REVIEW_22_NATIVE_ACCEPTANCE.md`
- `CONSTRUCTION_REVIEW_22_ACCEPTANCE.md`
- `AGENTS.md`, `ARCHITECTURE.md`, `ARCHITECTURE_V2.md`, `README.md`,
  `TESTING.md`, `CHANGELOG.md`
- `snapshots/construction_review_22/v2_execution_evidence.json`,
  `native_ui_evidence.json`, `farmhouse_view_audit.json`, `README.md`
