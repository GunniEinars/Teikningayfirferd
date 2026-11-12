# CONSTRUCTION REVIEW-20 — IMPLEMENTATION AND TESTING

Status: source implemented in the existing working tree, uncommitted, unreleased,
not pushed and not independently reviewed.

## 1. Production changes

### 1.1 V1 comparison is invoked by a V1 `heild` full review

`desktop/src-tauri/src/jobs.rs` — `pipeline_args` previously added
`--native-dimension-comparison` only when `offline_full_review` was set. The
**V1 `heild`** detect step (the cloud/visual path) therefore persisted no local
comparison records. The V2 local offline-full-review profile already forwarded
the flag and produced 18 comparisons on the 44-sheet evidence.

The first UI project in this session was a **grunn** run because `BIM_V2_DEV` was
unset; it produced 3 findings and 0 comparisons, which is the expected basic
reading path, not a full review. The V2 local full review (with `BIM_V2_DEV=1`)
produced the 18 comparisons described in the native acceptance.

The detect step now also adds `--native-dimension-comparison` when it is a
non-V2 `heild` run and `offline_full_review` is not set. The V2 path keeps its
own comparison/materialization behaviour and the `grunn` steps are unchanged. The
engine remains the authority: the flag only invokes the already accepted
deterministic comparison pass. This V1 branch is verified by Rust unit tests, not
by a UI run; the V1 `heild` action is the cloud/AI-authorised path and was not
executed.

Two Rust tests were added:

- `heild_detect_requests_native_dimension_comparison_in_v1`
- `v2_detect_keeps_its_own_comparison_path`

### 1.2 Page-level relationship provenance

`bim_review_engine/bim_engine/native_dimension_comparison.py`:

- New `_page_relationship_evidence(graph, pair)` reads the existing
  `relationship_edges` relationship (printed reference/callout/shared element
  mark), deterministically selects one resolved edge, and records its type,
  basis, confidence, resolution, reference type, target identifier, edge
  orientation and evidence.
- `_general_annotation_subjects` now returns the admitted subject pairs, the
  validated CORE-Q7 relationship payload (unchanged) and a separate page
  relationship payload.
- `_comparison_record` accepts `page_relationship` and persists it as
  `deterministic_json.page_relationship`.
- The payload always states
  `view_relationship_established=false`,
  `physical_instance_correspondence=false` and
  `value_used_for_correspondence=false`.

`bim_review_engine/bim_engine/review_contract.py` exposes the same
`page_relationship` on the comparison item. The CORE-Q7 `relationship` block is
left exactly as before; a page-level mention is never promoted to a view
relationship.

### 1.3 Source UTF-8 integrity repair

The uncommitted `native_dimension_comparison.py` contained 599 mojibake
occurrences (UTF-8 bytes that had been decoded as Latin-1/cp1252) introduced
after the CR19 suite run; the Q7
title test failed because the persisted Icelandic finding title was
double-encoded. CR20 repaired the corrupted strings in that file with a bounded
single-file re-decode (132 lines plus two control-character tokens) and removed a
BOM that was not present at HEAD. No logic, comparator, threshold or admission
rule changed. After the repair, `test_core_q7_comparison_relationship_truth.py`
passes and the module compiles.

The repo-wide canonical Markdown and `desktop/src/i18n.ts` still contain
pre-existing mojibake. They were **not** broadly normalised because the CR20
instruction explicitly warns against broad encoding normalization; this remains a
documentation/presentation limitation, not a hidden claim of clean UTF-8
everywhere.

### 1.4 Versions

- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.18.0 → **1.19.0** (persisted comparison
  evidence now includes page-level relationship provenance).
- `CONTRACT_VERSION` 1.52.0 → **1.53.0** (the review contract exposes the new
  field).
- `COVERAGE_VERSION` 1.20.0, `REPORT_VERSION` 1.5.27, `RULE_SET_VERSION` 3.11.0,
  `ASSISTANT_VERSION` 1.3.13, `INDEX_RULE_VERSION` 2.9.17, schema 18 and all
  other versions are unchanged.

### 1.5 No new subsystem

No new comparator, subject database, parser, scheduler, evidence store, schema,
provider, OCR/VLM path, installer or release was added. The existing
`skill_dimension.compare_dimension_pairs`, comparison/finding lifecycle, CORE-Q7
relationship semantics and coverage projection are reused.

## 2. Tests

### 2.1 Focused Python

- New: `tests/test_construction_review_20_page_relationship.py` (2 tests) — a
  real printed reference, no edge injection, asserts the comparison,
  `page_relationship`, empty CORE-Q7 `relationship` and the no-reference
  refusal.
- `test_general_annotation_comparison.py`,
  `test_core_q5_cross_drawing_binding.py`,
  `test_core_q6_view_reference_consistency.py`,
  `test_core_q7_comparison_relationship_truth.py`,
  `test_stage4b_p1_provenance.py`,
  `test_construction_review_1_grid_correspondence.py`:
  **73 passed, 2 skipped**.

### 2.2 Rust

`cargo test`: **177 unit passed, 0 failed, 1 ignored; 3 integration passed**.
The `jobs::` subset is **44 passed** including the two new tests.

### 2.3 Frontend

- `npm run typecheck`: pass.
- `npm run test:layout`: **146/146**.
- `npm run test:analysis`, `test:analysis-copy`, `test:assistant-context`: pass.

### 2.4 Packaging guards

`release_publish.tests.ps1`, `qualification.tests.ps1`,
`toolchain.tests.ps1`, `installer_hooks.tests.ps1` and
`workspace_paths.tests.ps1`: all pass. No installer was produced.

### 2.5 Isolated full Python suite

`python tools/run_suite_isolated.py --json ..\snapshots\construction_review_20\suite-isolated.json`:

- **278 files, 3,290 passed, 14 skipped, 4 failed, 0 errors, 0 crashes,
  0 timeouts**, 1,798.8 s.
- Non-zero files: `tests/test_detection.py` (known `run_liveness.py` socket audit
  baseline), `tests/test_real_drawing_verkis_regression.py` (two known OCR
  title-block identity cases) and `tests/test_stage4b2r_remediation.py`
  (pre-existing Stage 4B2R coverage expectation). No new failure was observed.
- The single-process suite was not run; this is fresh-process per-file coverage
  only.

### 2.6 Real 44-sheet production run

Fresh CLI run on the preserved 44-sheet structural set, **first pass**:

- 25 related pairs considered, 13 admitted, 13 equal, 0 different.
- **18 comparison records inserted** (13 type-level + 5 grid).
- 4 project-identity inquiries; 2 confirmed grid systems; 5 grid pairs.
- No OCR, no provider, no V2 materialization.
- Repeat `detect` on the same run: **0 inserted, 18 deduplicated, 0 findings
  inserted, 4 findings refreshed, 4 duplicate findings avoided**.

### 2.7 Performance (measured)

44-sheet 44-page run: extract **5.13 s**, index **26.51 s**, detect **7.33 s**
(including 4.97 s comparison), total **~39 s**. The comparison pass is bounded
and the repeated run inserts no duplicate work. The WCU 49-page run was also
completed under the current source; its exact CR20 step timings were not
captured because the session measured counts rather than wall time for that run.

## 3. Real/model evidence separation

- **Real professional:** the 44-sheet structural set (18 comparisons) and the
  WCU set (0 comparisons, 9 geometry/print disagreements).
- **Model-derived controlled:** the BIM4LCA ARCH/STRUC pair (1 equal comparison,
  controlled mutations).
- **Synthetic tests:** the new printed-reference test and existing fixtures.

The model-derived comparison is never presented as real-professional
generalization. The WCU 0-comparison result is not presented as a clean review.
