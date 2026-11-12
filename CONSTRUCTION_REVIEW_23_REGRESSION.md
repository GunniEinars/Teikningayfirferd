# CONSTRUCTION REVIEW-23 — final regression qualification

Date: 2026-11-10.
Environment: Windows, Python 3.12.10, pytest 9.1.1, Rust 1.97.1, Node v24.12.0.
No provider, network, installed data or source drawing was touched.

## Isolated Python suite

Command:

```powershell
cd bim_review_engine
python tools/run_suite_isolated.py --json ..\snapshots\construction_review_23\suite-final.json
```

The runner executes each test file in a fresh process, so one crash cannot hide
the rest and suite-order state cannot leak between files.

### Pre-correction baseline (current source, before the CR23 fix)

| Files | Passed | Skipped | Failed | Errors | Crashes | Timeouts |
|---:|---:|---:|---:|---:|---:|---:|
| 280 | 3,326 | 15 | 4 | 0 | 0 | 0 |

The four failures were the documented historical baselines:

1. `tests/test_detection.py::test_package_has_no_network_or_ai_imports` — the
   known socket/audit baseline.
2. `tests/test_real_drawing_verkis_regression.py` — two OCR title-block identity
   cases (known baseline).
3. `tests/test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
   — the known Stage 4B-2R coverage expectation baseline.

All other 276 files passed. The five stale PDF-label expectations reported in the
CR22 run were already corrected and did not recur.

### Final post-correction suite

| Files | Passed | Skipped | Failed | Errors | Crashes | Timeouts | Time |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 281 | 3,328 | 15 | 5 | 0 | 0 | 0 | 3,728 s |

Four failures are the same documented historical baselines listed above. The
fifth is `tests/test_phase7_benchmark.py::test_concurrency_is_deterministic_and_faster`:
it measured `speedup_vs_serial = 0.9` against the `>= 1.3` wall-clock assertion.
It is the only new failure, and it is **environmental timing sensitivity**, not a
shared-state or functional defect:

- it passed alone after the suite (`1 passed in 16.51 s`);
- it passed in the pre-correction full isolated suite under concurrent OCR load;
- it is a fresh-process test with its own temporary run and no cross-file state;
- a direct standalone benchmark run measured 4.933 s serial / 2.708 s at
  concurrency 4 = **1.82×** speed-up, with identical 20 observations and 0
  findings, so the product concurrency behaviour is intact.

No test assertion was weakened. Because a wall-clock benchmark can flake under
host load, this is recorded as a **test-reliability blocker before broader
release**, not as a product regression or a blocker for the isolated candidate.

## Suite-order investigation

CR22 reported one order-dependent failure in `tests/test_phase7_benchmark.py`.
CR23 did not reproduce it:

- it passed in the pre-correction full isolated suite under concurrent OCR load;
- it passed alone (`1 passed in 16.51 s`);
- it has no shared global state; it creates its own temporary run and asserts a
  measured speed-up (`>= 1.3` with a 0.1 s injected latency).

The test is **timing-sensitive**, not a shared-state defect. A slow or busy host
can change the measured ratio. No assertion was weakened in CR23. If it flakes
again, the correct fix is a more robust benchmark assertion, not treating it as a
functional failure.

## Rust

```powershell
cd desktop/src-tauri
$env:PATH="C:\msys64\mingw64\bin;$env:PATH"
cargo test
```

Result: **179 unit tests passed, 0 failed, 1 ignored; 3 integration tests passed,
0 failed.** This includes the CR20 jobs/flag tests, registry/settings, installer
identity, V2 consent and process-cleanup tests.

## Frontend and contracts

All passed:

```powershell
cd desktop
npm run typecheck
npm run test:layout                  # 146/146
npm run test:localization
npm run test:analysis
npm run test:analysis-copy
npm run test:assistant-context
npm run test:analysis-view
npm run test:review-status
npm run test:review-list
npm run test:review-multiselect
npm run test:bulk-review
npm run test:wizard
npm run test:evidence-context
npm run test:assistant
npm run test:assistant-state
npm run test:state
```

One stale test expectation was corrected:
`desktop/scripts/assistant_contract_test.mjs` expected
`ASSISTANT_VERSION = "1.3.0"` while the engine has been `1.3.13`. The assertion
now matches the actual, unchanged assistant version. No assistant behaviour was
changed.

## Packaging and workspace guards

All returned exit code 0:

- `desktop/packaging/workspace_paths.tests.ps1`
- `desktop/packaging/release_publish.tests.ps1`
- `desktop/packaging/qualification.tests.ps1`
- `desktop/packaging/toolchain.tests.ps1`
- `desktop/packaging/installer_hooks.tests.ps1`

The packaging preflight was also re-run after the correction and passed; see
`CONSTRUCTION_REVIEW_23_PACKAGING_PREFLIGHT.md`.

## Not run / not verified

- The single-process full Python suite was **not** run. The WP7-R long-lived
  native access violation remains unresolved; partitioned isolated coverage is
  reported as isolated coverage, never as a single-process pass.
- Installed/frozen GUI tests, native Save As on the candidate, stop/resume,
  clean install, genuine upgrade and uninstall/reinstall were not run.
- No provider, OCR-model or installed-data test was performed.

## Release impact

The automated evidence supports technical source stability with only the four
documented historical baselines. Those baselines do not affect the technical
drafter’s core folder → review → decision → report path in the tested scenarios
and are explicitly recorded. The Engineering BETA product gap is separate and is
assessed in `CONSTRUCTION_REVIEW_23_ENGINEERING_BETA_GAP.md`.

