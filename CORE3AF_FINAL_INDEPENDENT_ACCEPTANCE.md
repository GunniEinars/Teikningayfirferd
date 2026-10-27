# CORE 3A-F — Final Independent Acceptance and Closure

**Date:** 2026-10-27
**Reviewer role:** Independent Senior Engineering Software Validation Specialist
**Scope:** bounded final verification of Core 3A-F and the closure decision for Core 3A.
**Constraint:** no source or Git-state modification was performed. This report is the
only file added by the review.

---

## 1. Verified source integrity

| Item | Expected | Observed |
|---|---|---|
| `git rev-parse HEAD` | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` | **match** |
| `git rev-parse HEAD^{tree}` | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` | **match** |
| Core 3A / 3A-R / 3A-F | uncommitted | **uncommitted** |
| Working-tree entries | Core 3A/3A-R/3A-F | **29 porcelain entries**, unchanged before and after review |
| Core 3A-F untracked | correction doc, focused test, snapshot | `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`, `bim_review_engine/tests/test_core3af_failure_propagation.py`, `snapshots/core3af/` |

No commit, merge, push, tag, installer or production-data operation was performed.
The reviewed document set was:

- `CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md`
- `CORE3AR_FINAL_INDEPENDENT_ACCEPTANCE.md`
- `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`

The confirmed prior blocker was exactly one item: **B-1 — a failed same-sheet
cross-view pass was projected as complete engineering coverage** (contract,
detection completeness, Results stage and PDF surfaces). The correction was
reviewed against that single blocker, not re-litigated as a new feature.

---

## 2. Corrected code paths (reviewed, not modified)

**PROVEN by reading the working tree:**

1. `native_dimension_comparison.cross_view_engineering_gap()` treats a missing/empty
   status, `completed` and `not_applicable` as neutral; every other value
   (`failed`, `stopped`, `interrupted`, future values) is returned as a gap.
2. `NativeDimensionComparisonReport.engineering_complete` and
   `cross_view_limited` both consult the helper; refusals and quarantined
   candidates also prevent a complete claim.
3. `detection.DetectionController.status()` sets `all_rules_complete = False`
   when the persisted cross-view gap is non-neutral, and
   `detection._cross_view_coverage_limitations()` emits explicit failed /
   stopped / interrupted limitation text with the persisted reason before the
   existing quarantine/refusal text.
4. `review_contract._detection_coverage_projection()` requires a neutral
   cross-view gap and zero cross-view refusals/quarantine for
   `engineering_rules=complete`; the nested native projection exposes
   `cross_view_engineering_gap` and `cross_view_limited`; the contract notes add
   an explicit `cross-view comparison FAILED ...` line.
5. `report_pdf._execution_status_projection()` gives the cross-view gap
   precedence over a completed V2 claim, the management coverage label becomes
   `Hlutaþekja - samanburður milli sjónarhorna ...`, the `_limitations()` section
   emits a `VIÐVÖRUN` line with the reason, and the detailed
   `V1 gerðarstigur — þekja` row requires a neutral cross-view status.
6. `desktop/src/views/verkefni.ts` keeps a failed/stopped/interrupted cross-view
   stage visible instead of returning `null`, maps failed to `Mistókst`, and
   merges it into the done stage so the overall stage cannot be `Lokið`.

Version constants observed: `CONTRACT_VERSION = 1.20.0`, `REPORT_VERSION = 1.5.1`,
`NATIVE_DIMENSION_COMPARISON_VERSION = 1.5.0`, `CROSS_VIEW_COMPARISON_VERSION = 1.1.0`,
`COVERAGE_VERSION = 1.6.0`, `INDEX_RULE_VERSION = 2.6.0`; no schema change.

---

## 3. Independent failure reproduction from persisted records

A synthetic isolated run (two views of one sheet, explicit S-mark chains, 500 mm vs
550 mm) was produced through the production pipeline. After the initial completed
pass, `native_dimension_comparison.build_cross_view_inputs` was made to raise
`RuntimeError` and detection was re-run, exactly reproducing the confirmed
failed-cross-view scenario. Values below were read from the persisted SQLite
records and the production contract, not copied from test output.

| Surface | Before failure | After injected failure |
|---|---|---|
| Native report `status` | `completed` | `completed` (execution not relabelled) |
| Native report `cross_view_status` | `completed` | **`failed`** |
| Native report `engineering_complete` | `true` | **`false`** |
| Native report `cross_view_limited` | `false` | **`true`** |
| Native report `cross_view_reason` | — | `RuntimeError: independent acceptance injected cross-view failure` |
| Contract nested `cross_view_engineering_gap` | `null` | **`failed`** |
| Contract `analysis_coverage.overall_status` | `analyzed_with_findings` | **`partially_analyzed`** |
| Contract `analysis_coverage.engineering_rules` | `complete` | **`partial`** |
| Detection status `overall_status` / `engineering_rules` | — | **`partially_analyzed` / `partial`** |
| Persisted findings | 2 | **2 (unchanged)** |
| Persisted comparisons | 2 | **2 (unchanged)** |
| Run execution status | `completed` | `completed` |

The contract limitation list contained, verbatim:

- `The same-sheet cross-view comparison pass failed, so complete native engineering coverage cannot be claimed for this run. Comparisons and findings persisted before the failure remain visible and require human review; they are not evidence that the cross-view review completed. Reason: RuntimeError: independent acceptance injected cross-view failure.`
- `overall analysis coverage is incomplete; absence of findings is not evidence of a clean drawing`

The contract notes contained an explicit `Same-sheet cross-view comparison FAILED (...)`
line. No finding was created, deleted or mutated by the failure.

**Conclusion:** B-1 is closed for the persisted report, the contract, detection
completeness and the downstream surfaces.

---

## 4. Real Tauri/WebView2 verification

- The current source desktop application was built with
  `cargo build` (`CARGO_TARGET_DIR` on a non-accented temporary path, MinGW on
  `PATH`). Cargo confirmed the current tree is fresh; the debug binary
  `...\cargo-target-core3af\debug\bim-teikningar.exe` (SHA-256
  `46D15ED65D39E87CFDEB2B7353603249F6796B86F79C22C911F09620607DBC5C`) was
  exercised with the current Vite-served frontend.
- Isolated roots only, no production data:
  `C:\Users\goe\AppData\Local\Temp\kilo\core3af-accept-final\app` and
  `...\engine`.
- The app was driven through the WebView2 CDP endpoint on port 9333. The
  contract was also read directly through the real Tauri IPC
  (`read_review_contract`).

**Observed in the live project view:**

```text
Samanburður teikninga
Samanburður milli sjónarhorna á sömu teikningu mistókst: RuntimeError:
independent Core 3A-F acceptance: injected cross-view adapter failure.
Verkfræðileg þekja er ekki full; samanburðir og niðurstöður sem vistaðar
voru fyrir mistökin haldast sýnilegar en krefjast mannlegrar yfirferðar.
Mistókst
...
Að hluta
```

**Observed in the live Results view:**

```text
Þekja greiningar
Hlutaþekja — verkfræðilegri yfirferð er ekki lokið
Takmarkanir greiningar (4)
The same-sheet cross-view comparison pass failed, so complete native
engineering coverage cannot be claimed for this run. ...
Reason: RuntimeError: independent Core 3A-F acceptance: injected
cross-view adapter failure.
```

Both persisted findings and both comparisons remained listed. Selecting finding
`#1` loaded both drawing sides, the cross-view explanation, the two values
(`500` / `550`), units, evidence origin and technical page IDs, with the
human-review controls available. No fabricated third finding appeared.

**PDF generation** was performed from the same persisted run through the
production bridge (`review-report`) in both modes:

| Report | Pages | Findings | Failure text | Full-coverage claim |
|---|---|---|---|---|
| Management | 6 | 2 | `Verkfræðileg þekja: Hlutaþekja - samanburður milli sjónarhorna mistókst`; `VIÐVÖRUN` with reason | **absent** |
| Detailed | 8 | 2 | `V1 gerðarstigur — þekja = Hluta`; note `Samanburður milli sjónarhorna: failed`; `VIÐVÖRUN` with reason | **absent** |

Rendered pages were inspected (management pages 2–3; detailed pages 4, 6 and 8).
The management overview showed execution status `Lokið` and engineering coverage
`Hlutaþekja`. The detailed report showed `V1 gerðarstigur — þekja = Hluta` and did
not claim full engineering coverage. Both reports contained the two persisted
findings (`500 → 550`) and the failure limitation with the persisted reason.

---

## 5. Non-failure and edge behaviour

Executed focused suite (all assertions read persisted DB state, the production
contract and rendered PDF text):

| Case | Result | Key persisted/projected evidence |
|---|---|---|
| Completed cross-view, equal comparisons | PASS | `cross_view_status=completed`, gap `null`, `engineering_complete=true`, `engineering_rules=complete`, PDFs show full |
| Completed cross-view, valid discrepancies | PASS | 2 different comparisons, 2 findings, complete coverage, PDFs full |
| Completed pass with relevant quarantined evidence | PASS | `status=completed`, gap `null`, `cross_view_limited=true`, `engineering_complete=false`, coverage/detection partial, quarantine limitation present |
| `not_applicable` cross-view | PASS | `engineering_complete=true`, gap `null`, no failure limitation, PDFs full |
| Legacy run without cross-view metadata | PASS | no `cross_view_status` key, gap `null`, not stale, coverage complete, PDFs full |
| Failed pass with pre-existing valid findings | PASS | 2 findings and 2 comparisons retained, `current=2`, run `completed`, coverage partial |
| Stopped / interrupted projection | PASS | gap equals lifecycle, coverage partial, lifecycle-specific limitation, PDF partial; lifecycle copy remains visible |
| Failed alongside completed V1, then completed V2 | PASS | V2 completion does not repair the gap; coverage partial and PDFs partial |
| Failed pass with zero findings | PASS | no fabricated finding; `counts.total=0`, coverage partial, PDFs partial |

`cross_view_engineering_gap()` was verified to remain neutral for missing/empty,
`completed` and `not_applicable`, so legacy and inapplicable runs are not made
incorrectly incomplete. A completed pass with unresolved mandatory evidence
(quarantine/refusal) remains honestly partial through `extra_limitations` and the
native `engineering_complete` flag.

---

## 6. Accepted Core 3A-R behaviour (focused protection)

The following were re-exercised by the focused Core 3A-R modules; no regression
was reproduced:

- source/target view and value attribution, including reversed-value evidence
  orientation (`test_evidence_for_reorients_a_reverse_pair...`);
- canonical chain keys and coordinates, stable fingerprints on repeated
  comparison;
- quarantine admission/refusal, deduplicated coverage limitations, unrelated
  annotations not invalidating valid comparisons;
- UI comparison count units and evidence sections (real GUI showed distinct
  comparison/view wording and full evidence headings);
- source freshness with preserved human review and stored orientation
  (`test_changed_source_preserves_review_and_stored_orientation`);
- PDF evidence sections with full headings, values and provenance;
- V2 dimension claim remains an open question, not a duplicate V1 finding.

No area was reopened merely because it could be refined.

---

## 7. Exact tests executed

| Command | Result |
|---|---|
| `python -m pytest tests/test_core3af_failure_propagation.py -q` | **10 passed** (42.66 s) |
| `python -m pytest tests/test_core3ar_correction.py tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py tests/test_stage4b_p1_provenance.py tests/test_stage4b2_native_dimension_comparison.py tests/test_stage4b2r_remediation.py -q` | **82 passed** (38.65 s) |
| `python -m pytest tests/test_detection.py tests/test_reporting.py tests/test_report_export_honesty.py tests/test_phase5d_report.py tests/test_phase4e4_contracts.py tests/test_v2_phase6_status_vs_coverage.py -q` | **72 passed, 1 skipped** (28.24 s); skip is the environment's unavailable directory-symlink privilege, unrelated to Core 3A-F |
| `npm run typecheck` | passed (no diagnostics) |
| `npm run test:layout` | `109/109 checks passed`, `LAYOUT CONTRACT: PASSED` |
| `npm run test:analysis` | `Analysis assistance status OK: 5 states.` |
| `npm run test:analysis-copy` | `Analysis copy contract OK: 11 exact strings, 20 neutral analysis labels, consent disclosure preserved.` |
| `cargo build` (current source, temporary target dir) | succeeded |

The full Python suite was not re-run, per the bounded-review instruction. No
material regression risk was observed that would require it. Rust tests were not
re-run; no Rust source changed in Core 3A/3A-R/3A-F, and the desktop shell was
compiled successfully.

---

## 8. PASS / FAIL / NOT VERIFIED matrix

| Requirement | Verdict | Basis |
|---|---|---|
| Source integrity (HEAD/tree, uncommitted 3A/3A-R/3A-F) | **PASS** | Git commands before and after review |
| Persisted `cross_view_status=failed` | **PASS** | Independent reproducer, isolated SQLite |
| Nested cross-view projection incomplete | **PASS** | `engineering_complete=false`, gap `failed` |
| Detection completeness not falsely complete | **PASS** | `analysis_coverage` `partially_analyzed`/`partial` |
| Top-level engineering coverage partial | **PASS** | Contract + detection status |
| Results shows failed stage | **PASS** | Live WebView2 DOM: `Mistókst` + reason |
| Results overall stage partial | **PASS** | Live WebView2 DOM: `Að hluta` |
| Management PDF reports limitation | **PASS** | Generated from persisted run; rendered page inspected |
| Detailed PDF does not claim full coverage | **PASS** | `V1 gerðarstigur — þekja = Hluta`; no full claim |
| Valid previous findings remain visible | **PASS** | 2 findings / 2 comparisons retained; live review opened finding `#1` |
| No unsupported finding invented | **PASS** | Counts unchanged (2/2); failure-with-zero-findings case total 0 |
| Completed equal / discrepancy cases | **PASS** | Focused suite |
| Quarantine stays partial, not failed | **PASS** | Focused suite + coverage limitation |
| Not-applicable and legacy neutrality | **PASS** | Focused suite + PDFs full |
| Stopped/interrupted projection | **PASS** | Contract + PDF + UI mapping inspected |
| Core 3A-R correctness protection | **PASS** | 82 focused regressions + live evidence |
| Full Python suite | **NOT VERIFIED** | Not run by design (bounded review) |
| Rust test suite | **NOT VERIFIED** | Not rerun; no Rust source change |
| Native Save-As dialog | **NOT VERIFIED** | PDFs generated through the production bridge, not the dialog |
| Live stopped/interrupted run | **NOT VERIFIED** | Producer does not emit these states; seam tested |

---

## 9. Confirmed blockers

**None.**

The single confirmed Core 3A-R blocker B-1 is closed on every surface inspected:
persisted native report, detection status, review contract, Results project stage,
Results coverage card/limitations, management PDF and detailed PDF.

---

## 10. Remaining non-blocking limitations

- **Native Save-As not automated.** Both PDFs were produced from the same
  persisted run by the production report builder and rendered/inspected. The
  Tauri file dialog itself is unverified.
- **`native evidence is complete; OCR not required`** remains one of the
  coverage limitations. It describes native text extraction, not engineering
  comparison completeness; the same coverage object is explicitly
  `partially_analyzed`/`partial`. Changing it would alter unrelated OCR
  semantics.
- **`rule_completeness.evaluated_completely`** can remain `true` because the
  detection rules did evaluate; the authoritative engineering fields are
  `analysis_coverage.engineering_rules=partial` and
  `engineering_analysis_status=partial`, both correct.
- **V1 execution badge on the project/Results page remains `Lokið`** during a
  failed cross-view pass, while the comparison stage, overall stage and coverage
  card are failed/partial. This is the previously accepted Core 3A-R label
  refinement, not a newly reproduced regression; the coverage card and explicit
  limitation are the authoritative completeness statement.
- **Stopped/interrupted live GUI run was not exercised.** The current producer
  emits only `completed`/`failed`/`not_applicable`; the projection and copy were
  verified through the tested seam.
- No cross-revision matching, new comparator, new evidence pipeline, schema
  change, provider call, OCR activation, installer or release was added.

---

## 11. Final acceptance decision

Core 3A-F correctly closes the confirmed false-completeness propagation. A failed
same-sheet cross-view pass can no longer be presented as complete engineering
coverage in the persisted report, contract, detection status, Results stage,
coverage card, management PDF or detailed PDF, while valid persisted findings and
comparisons remain visible and no finding is fabricated. The accepted Core 3A-R
correctness behaviours remain intact. No remaining correctness blocker was
reproduced.

Recommendation: commit the verified Core 3A / Core 3A-R / Core 3A-F changes
locally after review. This review does not authorize a push, merge, release,
installer build or production-data change.

**A — CORE 3A ACCEPTED — READY FOR LOCAL CHECKPOINT AND NEXT CAPABILITY**
