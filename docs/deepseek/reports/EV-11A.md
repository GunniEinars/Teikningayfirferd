# EV-11A — R-D1 typo gate and identity-coverage honesty

**Status:** implemented in source, uncommitted, unreleased and **not independently
reviewed**. This report is the implementer's self-assessment only.

## 1. Phase and goal

Fix the EV-10B R-D1 precision defect and the identity-coverage honesty gap
without introducing a new detector:

1. a `foreign_typo` requires both prefixes to be meaningful (at least four
   characters, with the measured minimum chosen from the adjudicated findings)
   and one edit apart;
2. a series mention is not a single-sheet reference (index-time);
3. a printed date/time stamp is not an identifier (index-time);
4. `R-D1` cannot be clean when the run has no collection identity;
5. a run in which fewer than half of the drawing pages carry an extracted sheet
   number persists an explicit coverage limitation and the cross-sheet contract
   state `identity_low`, surfaced by Results, both PDFs and the assistant;
6. recall of the planted C3/C5 classes is unchanged.

## 2. Files changed and deliberately untouched

Changed:

* `bim_review_engine/bim_engine/references.py` — a printed date/date-time token
  and a series mention are not extracted as a single-sheet reference; helpers
  `_is_date_or_time_token` and `_is_series_reference`. `_BODY_DATE_RE` is now the
  shared date expression.
* `bim_review_engine/bim_engine/rules.py` — `R-D1` 3.5.0; a foreign-prefix typo
  requires both prefixes to be at least five characters and one edit apart
  (including one adjacent transposition); no collection prefixes means
  `EVAL_INSUFFICIENT` with `class=identity_unavailable`, never a vacuous clean.
* `bim_review_engine/bim_engine/analysis_coverage.py` — the identity-coverage
  honesty block: `drawing_pages`, `drawing_pages_with_identifier`,
  `pages_without_drawing_number`, `state` and `limitation`; one limitation line
  when at least five drawing pages exist and fewer than half carry a number.
  `COVERAGE_VERSION` 1.29.0.
* `bim_review_engine/bim_engine/constants.py` — `INDEX_RULE_VERSION` 2.9.21,
  `RULE_SET_VERSION` 3.18.0.
* `bim_review_engine/bim_engine/review_contract.py` — `CONTRACT_VERSION`
  1.66.0. The identity block is the existing `analysis_coverage.identity_coverage`
  projection; no parallel contract is created.
* `bim_review_engine/bim_engine/report_pdf.py` — the `identity_low` limitation
  is carried into the final limitations section of both report kinds, keyed on
  the contract state, never on a translated substring. `REPORT_VERSION` 1.5.39.
* `bim_review_engine/bim_engine/review_assistant.py` — the coverage identity
  fact carries the state/counts/limitation and the limitations answer states it.
  `ASSISTANT_VERSION` 1.3.20.
* `desktop/src/types.ts` — `identity_coverage` admits the string state and the
  null limitation. No rendering change was needed; Results already renders the
  coverage limitation list.
* Tests: new `tests/test_ev11a_rd1_typo_gate.py` (13 tests),
  `tests/test_ev11a_identity_coverage.py` (4 tests); version assertions updated
  in `test_construction_review_8_foundation.py`,
  `test_core_q3_view_label_classification.py`,
  `test_core_q7_comparison_relationship_truth.py`,
  `test_core_reports_1_consistency.py`,
  `test_generalization_4d_leader_component.py`,
  `test_stage4b_p1_provenance.py` and `test_wp6_review_assistant.py`.
* Documentation: `CHANGELOG.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`,
  `AGENTS.md`, the queue status and this report.
* `snapshots/phase5h/*` and `snapshots/phase5i/*` — regenerated with the logged
  generators; `snapshots/ev11/results_11a.json` — new counts-only census,
  reference diff, identity-limitation, recall and re-queue evidence.

Deliberately untouched: schema v18, the comparator and comparison admission, the
bridge, Rust/Tauri, provider/OCR/VLM code, the scheduler, the installer,
installed data, `%LOCALAPPDATA%\Teikningayfirferd`, the sealed intake-2 families
(pooled counts only), and the historical EV-9/EV-10 evidence files.

## 3. Behaviour

* An existing indexed project is re-queued by the next ordinary `index` run; its
  references and anchors are rebuilt at 2.9.21 without `--force`.
* `A500 SERIES`, `SERIES A500`, `SÉRÍA`, `SERÍA`, `SERIE` and `FLOKKUR` are
  series mentions, not one-sheet references. A real code is kept.
* `11.06.2025 17:18`, its fused normalized form `11.06.202517`, `11.06.2025` and
  `2025-06-11` are not identifiers. A numeric composite with dots/dashes such as
  `85.01-101` is kept.
* A foreign prefix within one edit of a collection prefix is `foreign_typo` only
  when both prefixes are at least five characters. The phase's own
  `21031`/`21013` example is an adjacent transposition (two Levenshtein edits but
  one typo operation), so one adjacent transposition counts as one edit. Short
  codes and 4-character type codes are external clean.
* When the run has no extracted sheet number, `R-D1` reports
  `insufficient_evidence` with a reason instead of `evaluated_clean`.
* `analysis_coverage.identity_coverage.state` is `not_applicable` for fewer than
  five drawing pages, `ok` at 50 % or more with a number, and `identity_low`
  below 50 %. The state is the cross-sheet contract state for R-E1, R-H1, R-D1
  and R-E2. The limitation reads, for example, “Á 5 af 6 blöðum fannst ekkert
  teikninganúmer, því var ekki hægt að meta afrit, auðkennavenju og tilvísanir
  milli blaða.”
* “Drawing page” is the existing production page-role rule
  (`dimension_annotations.classify_page_role` on the persisted drawing title); a
  page already classified non-applicable by the identity layer is excluded. No
  new classifier is introduced.
* Results already renders the coverage limitation list, so no Results rendering
  change was needed; the assistant states it in the coverage/limitations answer;
  both PDF kinds carry it in the final limitations section.

## 4. Versions

`INDEX_RULE_VERSION` **2.9.21** · `R-D1` **3.5.0** · `RULE_SET_VERSION`
**3.18.0** · `COVERAGE_VERSION` **1.29.0** · `CONTRACT_VERSION` **1.66.0** ·
`REPORT_VERSION` **1.5.39** · `ASSISTANT_VERSION` **1.3.20**. Schema v18, the
comparator, `DUPLICATE_DIMENSION_VERSION`, `R-E1`, `R-E2`, `R-H1` and the
dimension-annotation versions are unchanged.

## 5. Why five characters, and the transposition

The phase sets the prefix floor at four characters and asks for the minimum to
be chosen from the measurements. The adjudicated false findings have prefixes of
1–4 characters (`BP`, `R`, `11`, and the 4-character type/series code `A500`);
the planted and real typo prefixes are five (`21031`/`21013`, `21031`/`31031`).
Four would still admit `A500` vs `A501`; five separates every measured false
positive from the real typo. The gate is stricter, so it can only turn a finding
into an external reference; it cannot create a finding or hide a real one that
was found before at four characters (no such measured case exists).

The phase's `21013` example is a transposition of the last two digits: one typo,
two Levenshtein edits. `_one_edit_apart` therefore accepts one adjacent
transposition in addition to substitution/insertion/deletion. Without it the
phase's own positive example would not be reported.

## 6. Evidence

All roots are disposable copies under `%TEMP%\kilo\`. The sealed intake-2
families contribute pooled counts only; no per-family sealed row, page, text,
identifier or finding is written or shown. Evidence file:
`snapshots/ev11/results_11a.json`.

### 6.1 Re-queue proof

Preserved bench-wcu root (49 pages), ordinary `index` then `detect` with no
`--force`:

| | before | after |
|---|---|---|
| index states | 2.9.20 × 49 | 2.9.21 × 49 |
| references | 2.9.20 × 137 | 2.9.21 × 137 |
| markers | 2.9.20 × 1 | 2.9.21 × 1 |

The reference and marker counts are unchanged; only the version moved.

### 6.2 Finding census (per rule; 0 added)

| Group | Roots | Before | After | Rules (before → after) |
|---|---|---|---|---|
| EV-0A/EV-7A native | 10 | 35 | 35 | R-D1 24→24, R-E1 9→9, R-H1 1→1, R-J6 1→1 |
| EV-8A blind, open | 8 | 33 | 32 | R-D1 5→4, R-E1 9→9, R-H1 19→19 |
| Intake-2 open | 8 | 16 | 3 | R-D1 13→0, R-H1 2→2, R-I1 1→1 |
| Sealed (11 pooled) | 11 | 4 | 4 | R-D1 1→1, R-E1 2→2, R-H1 1→1 |

Named total 84 → 70 (10 native + 8 open blind + 8 open intake-2); sealed pooled
4 → 4. No finding of any other rule appears or disappears.

The intake-1 blind families `i1-f02`, `i1-f04`, `i1-f05` and `i1-f06` are sealed
by the EV-8A record. Their counts are in the sealed pooled row only and are not
shown per family; the phase's "22 earlier roots" therefore contributes 18 named
earlier roots plus those 4 sealed roots.

Per-root counts for the named earlier roots and the 8 open roots:

| Root | Before | After | `identity_low`? |
|---|---|---|---|
| bench-wcu | 1 | 1 | no |
| case-USK23020107 | 4 | 4 | yes (15/39 with a number) |
| case-USK23050295 | 0 | 0 | not applicable (2 pages) |
| case-USK23070155 | 9 | 9 | no |
| case-USK23100364 | 0 | 0 | yes (0/45) |
| case-USK24020089 | 0 | 0 | no |
| case-USK24030047 | 1 | 1 | no |
| case-USK24100226 | 0 | 0 | yes (0/76) |
| set-a | 18 | 18 | no |
| set-b | 2 | 2 | no |
| i1-f01 | 0 | 0 | yes (0/21) |
| i1-f03 | 0 | 0 | not applicable (0 pages) |
| i1-f07 | 22 | 21 | no |
| i1-f08 | 9 | 9 | no |
| i1-f10 | 2 | 2 | yes (2/5) |
| i1-f12 | 0 | 0 | yes (0/5) |
| i1-f13 | 0 | 0 | yes (0/6) |
| i1-f16 | 0 | 0 | yes (0/46) |
| i2-f04 | 1 | 0 | yes (1/25) |
| i2-f05 | 2 | 0 | yes (1/18) |
| i2-f06 | 0 | 0 | yes (0/16) |
| i2-f07 | 0 | 0 | not applicable (1 page) |
| i2-f10 | 0 | 0 | yes (0/169) |
| i2-f12 | 2 | 2 | no |
| i2-f13 | 5 | 0 | no |
| i2-f15 | 6 | 1 | no |

`identity_low` fires on 12 of the 26 named roots: native 3/10, open blind 5/8,
open intake-2 4/8. Pooled sealed: 4 of 11 roots. `i2-f10` is the phase's named
case: 0 of 169 drawing pages carry an extracted sheet number (171 pages, 2
explicitly non-applicable).

### 6.3 Persisted references diff (same roots)

| Guard | Rows dropped | Reference class |
|---|---|---|
| date/time stamp | 23 | body_standalone |
| series mention | 12 | body_standalone |
| **total** | **35** | **body_standalone** |

0 rows were added. The short-prefix guard drops no reference rows: the 8 false
`foreign_typo` findings on i2-f05 (2), i2-f13 (5) and i1-f07 (1) keep their rows
and are re-classed external clean. The private locator of dropped rows (context
text) is under `%TEMP%\kilo\ev11a\dropped_locator.json` for the reviewer; the
implementer did not open it and it is not part of the repository.

`i2-f10` is the phase's clean-with-zero-identities case. Before the change its
5 `R-D1` scopes (50 records examined) were `evaluated_clean`: with no collection
prefix, the rule could only call every reference external. After the change the
same 5 scopes (50 records) are `insufficient_evidence` with
`class=identity_unavailable` and the reason “Ekkert staðfært teikninganúmer er í
safninu; ekki er hægt að meta hvort tilvísunin vanti í safnið eða eigi sér stað
utan þess.” The `R-D2` `could_not_check` state and limitation are unchanged and
are a separate reason from `identity_low`; the R-D2 tests still pass.

### 6.4 The 15th earlier `foreign_typo`

The open 13 left (R-D1 13 → 0) and the blind false one left (i1-f07 1 → 0). The
15th is SET-A's `foreign_typo`: a 5-character project prefix one edit from the
collection prefix (`31031` for `21031`), which EV-7A adjudicated as a **real
drafting typo**. The phase says the 15-finding class has 0 confirmed real ones;
the project's own EV-7A record says otherwise. The gate intentionally retains
this true positive. Forcing it to leave would require weakening the 5-character
gate or suppressing the one real R-D1 find, which is not done. This is a
phase-acceptance contradiction, not an implementation defect; the reviewer
should adjudicate whether retaining the true positive is the desired outcome
(it is the safe engineering outcome).

### 6.5 Planted recall

`python snapshots\ev1\tools\ev5a_recall_matrix.py run --classes
C3_dead_cross_reference,C5_duplicate_extent_two_values`:

* C3 12/12 (R-D1), 3 infeasible `outside_region_diff` sites as before;
* C5 9/9 (R-I1);
* 21 planted, 21 caught expected, 0 caught other, 0 missed, 0 side-effect
  findings.

### 6.6 Tests

* New tests: 17 (13 R-D1/reference, 4 identity coverage/PDF).
* Focused gate (new/neighbouring tests, version pins, Phase 5H/5I): 241 passed;
  R-D2 documentary tests plus the coverage test: 26 passed.
* Full gate `python -m pytest tests -q`: **3,590 passed / 27 skipped / 18
  failed** in 814.7 s. The same 18 tests fail on a throw-away HEAD worktree
  (13 OCR-worker + 3 raster-stack environment failures, 2 Verkís fail-closed
  baselines); none involves an EV-11A file. They are the pre-existing
  environment/historical baselines, not regressions. The full gate was run
  before the final removal of the unused `_BODY_DATE_RE` alias; the focused
  reference suite passes after that removal.
* Desktop: `npm run typecheck` passes; `npm run test:layout` 147/147;
  `npm run test:analysis`, `test:analysis-copy` and `test:assistant-context`
  pass.
* Rust: `cargo test` 191 unit + 3 integration (1 ignored), all pass.
* Packaging: `workspace_paths.tests.ps1`, `release_publish.tests.ps1`,
  `qualification.tests.ps1` and `toolchain.tests.ps1` all pass.

## 7. NOT VERIFIED

* No independent adversarial review; this report is the implementer's own.
* No native GUI, WebView2 or installed-app run. Results uses the existing
  limitation renderer; the PDF/assistant strings are proved by tests and the
  contract projection, not by native Save As.
* The full gate was run in the system Python, not the isolated runner; the 18
  failures are environment-bound and reproduce on HEAD.
* The sealed intake-2 families were re-run only to prove the re-queue and to
  obtain pooled counts; no per-family sealed result exists.
* No installer, release, tag or installed-data change.

## 8. Limitations and reviewer notes

* The page-role definition is the existing production
  `classify_page_role(drawing_title)`. Pages with no persisted title default to
  “drawing”, so the drawing-page count can be slightly higher than the EV-8A
  title-label count (for `i2-f10`, 169 rather than 164). EV-9D remains the
  planned page-role fix.
* The identity-coverage state is a coverage statement, not a finding, review
  status, comparison or defect claim. It never says a sheet is missing or wrong.
* The 5-character floor is the measured minimum. A real 4-character project
  prefix typo would be external clean; no such adjudicated case exists, and the
  4-character measured cases are false positives.
* The phase's “all 15 earlier false” premise is contradicted by SET-A's real
  typo; the implementation retains it (section 6.4).
* The date guard drops every `dd.mm.yyyy`-shaped token, including a real code
  that happens to look like a date. The measured dropped rows are body
  date/stamp tokens; the private locator is available for reviewer inspection.
* `R-D1` with no collection identity now reports `insufficient_evidence`; it
  does not attempt to prove an external reference.
* Historical evidence (`snapshots/ev9`, `snapshots/ev10`) is unchanged.

## 9. Next

The queue entry is set to **AWAITING_REVIEW**. Do not begin EV-9B, EV-9D or any
other entry automatically. The reviewer should decide the SET-A true-positive
retention and inspect the private dropped-row locator if desired.
