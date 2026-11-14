# EV-9D-M — Page role for text documents, step 1 (read-only dev measurement)

## 1. Phase and goal

Measure on the dev corpus how often registers and specification books are classed as drawings by the production title rule, what those pages cost today, and whether a structural signal persisted in the page row separates them with zero drawing→text errors.

## 2. Files changed (path + reason) and files deliberately left untouched

New:

- `bim_review_engine/tools/page_role_probe.py` — read-only DEV probe. Opens every database with `mode=ro`, refuses a `data_dir` the supplied map does not name, computes the current-rule cross-tab, the text-page cost, the signal distributions/confusion matrices, and the whole-population census; writes only its JSON and per-page TSV. Counts only on stdout.
- `bim_review_engine/tests/test_page_role_probe.py` — 9 synthetic tests: read-only + byte determinism, map guard, current-rule cross-tab and cost, prose-signal separation, per-family census, no title text in the TSV, labels optional, no identifier/family literal, and no `bim_engine` module importing the tool.
- `snapshots/ev11/results_9d_m.json` — aggregate counts only (deterministic; SHA-256 `E76B4144CC8E6E307E03A2B766F527E87E6E3DACAD15FECB1A5FB2271486493C`, two runs byte-identical).
- `docs/deepseek/reports/EV-9D-M.md` — this report.

Edited (allowed):

- `docs/deepseek/QUEUE.md` — status cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`).
- `CHANGELOG.md` — one new entry.
- `TESTING.md` — one new row.

Deliberately untouched: every production engine, desktop, Rust, schema, rule, contract, report, PDF, assistant and version file; `analysis_coverage.py`, `dimension_annotations.py` and `storage.py` were read only. No existing snapshot was edited. `%LOCALAPPDATA%\Teikningayfirferd`, the installed application, MAIN/PILOT data, the USB installer, sealed families and the held-out family were not opened.

## 3. Behaviour

None: measurement only. Nothing user-visible, no finding, no rule, no contract, no report output, no schema and no version constant changed.

## 4. Verified (command + result for each check; counts)

Device: 17 dev roots named by `dev_pages.tsv`, 1,073 persisted pages, 101 labelled pages (83 `yes`, 15 `no` + 3 `register`; 18 text/non-drawing).

**Current rule on dev.** `classify_page_role` applied to the persisted `drawing_identities.drawing_title`:

| | schedule_or_notes | drawing |
|---|---|---|
| text (18) | 0 | 18 |
| drawing (83) | 0 | 83 |

Text pages classed `drawing`: **18 of 18**. Drawing pages wrongly called text: **0 of 83**. No labelled page's persisted title contains a schedule word.

**Cost of the 18 misclassified text pages** (persisted rows only):

- pages: 18
- `dimension_annotations` rows: **304** (7 pages carry annotations; five dense register pages carry 263 of the 304)
- `comparison_eligible = 1` rows: **0**
- `dimension_candidates` rows: **0**
- distinct findings citing them: **0** (no rule id)
- coverage: **9 of 18** satisfy the two conditions of the EV-11A `drawing_pages` numerator (not identity-not-applicable and role `drawing`); the other **9** are already identity-not-applicable and are not counted. Replicated from `analysis_run_completeness.identity_applicability/identity_status` plus the persisted title; `analysis_coverage` itself was not re-run.

**Signal distributions (labelled pages; min / median / max):**

| signal | text (18) | drawing (83) |
|---|---|---|
| chars per line | 8.971 / 13.189 / 64.873 | 2.234 / 11.100 / 43.224 |
| lines per block | 1.633 / 4.400 / 33.333 | 1.111 / 1.462 / 8.429 |
| text lines per page | 0 / 105 / 312 | 0 / 142 / 688 |
| chars per page | 0 / 2,073.5 / 4,087 | 0 / 1,375 / 14,264 |
| spans per page | 0 / 116 / 350 | 0 / 148 / 1,235 |
| image blocks | 0 / 0 / 162 | 0 / 2 / 280 |
| same-file signature fraction | 0.003 / 0.034 / 0.283 | 0.017 / 0.105 / 1.000 |
| annotation rows | 0 / 0 / 58 | 0 / 1 / 353 |

**Confusion matrices at the chosen dev threshold** (text captured of 18; drawing called text of 83; a 0-error threshold is preferred, otherwise the best-balanced point is shown and clearly does not qualify):

- `chars_per_line >= 49.379`: **3 / 0**, qualifies (structural).
- `lines_per_block >= 10.759`: **4 / 0**, qualifies (structural).
- union `chars_per_line >= 49.379 OR lines_per_block >= 10.759`: **7 / 0**, qualifies (structural).
- `annotations == 0 AND chars_per_line >= 41.735`: **4 / 0**, qualifies.
- `annotations == 0 AND lines >= 688`: 0 / 1 — no 0-error threshold exists.
- `lines_per_page >= 688`: 0 / 1 — none.
- `chars_per_page >= 14,264`: 0 / 1 — none.
- `spans_per_page >= 1,235`: 0 / 1 — none.
- same-file fraction `>= 1.0`: 0 / 9 — none.
- no persisted title AND `lines >= 447`: 0 / 1 — none.
- `annotation_rows <= 0`: 11 / 40 — none.

Only the two prose-density signals and their union reach the safety bar. The union's margins are thin (drawing maxima 43.224 and 8.429 against thresholds 49.379 and 10.759) and both thresholds were chosen from the dev separation itself, so they are fitted to dev, not validated.

**Whole-population census** (all 1,073 pages, no labels used) for the qualifying union rule:

| family | pages | called text | annotation rows on them | findings on them | numerator pages removed |
|---|---|---|---|---|---|
| i1-f01 | 407 | 160 | 110 | 0 | 4 |
| i1-f07 | 44 | 1 | 0 | 0 | 1 |
| i1-f08 | 68 | 2 | 83 | 0 | 2 |
| i2-f04 | 26 | 1 | 0 | 0 | 1 |
| all 13 other families | 528 | 0 | 0 | 0 | 0 |
| **pooled** | **1,073** | **164** | **193** | **0** | **8** |

The current title rule calls **0** pages of the whole population text, so its population cost is 0 annotation rows and 0 findings — it is effectively inert on dev.

**Tests and gates (each file in a fresh process):**

- `python -m pytest tests/test_page_role_probe.py -q` → **9 passed**.
- Neighbours: `tests/test_titleblock_shadow.py` → 70 passed; `tests/test_ev9f_identity_guard.py` → 16 passed; `tests/test_ev9e_identity_scope.py` → 8 passed.
- Byte determinism on dev: two runs, identical SHA-256 `E76B4144…493C`.
- `git status --short`: only `CHANGELOG.md`, `TESTING.md`, `docs/deepseek/QUEUE.md`, the two new source files, the snapshot and this report.

Not run: the full Python suite (the manual forbids it: a long single process can crash), desktop/Rust/packaging gates (no desktop/Rust code changed), native GUI.

## 5. Not verified / limitations / assumptions

- **Dev only, regression data.** Dev has 101 labelled pages (18 text); none of this is evidence of generalisation. Sealed families, the spent holdout and the private truth directory were never opened.
- **Thresholds are fitted to dev.** The union thresholds are the first observed values above the drawing maxima on these 101 pages. The margins are small; a blind set could move either value. No holdout was run.
- **The material pages are not separable.** The five dense register pages that own 263 of the 304 annotation rows have chars-per-line 11.6–15.0 and lines-per-block 4.4–4.5, inside the drawing range. No tested 0-error signal reaches them. The qualifying union removes only 41 of the 304 rows (two annotated pages) plus five annotation-free pages.
- **Cost is measured, not adjudicated.** "0 findings" is a persisted-row count on this dev data; it is not a statement that unnecessary comparison subjects can never produce a finding on another set.
- **Coverage replication.** The numerator count of 9/18 replicates the two conditions in `analysis_coverage.py` (not identity-not-applicable, `classify_page_role == "drawing"`); `analysis_coverage` was not executed. `identity_applicability` was read from the persisted completeness rows without re-deriving pass selection.
- **Unlabelled population.** The 164 pages the candidate rule would call text in the census are unlabelled; only the 101 labelled pages carry truth. The census sizes the effect, not its precision.
- **`same_file_fraction` signature** is a coarse bucket of persisted counters, not a visual comparison; it did not separate on dev.
- A few pages have zero native text lines (scanned books and drawings); no structural signal computed from persisted text counters can classify them.

## 6. Engineering-claim audit

None: measurement only; no new user-visible or report statement. Every count in this report rests on persisted rows: `pages` counters, `drawing_identities.drawing_title`, `dimension_annotations` / `dimension_candidates` rows scoped to the page's latest run, `finding_drawings`/`finding_evidence` joins, and `analysis_run_completeness` applicability. No claim of a defect, of generalisation, or of production validation is made.

## 7. Documentation updated (file + anchor phrase)

- `CHANGELOG.md` — new section `EV-9D-M - TEXT-DOCUMENT PAGE ROLE, DEV MEASUREMENT`, inserted above `EV-9E-R1`.
- `TESTING.md` — new table row `EV-9D-M text-document page role, dev measurement`, inserted after the EV-9F row (`results_9f_finish.json`).
- `docs/deepseek/QUEUE.md` — the EV-9D-M status cell.
- No AGENTS/ARCHITECTURE edit: the phase allows none and there is no production change.

## 8. Version/schema changes and pinned tests updated

None. No version constant, schema, rule, contract, report or assistant version changed; no pinned-test assertion was touched.

## 9. Observations and risks (including anything noticed outside scope)

- The production title rule has **zero recall** for the dev text class because the persisted titles are mostly empty or do not contain a schedule word; its safety direction is nevertheless perfect (0 drawing→text).
- The dominant dev cost is five dense register pages (263 annotation rows, 0 findings). They look structurally like drawings on the persisted counters, so the realistic defect is "register pages are annotated", not "register pages are compared into false findings".
- If the reviewer wants option (a) anyway, the weak rule is the prose-density union; a wiring phase would touch `bim_engine/dimension_annotations.py` (`classify_page_role` and its call site at `detect_dimension_annotations`), `bim_engine/analysis_coverage.py` (the drawing-page numerator query and role gate), the role test in `tests/test_general_annotation_comparison.py`, the Phase 5H/5I baselines, and the affected rule-set/index/coverage version constants. That is not recommended on this evidence: it removes 13 % of the annotation rows and none of the dominant pages.
- Outside scope, not measured here: the EV-8A blind-set register cost (a text register carrying thousands of annotations) is not re-measured in this phase; dev shows a smaller cost than that report suggested.

**Recommendation to the reviewer: (c) not separable on dev for the material cases.** A weak structural rule exists (the prose-density union, 7/18 text, 0/83 drawing, fitted to dev with thin margins), but it cannot reach the five dense register pages that own 263 of the 304 annotation rows, and the measured current cost is small (0 comparison-eligible rows, 0 candidate rows, 0 findings, 9 coverage-numerator pages). Do not start EV-9D wiring on this evidence; a structural signal that covers dense tables would need a different measurement (cell/table structure, not page-level text counters).

## 10. Confirmation

No production data was opened or written; `%LOCALAPPDATA%\Teikningayfirferd` was not touched. No held-out or sealed family was opened. No network, provider call, OCR, installer, build, commit, push or tag. No other queue entry was started. Test output, reports and the snapshot contain counts and family codes only; no title, drawing number, project name, file name or page text.

VERDICT: PASS — measurement complete (dev only; not independently reviewed).
