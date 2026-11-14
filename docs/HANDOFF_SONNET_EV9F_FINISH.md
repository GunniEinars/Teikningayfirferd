# Handoff: finish EV-9F (identity guard) and continue the product plan

Paste everything below the line into a new session opened in the repository root
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`, branch
`review/stage3-source-freeze-2026-10-23`). The repository, `AGENTS.md` and
`docs/HANDOFF_FABLE_5_2_PRODUCT_STATE_2026-11-14.md` win over this text.

---

You are continuing work on Teikningayfirferð as the sole coder and reviewer (the DeepSeek queue
loop is retired; do not write phase files). Read first: `AGENTS.md` (rules, non-negotiable),
`docs/HANDOFF_FABLE_5_2_PRODUCT_STATE_2026-11-14.md` (mandate and definition of done),
`docs/EV-9C-H_SEALED_PROTOCOL.md` (the sealed test and its result), the top two entries of
`CHANGELOG.md`. Verify with `git status` and `git log --oneline -8` before doing anything.

## State you inherit (2026-11-14)

1. **Guard reader 1.2.2** (`bim_engine/titleblock_shadow.py`): committed, reviewed, frozen. Do not
   change it. Its sealed one-shot test is done: **NUMBER PASS** (8 of 10 wrong engine sheet numbers
   silenced, 23 of 23 correct kept), **PROJECT FAIL**. Project recovery must NOT be wired or tuned;
   the sealed families and the 46 holdout pages are spent; never tune on them.
2. **EV-9F number guard wired into production** (last commit): `bim_engine/identity_guard.py`,
   hook in `indexing.py`, effective view used by `reconcile.py`, `detection.py`, `bulk_review.py`,
   `duplicate_submission.py`, `drawing_set_review.py`; coverage 1.30.0, contract 1.67.0,
   `INDEX_RULE_VERSION` 2.9.22. Parity with the frozen reader and a 37-root findings census are
   clean (`snapshots/ev11/results_9f_census.json`). It was committed **before the full gates
   were re-run after the last review fixes** — that is your first job.

## Do these, in order

**A. Gates (treat any new failure as yours; never weaken a test).**
`cd bim_review_engine; python tools/run_suite_isolated.py --json <temp>.json` (about 18 minutes;
run it in the background). Expected: 298+ files, only the 18 named baseline failures in exactly
three files (`test_construction_review_27_raster_apparatus.py` 3,
`test_construction_review_29_ocr_timeout.py` 13, `test_real_drawing_verkis_regression.py` 2).
Note from the last session: a single-process run of the whole tree at commit de7e68f gave 3,672 passed / 27 skipped / 19 failed = the 18 named baselines plus `tests/test_phase7_benchmark.py::test_concurrency_is_deterministic_and_faster` (a wall-clock speed-up ratio, 1.1x measured vs 1.3x required; it passed in both isolated-runner runs earlier the same day and touches no code changed by EV-9F). Re-run it on an idle machine; if it still fails, investigate it as timing, do not weaken it.
Then `cd desktop; npm run typecheck; npm run test:layout; npm run test:analysis; npm run
test:analysis-copy; npm run test:assistant-context`, `cargo test` in `desktop/src-tauri` with
`C:\msys64\mingw64\bin` on PATH (191 unit + 3 integration), and the four packaging guards **from
PowerShell, not Git Bash** (Git Bash mangles the `ð` in the path and prints false errors). If a
pinned-hash test fails for a file you legitimately changed, update the single hash byte-exactly in
`snapshots/phase5h/phase5h-baseline-manifest.json` and then the manifest's hash in
`snapshots/phase5i/phase5i-integrity.json` (never with `sed -i`; it rewrites line endings).

**B. Finish the EV-9F documentation** (documentation is a completion gate): add an
`ARCHITECTURE.md` subsection (after "2a-7i"), a `TESTING.md` row (before the EV-9C-G-G row), a
`README.md` note next to the EV-11A item (what the guard does, the sealed result incl. PROJECT
FAIL, the engine's own unseen-data accuracy: sheet number right on 23 of 58 scored pages), update
the EV-9C-H / EV-9F rows and add a log line in `docs/deepseek/QUEUE.md`, then remove the "GATES
NOT YET COMPLETE / PENDING" wording from the EV-9F entries in `CHANGELOG.md` and `AGENTS.md` and
state the measured gate numbers. Keep history; add successor notes instead of rewriting.

**C. Close the remaining EV-9F items** (each small; test each):
 1. Re-queue proof: on a **copy** of a preserved indexed root (never the originals under
    `%TEMP%\kilo\ev8a`, `ev10b` or the truth directory, never `%LOCALAPPDATA%\Teikningayfirferd`),
    run the index and confirm pages re-queue under 2.9.22 and complete; record counts only.
 2. Decide, with a census on copies (`python -m tools.identity_guard_census MAP WORKDIR`; rule:
    roots where the guard is silent must stay identical), whether to route the remaining raw-number
    readers through `identity_guard.effective_identity`: `native_dimension_comparison.py` (~2124,
    1831), `grid_correspondence.py` (~504), `view_references.py` (~2413, 213),
    `project_property_consistency.py` (~338). Convert only where it is a pairing/identity decision;
    leave display labels; document what stays raw as a known limit.
 3. A partially indexed run keeps a stale annotation until the set completes; either document it
    in `ARCHITECTURE.md` as a limit or clear the guard entries when `remaining > 0`. Add a test.
 4. Get one fresh independent adversarial review (subagent) of the final EV-9F diff, fix confirmed
    defects, re-run the affected tests, commit with explicit paths only (never `git add -A`), push.

**D. Then continue the mandate's definition of done** (section 5 of the Fable handoff), in this
order unless evidence says otherwise: (1) re-measure planted-error recall / blindness / noise now
that identity is guarded; (2) EV-9E scoping of R-E1/R-H1 by project (the sealed result shows sheet
number recall on unfamiliar title blocks is only ~40 %, so do not build on identity alone);
(3) EV-9D page role for text documents; (4) fix or formally retire the 18 baseline failures;
(5) release engineering — **build nothing without the owner's explicit authorisation**.

## Rules that bite most often

* Never touch installed data, `%LOCALAPPDATA%\Teikningayfirferd`, or the DEMO21 projects.
* Private truth data lives in `C:\Users\goe\Build\drawing-corpus\truth\` and is never committed;
  only counts, hashes and rule ids go into the repo. Never open or run anything in place on a
  truth/dev/sealed data root that writes; work on copies.
* New unseen data is required before any further title-block reader change (owner-supplied sets in
  `drawing-corpus\intake-2-owner\`, which does not exist yet; ask the owner).
* Report in plain short language, separating proven / implemented / verified / not verified.
* Owner-only decisions (ask, do not decide): production release build and installation, isolated
  Windows test environment, code signing, unseen drawings, technician pilot, any cloud use.
