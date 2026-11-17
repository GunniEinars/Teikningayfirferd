# Baseline test failures — classification and gate

Classification and documentation only. No test, production file, version, snapshot or
schema was changed by EV-12A.

## How the 18 were obtained

- Date: 2026-11-15 (UTC).
- Repository HEAD: `e1037401708be66a7b9dee8d1f6a423a5c3e74db`.
- Working tree at measurement: clean (`git status --short` empty).
- Interpreters (both PowerShell, from `bim_review_engine`):
  - system "documented environment" Python: 3.12.10 (Microsoft Store install at
    `C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.12_3.12.2800.0_x64__qbz5n2kfra8p0`;
    `sys.prefix == sys.base_prefix`; its packages, including `numpy` 2.5.2, live in the
    per-user site directory);
  - OCR environment: `.venv-ocr\Scripts\python.exe`, 3.12.10 (base prefix identical to the
    Store install; `numpy` 2.5.4, `cv2` 5.0.0, `onnxruntime` in the venv site-packages).
- Each file was run in its own fresh process with a 900 s wall-clock cap; no full suite was run.
- Command (per file): `python -m pytest tests/<file> -q -rf`.
- Results reproduce exactly over two runs, in the same three files, with 0 passes among the 18:

| File | System Python | `.venv-ocr` | Wall time (system / OCR) |
|---|---|---|---|
| `tests/test_construction_review_29_ocr_timeout.py` | 13 failed, 9 passed | 22 passed | 9.1 s / 23.3 s |
| `tests/test_construction_review_27_raster_apparatus.py` | 3 failed, 9 passed | 12 passed | 0.5 s / 1.0 s |
| `tests/test_real_drawing_verkis_regression.py` | 2 failed, 9 passed | 2 failed, 9 passed | 0.7 s / 1.4 s |

Total: **18 failed** under the system interpreter; **2 failed** under `.venv-ocr`.
The 18 are therefore 16 environment-bound failures and 2 assertion baselines.

No test that failed under the system interpreter passed there on repetition, so the
three-repetition rule for a flaky test was not triggered. The failures are deterministic.

## Environment mechanism (measured)

- `test_construction_review_27_raster_apparatus.py` needs OpenCV: `bim_engine/raster_dimensions.py`
  `_lazy_cv()` returns no stack when `cv2` cannot be imported, and
  `detect_page_raster_apparatus` then returns the bounded `raster_stack_unavailable` summary
  instead of geometrical candidates. `cv2` is absent from the system interpreter and present in
  `.venv-ocr` (`cv2` 5.0.0). No test imports `cv2` directly; the module itself is optional.
- `test_construction_review_29_ocr_timeout.py` starts the real isolated OCR worker. The worker
  is launched as `sys.base_prefix\python.exe -m bim_engine.ocr_worker` with
  `PYTHONNOUSERSITE=1` (`bim_engine/ocr_worker.py`, `_worker_interpreter` and the child
  environment). Under the system (Store) interpreter `numpy` exists only in the per-user site
  directory, which that child environment disables, so every inference attempt returns the
  bounded `image_invalid` error whose detail is
  `ModuleNotFoundError: No module named 'numpy'`; the tests then observe the wrong error code
  or no executed page instead of the containment/timeout behaviour they assert. Under
  `.venv-ocr` the same worker command adopts the venv site-packages through CPython's
  `__PYVENV_LAUNCHER__` contract and all 22 tests pass.

## The 18 failures

Reason classes are from the phase's closed list. Exception classes are as pytest reports them;
`E1`, `E2`, `E3` name the grouped documentation anchors below the table.

| # | File | Test id | Exception | Reason class | Passes under `.venv-ocr` | Documented intent (anchor) |
|---|---|---|---|---|---|---|
| 1 | CR-29 | `test_hard_timeout_terminates_actual_worker_and_next_request_succeeds` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 2 | CR-29 | `test_repeated_timeouts_are_bounded_and_do_not_retry_without_limit` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 3 | CR-29 | `test_worker_exits_when_its_parent_process_is_killed` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 4 | CR-29 | `test_actual_interpreter_is_in_owned_job` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 5 | CR-29 | `test_worker_is_created_suspended_before_job_assignment` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 6 | CR-29 | `test_gil_holding_native_stall_is_terminated_by_the_job` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 7 | CR-29 | `test_job_refuses_breakaway` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 8 | CR-29 | `test_concurrent_engines_own_independent_jobs` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 9 | CR-29 | `test_page_timeout_withholds_one_region_and_a_later_region_still_runs` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 10 | CR-29 | `test_source_change_after_timeout_is_refused_without_stale_writes` | AssertionError | `ocr_worker_unavailable` | yes | yes — E1 |
| 11 | CR-29 | `test_worker_environment_removes_provider_secrets` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 12 | CR-29 | `test_same_image_is_staged_once` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 13 | CR-29 | `test_poisoned_child_pid_cannot_terminate_unrelated_process` | OcrEngineError | `ocr_worker_unavailable` | yes | yes — E1 |
| 14 | CR-27 | `TestSegmentProposals::test_recovers_tick_bounded_segment` | KeyError (`segments`) | `missing_module: cv2` | yes | yes — E2 |
| 15 | CR-27 | `TestSegmentProposals::test_bridges_text_printed_on_the_line` | AssertionError | `missing_module: cv2` | yes | yes — E2 |
| 16 | CR-27 | `TestDetectBoundaries::test_rotated_page_is_refused` | AssertionError | `missing_module: cv2` | yes | yes — E2 |
| 17 | Verkís | `test_merged_ocr_verkis_label_recovers_project_metadata` | AssertionError | `assertion_on_value` (recovered OCR title-block identifier and identifier authority vs. the expected identifier) | **no** | yes for the refusal — E3 |
| 18 | Verkís | `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` | AssertionError | `assertion_on_value` (recovered OCR title-block identifier and identifier authority vs. the expected identifier) | **no** | yes for the refusal — E3 |

No row is classed `other`. No row is `timeout_bound` or `identity_refusal_by_design`: the
Verkís refusal is deterministic but the assertion is on a recovered value, so it is recorded
as a value assertion with the refusal as its cause.

### Documentation anchors

- **E1 (rows 1–13).** `TESTING.md` §1, PHASE 3A row: the OCR timeout check is
  `.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py -q`
  and it states plainly "(system python is an environment-bound failure)". The CR29-R3 row in
  the same table records "CR29 containment 22/22" under the OCR environment; the CR30, CR33
  and CR34 rows repeat 22/22. `ARCHITECTURE.md` §2a-4b documents the hard-bounded worker.
- **E2 (rows 14–16).** `TESTING.md` §1, CONSTRUCTION REVIEW-27 row, documents the 12 test
  intentions (tick-bounded segment, text-on-line, rotated refusal) but gives the reproduction
  command as system `python -m pytest tests/test_construction_review_27_raster_apparatus.py -q`.
  On this host that command cannot pass because `cv2` exists only in `.venv-ocr`; the row's
  interpreter is inconsistent with the module's optional-OpenCV design. This is a documentation
  inconsistency, not a test defect; it is recorded here and not edited (EV-12A allows one
  `TESTING.md` line only).
- **E3 (rows 17–18).** The refusal is documented as intended: `CHANGELOG.md` CR34 section
  ("the two Verkís identity cases remain deterministic OCR identity-authority refusals") and
  `TESTING.md` §1, CONSTRUCTION REVIEW-34 row ("Verkís 9 passed / 2 deterministic OCR-identity
  refusals"). The two tests assert the opposite (that the OCR-only identity is recovered);
  that expectation is documented in `TESTING.md` §1.0a and §1.0m and in the test module
  docstrings, which describe the pre-policy recovery behaviour. The tests are therefore stale
  assertions against the current identity-authority contract, not evidence that the contract
  is wrong. Whether to update or retire them is a reviewer decision.

### Why the two Verkís tests fail (measured, no values reproduced)

A DEV probe (identical spans, `build_identity` from `bim_engine/drawing_identity.py`) shows both
cases return `identifier_authority = ambiguous` with the reason
`OCR title-block identity did not meet the authority policy: labelled_field,
single_admitted_candidate, field_context`. The persisted qualification record reports
`labelled_field = false`, `single_admitted_candidate = false`, `field_context = false` and
`ocr_confidence_ok = true`, `standalone_value = true`, `label_text_reliable = true`. The winning
identifier hypothesis is `titleblock_spatial`, not `titleblock_label`, and it carries no field
context: `_qualify_ocr_identity` requires a labelled field with exactly one admitted candidate
and a recorded field context, and it fails closed otherwise. That is deterministic and matches
the documented authority contract (`IDENTITY_AUTHORITY_CONTRACT_VERSION`, covered by the 20
passing tests in `tests/test_generalization_3_identity.py`, including
`test_low_confidence_ocr_identity_fails_closed_as_ambiguous`).

The assert compares the recovered drawing identifier and its authority, not a drawing value, so
no drawing number, title, address or file name from the failing output is reproduced here.

## Reproduction commands

Environment-bound group (expect 13 + 3 failures under the system interpreter, 0 under OCR):

```powershell
cd bim_review_engine
python -m pytest tests/test_construction_review_29_ocr_timeout.py -q -rf
python -m pytest tests/test_construction_review_27_raster_apparatus.py -q -rf
..\.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py tests/test_construction_review_27_raster_apparatus.py -q -rf
```

Known-baseline pair (expect 2 failures under both interpreters):

```powershell
cd bim_review_engine
python -m pytest tests/test_real_drawing_verkis_regression.py -q -rf
..\.venv-ocr\Scripts\python.exe -m pytest tests/test_real_drawing_verkis_regression.py -q -rf
```

Interpreter check used to identify the mechanism:

```powershell
python -c "import cv2"            # ModuleNotFoundError on the system interpreter
..\.venv-ocr\Scripts\python.exe -c "import cv2, numpy; print(cv2.__version__, numpy.__version__)"
```

## Gate rule

**A new failure outside this table fails the gate. A row may leave the table only when the
test passes under the documented interpreter.** Rows 1–13 are environment rows whose
documented interpreter is `.venv-ocr` (`TESTING.md` §1, PHASE 3A row). Rows 14–16 are the same
kind of environment row: `TESTING.md` §1, CONSTRUCTION REVIEW-27 row names the system
interpreter, but the module requires OpenCV, so on this host the truthful interpreter is
`.venv-ocr` and the row's command is the inconsistency recorded under E2. Running those 16
tests with the system interpreter is expected to be red and is not a gate failure when the
interpreter named for the module is used. Rows 17–18 are a known baseline: they remain red
under both interpreters and must not be weakened, skipped or marked to make the gate green.
Any change to the table requires a new reviewer-approved phase.

## Notes

- The isolated full-suite result recorded in `AGENTS.md` and `TESTING.md` ("18 failed in exactly
  the three named baseline files") is consistent with this classification: 16 environment-bound
  and 2 stale identity assertions.
- No file under `%LOCALAPPDATA%\Teikningayfirferd`, no held-out or sealed family, no network or
  provider, and no installer was used. All three test files are synthetic or in-repo; no real
  drawing file was opened by EV-12A.

## Successor note (reviewer, 2026-11-15): the gate is defined per interpreter

The tables above are the 2026-11-15 EV-12A measurement under the system Python and remain as evidence. After the
reviewer's follow-up the Verkis pair changed: `test_rotated_ocr_verkis_rows_use_mirrored_reading_frame` was
rewritten to assert the policy's refusal (its fixture has no drawing-number label cell) and now passes with its
previously masked reading-frame assertions; `test_merged_ocr_verkis_label_recovers_project_metadata` is a
`strict` expected failure (its fixture does contain the profile's `TEIKNING` label on the value's row, so the
refusal may be a label-binding gap; undecided; its project assertions pass). Measured isolated-suite gates
(`tools/run_suite_isolated.py`, one fresh process per file, 301 files):

| Interpreter | passed | skipped | failed | where the failures are |
|---|---|---|---|---|
| system Python (before the Verkis edit) | 3,693 | 27 | 18 | CR-29 13, CR-27 3, Verkis 2 (environment-bound 16 + 2) |
| `.venv-ocr` (after the Verkis edit) | 3,737 | 37 | 12 | `tests/test_ocr_stage3_real.py` 12 (real OCR identity refused by the authority policy; the same family as the CR29-R3 record of "known Stage 3 / Verkis OCR identity limitations") |

**Release-gate rule.** Run the isolated suite under `.venv-ocr`; the only acceptable failures are the 12
`test_ocr_stage3_real.py` ones and the single strict expected failure. The system-Python run is a smoke run:
its 16 environment-bound failures are expected, and it silently skips the real-OCR tests (10 more skips under
the OCR interpreter), so it must never be the only gate. Diagnosis of the 13 OCR identity cases (12 + 1):
EV-13A (read-only).

## Successor note 2 (reviewer, 2026-11-15): the 12 Stage 3 failures are mostly pre-policy

The previous successor note describes the 12 `test_ocr_stage3_real.py` failures as real OCR identity refused by the
authority policy. EV-13A (`docs/deepseek/reports/EV-13A.md`) measured that this holds for only 3 of the 13 OCR cases
(including the Verkis merged-label fixture); for the other 8 records (10 test ids) the title-block-role identity
evidence is empty or fragmentary, the qualification is `not_applicable` and the policy is never reached. The release-gate
rule is unchanged. The cause of the empty evidence is being attributed in EV-13B; do not change these tests to assert
refusal.

**Successor note 3 (2026-11-15, EV-14F, reviewer).** After EV-12B made the Verkís merged-label case a strict xfail, the measured isolated-suite baseline under the system Python is 16 failures (CR-27: 3, CR-29: 13) plus that one strict xfail; the 18 above counted the two Verkís tests as failures. The gate rule is unchanged: no failure outside these files and no weakened test.

**Successor note 4 (2026-11-15, 0.10.0 freeze gates, reviewer).** Measured at commit `bb072c9` (plus one uncommitted browser-check fix): isolated suite under `.venv-ocr`, 305 files, **3,802 passed / 38 skipped / 12 failed**, 0 errors, 0 crashes, 0 timeouts, the 12 failures all in `tests/test_ocr_stage3_real.py` (single-file rerun alone reproduces the first one with no concurrent load: the raster A3 title block gives an identity row with a NULL `full_identifier`), i.e. exactly the release-gate rule above; run time 1,651 s. Desktop: typecheck, build and 23 of the 24 npm test scripts exit 0; `test:layout:browser` (not in the standard list) failed 7: the 3 documented `verkefni` baseline failures plus 4 stale `review interaction` checks that still expected a confirm dialog, although since `9db2f8a` a dirty draft refuses selection until it is discarded; that check now asserts the refusal, discards, and switches (3 failures remain, the baseline). Rust 192 unit (1 ignored) + 3 integration; four packaging guards pass.


**Successor note 5 (2026-11-15, EV-16B-1, reviewer).** The 3 `verkefni` `test:layout:browser` failures recorded above were a harness false positive, not a product defect: `offsetParent !== null` keeps descendants of a closed `<details>` in the audit. `desktop/scripts/layout_browser_check.mjs` now uses `checkVisibility({contentVisibilityAuto:true, visibilityProperty:true, opacityProperty:true})` and carries a synthetic off-screen positive control (a visible button below the viewport) that must be reported unreachable before a page is called clean. It also audits a selected-finding Drawing Review state at 1180x720, 1366x768, 1536x864 and 1920x1080 for page horizontal overflow, a one-line finding counter, a fitting or ellipsized-and-titled pane title, and 2/1/1/2 visible panes across the maximise sequence. Measured final run: **0 failures** at every size (`RENDERED LAYOUT CHECK: PASSED`). No Python test, engine file or baseline threshold changed; the release-gate rule is unchanged.

## Successor note 6 (reviewer, 2026-11-16, EV-15B-7): the 12 Stage 3 failures are fixed

`tests/test_ocr_stage3_real.py` now passes 23 of 23 under `.venv-ocr`: the product was changed (scanned-sheet identity), no test was weakened (`docs/deepseek/reports/EV-15B-7.md`). The release-gate rule is therefore **zero** failures in the isolated suite under `.venv-ocr`; any failure there is a regression. The strict expected failure of the merged Verkis label fixture is unchanged. EV-15B-7 isolated run: 331 files, 5,440 passed, 60 skipped (one frozen-hash file failed before the constants rebaseline and passes after it).

## Successor note 7 (reviewer, 2026-11-17, 0.10.1 release gates): baseline is ZERO failures

Measured on commit `0c7cd59` (the source of the built `cf350ae` differs only in the footer OCR line, the partial-OCR wording and documentation, re-checked on targeted selections): isolated per-file suite under `.venv-ocr`, **338 files, 5,564 passed, 70 skipped, 0 failed, 0 errors, 0 crashes, 0 timeouts** (3,631 s; long real-OCR file run under the 2,400 s cap). Rust `cargo test` 193 + 3 passed (1 ignored); four packaging guards pass; desktop typecheck, layout 162/162, i18n parity (1,727 keys), localization, analysis, analysis-copy, assistant, assistant-context, assistant-state, language-switch, engine-text and ev14c pass. The release-gate rule stays **zero** failures; strict xfails of known, declared defects remain pinned (for example the two cell-shape defects in `test_ev15b8d_ocr_project_cells.py` and the merged Verkis label fixture); a selection run of the engine suite reported 11 xfailed. Not measured: a single-process full run, `test:layout:browser` on the final tree, a native GUI journey on the final tree beyond the walkthrough and installed acceptance recorded in `OWNER_INSTALL_0101_ACCEPTANCE.md`.
