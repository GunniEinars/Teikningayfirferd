# RELEASE P0 — SOURCE BASELINE AND CHECKPOINT PRESERVATION

**Date:** 2026-11-03
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Starting HEAD:** `49645247f4a4726968fff167f484dff89c61cfbf`
**Ending HEAD:** `9565d51b18ad440a4782e75dd14a1933c5b70e06`
**Ending tree:** `8461a287bb88a9bd7bd6f356757c8780edb6fddc`
**Push / tag / package / install:** none

---

## 1. Verified starting state

The starting state matched `CORE_CHECKPOINT_1_UNCOMMITTED_WORK_INVENTORY.md`:

- 0 staged entries
- 26 modified tracked files
- 274 untracked paths
- CORE-Q10/Q11/Q12 committed

No file was reset, cleaned, stashed or checked out. Installed data
(`%LOCALAPPDATA%\Teikningayfirferd`), `DEMO21` and all production databases were
not touched.

## 2. Executed checkpoints

| Order | Commit | Content |
|---|---|---|
| C0 | (no commit) | Working-tree truth corrections only: restore `13/13` at the two erroneous `15/15` CHANGELOG lines, remove the UTF-8 BOM from `README.md`/`TESTING.md`/`CHANGELOG.md`, drop the stray blank-line hunks in `ARCHITECTURE.md`/`CHANGELOG.md`. Every correction restores the pre-existing HEAD content, so no non-empty C0 commit exists. |
| C1 | `f015110` | CORE-Q8 report, tests and `snapshots/core_q8/` (15 paths) |
| C2 | `042c21e` | CORE-Q9 report and `snapshots/core_q9/` plus the Q10 current-state wording correction (10 paths) |
| C3 | `90d8598` | CORE-AI-1 report and `snapshots/core_ai_1/` (24 paths) |
| C4 | `f62c091` | All 26 tracked production/build/test/documentation modifications: CORE-AI-6/6R, CORE-AI-7, CORE-AI-8, CORE-RESULTS-9 documentation and CORE-REPORTS-1 source |
| C4b | `5b8a492` | The four additive source/test modules that `git add -u` cannot see: `test_core_ai_6_context_assistant.py`, `test_core_reports_1_consistency.py`, `desktop/src/assistant_context.ts`, `desktop/scripts/assistant_context_test.mjs` |
| C5 | `b5083eb` | CORE-AI-6 + CORE-AI-6R reports and snapshots (17 paths) |
| C6 | `b6acdcb` | CORE-AI-7 report and snapshot |
| C7 | `9126f7d` | CORE-AI-8 report and snapshot |
| C8 | `3b41cc4` | CORE-RESULTS-9 report and snapshot (13 paths) |
| C9 | `1b2edbb` | CORE-REPORTS-1 report and snapshot (83 paths; ignored generated PDFs excluded) |
| C10 | `17fa20e` | CORE-CHECKPOINT-1 inventory and its sanitized evidence |
| C11 | `119d805` | CORE-AI-4 baseline report and snapshot (7 paths) |
| C12 | `de57d7f` | CORE-AI-5 qualification report and snapshot (16 paths) |
| C13 | `9565d51` | Bounded documentation index for CORE-Q8/Q9 and CORE-AI-1 |

`git status` after C13 reports **0 modified tracked files**. The only remaining
untracked paths are the CORE-AI-2 (26 files) and CORE-AI-3 (29 files) evidence
sets plus their two root reports.

## 3. Deviations from the proposed C0–C8 sequence

These are disclosed rather than hidden:

1. **C0 has no commit.** Its corrections are pure reverts to HEAD content; the
   only effect is that later checkpoints no longer stage the unintended edits.
2. **C4 merges the CORE-AI-6/6R/7/8, RESULTS-9 and REPORTS-1 source work into one
   commit.** The three shared frontend files (`nidurstodur.ts`, `i18n.ts`,
   `layout_contract_test.mjs`) and the shared Markdown files contain hunks from
   several increments. Hunk-level splitting would have produced intermediate
   states that were never executed, and the delivery program explicitly forbids
   turning preservation into a Git-history restructuring exercise. The final
   tree is the tested tree; per-increment evidence is preserved in the following
   commits.
3. **`f62c091` alone is not self-contained** because four untracked source/test
   modules were added in `5b8a492`. The current HEAD is self-contained and was
   the tree used for the regressions below.
4. **CORE-AI-4 and CORE-AI-5 evidence is committed** even though the plan
   ordered it after the blocked CORE-AI-2/3. Both sets passed the sensitive-text
   scan (no client drawing identifiers or absolute paths in the AI-4 set; the
   AI-5 hits are `DWG-###` aliases and a truncated model token). The Committed
   canonical documents already referenced these reports, so committing them
   removes broken references without importing CORE-AI-2/3 source data.
5. **CORE-AI-2 and CORE-AI-3 remain untracked** exactly as the inventory
   requires. They were not sanitized, edited or removed.

## 4. Confidentiality scan

Scanned every committed evidence directory for `C:\Users`, `c50137`, `c50138`,
`17184` and `C50.`:

- CORE-Q8, CORE-Q9, CORE-AI-6, CORE-AI-8: clean.
- CORE-AI-1: three tooling defaults contain the local `C:\Users\goe\...\Temp`
  path. These are tool defaults, not drawing content; they are committed as
  evidence and disclose no client material.
- CORE-RESULTS-9 / CORE-REPORTS-1: only synthetic fixture identifiers
  (`C50.900`–`C50.923`, `alpha-source.pdf`) and disposable temp paths.
- Generated report PDFs under `snapshots/core_reports_1/` remain ignored by
  `.gitignore`; they were not staged. No production database, drawing, review
  ledger or installed data was staged.

## 5. Regression evidence at the final HEAD

| Suite | Result |
|---|---|
| CORE-Q8 tests | 17 passed |
| CORE-Q10/Q12 grid tests | 112 passed |
| Focused assistant/report/Q7 Python suites | 151 passed |
| Desktop typecheck | passed |
| Desktop layout contract | 131/131 |
| Desktop assistant, assistant-context, assistant-state contracts | passed |

The complete single-process Python suite was **not** run (the historical
long-lived CPython access violation is unchanged). Rust, rendered browser and
installed-GUI runs are covered in Phase 3.

## 6. Repository state

- Tracked working tree: clean.
- Untracked: CORE-AI-2/AI-3 evidence only (blocked on sanitization, preserved
  locally).
- Branch unchanged; no remote configured; no push or tag.

## 7. Decision

**PHASE 0 COMPLETE — SOURCE BASELINE PRESERVED AND REPRODUCIBLE.**

The release source baseline is the final HEAD above. CORE-AI-2/AI-3 remain
local-only blockers for their own evidence checkpoints and do not block the
production installer, because their required runtime dependencies (the
deterministic engine and the existing assistant) are already present.
