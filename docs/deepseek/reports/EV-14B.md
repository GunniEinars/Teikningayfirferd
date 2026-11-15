# EV-14B — Release review 2/3: carry-over, contract, coverage, reports, assistant, file lookup, re-queue

## 1. Phase and goal

This is the second of the three release-review entries (EV-14A accepted; EV-14B; EV-14C).
It is a **read-only adversarial review**: no production code, rule, contract, report,
assistant, path or schema behaviour is changed. The only source-tree addition is one
new test file; the queue status and this report are the other artifacts.

Reviewed tree: `5cde711a44dc31e413fa3ccc3d084af5b542f572` (2026-11-15), diff base
`943586d`. The installed 0.9.7 application and `%LOCALAPPDATA%\Teikningayfirferd`
were not opened or modified.

## 2. Files changed and files deliberately left untouched

* `bim_review_engine/tests/test_ev14b_review_probes.py` — new (the only source-tree
  file): 21 probes, of which 17 pass, 1 skips (Windows symlink privilege) and 3 are
  strict `xfail` for the three confirmed defects below. Each `xfail` asserts the
  **correct** behaviour, so it turns into a failure (and must lose its marker) when
  the defect is fixed.
* `docs/deepseek/QUEUE.md` — this entry's status only.
* `docs/deepseek/reports/EV-14B.md` — this report.
* No production file under `bim_review_engine/`, `desktop/` or `desktop/src-tauri/`
  was edited.

## 3. What was read

* `bim_engine/review_carry.py` (new, 1,253 lines) in full: pointer parsing, link
  validation, chain walk, event/version/context/evidence comparisons, source
  freshness gate, payload construction.
* The changed hunks (diff `943586d..HEAD`) in `review_contract.py`,
  `findings.py`, `bulk_review.py`, `drawing_set_review.py`,
  `analysis_coverage.py`, `report_pdf.py`, `review_assistant.py`,
  `ocr_documentary_qualification.py`, `project_files.py`, `detection.py`,
  `index_store.py`, `indexing.py`.
* `desktop/src/state.ts`, `desktop/src/views/nidurstodur.ts`,
  `desktop/src/views/verkefni.ts`, `desktop/src/types.ts`,
  `desktop/src-tauri/src/commands.rs`, `desktop/src-tauri/src/jobs.rs`,
  `desktop/bridge/bim_bridge.py` for the entry points and the re-queue path.
* The existing tests used by the phase: `test_review_carry.py`,
  `test_ev14a_review_probes.py`, `test_core_reports_1_consistency.py`,
  `test_phase5d_report.py`, `test_ev11a_identity_coverage.py`,
  `test_construction_review_6_ocr_documentary.py`,
  `test_wp6_review_assistant.py`, `test_phase4e4_contracts.py`,
  `test_bridge_commands.py`, plus `test_ev9f_identity_guard.py` and
  `test_ev3c_chain_member_rule.py` used as fixtures.

## 4. Verified (commands and actual results)

```
cd bim_review_engine
python -m pytest tests\test_review_carry.py tests\test_ev14a_review_probes.py ^
  tests\test_core_reports_1_consistency.py tests\test_phase5d_report.py ^
  tests\test_ev11a_identity_coverage.py tests\test_construction_review_6_ocr_documentary.py ^
  tests\test_wp6_review_assistant.py tests\test_phase4e4_contracts.py ^
  tests\test_bridge_commands.py tests\test_ev9f_identity_guard.py ^
  tests\test_ev3c_chain_member_rule.py tests\test_ev14b_review_probes.py -q
=> 201 passed, 2 skipped, 5 xfailed in 49.81s
```

The two skips are the same Windows directory-symlink privilege check in an existing
test and in the new file. The five xfails are EV-14A's two historical findings plus
this entry's F1–F3.

```
python -m pytest tests\test_core_q7_comparison_relationship_truth.py ^
  tests\test_stage4b_p1_provenance.py -q
=> 26 passed
```

```
cd desktop; npm run typecheck
=> tsc --noEmit, exit 0
```

Contract measurement on the disposable 1000-finding fixture (the same fixture as
`test_review_carry`'s latency probe, trimmed to 1000 current findings):

```
findings 1000, build 0.128 s, JSON 4,100,525 bytes (UTF-8, strict-serialisable)
```

The new probe file alone: 17 passed, 1 skipped, 3 xfailed (13.94 s). With
`--runxfail`, the three xfails fail for the intended reasons (not for a fixture or
import error): `ValueError: Out of range float values are not JSON compliant: nan`,
the detailed report's `Heimildamappa C:\Users\goe\...` line, and
`ValueError: cannot convert float NaN to integer` in `_mm_display`.

## 5. Findings

All findings are reproduced on synthetic/disposable data only. "Version" means the
reviewed HEAD (`5cde711`, 2026-11-15) and the stamped contract/report versions.

| id | severity | area / version | finding | reproduction and evidence | impact |
|---|---|---|---|---|---|
| F1 | S2 | `report_pdf.py` detailed body line 2911 (`Heimildamappa`, `project.get("origin")`); `REPORT_VERSION` 1.5.40; pre-existing, not introduced by the diff | The **detailed** report prints the run's absolute source root in the project metadata. Both templates shown; the management kind does not print it. This is exactly the absolute local source/profile path the phase forbids. | `test_reports_do_not_print_the_absolute_source_root` (strict xfail). Observed text includes `Heimildamappa` followed by `C:\Users\goe\AppData\Local\Temp\...\src`; the test also asserts `Path.home()` is absent. `--runxfail` shows the failure. | A report shared with a client/employer discloses the local username/profile or share path. It is not a wrong engineering finding, but it is a content/confidentiality defect in a release surface. |
| F2 | S2 | `review_contract.py` `_chain_member_projection` line 313; `CONTRACT_VERSION` 1.68.0 | The R-J7 projection copies `member`/`overall` floats and boxes straight from the persisted `comparison_json`. A non-finite value becomes `float('nan')`/`float('inf')`; `json.dumps` then emits the non-standard tokens `NaN`/`Infinity`. `json.dumps(..., allow_nan=False)` raises and the desktop's `JSON.parse` rejects the same text (`node` confirms `SyntaxError`). | `test_contract_nonfinite_rj7_payload_stays_strict_json` (strict xfail): create a real R-J7 finding, replace `member.geometric_mm` with `NaN` and a box value with `Infinity` in the persisted payload, build the contract, then `_strict_json(contract)`. Observed `ValueError: Out of range float values are not JSON compliant: nan`. | A malformed/edge persisted R-J7 payload makes the whole `review-contract` response unparseable, not just the one finding. The input is unusual/corrupt rather than observed production data, hence S2 rather than S1. |
| F3 | S2 | `report_pdf.py` `_mm_display` line 5312, used by `_chain_member_evidence_block` line 5355 and by the detailed `_finding_block`; `REPORT_VERSION` 1.5.40 | `_mm_display` calls `int(number ± 0.5)` without a finite check. `nan` raises `ValueError`; `±inf` raises `OverflowError`. Both report kinds therefore crash on the same R-J7 payload (management in the R-J7 section, detailed in the finding block). | `test_reports_render_nonfinite_rj7_values_without_crashing` (strict xfail). Observed traceback: `ValueError: cannot convert float NaN to integer` at `report_pdf.py:5319`, reached from `_management_body` line 5115. | A report cannot be generated for such a run; the failure is an exception rather than a stated limitation. Same unusual-input class as F2; fixing F2 at the projection would also hide F3 for this path, but the display helper itself remains unsafe. |

### Confirmed defect evidence summary

* **F1** is a direct code/text observation: `report_pdf.py:2911` renders
  `project["origin"]`, which `collect_report_data` sets from `run.source_root`
  (`report_pdf.py:634`). The detailed body includes it; the management body does not.
* **F2** is a strict serialisability failure: the contract is the JSON bridge payload,
  and the desktop `JSON.parse` path cannot accept `NaN`/`Infinity`.
* **F3** is a crash on the same class of persisted R-J7 value; it is a separate
  display-layer defect because `_mm_display` is also reachable from any future
  caller that passes a non-finite number.

## 6. Claims attacked and held

| # | Claim | Evidence (test actually run) |
|---|---|---|
| 1 | A malformed, bare, duplicated, missing, self-referencing, cross-root or detection-incomplete predecessor pointer never carries and never raises. | `test_carry_malformed_missing_self_and_cross_root_pointers_never_carry`; observed `False` with `malformed_previous_run_note` / `previous_run_not_found` / `self_referencing_previous_run` / `previous_run_cross_project` / `previous_run_detection_incomplete`. |
| 2 | A two-run cycle does not raise; the ancestry walk stays within three links and the source-freshness gate keeps it at `needs_confirmation`, not a clean candidate. | `test_carry_two_run_cycle_does_not_raise_or_escape_three_links`; existing chain-length tests in `test_review_carry.py`. |
| 3 | The carry projection writes nothing: every table is byte-identical before/after `plan_previous_decisions` and it still finds the candidate. | `test_carry_never_writes_any_database_row` (full table digest before/after). |
| 4 | Rejected/resolved previous decisions are `needs_confirmation`; changed evidence pages, rule/index/engine versions, Q3 context or unverified source are never a clean candidate. | Existing `test_review_carry.py` cases (`deferred…rejected_resolved…`, changed-evidence, changed-version, context, source-freshness) all pass in the 201-test run. |
| 5 | The contract is strict JSON with zero findings and with legacy rows whose `comparison_json`/`uncertainty_is` are null; `CONTRACT_VERSION` is 1.68.0. | `test_contract_zero_findings_and_legacy_null_rows_are_strict_json`, `test_contract_ts_field_names_and_required_finding_fields`. |
| 6 | A 1000-finding contract builds in well under 5 s and reports its measured size (0.128 s; 4.10 MB). | `test_contract_1000_findings_builds_under_five_seconds` (asserts <5 s). |
| 7 | The contract's changed field names agree with the desktop interface (`PreviousDecision`, `ReviewCarry`, required `Finding` fields) and the TypeScript project typechecks. | `test_contract_previous_decision_payload_matches_typescript_shape`; `npm run typecheck`. |
| 8 | `identity_low` boundary and set-shape claims: 4 drawing pages → `not_applicable`; 5 pages/2 numbers → `identity_low`; 5/3 and 6/3 → `ok`; empty set → `not_applicable`; raster-only 6 pages → `identity_low` with “6 af 6”. | `test_identity_low_boundary_empty_and_raster_only_sets`; existing `test_ev11a_identity_coverage.py`. |
| 9 | The guard rejection sentence is truthful in both states: low (4 of 5, of which 4 rejected) and ok (4 of 8, sentence in the limitations list, no `identity_coverage.limitation`). | `test_guard_rejection_count_and_sentence_are_truthful_in_both_states`; existing `test_ev9f_identity_guard.py` low-state test. |
| 10 | Both report kinds carry the `identity_low` limitation and two renders of the same options have the same page count. | `test_reports_carry_identity_low_limitation_and_stable_page_count` (both kinds, both templates). |
| 11 | A finite R-J7 finding renders the persisted two-anchor numbers and the advisory wording (“ekki staðfest hönnunarvilla”) in both kinds. | `test_reports_render_rj7_numeric_evidence_without_affirming_a_defect`. |
| 12 | Long text, Icelandic characters outside Latin-1, CJK/emoji, zero findings, both kinds/templates: no exception; every page's `Bls. X af Y` is sequential and `Y` equals the page count. | `test_reports_survive_long_unicode_text_and_keep_footer_sequence`. |
| 13 | An unreviewed finding is not presented as confirmed: the management report says `1 bíður mannlegrar yfirferðar, 0 eru staðfestar af manni` and keeps the human-review-only wording. | `test_reports_keep_unreviewed_findings_advisory`. |
| 14 | The assistant refuses “which value is correct” for a contract containing R-J7 and R-I1; the R-J7 answer says it is not a confirmed design error and leaves the choice to the reviewer. | `test_assistant_refuses_to_choose_a_value_for_rj7_and_ri1`. |
| 15 | Assistant counts match the real contract (3 current, 1 pending, 1 rejected, 1 accepted). | `test_assistant_counts_match_the_real_contract`. |
| 16 | Assistant identity coverage agrees with the contract: the `identity_low` limitation is in the answer; a state-ok guard sentence is in `data_layer.technical_limitations`. | `test_assistant_identity_numbers_match_the_contract`. |
| 17 | Registered source lookup refuses absolute, traversal, drive, UNC, mixed-separator/traversal, trailing-dot/space and different-case forms; a registered subfolder resolves in native and forward-slash forms; an outside relink target is refused. | `test_source_lookup_rejects_unsafe_forms_and_resolves_subfolders`; existing `test_phase4e4_contracts.py`. The directory-symlink case skipped on this host (privilege). |
| 18 | Opening/reading a project at an old `INDEX_RULE_VERSION` does not re-index; the explicit index step re-queues all three pages. | `test_opening_a_project_at_an_old_index_version_does_not_reindex` (real bridge subprocesses on a disposable data directory). |

## 7. Re-queue trigger table (live-data upgrade)

`INDEX_RULE_VERSION` at HEAD is **2.9.22**. `IndexStore.pending_pages`
(`index_store.py:92–101`) includes a page when its status is pending/failed **or**
its stored `rule_version != 2.9.22`; completed pages are therefore re-queued by a
version bump.

| Entry point | Code path | Runs `index`? | Evidence |
|---|---|---|---|
| Opening/selecting a project | `state.ts:931` → `loadContract` (`:1119`) and `refreshJob` (`:1270`) → bridge `review-contract` / `run-status` (read-only) | **No** | Bridge test: after setting all 3 pages to `2.9.21`, `review-contract` and `run-status` left them `indexed/2.9.21`; no pending page. |
| Opening Results / contract refresh | same `loadContract`/`refreshJob` poll; no `startAnalysis` call on this path | **No** | Frontend reading; bridge test as above. |
| Recovery after a crash (`recoverInterruptedAnalysis`) | `state.ts` recovery path → Rust command → bridge `visual-recover` (visual task queue) | **No index** | Code reading; `visual-recover` only requeues visual work. |
| Run reconciliation (`reconcileInterruptedRun`) | `state.ts:1086` → bridge `run-recover` (status/event only) | **No index** | Code reading. |
| Clicking start analysis (`grunn`) | `nidurstodur.ts:2856` / `verkefni.ts:63` → Rust `start_analysis` (`commands.rs:2945`) → `steps_for_level` = `["extract","index","detect"]` (`jobs.rs:193`) → bridge `pipeline --step index` (`jobs.rs:592–604`) | **Yes** | Bridge test: `pipeline --step index` re-indexed 3/3 and moved them to `2.9.22`. |
| Resuming a paused run (`Halda greiningu áfram`) | `verkefni.ts:747/785` → `startAnalysis(..., {resume:true})`; a paused job has `active=false`, `paused=true` (`jobs.rs` ~420–424), so `is_active` does not refuse it | **Yes** (index step is still in the level's step list) | Code reading; not reproduced as a paused job in this review. |
| Background timer | no automatic `startAnalysis`; only read-only `loadContract`/`refreshJob` polling | **No** | Frontend reading. |
| Provider (cloud) transmission | only `startAnalysis("heild", {cloud:true})` (`verkefni.ts:762/770`) with a recorded content-bound consent and credential; opening/Results/recovery do not transmit | **No on open** | Frontend/Rust reading; no provider was called. |

**Live-upgrade risk (observation, not counted as a defect):** because opening a
project does not re-index, a run whose index was produced under an older
`INDEX_RULE_VERSION` keeps showing the older index-derived results. The contract and
coverage contain no “index rule is stale” limitation; the re-queue happens only when
the analyst explicitly starts/resumes an analysis. This is the intended explicit-
analysis path as read, but it should be a conscious release decision: an upgrade
alone does not refresh identity/cross-sheet results.

## 8. Behaviour changed in the reviewed hunks and its coverage

* `project_files.py`: `_registered_row` now retries a native (backslash) relative
  path as a forward-slash registered path, so a registered subfolder file resolves on
  Windows. Covered by `test_resolve_source_resolves_registered_file_in_subfolder`
  (existing) and claim 17.
* `ocr_documentary_qualification.py`: `run_has_raster_pages` gates the qualification;
  `summarise_for_coverage` adds `state = could_not_check` when OCR was evaluated but
  examined nothing on a raster-bearing run, and `not_applicable` when there are no
  raster pages, with a limitation. Covered by
  `test_evaluated_ocr_without_candidates_is_could_not_check` and
  `test_evaluated_ocr_without_raster_pages_is_not_applicable`
  (`test_construction_review_6_ocr_documentary.py`; the four report/coverage files
  run together in section 4: 32 passed).
* `analysis_coverage.py`: the identity block (drawing pages, usable numbers,
  `identity_low`, guard-rejected count and limitation). Covered by
  `test_ev11a_identity_coverage.py`, `test_ev9f_identity_guard.py` and claims 8–9.
* `report_pdf.py`: 1.5.40 carries the R-D2/identity limitations and the R-J7 numeric
  block. Covered by the existing report tests and claims 10–13; F1/F3 are the two
  report defects.
* `review_contract.py`: `previous_decision`/`review_carry` and the `chain_member`
  projection. Covered by `test_review_carry.py` and claims 1–7; F2 is the
  projection defect.
* `review_assistant.py`: the R-J7 chain-member answer and coverage/identity facts.
  Covered by `test_wp6_review_assistant.py` and claims 14–16.
* `review_carry.py`: new read-only planner; claims 1–4.
* `findings.py` / `bulk_review.py` / `drawing_set_review.py` / `detection.py`:
  additive project-by-page scoping and the effective identity view. The EV-9F
  effective-identity tests in this run and the EV-14A rule probes pass; the
  EV-9E-specific file (`test_ev9e_identity_scope.py`) was **not** re-run in this
  entry, so the scoping path is covered by EV-9E's own record and the EV-14A probes,
  not by a fresh run here. No new defect was found in these hunks.

## 9. Not verified / limitations of this review

1. **Native GUI was not run.** No Tauri/WebView2 session, no installed 0.9.7, no
   production data. Visual layout, native opening of the reports and the actual
   desktop `JSON.parse` handler are source/test-level claims only.
2. **Rust `serde_json` parsing of a NaN contract was not run.** The invalid-JSON fact
   is demonstrated with Python's strict encoder and Node's `JSON.parse` (both
   reject); the Rust bridge parser was read, not executed on the malformed payload.
3. **Directory-symlink/junction escape was skipped** on this Windows host because the
   privilege was unavailable; the existing test skips for the same reason. The
   non-symlink path forms are tested.
4. **Real drawings and the installed application were not used.** Every finding and
   held claim above is synthetic/disposable; no client PDF, database or
   `%LOCALAPPDATA%` state was touched.

## 10. Observations and residual risks (not confirmed defects)

* `normalize_relative("sub/C:plan.pdf")` returns a drive-relative `C:plan.pdf`
  because `Path(*parts)` drops the preceding segment. `resolve_in_project` still
  keeps the result inside the authorized root (or rejects it), and the registered
  lookup key changes so it does not return a different registered file. This is a
  normalization inconsistency worth hardening, not a demonstrated escape.
* The assistant's short `coverage.limitations` answer does not repeat the
  guard-rejection sentence when `identity_coverage.state == "ok"`; the sentence is in
  `data_layer.technical_limitations` and the UI renders that details list. The
  answer text also omits some routine English coverage limitations. No number or
  claim disagrees with the contract, so this is an omission/UX note, not a finding.
* The detailed report's coverage section shows only the first five generic
  limitations; the identity-low and R-D2 limitations are explicitly promoted to the
  final limitations section, but a state-ok guard sentence beyond the first five
  could be omitted. Not reproduced with a real >5-limitation run; noted for EV-14C.
* `PreviousDecision.status` is typed `string` in `types.ts` but the engine emits
  `null` on a `chain_gap` entry; the UI's `statusLabel` accepts null at runtime
  (`status: string | null | undefined`). A type-level nit, not a runtime failure.
* No index-version staleness marker exists for an opened old-index run (section 7);
  this is the main live-upgrade decision point.

## 11. Confirmation

No production code was changed. The three confirmed defects are asserted as strict
`xfail` probes; the seventeen passing probes and the existing suites are the held
claims. The queue entry is set to `AWAITING_REVIEW`; it is not accepted and no other
entry is started.

VERDICT: 3 defects (S1 0, S2 3, S3 0); 18 claims held; 4 not exercised — self-acceptance only, not independent review.
