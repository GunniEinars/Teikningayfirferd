# CORE 3A-F — Cross-View Failure Propagation Correction

**Date:** 2026-10-26
**Scope:** the single independently confirmed Core 3A-R acceptance blocker B-1.
**Status:** implemented in source; uncommitted, unreleased, not pushed, not
independently reviewed.

## 1. Starting and ending Git state

Starting state (verified before any edit):

- `git rev-parse HEAD` = `e1d2e5459f55926926de6e192e866ebf3cb0f90a`
- `git rev-parse HEAD^{tree}` = `9e1a255a83fd447f66e6df0e70e33fc4103ee595`
- The working tree already contained the uncommitted Core 3A and Core 3A-R
  source, tests, documentation and `snapshots/core3ar/`. Nothing was reset,
  overwritten or committed.

Ending state:

- HEAD `e1d2e5459f55926926de6e192e866ebf3cb0f90a` and tree
  `9e1a255a83fd447f66e6df0e70e33fc4103ee595` are unchanged; all work remains
  uncommitted.
- The worktree now also contains this correction, its focused test module and
  `snapshots/core3af/` evidence.
- No file was committed, merged, pushed, installed or released.

3A-F modified: `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `README.md`,
`TESTING.md`, `bim_review_engine/bim_engine/detection.py`,
`bim_review_engine/bim_engine/native_dimension_comparison.py`,
`bim_review_engine/bim_engine/report_pdf.py`,
`bim_review_engine/bim_engine/review_contract.py`,
`bim_review_engine/tests/test_stage4b_p1_provenance.py`,
`desktop/scripts/layout_contract_test.mjs`, `desktop/src/i18n.ts`,
`desktop/src/types.ts`, `desktop/src/views/verkefni.ts`.

3A-F untracked: `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`,
`bim_review_engine/tests/test_core3af_failure_propagation.py`,
`snapshots/core3af/`.

Pre-existing uncommitted files not changed by this correction include
`analysis_coverage.py`, `skill_dimension.py`, `cross_view_comparison.py` and the
Core 3A/3A-R test modules; they are part of the accepted Core 3A/3A-R baseline,
not this delta.


## 2. Confirmed failure and root cause

The independent acceptance established, and I reproduced against the exact
working tree, that a run with:

```text
native_dimension_comparison.status = completed
native_dimension_comparison.cross_view_status = failed
native_dimension_comparison.engineering_complete = false
```

was still projected by `review_contract.build_review_contract` as:

```text
analysis_coverage.overall_status = analyzed_with_no_reportable_findings
analysis_coverage.engineering_rules = complete
```

and the Results comparison stage was suppressed for any non-`completed`
cross-view status.

The root cause was ownership spread across five narrow checks:

1. `detection._cross_view_coverage_limitations()` emitted text only for
   quarantined/refused cross-view counts. A failed pass with zero counts
   therefore added no coverage limitation, so
   `analysis_coverage.build_coverage_summary()` had no reason to downgrade the
   overall status.
2. `review_contract._detection_coverage_projection()` computed `rules_complete`
   from the page-level `status`, `pairs_refused` and cross-view refusal counts,
   but not from `cross_view_status`.
3. `DetectionController.status()` computed `all_rules_complete` the same way, so
   the status endpoint could still call the engineering rules complete after the
   page-level pass completed even though the cross-view pass failed.
4. `desktop/src/views/verkefni.ts` returned `null` from
   `nativeCrossViewCoverage()` whenever `cross_view_status !== "completed"`, and
   the stage merge only downgraded the comparison stage for `partial` (never
   `failed`), while the overall done stage ignored the comparison state.
5. The PDF surfaces did not consistently fail closed: the detailed
   `V1 gerðarstigur — þekja` row checked only the page-level status/refusals, and
   the management coverage label let a successful V2 run override the
   cross-view failure.

The persisted cross-view status was already authoritative and correctly
projected in the nested cross-view object. The defect was that the top-level
coverage, detection completeness, Results and PDFs did not consult it.

## 3. Correction

### 3.1 One authoritative cross-view gap rule

`bim_engine/native_dimension_comparison.py` now exports:

- `CROSS_VIEW_STATUS_COMPLETED` / `CROSS_VIEW_STATUS_NOT_APPLICABLE`
- `cross_view_engineering_gap(record)`

The helper returns `None` for:

- a missing `cross_view_status` key (legacy report; neutral, not failed), and
- `completed` / `not_applicable`.

It returns the explicit status for every other value (`failed`, `stopped`,
`interrupted`, `not_started`, a future lifecycle value). This keeps a missing
legacy key distinct from an explicit non-completed state and avoids a second
parallel status system.

`NativeComparisonReport.engineering_complete` and `.cross_view_limited` now use
the helper, so a stopped/interrupted pass can never be treated as complete even
if a producer starts emitting those values.

### 3.2 Detection and contract reconciliation

`bim_engine/detection.py`:

- imports `cross_view_engineering_gap`;
- `_cross_view_coverage_limitations()` now emits explicit failure, stopped and
  interrupted limitation text (with the persisted reason) before the existing
  quarantine/refusal text;
- `DetectionController.status()` sets `all_rules_complete = False` when the
  cross-view gap is non-neutral;
- `DetectionController.detect()` passes the cross-view limitations into the
  detection outcome's `analysis_coverage`.

`bim_engine/review_contract.py`:

- `_detection_coverage_projection()` requires
  `cross_view_engineering_gap(native_comparison) is None` for
  `rules_complete` and therefore for `engineering_rules=complete`;
- the top-level native projection exposes `cross_view_engineering_gap` and
  `cross_view_limited` includes it;
- `analysis_coverage` therefore becomes `partially_analyzed` with
  `engineering_rules=partial` and the failure limitation;
- contract notes include an explicit `cross-view comparison FAILED ...` note
  (or the stopped/interrupted equivalent);
- `CONTRACT_VERSION` is **1.20.0**.

The persisted report shape is unchanged. In particular,
`NATIVE_DIMENSION_COMPARISON_VERSION` remains 1.5.0 and a legacy completed
report without cross-view keys is not made stale.

### 3.3 Results UI

`desktop/src/views/verkefni.ts`:

- `nativeCrossViewCoverage()` returns the coverage object for an explicit gap
  even when it persisted zero comparisons/refusals/findings; it still returns
  `null` for `not_applicable` and a missing legacy key;
- `crossViewStage()` maps `failed` to the red `Mistókst` state and
  stopped/interrupted/other non-completed statuses to partial with
  status-specific Icelandic copy and the persisted reason;
- `worstStage()` prevents a later merge from softening a failure;
- the stage merge is applied even when the legacy visual summary is absent;
- the overall done stage becomes `Að hluta` (never `Lokið`) while the
  comparison stage is failed/partial.

`desktop/src/i18n.ts` adds the failure, stopped, interrupted and generic
incomplete keys. `desktop/src/types.ts` adds the optional
`cross_view_engineering_gap` field. No Results page redesign.

### 3.4 PDF reports

`bim_engine/report_pdf.py`:

- `_limitations()` emits a `VIÐVÖRUN` line with the persisted reason for a
  failed/stopped/interrupted cross-view pass;
- `_execution_status_projection()` makes the cross-view gap take precedence
  over a V2 `engineering_complete=true` claim, so the management coverage label
  becomes `Hlutaþekja - samanburður milli sjónarhorna ...`;
- the detailed coverage row `V1 gerðarstigur — þekja` now requires a neutral
  cross-view status and zero cross-view refusals/quarantine, and its note reads
  `Samanburður milli sjónarhorna: failed`;
- `REPORT_VERSION` is **1.5.1**.

## 4. Before/after reconciliation

| Surface | Before (failed cross-view) | After (failed cross-view) |
|---|---|---|
| `native_dimension_comparison.cross_view_status` | `failed` | `failed` (unchanged) |
| nested cross-view `engineering_complete` | `false` | `false` (unchanged) |
| top-level native `engineering_complete` | `false` | `false` |
| `cross_view_limited` | `true` | `true` (now includes gap) |
| `analysis_coverage.overall_status` | `analyzed_with_no_reportable_findings` | `partially_analyzed` |
| `analysis_coverage.engineering_rules` | `complete` | `partial` |
| coverage limitations | no cross-view failure text | explicit failure + reason |
| contract notes | only the generic page-level note | explicit `cross-view comparison FAILED ...` |
| detection status `engineering_rules` | `complete` | `partial` |
| Results comparison stage | suppressed | `Mistókst` with reason |
| Results overall done stage | `Lokið` | `Að hluta` |
| Results coverage card | full / no-reportable | `Hlutaþekja — verkfræðilegri yfirferð er ekki lokið` |
| management PDF coverage | could claim full | `Hlutaþekja - samanburður milli sjónarhorna mistókst` |
| detailed PDF V1 coverage row | could say `Full` | `Hluta`, note `Samanburður milli sjónarhorna: failed` |
| persisted comparisons/findings | visible | unchanged and still visible |
| finding fabrication | none | none |
| run execution status | `completed` | `completed` (execution is not relabelled as failed) |

Completed passes are unchanged: equal values remain full/no-findings, a supported
discrepancy remains full with findings, and quarantine remains partial without
being called failed. `not_applicable` and legacy missing metadata remain neutral.

## 5. Exact files/functions changed by this correction

Python:

- `bim_review_engine/bim_engine/native_dimension_comparison.py` —
  `cross_view_engineering_gap`, `NativeComparisonReport.engineering_complete`,
  `.cross_view_limited`, `__all__`.
- `bim_review_engine/bim_engine/detection.py` — import,
  `_cross_view_coverage_limitations`, `DetectionController.status`,
  `DetectionController.detect` (coverage `extra_limitations`).
- `bim_review_engine/bim_engine/review_contract.py` — import,
  `CONTRACT_VERSION`, `_detection_coverage_projection`, native projection
  `engineering_complete`/`cross_view_limited`/`cross_view_engineering_gap`,
  notes.
- `bim_review_engine/bim_engine/report_pdf.py` — `REPORT_VERSION`,
  `_limitations`, `_execution_status_projection`, detailed coverage table.
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` — version assertion.

Desktop:

- `desktop/src/views/verkefni.ts` — `StageState` severity helper,
  `nativeCrossViewCoverage`, `crossViewStage`, `computeStages` merge,
  done-stage consolidation.
- `desktop/src/i18n.ts` — four new copy keys.
- `desktop/src/types.ts` — optional gap field.
- `desktop/scripts/layout_contract_test.mjs` — three static contract
  assertions.

Tests/evidence/documentation:

- `bim_review_engine/tests/test_core3af_failure_propagation.py` (new, 10 tests)
- `snapshots/core3af/failure-path-coverage.json` (new)
- `snapshots/core3af/gui-evidence.json` (new)
- `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md` (this file)
- `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `README.md`, `TESTING.md`

No change to `compare_dimension_pairs`, cross-view evidence orientation or
admission, V1/V2 evidence authority, finding materialization, source freshness,
human-review persistence, SQLite schema/migrations, OCR routing/runtime or
provider authorization.

## 6. Tests

### 6.1 Focused suite

`python -m pytest tests/test_core3af_failure_propagation.py -q` — **10 passed**.

Coverage:

1. completed equal values — full, no findings;
2. completed supported discrepancy — full, two findings;
3. completed with quarantined evidence — partial, not failed;
4. failed with no findings — partial, explicit failure, no fabricated finding;
5. failed after persisted findings — rows/findings retained, partial, execution
   still completed;
6. stopped and interrupted — lifecycle preserved, partial;
7. not applicable — neutral, full, not failed;
8. legacy completed report without `cross_view_*` — neutral, not stale, full;
9. failed alongside completed V1 page-level work, then a completed V2 pass — the
   V2 completion does not repair the gap.

Every scenario asserts persisted status, projection, detection completeness,
top-level coverage and both rendered PDFs. The failure is injected through the
production `build_cross_view_inputs` boundary (and the stopped/interrupted
states through the existing cross-view pass seam, which has no production
producer today).

The original independent reproducer now reports:

```text
native cross_view_status = failed
native engineering_complete = false
contract engineering_complete = false
contract analysis_coverage.overall_status = partially_analyzed
contract engineering_rules = partial
contract cross_view_engineering_gap = failed
```

with the failure in `analysis_coverage.limitations` and `notes`. See
`snapshots/core3af/failure-path-coverage.json`.

### 6.2 Neighbouring and full suites

- Full Python suite: **2349 passed, 14 skipped** (first run: 2348 passed,
  1 failed, 14 skipped; the single failure was the expected
  `CONTRACT_VERSION == "1.19.0"` assertion, updated to 1.20.0 and re-run green).
- Related contract/report/detection/Core 2 suites: green before the full run.
- Desktop: `npm run typecheck` green; `test:layout` **109/109**;
  `test:analysis`, `test:analysis-copy`, `test:localization`,
  `test:review-status`, `test:state` green.
- Rust: **165 passed, 1 ignored** (162 library + 3 credential tests; no Rust
  source change; see the build-path limitation in section 9).


## 7. Real desktop verification

The actual Tauri/WebView2 development application was built and launched from
isolated roots:

```text
BIM_APP_ROOT   = C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\app
BIM_ENGINE_DATA_ROOT = C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\engine
BIM_DEBUG_WS_PORT = 9222
```

The isolated engine DB was created by the production pipeline on a synthetic
two-view sheet (500/550), then a second detection pass injected the same
cross-view adapter failure. The DB persists:

- two advisory findings (width/depth) from the first pass, still visible;
- two persisted comparisons;
- `cross_view_status=failed` with the injected reason;
- `engineering_complete=false`.

Observed through the real GUI (WebView2 CDP, not a mocked contract):

- Project page comparison stage: red `Mistókst` with the full Icelandic failure
  explanation and reason; overall run stage `Að hluta`.
- Results coverage card: `Hlutaþekja — verkfræðilegri yfirferð er ekki lokið`.
- Results limitations (expanded): the English contract limitation
  `The same-sheet cross-view comparison pass failed ...` with the injected
  reason.
- Results still lists both findings and both comparisons.
- The run execution badge remains `Lokið`; this is intentional: the execution
  completed, but engineering coverage is partial.

Evidence:

- `C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\screenshots\01b-project-stage-failed-scrolled.png`
- `C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\screenshots\02-results-coverage-partial.png`
- `C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\screenshots\03-results-limitations.png`
- `C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\reports\gui-project.txt`
- `C:\Users\goe\AppData\Local\Temp\kilo\core3af-gui\reports\gui-results.txt`
- `snapshots/core3af/gui-evidence.json`

The native GUI Save-As dialog was **not automated**. Both PDFs were generated by
the production report builder (`desktop/bridge/bim_bridge.py review-report`) from
the same isolated persisted run, which is the same engine path the GUI command
invokes after the dialog returns a path.

## 8. Rendered PDF verification

Both reports were rendered from the same isolated run with `--scope all`:

| Report | Pages | Size | SHA-256 |
|---|---|---|---|
| management | 6 | 167,630 B | `c67d4794b4915bfd2bb9281ac172b4d1bae13fbc055dfc1920529de361201496` |
| detailed | 8 | 206,647 B | `eb19a5d9485277759052cc4d3b8a7ce19d0f5d6a74f9847f2a1f7578e89ad508` |

Both use report version **1.5.1**. Extracted text confirms:

- management: `Hlutaþekja - samanburður milli sjónarhorna mistókst` and the
  `VIÐVÖRUN` failure line with the reason;
- detailed: `V1 gerðarstigur — þekja` = `Hluta`, note
  `Samanburður milli sjónarhorna: failed`, plus the same `VIÐVÖRUN` line;
- neither report contains `Full verkfræðileg þekja`;
- both include the two persisted findings.

## 9. Remaining limitations

- The native GUI Save-As dialog for report generation was not automated. PDF
  generation was verified through the production bridge on the same persisted
  run.
- The per-page OCR reason string `native evidence is complete; OCR not required`
  is produced by the existing indexing/OCR coverage model and describes native
  text extraction, not engineering-comparison completeness. It remains visible
  alongside the new explicit cross-view failure limitation; it does not change
  `engineering_rules=partial` or the coverage status. Changing that string would
  alter unrelated OCR semantics and was out of scope.
- `rule_completeness.evaluated_completely` still reports the detection rules'
  own completion (they did evaluate). The authoritative engineering-completeness
  fields are `analysis_coverage.engineering_rules=partial` and
  `engineering_analysis_status=partial`; both are now correct.
- The stopped/interrupted cross-view lifecycle is fully projected, rendered and
  tested, but the current cross-view pass producer only emits
  `completed`/`failed`/`not_applicable`. The tests exercise the seam directly;
  no production code was added to invent a stop/interrupt state.
- Rust source was not changed. The Rust suite passed **165 passed, 1 ignored**
  (162 library plus 3 credential tests) with `CARGO_TARGET_DIR` on a
  non-accented temporary path. A later clean rebuild in the default accented
  `desktop/src-tauri/target` path failed in the MinGW linker with missing `.o`
  files before compiling project code — an environment/toolchain path issue,
  not a source failure. The earlier default-path `cargo test` run also passed
  before that cache was cleaned.
- No cross-revision matching, cross-sheet component analysis, new scheduler,
  new comparator or new evidence pipeline was added.


## 10. Correctness blocker status

No known correctness blocker remains for B-1 within this scope. A failed,
stopped or interrupted cross-view pass can no longer be presented as complete
engineering coverage in the persisted contract, detection status, Results
comparison/done stages, coverage card, management PDF or detailed PDF. Existing
valid findings and human reviews are preserved, and no finding is fabricated.

## Recommendation

**CORE 3A-F IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**
