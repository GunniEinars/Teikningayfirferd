# CORE-CHECKPOINT-1 — Uncommitted AI, Results and Reporting Work Inventory

**Date:** 2026-11-03
**Status:** read-only inventory and qualification. No file was staged, committed,
reset, cleaned, stashed, checked out, pushed, tagged, packaged or distributed.
No installed data or provider path was touched.

**Scope:** preserve and qualify the existing uncommitted CORE-AI, CORE-RESULTS-9,
CORE-REPORTS-1 and CORE-Q8/Q9 work on top of the committed CORE-Q11/Q12 state,
then propose but do not execute a dependency-correct local checkpoint sequence.

**Evidence:** `snapshots/core_checkpoint_1/`.

---

## 1. Exact repository baseline

| Item | Value |
|---|---|
| Repository root | `<repo>` — the authoritative checkout confirmed by `git rev-parse --show-toplevel` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `49645247f4a4726968fff167f484dff89c61cfbf` |
| HEAD tree | `7365b331f43551cceffa914e3bbc4e872a28c472` |
| HEAD subject | `CORE-Q12: record cross-page grid-system correspondence` |
| HEAD committed at | `2026-11-03T01:48:29Z` |
| CORE-Q11 in history | `631148b` — record grid-axis engineering-review evidence |
| CORE-Q12 in history | `4964524` — record cross-page grid-system correspondence |
| Upstream | none configured on this branch |
| Tags at HEAD | none |
| Staged entries | **0** |
| Tracked modified | **26** |
| Untracked | **274** |
| Ignored | **14,083** |
| Pre-existing working-tree entries | **300** |
| Untracked bytes | 14,198,916 |
| Toolchain | Python 3.12.10, pytest 9.1.1, Node v24.12.0, npm 11.6.2, cargo 1.97.1 |

The branch and HEAD match the task report exactly. CORE-Q10 (`6a6af04`),
CORE-Q11 and CORE-Q12 are present. The working tree has no staged changes.

`repository-baseline.json` records the exact hashes of the filtered status list
and the tracked diff. `ignored-summary.json` groups the 14,083 ignored entries by
top-level directory and records the generated PDF/log evidence under
`snapshots/` that must not be removed by a clean operation. The inventory
excludes the checkpoint evidence directory itself so that the 300 pre-existing
entries remain the measured baseline.

### Operations not performed

`git add`, `git commit`, `git reset`, `git clean`, `git stash`, `git checkout`,
`git push`, `git tag`, package, install and distribute. The only writes are the
four evidence files, the inventory generator and this report under
`snapshots/core_checkpoint_1/` and the repository root.

---

## 2. Complete uncommitted-file ownership matrix

### 2.1 Tracked modifications (26)

Owner names below are inferred only from the report that introduced the change,
its test references and the file history. A shared file is listed with every
increment that actually contributes a hunk. Whitespace-only, BOM and erroneous
count edits are called out as unattributed/incorrect rather than assigned to a
feature.

| File | Role | Owning increment(s) | Hunk summary |
|---|---|---|---|
| `AGENTS.md` | documentation | CORE-AI-5, 6, 6R, 7, 8, RESULTS-9, REPORTS-1 | One status block per increment plus the `test:assistant-context` command. Additive. |
| `ARCHITECTURE.md` | documentation | CORE-AI-4, 6, 6R, 7, 8, REPORTS-1 | AI-4 contract-version correction; 12.2 selected-record/6R/7/8 paragraphs; §26 reports; two unattributed blank-line hunks. |
| `BUILD.md` | documentation | CORE-AI-6 | Staged-engine selected-record capability/context-version gate. |
| `CHANGELOG.md` | documentation | CORE-AI-5, 6, 6R, 7, 8, RESULTS-9, REPORTS-1 | One section per increment; BOM; one unattributed blank line; **two erroneous 15/15 edits** (DOC-1/DOC-2). |
| `README.md` | documentation | CORE-AI-4, 5, 6, 6R, 7, 8, RESULTS-9, REPORTS-1 | Documentation-map links, combined assistant product row, PDF product row, BOM. |
| `TESTING.md` | documentation | CORE-AI-5, 6, 6R, 7, 8, RESULTS-9, REPORTS-1 | AI-5 test-count correction; one row/section per increment; BOM. |
| `bim_review_engine/bim_engine/report_pdf.py` | production | REPORTS-1 | Current/stale separation, singular grammar, mojibake-safe labels, page pairing, evidence examples, `REPORT_VERSION` 1.5.8. |
| `bim_review_engine/bim_engine/review_assistant.py` | production | CORE-AI-6 | Selected-record context, validation, bounded answers, `ASSISTANT_VERSION` 1.2.0, context contract 1.0.0. |
| `bim_review_engine/bim_engine/review_contract.py` | production | REPORTS-1 | `CONTRACT_VERSION` 1.32.0 → 1.32.1 and corrected Icelandic source-freshness literals. |
| `bim_review_engine/tests/test_core_q7_comparison_relationship_truth.py` | test | REPORTS-1 | Contract-version assertion 1.32.0 → 1.32.1. |
| `bim_review_engine/tests/test_phase23_release_integration.py` | test | REPORTS-1 | Singular/plural `úreltur/úreltar` expectation. |
| `bim_review_engine/tests/test_stage4b_p1_provenance.py` | test | REPORTS-1 | Contract-version assertion 1.32.0 → 1.32.1. |
| `bim_review_engine/tests/test_wp6_review_assistant.py` | test | CORE-AI-6 | Assistant-version assertion 1.1.1 → 1.2.0. |
| `build_release.ps1` | build | CORE-AI-6 | Refuse a staged engine without `selected_record_context` / context version 1.0.0. |
| `desktop/bridge/bim_bridge.py` | production | CORE-AI-6 | `--context-json` parsing and forwarding. |
| `desktop/package.json` | build | CORE-AI-6 | Adds `test:assistant-context`. |
| `desktop/scripts/assistant_contract_test.mjs` | test | CORE-AI-6 | Transport/context contract assertions. |
| `desktop/scripts/assistant_state_test.mjs` | test | CORE-AI-6 | Context-key freshness assertions. |
| `desktop/scripts/layout_contract_test.mjs` | test | CORE-AI-6/6R, 7, 8 | Selection-handler regex (AI-6/6R), AI-7 reuse/explicit-load checks, AI-8 run guard checks. |
| `desktop/src-tauri/src/commands.rs` | production | CORE-AI-6 | Optional context, project/run refusal, bridge argument. |
| `desktop/src/api.ts` | production | CORE-AI-6 | Optional context on `askReview`. |
| `desktop/src/assistant_state.ts` | production | CORE-AI-6 | `contextKey` and `isAnswerContextCurrent`. |
| `desktop/src/i18n.ts` | production | CORE-AI-6, 7, 8 | Context labels; `loadPrompt`; `runChanged`. |
| `desktop/src/styles/components.css` | production | CORE-AI-6 | Selected comparison-row style. |
| `desktop/src/types.ts` | production | CORE-AI-6 | Typed context and answer context state. |
| `desktop/src/views/nidurstodur.ts` | production | CORE-AI-6, 6R, 7, 8 | Context selection/rendering, navigation validation, 6R state corrections, WeakMap projection reuse, explicit-load, run-identity guard. |

### 2.2 Untracked increments

`uncommitted-inventory.json` lists every path individually. Summary:

| Owner | Untracked files | Paths |
|---|---:|---|
| CORE-Q8 | 15 | report, 2 tests, `snapshots/core_q8/**` |
| CORE-Q9 | 9 | report, `snapshots/core_q9/**` |
| CORE-AI-1 | 24 | report, `snapshots/core_ai_1/**` |
| CORE-AI-2 | 27 | report, `snapshots/core_ai_2/**` |
| CORE-AI-3 | 30 | report, `snapshots/core_ai_3/**` |
| CORE-AI-4 | 7 | report, `snapshots/core_ai_4/**` |
| CORE-AI-5 | 16 | report, `snapshots/core_ai_5/**` |
| CORE-AI-6 | 8 | report, `snapshots/core_ai_6/**`, new engine test, `assistant_context.ts`, its test |
| CORE-AI-6R | 12 | report, `snapshots/core_ai_6r/**` |
| CORE-AI-7 | 13 | report, `snapshots/core_ai_7/**` |
| CORE-AI-8 | 16 | report, `snapshots/core_ai_8/**` |
| CORE-RESULTS-9 | 13 | report, `snapshots/core_results_9/**` |
| CORE-REPORTS-1 | 84 | report, `snapshots/core_reports_1/**`, new consistency test |

The 84 untracked REPORTS-1 paths include 13 rendered PNG sets, text output,
native export evidence, three isolated-suite summaries, three generator/probe
tools and a README. The ignored `*.pdf` and `*.log` outputs under
`snapshots/core_reports_1/` and the browser logs under `snapshots/core_ai_*`
remain on disk as local evidence but are not commit candidates under the
current `.gitignore`. They must not be removed by `git clean`.

### 2.3 Shared and unattributed changes

- Shared production files: `desktop/src/views/nidurstodur.ts`,
  `desktop/src/i18n.ts`, `desktop/scripts/layout_contract_test.mjs`.
- Shared documentation: `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`,
  `README.md`, `TESTING.md`.
- Unattributed/incorrect hunks: the two `15/15` edits in `CHANGELOG.md`, the
  BOM line-1 edits in `README.md`/`TESTING.md`/`CHANGELOG.md`, and the stray
  blank lines in `ARCHITECTURE.md`/`CHANGELOG.md`. No source history justifies
  assigning these to a feature.

### 2.4 Overlap with committed CORE-Q11/Q12

- **No production overlap.** No uncommitted change touches
  `bim_engine/grid_axes.py` or `bim_engine/grid_correspondence.py`.
- **No behavioural overlap.** The contract-version bump and report changes do
  not alter grid classification, correspondence or their admission rules.
- **Documentation overlap is textual only.** `ARCHITECTURE.md` has two
  whitespace-only edits adjacent to the committed CORE-Q12 section, and
  `CHANGELOG.md` has one whitespace-only edit after the CORE-Q11 entry.
- **One stale current-state claim.** `CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md`
  line 393 says CORE-Q8/Q9 artifacts “remain untracked”. That becomes false
  after the proposed Q8/Q9 checkpoints (DOC-5).
- **References are historical, not conflicting.** CORE-Q11/Q12 correctly cite
  the then-uncommitted CORE-AI/Results work as pre-existing state. Those
  statements do not need to be rewritten after the checkpoints.

---

## 3. Dependency and overlap analysis

| Increment | Depends on | Reason |
|---|---|---|
| CORE-Q8 | committed HEAD | Additive test/report/snapshot only. No production change. |
| CORE-Q9 | CORE-Q8 preservation | Additive report/snapshot only. Q10 wording must be updated once Q8/Q9 are committed. |
| CORE-AI-1 | CORE-Q8 | Reuses the 15/15 CORE-Q8 synthetic matrix. |
| CORE-AI-2 | CORE-AI-1, Q8, Q10 | Uses the preserved WP3/CORE-AI-1 benchmark and Q8 artifacts. |
| CORE-AI-3 | CORE-AI-2, Q10 | Uses the CORE-AI-2 benchmark definitions and Q9/Q10 grid evidence. |
| CORE-AI-4 | CORE-AI-1..3 | Source-verified baseline over the same Results/assistant architecture. |
| CORE-AI-5 | CORE-AI-4, Q8/Q9 | Evaluation over the preserved question set and evidence. |
| CORE-AI-6 | committed WP6/Q7 | Adds only selected-record context and navigation validation. |
| CORE-AI-6R | CORE-AI-6 | Fixes the AI-6 navigation-restore and selection-state regression. |
| CORE-AI-7 | CORE-AI-6R | Reuses the tested Results/assistant render path. |
| CORE-AI-8 | CORE-AI-7 | Adds the run-identity guard to the AI-7 projection cache. |
| CORE-RESULTS-9 | CORE-AI-6 | Uses the selected-record evidence answer and existing navigation. |
| CORE-REPORTS-1 | committed Q7 contract, RESULTS-9 fixture | Bumps contract 1.32.1 and reuses the synthetic production-pipeline fixture. |

`AI-6R` is folded into the AI-6 checkpoint rather than split: it is a correction
to the same uncommitted increment, and the combined state is the state that
passed the browser/navigation acceptance. Splitting it would create an
intermediate commit with a known navigation-restore regression.

The production track (AI-6/6R → AI-7 → AI-8 → RESULTS-9 → REPORTS-1) is
independent of the evaluation-evidence blockers in AI-2/AI-3. It can be
checkpointed first without creating a second source of truth.

---

## 4. Existing acceptance and review evidence

Distinguish **previous evidence** (recorded in the reports) from **tests rerun in
this increment** (section 5).

| Increment | Recorded evidence | Independent review status |
|---|---|---|
| CORE-Q8 | 15/15 synthetic matrix; 179 focused + 17 Q8 tests; 47/236 isolated files (partial, no full-suite claim); real 44-sheet funnel | not independently reviewed |
| CORE-Q9 | 390 tests grouped/isolated; 15/15 fixtures; 10/10 refusal controls; 44-sheet field-identical to Q8 | not independently reviewed |
| CORE-AI-1 | 225 focused tests; Q8 15/15; 10 real VLM tasks; 24-question mode A/B; sanitized DWG aliases | not independently reviewed |
| CORE-AI-2 | 12 synthetic cases; 28 WP3 variants; 10 real tasks; 24 Q&A; local-only models; no engineering gain | not independently reviewed; two snapshot files explicitly barred from commit |
| CORE-AI-3 | Qwen3.5-2B/4B synthetic, WP3, VLM and Q&A results; runtime/memory; NO-GO/DEFER | not independently reviewed; sanitization claim inconsistent (DOC-9) |
| CORE-AI-4 | source-verified Results/evidence/chat baseline; capability matrix; measured baselines | not independently reviewed |
| CORE-AI-5 | A/B/C on 24 fixed + 15 holdout; NO-GO for model-assisted chat; deterministic assistant retained | not independently reviewed |
| CORE-AI-6 | 21 new tests; real bridge subprocess; desktop contracts; Rust; 2799 passed/20 skipped/1 pre-existing socket failure | not independently reviewed |
| CORE-AI-6R | 4/4 navigation-restore cases; 12 Tauri/WebView2 journeys; 3 pre-existing `verkefni` harness failures | not independently reviewed |
| CORE-AI-7 | 7+7 → 0+1 projection calls; queue 8.116 s → 1.034 s; native cold ask 37.9 s → ~3.08 s | not independently reviewed |
| CORE-AI-8 | cache 9/9; six concurrent bridge children 2.51×; 417 writer commits/0 errors; native journeys 0 errors | not independently reviewed |
| CORE-RESULTS-9 | 8/8 native journeys on isolated synthetic production-pipeline fixture | verification-only; not independently reviewed |
| CORE-REPORTS-1 | 13 report variants; native Save As exports; both PDF kinds/templates | not independently reviewed |

CORE-Q11 and CORE-Q12 are committed and accepted for their bounded scope. Their
acceptance does not certify any of the uncommitted increments.

---

## 5. Focused regression results (rerun in this increment)

All commands ran against the combined working tree, with temporary/synthetic
fixtures only. No provider, network, OCR model, VLM, installer or installed data
was used.

| Suite | Result |
|---|---|
| Focused Python (AI-6, REPORTS-1, Q8, WP6, Q7, Stage 4B-P1, Phase 23, Q10, Q12, reporting/PDF) | **292 passed** in 176.85 s |
| CORE-Q11 package tests | **17 passed** in 0.19 s |
| Desktop typecheck | passed |
| Desktop layout contract | **131/131** |
| Desktop assistant / assistant-context / assistant-state / analysis / analysis-copy / localization / review-status / review-list / wizard / state | all passed |
| Frontend build | passed (Vite 8.3.4, 48 modules) |
| Rendered browser layout | **25 passed / 3 failed** — the 3 are the documented pre-existing `verkefni` closed-details harness cases at 1600×900, 1366×768 and 1180×720; all four navigation-restore cases passed |
| Rust | **170 unit passed, 1 ignored; 3 integration passed; 0 failed** |

The browser failures are not presented as a pass. They match the limitation
recorded by CORE-AI-6R/7/8. The HEAD-baseline reproduction was not rerun in this
increment; the prior reports record it.

**Not run:** complete single-process Python suite (the historical long-lived
CPython access violation is unchanged), a new Tauri/WebView2 CDP journey,
installed/frozen GUI, native Save As in the installed application, provider,
OCR/VLM, installer, release and production-data paths.

---

## 6. Proposed scoped commit sequence

The exact structured sequence, file sets, shared-hunk rules and blockers is in
`snapshots/core_checkpoint_1/commit-plan.json`. The recommended order is:

| # | Checkpoint | Status |
|---|---|---|
| C0 | Documentation truth: restore 13/13, remove BOM, drop stray whitespace | ready |
| C1 | CORE-Q8 evidence + tests | ready |
| C2 | CORE-Q9 evidence + Q10 current-state wording | ready |
| C3 | CORE-AI-1 evaluation evidence | ready |
| C4 | CORE-AI-6 + CORE-AI-6R production/context/browser correction | ready |
| C5 | CORE-AI-7 Results responsiveness | ready |
| C6 | CORE-AI-8 run-identity guard + concurrency qualification | ready |
| C7 | CORE-RESULTS-9 verification evidence | ready |
| C8 | CORE-REPORTS-1 report truth + native export | ready |
| C9 | CORE-AI-2 evaluation evidence | **blocked — sanitization** |
| C10 | CORE-AI-3 evaluation evidence | **blocked — sanitization** |
| C11 | CORE-AI-4 integration baseline | blocked by C9/C10 |
| C12 | CORE-AI-5 tool-augmented evaluation | blocked by C11 |
| C13 | Documentation index completion for AI-1..5 / Q8/Q9 / Q10..Q12 | after C1–C12 |

The production checkpoints C1–C8 are independent of the C9–C12 evidence
blockers. They should not be delayed by an evaluation-report sanitization
exercise.

### Why this order

- C0 prevents the erroneous `15/15` counts, BOMs and whitespace from being
  swept into a feature checkpoint.
- Q8 before AI-1 because AI-1 cites the Q8 synthetic matrix.
- AI-6/6R before AI-7/8 because both later increments modify the same Results
  projection code and assume the AI-6 context/navigation state.
- RESULTS-9 after AI-8 because its native journeys use the contextual evidence
  answer and the final Results state.
- REPORTS-1 after RESULTS-9 because its probe reuses the RESULTS-9 fixture.
  Its 1.32.1 contract bump must precede the deferred AI-4 ARCHITECTURE
  contract-version hunk.
- AI-2/AI-3/AI-4/AI-5 remain chronological but blocked until their evidence is
  safe to commit.

---

## 7. Per-commit file list and shared-hunk handling

`commit-plan.json` is authoritative. Summary:

- **C1 CORE-Q8**: 15 paths (report, two tests, `snapshots/core_q8/**`). No shared
  files. No production source.
- **C2 CORE-Q9**: 9 paths (report, `snapshots/core_q9/**`) plus the single
  `CORE_Q10...` line-393 wording hunk.
- **C3 CORE-AI-1**: 24 paths (report, `snapshots/core_ai_1/**`).
- **C4 CORE-AI-6 + 6R**: 33 paths. Non-shared production/test/evidence paths are
  enumerated in the plan. Shared hunks are limited to the AI-6/6R paragraphs in
  `AGENTS.md`, the 12.2 section in `ARCHITECTURE.md`, the AI-6/6R links in
  `README.md`, the AI-6/6R rows/section in `TESTING.md`, the AI-6/6R sections in
  `CHANGELOG.md`, the context strings in `i18n.ts`, the context/6R hunks in
  `nidurstodur.ts`, and the selection-handler regex in `layout_contract_test.mjs`.
  The AI-7 WeakMap/explicit-load and AI-8 guard hunks in the same files stay
  unstaged.
- **C5 CORE-AI-7**: 13 paths plus the AI-7 hunks in `nidurstodur.ts`, the
  `loadPrompt` string, the AI-7 layout checks and the AI-7 documentation
  blocks. `projectionRunIsCurrent` and `runChanged` stay unstaged.
- **C6 CORE-AI-8**: 16 paths plus the run-guard hunks in `nidurstodur.ts`, the
  `runChanged` string, the AI-8 layout checks and the AI-8 documentation blocks.
- **C7 RESULTS-9**: 13 paths plus the RESULTS-9 documentation blocks and the
  combined assistant product row (safe only after C4–C6).
- **C8 REPORTS-1**: 89 paths, including 84 untracked evidence files, the report
  builder, contract version, four test files and the report documentation
  blocks. This is the only checkpoint that changes `CONTRACT_VERSION`.
- **C9/C10 AI-2/AI-3**: full owner sets only after sanitization.
- **C11 AI-4**: 7 paths plus the README link and the ARCHITECTURE
  contract-version correction (now consistent with C8).
- **C12 AI-5**: 16 paths plus the AI-5 AGENTS/README/TESTING/CHANGELOG hunks.
- **C13 documentation index**: new short entries/links only; no source, tests or
  evidence changes.

**Never stage whole shared files.** In particular:

- `nidurstodur.ts` contains four increments and must be staged hunk-by-hunk.
- `i18n.ts` contains three increments at three separate key locations.
- `layout_contract_test.mjs` contains three separate test blocks.
- `README.md`, `TESTING.md`, `AGENTS.md`, `ARCHITECTURE.md` and `CHANGELOG.md`
  contain multiple increment blocks plus the unattributed edits.

The combined tree is tested. An intermediate commit tree has not been executed
in this read-only increment; each checkpoint must be verified from a clean
checkout of the staged tree before it is committed.

---

## 8. Outstanding genuine blockers

1. **CORE-AI-2 evidence confidentiality (blocker).**
   `snapshots/core_ai_2/benchmark_manifest.json` and
   `task_selection_analysis.json` carry local crop paths and sheet-derived
   identifiers. The CORE-AI-2 report explicitly says these local-only rows must
   not be committed. The AI-2 checkpoint is blocked until they are sanitized or
   an explicit owner decision keeps them outside Git.
2. **CORE-AI-3 sanitization inconsistency (blocker).**
   The snapshot README claims DWG-xxx aliases and placeholder paths, but four
   JSON files contain `c50137` case IDs and the README contains a local absolute
   path. The AI-3 checkpoint is blocked until the claim and files agree.
3. **Documentation truth defects (must fix before C0).**
   The two `15/15` edits in `CHANGELOG.md` contradict 13-comparison evidence;
   the BOMs and stray blank lines are unintended.
4. **Release-boundary verification remains open, as already documented.**
   Installed/frozen GUI, native Save As and a new installed stop/resume journey
   are not verified on this working tree. These are release gates, not
   source-checkpoint blockers.
5. **Three pre-existing browser-harness failures remain.**
   The `verkefni` closed-details audit is a test-harness visibility defect, not
   an application or CORE-AI regression, and was not modified.
6. **No independent adversarial review of the uncommitted slices.**
   CORE-Q11/Q12 acceptance does not transfer to AI/Results/Reports work.
7. **Full-suite and native-runtime claims remain limited.**
   The single-process Python suite was not run; the historical long-lived
   CPython access violation is unchanged. CORE-Q8 explicitly records a partial
   47/236 isolated run, not a full-suite pass.
8. **AI-1..4/Q8/Q9 canonical index gaps.**
   The reports/tests are absent from `AGENTS.md`, `CHANGELOG.md`, `TESTING.md`
   and the `README.md` map (DOC-6/DOC-7). This is a documentation-gate issue, not
   a runtime defect.

---

## 9. Documentation consistency assessment

Full detail and line references: `snapshots/core_checkpoint_1/docs-consistency.json`.

**Confirmed current defects:**

- `CHANGELOG.md` line 491: “all 13 comparisons … 15/15 observation view keys”.
  Restore `13/13`.
- `CHANGELOG.md` line 1012: “Causes: G … 15/15”. Restore `13/13`.
- `README.md`, `TESTING.md`, `CHANGELOG.md` line 1: unintended UTF-8 BOM.
- `ARCHITECTURE.md` ~455/~549 and `CHANGELOG.md` ~123: stray blank lines.
- `CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md` line 393: “remain untracked”
  becomes false after C1/C2.

**Documentation gaps:**

- `README.md` map omits CORE-AI-1/2/3, CORE-Q8/Q9 and the committed
  CORE-Q10/Q11/Q12 records.
- `AGENTS.md`/`CHANGELOG.md` have no CORE-AI-1..4 or CORE-Q8/Q9 entries.
- `TESTING.md` has no CORE-Q8 test row or CORE-Q9 evidence note.
- AI-2/AI-3 evidence claims and contents disagree (DOC-8/DOC-9).

**No change required:**

- CORE-Q11/Q12 behavioural statements are current and consistent.
- CORE-Q7/Q8/Q9 historical `CONTRACT_VERSION 1.32.0` records should remain
  historical; only canonical current-state documents and the Q7 test assertion
  move to 1.32.1.
- CORE-AI-4's “Tracked diff: none” is a historical snapshot statement; the AI-5
  report already records the actual start state.

No broad rewrite is proposed. The corrections are line-level.

---

## 10. Preserved working-tree verification

After all inspection, tests and evidence generation:

- The pre-existing 300-entry status list is unchanged when the checkpoint
  evidence directory is excluded.
- `git diff` raw-byte hash is
  `E220ADABD11A849E87964D371446956AFE675F592A71125518BA00CD4D48C3F1`.
  The pre-existing status list is identical to the inventory capture; no tracked
  file was edited by this inventory.
- Staged entries remain **0**.
- No production source, test or documentation file was modified by this
  inventory. The only new paths are this report and
  `snapshots/core_checkpoint_1/**`.
- No installed data, `DEMO21`, production database, provider or network path was
  touched.
- The frontend build refreshed only the ignored `desktop/dist/` output.

The checkpoint evidence itself is additive and excluded from the inventory
counts so that the recorded baseline remains the 300 pre-existing entries.

---

## 11. One bounded next recommendation

**Authorize only a checkpoint-execution slice that performs C0 and then C1–C8,
stopping before CORE-AI-2.** C0 corrects the four documentation-truth defects;
C1–C8 preserve the tested CORE-Q8/Q9 evidence, the CORE-AI-6/6R/7/8 production
work, CORE-RESULTS-9 and CORE-REPORTS-1 in dependency order. Do not begin
CORE-Q13, do not commit the AI-2/AI-3 evidence until it is sanitized, and do not
treat the source checkpoints as an installed-release acceptance.

---

## Status distinctions

**PROVEN (observed directly):** the branch/HEAD/tree, the 26 modified and 274
untracked paths, the Q11/Q12 commits, the shared-file hunk ownership, the
documentation defects, and the focused regression outcomes.

**IMPLEMENTED (by this increment):** the sanitized inventory evidence and this
report. No application feature, source, test, schema, provider, installer or
release was implemented.

**VERIFIED (actually exercised):** 292 focused Python tests, 17 Q11 package
tests, desktop typecheck and 131/131 layout checks, all desktop contract scripts,
the frontend build, 25/28 rendered browser cases, and Rust 170 unit + 3
integration tests.

**NOT VERIFIED:** complete single-process Python suite, a new Tauri/WebView2
journey, installed/frozen GUI, native Save As, installed stop/resume, independent
adversarial review of the uncommitted slices, and any AI-2/AI-3 sanitization.

**LIMITATIONS:** the three known `verkefni` browser-harness failures, the
ignored generated PDF/log evidence, the historical AI-4 snapshot statement, and
the fact that intermediate commit trees were not executed in this read-only
increment.

**Verdict:** CHECKPOINT INVENTORY COMPLETE — READY FOR SCOPED CHECKPOINT
EXECUTION (C0–C8); CORE-AI-2/CORE-AI-3 CHECKPOINTS BLOCKED ON EVIDENCE
SANITIZATION.
