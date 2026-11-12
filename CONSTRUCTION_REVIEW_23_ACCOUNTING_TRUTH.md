# CONSTRUCTION REVIEW-23 — accounting-truth correction

Date: 2026-11-10.
Defect class: truth/accounting (not a new engineering rule).
Verdict: **corrected and verified in the persisted contract and PDF.**
Versions: `CONTRACT_VERSION` 1.54.0 → **1.54.1**;
`REPORT_VERSION` 1.5.28 → **1.5.29**.

## Reproduction

A fresh real 20-page project was analysed through the normal source
Tauri/WebView2 application, local offline V2 mode and local OCR. The run made no
provider request: `visual_model_responses = 0`, provider usage reported 0 live
requests and 0 unresolved uncertain requests.

Results nevertheless displayed:

```
ÓVISS UTANAÐKOMANDI BEIÐNI   10
```

The detailed PDF contained the same row/value. The persisted inventory
`work_disposition.uncertain_external_requests` and
`inventory.reconciliation.v2.uncertain_external_requests` were both 10. This is
false, alarming and privacy-relevant: it tells a technical drafter that ten
external requests may have been transmitted when nothing left the machine.

## Root cause

`bim_engine/input_accountability.py::merge_visual_completeness` accumulated V2
`deferred` tasks into `v2_uncertain`, then assigned

```python
v2_uncertain_external = v2_uncertain
```

before adding the unresolved questions. A deferred V2 task is local work whose
required evidence is missing (`missing evidence kinds: visual_observation` on
this run), not an external provider dispatch. The durable provider accounting
already distinguishes the two, but the projection ignored it.

## Correction

- `input_accountability.merge_visual_completeness` reads an explicit
  `uncertain_external_requests` value from the caller. Missing accounting stays
  at zero; a deferred local task never raises the external-request count.
- `review_contract._v2_uncertain_external_requests` is authoritative:
  - use `provider_usage.unresolved_uncertain_requests` when the durable field is
    present;
  - otherwise use the legacy explicit `task_states.uncertain` (which the V2
    ledger defines as an external paid request whose outcome is unknown);
  - never use `task_states.deferred`.
- The local work remains visible: `uncertain_tasks` is still 34 (10 deferred
  tasks + 24 unresolved mandatory questions) and the run remains
  `insufficient`/partial.

No provider, comparator, OCR model, schema, scheduler or installed data changed.

## Before/after evidence (same persisted run)

| Field | Before | After |
|---|---:|---:|
| `work_disposition.uncertain_external_requests` | 10 | **0** |
| `v2.uncertain_external_requests` | 10 | **0** |
| `v2.uncertain_tasks` | 34 | 34 |
| `v2.unresolved_mandatory` | 24 | 24 |
| `visual_model_responses` | 0 | 0 |
| Detailed PDF “Óviss utanaðkomandi beiðni” | 10 | **0** |
| Detailed PDF report version | 1.5.28 | **1.5.29** |
| Results UI row (after reload) | 10 | **0** |

## Regression proof

- New test `tests/test_construction_review_23_accounting_truth.py` proves:
  deferred local tasks do not raise the external count; an explicit external
  uncertainty is preserved; durable provider usage is authoritative; a legacy
  explicit `uncertain` task state is preserved; a deferred task is never used.
- Focused run: 85 passed (accounting, V2 integration, Q7, Stage 4B-P1, CR8,
  reports consistency, Core 3B-P DF truth).
- The pre-fix isolated suite was 280 files / 3,326 passed / 15 skipped / 4 known
  baseline failures. The final suite is recorded in
  `CONSTRUCTION_REVIEW_23_REGRESSION.md`.

## Release impact

**MUST FIX BEFORE TEST INSTALLER.** A false external-request count is not an
engineering limitation; it is incorrect privacy/accounting information shown to
the user and written into a report. It is now corrected and should be included
in the next candidate rather than shipped as a known limitation.

