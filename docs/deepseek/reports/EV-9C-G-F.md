# EV-9C-G-F — guard reader fix pass: project gate and one frozen default

Status: **AWAITING_REVIEW** (uncommitted, unreleased, not independently reviewed).
Phase: `docs/deepseek/phases/EV-9C-G-F_guard_fix.md`.
Reader: `bim_engine/titleblock_shadow.py`, `TITLEBLOCK_SHADOW_VERSION` **1.2.1**.
Tool: `tools/titleblock_shadow.py` (`--mode shadow|composed|guard`; guard default
variant `engine_constants_only`, `GuardOptions()` is that same default).

Privacy: this report gives counts, state names, reason codes and family codes
only. No drawing number, drawing title, project number, file name or page
content is reproduced. Only `truth\dev_export\` and the data roots the dev map
names were read; the 46 holdout pages and their labels were never opened.

## 1. Phase and goal

Fix the two EV-9C-G review defects in the inert guard reader: restore the
shadow-read sheet number as drawing evidence for the **project** gate so no
baseline-correct project is lost, and make `GuardOptions()` the single frozen
default the DEV tool uses — on dev regression data only.

## 2. Files changed, and files deliberately left untouched

Changed:

* `bim_review_engine/bim_engine/titleblock_shadow.py` — `TITLEBLOCK_SHADOW_VERSION`
  1.2.1; `GuardOptions.shadow_constants` default `False`; the guard drawing gate
  is now `engine number OR shadow-read number OR drawing-number/drawing-label
  cell`. `shadow` and `composed` code paths untouched.
* `bim_review_engine/tools/titleblock_shadow.py` — `GUARD_VARIANTS` re-expressed
  against the new default (`engine_constants_only` = `GuardOptions()`,
  `engine_plus_shadow_constants`/`full` = explicit `shadow_constants=True`);
  `GUARD_DEFAULT_VARIANT` unchanged.
* `bim_review_engine/tests/test_titleblock_shadow.py` — 5 new synthetic tests
  (61 total) and the one ablation test that assumed the old module default
  updated to pass the option explicitly.
* `snapshots/ev11/results_9c.json` — appended `guard_ev9cg_f` (conditions,
  conversions, ablation, never-worse counts, hashes, context, gates; counts
  only). Existing sections unchanged.
* `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md` (§2a-7h), `AGENTS.md`
  (one line under "Latest slice state").
* This report; the EV-9C-G-F queue status cell only.

Deliberately untouched: all production rule/bridge/scheduler/persistence code,
the shared label lexicon and profiles, the desktop/TypeScript/Rust code, the
schema and every production version constant, `snapshots/ev9/`,
`snapshots/ev10/`, `snapshots/ev11/truth_11x_summary.json`,
`snapshots/ev11/results_9c_holdout.json`, the EV-9C-G report and phase file, and
every other queue entry. The census was not re-run: no census counter can move,
because every one of them keys on pages that carry an engine number, and for
those pages the drawing gate was and is true; the gate change affects only
project emission on pages without an engine number. The phase says to re-run the
census only if a number changed.

## 3. Behaviour

None: measurement only. The reader remains inert (no production import, no
finding, no UI, no contract/PDF/assistant change, writes nothing).

## 4. Verified

All runs from the repository root unless stated; commands are those of the phase.

**Focused tests.** `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`
→ **61 passed** (56 prior + 5 new). New tests: the module default equals the
tool variant (`GuardOptions() == GUARD_VARIANTS[GUARD_DEFAULT_VARIANT]`,
`_guard_options(GUARD_DEFAULT_VARIANT) == GuardOptions()`, `full` reachable only
explicitly); a correct engine project survives with shadow-number evidence, with
a number label but no readable number, and when the engine number is rejected; a
never-worse-than-the-engine invariant over every field (title/revision exact
engine bytes, number only the engine's or silent, project only the engine's,
silent, or a shadow recovery), with the non-drawing page still silent. The
existing literal/import-isolation tests still pass.

**Project gate, before → after (dev, 83 drawing pages, whole-file context).**
Rows differing between the two runs: number 0, title 0, revision 0, **project
5**.

| Project state (truth-scored) | before | after |
|---|---:|---:|
| correct | 40 | **45** |
| wrong | 0 | **0** |
| ok-absent (truth absent, emitted nothing) | 22 | 22 |
| silent (truth present, emitted nothing) | 21 | 16 |

Conversions before → after: `correct->correct` 40, `ok_absent->ok_absent` 22,
**`silent->correct` 5**, `silent->silent` 16. No `correct->silent`,
`correct->wrong` or `wrong->*` row. Against the baseline (the unchanged engine):
`correct->correct` 24, `silent->correct` 21, `false_positive->ok_absent` 3,
`ok_absent->ok_absent` 19, `silent->silent` 15, `wrong->silent` 1 — i.e. the five
`correct->silent` conversions the review found are gone.

**DEV conditions** (`score_dev.py --baseline baseline_dev_predictions.tsv`, 83
drawing pages):

| Condition | Required | Measured | Result |
|---|---|---|---|
| number correct | exactly 37 | **37** | pass |
| number wrong | <= 2 | **0** | pass |
| silent->wrong / correct->wrong | 0 / 0 | **0 / 0** | pass |
| family losing a baseline-correct number | none | **none** | pass |
| title vs baseline | byte-identical | **0 rows differ** | pass |
| revision vs baseline | byte-identical | **0 rows differ** | pass |
| project correct | >= 45 | **45** | pass |
| project wrong / correct->wrong / correct->silent | 0 / 0 / 0 | **0 / 0 / 0** | pass |
| non-drawing pages with number or project | 0 | **0** (of 18) | pass |
| determinism | 2 runs byte-identical | **equal SHA-256** | pass |
| whole-file vs map-only | agree | **0 differing rows** (101 pages; 10 fully mapped) | pass |
| composed/shadow vs EV-9C-F | byte-identical | **hashes equal** | pass |

Number conversions: 37 `correct->correct`, 17 `wrong->silent`, 29 `silent->silent`.
Title: 11 correct / 3 wrong (the engine's own) / 69 silent. Revision: 25 correct
/ 1 wrong / 3 false positive / 36 ok-absent / 17 silent / 1 unscored — both
identical to the baseline.

**Non-drawing pages.** 0 of 18 emits a number or project. The new gate term fires
only when the shadow reader itself admitted a sheet number; on dev, 0 of the 18
non-drawing pages has a shadow number, and a shadow number requires a selected
title block carrying an admitted identifier (the shadow's own non-drawing gate),
so the gate cannot keep a project on such a page without the shadow also treating
it as a drawing sheet. That is an argument from the reader's own rules, not a
proof for every possible register page.

**Hashes (SHA-256).** Guard after the fix
`9F9748ACD196C9F1695CBFD8D6E6D40C0A04DFD8B50F7E2C9EB4717CCCA370AD`; a second
run and the map-only run are byte-identical to it. Guard before the fix
`11F655CEF997033C7CAB66685027010173D45682A56993C14BA60D3CD8DA5E2B` (equals the
stored EV-9C-G output and the record of the review session's `guard` run).
Composed
`494A049021188EE1D0AB4F85613461E688ECCF99B8C5A91FD0090507B6646349` and shadow
`2E077CD7F3A92216C4CBC34C6D647B045A47A5CFEE20C52759BED5CBD8AFD7B2` — both
byte-identical to the EV-9C-F run's stored outputs.

**Whole-file context.** 834 context pages over 36 files (per family unchanged
from EV-9C-G), 10.271 s against 1.690 s map-only; one 340-page file (4 mapped
pages) was capped: 300 pages in page-index order plus the mapped pages beyond
the cap, 301 of 340 read. Whole-file and map-only rows are
byte-identical on **all 101** mapped pages (stronger than the required
fully-mapped-file agreement): on this dev map the context pages do not change a
mapped constant. The synthetic test still proves the context can change a result
that a partially sampled file cannot reach.

**Ablation on DEV** (whole-file context in every variant; number states):

| Variant | correct | wrong | silent | conversions vs baseline |
|---|---:|---:|---:|---|
| `engine_constants_only` (default) | 37 | 0 | 46 | 17 wrong->silent |
| `engine_plus_shadow_constants` | 37 | 0 | 46 | 17 wrong->silent |
| `no_digit_overlap` | 37 | 0 | 46 | 17 wrong->silent |
| `no_project_role` | 37 | **5** | 41 | 12 wrong->silent, 5 wrong->wrong |
| `full` | 37 | 0 | 46 | 17 wrong->silent |

The four constant-bearing variants produce identical numbers to EV-9C-G;
`no_project_role` now leaves 5 wrong instead of 3 because the restored gate makes
the 5 project-role pages drawing pages, so with the rule ablated their numbers
remain. The default (rule on) has 0 wrong.

**Never worse than the engine (dev check, counts only).** Number invented 0;
title changed 0; revision changed 0; project changed where the engine was
correct 0; project changed from one non-empty value to another 0; non-drawing
pages with a number or project 0; non-drawing title/revision changed 0.

**Full gates.** Isolated Python runner (`tools/run_suite_isolated.py`, one file
per fresh process): **298 files / 3,651 passed / 27 skipped / 18 failed / 0
errors / 0 crashes / 0 timeouts**; the 18 failures are only the three named
pre-existing baseline files (13 OCR-worker, 3 raster-stack, 2 Verkis) and the
pass count is EV-9C-G's 3,646 plus the 5 new tests. `desktop`: `npm run
typecheck` pass, `npm run test:layout` **147/147**, `npm run test:analysis` pass,
`npm run test:analysis-copy` pass, `npm run test:assistant-context` pass.
`desktop/src-tauri`: `cargo test` **191 unit + 3 integration** (1 ignored) pass.
All four packaging guards (`workspace_paths`, `release_publish`, `qualification`,
`toolchain`) pass.

## 5. Not verified / limitations / assumptions

* **DEV is regression data only.** It was used to tune the reader. No number here
  is evidence of generalisation; the post-hoc narrowed reader has still **never
  been tested on unseen data**. The 46 EV-9C-F holdout pages are spent and were
  not opened.
* The project condition is met exactly (45). The engine's project cell is still
  trusted by the project-role rule: a wrong-but-number-shaped engine project
  could silence a correct sheet number (pre-existing risk, unchanged).
* The new gate term uses the shadow reading only as *evidence that a sheet
  number exists*; it never emits the shadow number. The non-drawing argument
  above is structural for this reader, not a corpus-wide proof.
* The title false positive on one non-drawing page remains (1 of 18): title is
  deliberately not gated, and the phase forbids only number/project there.
* The census was not re-run by design (see §2); its counts are the EV-9C-G ones.
* Whole-file and map-only agree on this dev map, so the dev run does not
  demonstrate a production effect of the context pages; the synthetic test is
  the only evidence that they can change a mapped result.
* Native GUI, installed app and independent adversarial review not performed.

## 6. Engineering-claim audit

None: infrastructure and measurement. No user-visible or report-facing product
statement is added; the reader is inert and unwired. The report's numbers rest on
the reviewer's frozen dev labels, `baseline_dev_predictions.tsv` (states), the
persisted engine rows read by the tool, and the tool's own counts; no claim of
correctness beyond those labels is made.

## 7. Documentation updated

* `CHANGELOG.md` — new heading `EV-9C-G-F - GUARD READER FIX PASS: PROJECT GATE
  AND ONE FROZEN DEFAULT`; a successor note on the EV-9C-G entry.
* `TESTING.md` — row `EV-9C-G-F guard reader fix pass: project gate and one
  frozen default`.
* `ARCHITECTURE.md` — new §2a-7h after §2a-7g.
* `AGENTS.md` — one line under `## Latest slice state (kept inline)`.
* `snapshots/ev11/results_9c.json` — appended `guard_ev9cg_f`.

## 8. Version/schema changes and pinned tests updated

`TITLEBLOCK_SHADOW_VERSION` 1.2.0 -> **1.2.1** only. No schema, index, rule-set,
coverage, contract, report or assistant version changed; no migration. No test
pinned the shadow version or the old `GuardOptions()` default except
`test_guard_options_ablate_the_shadow_constant_set`, which now passes
`shadow_constants=True` explicitly for the non-default case.

## 9. Observations and risks

* The two defects were exactly as the review described: the gate omitted the
  shadow-number term the EV-9C-F composed mode used, and the module/tool
  defaults disagreed. Both are corrected and asserted by tests.
* The restored term is only evidence, never an emitted value, so the no-shadow-
  fallback rule is preserved.
* `full` and `engine_plus_shadow_constants` remain value-identical (as in
  EV-9C-G); `full` is now a non-default explicit variant.
* The ablation shift in `no_project_role` (3 -> 5 wrong) is a consequence of the
  fixed gate, not a regression of the frozen default.

## 10. Confirmation

No production data was opened or changed; no installed data, no
`%LOCALAPPDATA%\Teikningayfirferd`, no MAIN/PILOT data. The held-out family
`case-USK23080234` was not indexed, opened or counted; the 46 spent holdout pages
were not opened. No network, provider or OCR call; no installer or build; nothing
committed, pushed, tagged or published; no other queue entry started.

VERDICT: PASS

self-acceptance only, not independent review
