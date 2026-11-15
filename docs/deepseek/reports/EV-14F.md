# EV-14F — Release fix phase 1/2, Python engine

## 1. Phase and goal

Fix the confirmed Python-engine defects from EV-14A and EV-14B in one change
with one version bump: the R-E1 two-unread rule, the two EV-14A probe gaps, the
non-finite R-J7 contract/report crash, the folder-name-only report line and
coverage-limitation completeness, the source-lookup hardening, and an
engine-side proof for the two automatic recovery commands.

## 2. Files changed and files deliberately left untouched

Changed:

* `bim_review_engine/bim_engine/rules.py` — `DuplicateDrawingIdentity.rule_version`
  3.3.2 and the EV-14F two-unread branch in `_scoped_identifier_groups`
  (two or more unread-project pages: one unscoped group with
  `unknown_project_pages`).
* `bim_review_engine/bim_engine/constants.py` — `RULE_SET_VERSION` 3.19.2 and
  the version-history comment.
* `bim_review_engine/bim_engine/review_contract.py` — finite checks in
  `_chain_member_projection` (`_number`, `_box`, `_finite_meta`) and
  `CONTRACT_VERSION` 1.68.1.
* `bim_review_engine/bim_engine/report_pdf.py` — `_source_folder_label` for
  `Heimildamappa`, `_mm_display` non-finite guard, the full coverage-limitation
  carry-through in `_limitations`, the "og N til viðbótar" note in the detailed
  coverage section, and `REPORT_VERSION` 1.5.41.
* `bim_review_engine/bim_engine/project_files.py` — reject a drive-relative
  component (`sub/C:plan.pdf`).
* `bim_review_engine/tests/test_ev14a_review_probes.py` — F1 xfail removed and
  expanded into four rule-shape tests plus a frozen-fingerprint invariance test;
  F2 xfail replaced by two documented-behaviour tests; the fuzz now asserts its
  own non-vacuity; the determinism probe asserts its rule set and yield.
* `bim_review_engine/tests/test_ev14b_review_probes.py` — three xfails removed;
  new probes for the folder label, coverage-limitation completeness, the
  junction escape, the drive-relative path, and the recovery-command matrix.
* Pinned-literal tests updated only in the version literal:
  `tests/test_construction_review_8_foundation.py`,
  `tests/test_core_reports_1_consistency.py`,
  `tests/test_core_q7_comparison_relationship_truth.py`,
  `tests/test_stage4b_p1_provenance.py`.
* `snapshots/phase5h/phase5h-baseline-manifest.json` — single
  `bim_engine/constants.py` hash, byte-exact (line endings preserved).
* `snapshots/phase5i/phase5i-integrity.json` — the phase5h manifest hash only.
* `CHANGELOG.md`, `ARCHITECTURE.md` (new `2a-7l`), `TESTING.md` (one row),
  `README.md` (EV-9E bullet successor note), `docs/deepseek/QUEUE.md` (status
  cell).
* This report.

The queue file was already uncommitted-dirty at session start with the
reviewer's EV-15A/EV-15B rows and the 2026-11-15 owner-request log line; those
were preserved untouched, and only this entry's status cell was edited.

Deliberately untouched: `bim_engine/duplicate_dimension.py` (F2 is documented
behaviour, not a fix), every desktop/TypeScript and Rust file (EV-14G),
`INDEX_RULE_VERSION` (2.9.22), the schema (v18), `AGENTS.md`, installed data,
`%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT, `dist/`, existing `snapshots/`
evidence and the held-out/sealed families.

## 3. Behaviour

* `R-E1` reports a printed number once when two or more unread-project pages
  share it: one unscoped inquiry with `comparison.unknown_project_pages` equal
  to the unread count, instead of one finding per project group. One unread page
  still joins every project group; unsplit numbers and numbers with at most one
  unread page are unchanged (fingerprints byte-identical).
* A persisted non-finite R-J7 value no longer breaks the review contract
  (`null`) or the PDF reports (`—`).
* The detailed report's `Heimildamappa` line shows only the source folder name;
  a drive root or UNC root shows `—`. Every coverage limitation now reaches the
  final limitations section; the concise coverage section says how many more
  there are.
* A drive-relative source path is rejected, and a junction pointing outside the
  source root cannot resolve a registered file.
* No new finding, no new rule, no new authority tier, no re-queue change.

## 4. Verified

```
cd bim_review_engine
python -m pytest tests/test_ev14a_review_probes.py tests/test_ev14b_review_probes.py -q
=> 45 passed, 1 skipped in 23.45s
   (skip = Windows directory-symlink privilege; the mklink /J junction probe ran)

python -m pytest tests/test_ev14a_review_probes.py \
  tests/test_ev14b_review_probes.py tests/test_ev9e_identity_scope.py \
  tests/test_ev9f_identity_guard.py tests/test_review_carry.py \
  tests/test_core_reports_1_consistency.py tests/test_phase5d_report.py \
  tests/test_phase4e4_contracts.py tests/test_bridge_commands.py \
  tests/test_phase5i_frozen_artifacts.py tests/test_phase5j_runner.py \
  tests/test_phase5j1_corrections.py -q
=> 194 passed, 2 skipped in 107.37s
   (skips = the two Windows directory-symlink privilege checks)

python tools/run_suite_isolated.py --json %TEMP%\kilo\EV-14F\suite.json
=> 305 files, 3,759 passed, 28 skipped, 16 failed, 0 errors,
   0 crashed files, 0 timed-out files, 1,097.6 s
   failed files: tests/test_construction_review_27_raster_apparatus.py (3)
                 tests/test_construction_review_29_ocr_timeout.py (13)
   tests/test_real_drawing_verkis_regression.py: 10 passed, 1 xfailed
```

The 16 failures are the environment-bound baseline (missing `cv2`/OCR worker
under the system interpreter), not new: EV-12B converted the Verkís merged-label
test to a strict xfail and made the rotated test assert the refusal, so the
pre-EV-12B count of 18 is now 16 failed + 1 strict xfail. The only strict xfail
left in the Python tree is that Verkís merged-label test.

R-E1 synthetic before/after census (48 generated numbers, unread count 0..3 ×
1..3 projects, real production detect path, two copies of one seeded database;
the "before" run swaps in the pre-change grouping body copied from HEAD):

```
numbers 48; findings before 72 -> after 48
projects/unread -> before/after (4 numbers each)
(1,0) 0/0  (1,1) 4/4  (1,2) 4/4  (1,3) 4/4
(2,0) 0/0  (2,1) 8/8  (2,2) 8/4  (2,3) 8/4
(3,0) 0/0  (3,1) 12/12 (3,2) 12/4 (3,3) 12/4
changed numbers: 16, each only in the projects>=2 and unread>=2 cells
(P findings -> 1 finding); the other 32 numbers are identical.
```

Fuzz non-vacuity: `readings_included` = 74 of 220 rows (33.6 %) reach the
shadow's reading classifier after the probe fix; the pre-change EV-14A probe
reached 0 of 220 (measured on the pre-change tree). `chains_examined` = 0, so
the probe still does not exercise chain classification; that limit is stated in
the test and below.

Determinism non-vacuity: 3 of 17 rules fire on the fixture (R-E1 1, R-H1 1,
R-I1 1); the probe asserts `>= 3` and those three rule ids.

Pinned hashes: `test_phase5i_frozen_artifacts.py`, `test_phase5j_runner.py` and
`test_phase5j1_corrections.py` => 53 passed after the single refresh.

## 5. Not verified / limitations / assumptions

* **Real-root census not run.** The EV-9E census tooling named by the queue is
  not in this repository (only `tools/identity_guard_census.py`, which is the
  guard census), and the preserved roots are privacy-restricted. The synthetic
  48-number before/after above is the substitute the phase permits. No claim is
  made about how often the two-unread shape occurs on real sets.
* **The fuzz still does not exercise chain classification.** 74 rows reach the
  reading classifier, but `_line_segments`/`_contiguous_runs` refuse the
  identical synthetic segments (`chains_examined` 0). Malformed *reading*
  construction and termination/evidence handling are exercised; malformed
  *chain* classification is not. This is reported, not hidden, and the threshold
  was not lowered.
* **Native GUI not run** (no desktop file changed). The report changes are
  verified by PDF text extraction in tests, not by opening the PDFs in a viewer.
* **OCR interpreter not used.** Under the documented `.venv-ocr` interpreter the
  two environment-bound files should pass (EV-12A/EV-12B); that run was not
  repeated here.
* `unknown_project_pages` is set only when the splitter had at least two
  printed projects to split by. With one printed project plus unread pages the
  number is already one unscoped group and the field is absent (shape (c)); the
  phase's rule text and the shape-(c) expectation are both satisfied.
* The two-unread rule intentionally merges the read-project pages of that
  number into one unscoped finding; a cross-project pair is no longer separated
  when two or more unread pages share the number. This is the documented cost.
* `_limitations` now repeats every `analysis_coverage` limitation in both report
  kinds. Longer reports are the intended honesty trade-off; page count is not
  pinned and was not visually reviewed.
* `normalize_relative` now rejects a colon in any path component. On POSIX a
  legal filename containing `:` would be refused; this is a Windows product and
  the phase ordered the drive-relative rejection.

## 6. Engineering-claim audit

| New user-visible/report statement | Stored evidence |
|---|---|
| "Á N blöðum var verkefni ekki lesið; þau gætu tilheyrt öðru verkefni." (existing sentence, now emitted for the unscoped two-unread finding) | `comparison.unknown_project_pages` = count of identities with no printed project; each identity row's persisted evidence |
| `comparison.unknown_project_pages` | the number of unread-project pages in the group, computed from the persisted project reading |
| `Heimildamappa` shows a folder name | `run.source_root` reduced to its name component; no other value is added |
| Coverage limitations repeated in the final section | the contract's `analysis_coverage.limitations` list, unchanged text |
| `chain_member` fields can be `null` | the persisted `comparison_json` value was non-finite; no value is invented. Nullable: `declared_scale_denominator`, `segment_count`, `member.printed_mm`, `member.geometric_mm`, `member.text_bbox`, `overall.printed_mm`, `overall.geometric_sum_mm`, `overall.text_bbox`; `member.extension_line_boxes` stays a list with invalid boxes dropped |
| "og N til viðbótar" | `len(analysis_coverage.limitations) - 5` |

No new defect, correspondence, level, dimension or physical-instance claim is
made. R-E1 remains an identifier-conflict warning, not a confirmed error.

## 7. Documentation updated

* `CHANGELOG.md` — `## EV-14F - RELEASE FIX PHASE 1/2, PYTHON ENGINE …`, after
  the file's intro paragraph.
* `ARCHITECTURE.md` — `### 2a-7l. Release fix 1/2 (EV-14F, 2026-11-15)`, before
  `### 2a-8.` (R-E1 two-unread rule and cost, non-finite policy, report lines,
  source lookup).
* `TESTING.md` — one row after the `| Layer | Command | Notes |` header.
* `README.md` — the EV-9E bullet, "EV-14F (3.3.2, 2026-11-15)" successor note.

## 8. Version/schema changes and pinned tests updated

`R-E1` 3.3.2; `RULE_SET_VERSION` 3.19.2; `CONTRACT_VERSION` 1.68.1;
`REPORT_VERSION` 1.5.41. `INDEX_RULE_VERSION` 2.9.22, `SCHEMA_VERSION` 18,
`ASSISTANT_VERSION` 1.3.21 and every other constant unchanged.

Pinned literals updated (literal only): `test_construction_review_8_foundation.py`
(report 1.5.41), `test_core_reports_1_consistency.py` (report 1.5.41),
`test_core_q7_comparison_relationship_truth.py` (contract 1.68.1),
`test_stage4b_p1_provenance.py` (contract 1.68.1),
`test_ev14b_review_probes.py` (contract 1.68.1). Pinned Phase 5H/5I hashes:
`bim_engine/constants.py` in the phase5h manifest and the manifest hash in the
phase5i integrity file; nothing else was regenerated.

## 9. Observations and risks

1. The EV-14A fuzz probe was **vacuous as written** (0 of 220 rows reached the
   classifier: `unit_status` was never set and origin/raster were random). It is
   now 74 of 220. The chain classifier is still not exercised (see §5).
2. The phase's expected 18 baseline failures is the pre-EV-12B count. The
   measured state is 16 failed (CR-27 3, CR-29 13) + the Verkís merged-label
   strict xfail; `docs/BASELINE_TEST_FAILURES.md` still describes 18 and should
   be updated by the reviewer if it is to stay the canonical baseline.
3. `review_carry` compares `rule_set_version`, so a new detection under 3.19.2
   makes earlier-run decisions `needs_confirmation` (unchanged policy; no
   automatic application).
4. Items the phase asked to record only: `run-recover` returned `changed: False`
   for `paused`, `stopped`, `completed`, `failed` and a running run with a live
   lease, and the full-table digest was identical in every case;
   `visual-recover` returned `recovered: 0` with no visual run and wrote nothing;
   an abandoned running run (no lease, old `started_at`) was reconciled to
   `interrupted` (`changed: True`), so the matrix is not vacuous.
5. The `_limitations` addition makes both report kinds longer on every run with
   coverage limitations. No cap was introduced; the phase's option of a
   summarised section was implemented as "first five + N", with the full list in
   the final section.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN/PILOT data or USB installer was opened or modified. The held-out family
`case-USK23080234` and the sealed families were never indexed, opened or
counted. No network, provider, OCR interpreter, installer,
`build_release.ps1`, commit, push or tag was used. Nothing was staged. The
owner's pre-existing uncommitted queue rows were preserved. No other queue entry
was started.

VERDICT: PASS (no known defect in the implementation; reported limits: real-root
census not run, chain classification not fuzzed, native GUI and OCR interpreter
not exercised) — self-acceptance only, not independent review.
