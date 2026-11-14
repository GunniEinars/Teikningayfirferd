# EV-9C-G — guard reader: engine value kept, shadow fallbacks cut

Status: **AWAITING_REVIEW** (uncommitted, unreleased, not independently reviewed).
Phase: `docs/deepseek/phases/EV-9C-G_guard_reader.md`.
Reader: `bim_engine/titleblock_shadow.py`, `TITLEBLOCK_SHADOW_VERSION` **1.2.0**.
Tool: `tools/titleblock_shadow.py` (`--mode shadow|composed|guard`, default
`shadow`; guard default variant `engine_constants_only`, `--context file|map`,
`--census`).

Privacy: this report gives counts, state names, reason codes and family codes
only. No drawing number, drawing title, project number, file name or page
content is reproduced. Only `truth\dev_export\` and the data roots the dev map
names were read; the 46 holdout pages and their labels were never opened.

## 1. Phase and goal

Build an inert `guard` reader that keeps the unchanged engine's persisted
title-block values, silences its two proven wrong-number classes (per-file
constant and project-role number) with **no shadow number/title fallback**,
measures each guard element separately, adds whole-file context, and reports a
census — on dev regression data only.

## 2. Files changed, and files deliberately left untouched

Changed:

* `bim_review_engine/bim_engine/titleblock_shadow.py` — `TITLEBLOCK_SHADOW_VERSION`
  1.2.0; frozen `GuardOptions`; `guard` mode in `read_document`; `_guard_reading`;
  `_engine_number_is_constant(..., digit_overlap=)`; census helper
  `labelled_number_cells`. `shadow` and `composed` logic untouched.
* `bim_review_engine/tools/titleblock_shadow.py` — `--mode guard`,
  `--guard-variant`, `--context`, `--census`; whole-file context (same database,
  same `sha256`, page-index order, deterministic `MAX_CONTEXT_PAGES = 300`
  bound); guard engine values are read verbatim, composed values keep the
  previous whitespace normalisation (composed output re-verified byte-identical).
* `bim_review_engine/tests/test_titleblock_shadow.py` — 16 new synthetic tests
  (56 total).
* `snapshots/ev11/results_9c.json` — appended `guard_ev9cg` (dev conditions,
  ablation, guard-vs-composed differences, context, census; counts only). The
  existing EV-9C/EV-9C-F sections are unchanged.
* `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md` (§2a-7g), `AGENTS.md`
  (one line under "Latest slice state").
* This report; the EV-9C-G queue status cell only.

Deliberately untouched: all production rule/bridge/scheduler/persistence code,
the shared label lexicon and profiles, the desktop/TypeScript/Rust code, the
schema and every production version constant, `snapshots/ev9/`,
`snapshots/ev10/`, `snapshots/ev11/truth_11x_summary.json`,
`snapshots/ev11/results_9c_holdout.json`, the phase files and every other queue
entry.

## 3. Behaviour

None: measurement only. The reader remains inert (no production import, no
finding, no UI, no contract/PDF/assistant change, writes nothing).

## 4. Verified

All runs from the repository root unless stated; commands are those of the phase.

**New tests.** `cd bim_review_engine; python -m pytest tests/test_titleblock_shadow.py -q`
→ **56 passed** (40 EV-9C/EV-9C-F + 16 new). New tests cover: no shadow number
fallback; engine title/revision copied byte-for-byte (a double space survives);
project recovered from the shadow; a number that is the page's project rejected;
a per-file engine constant rejected; each `GuardOptions` element ablated
(`project_role`, `digit_overlap`, `shadow_constants`); a non-drawing page emits
no number/project but keeps the engine title/revision; guard determinism; and
the whole-file context — 6-page file, repeated engine number on 5 pages, only 2
mapped pages: rejected with context and **not** rejected map-only (the map alone
cannot reach `CONSTANT_MIN_PAGES`); 2-page file unaffected; two genuine repeats
in a 6-page file kept; a fully mapped file gives byte-identical whole-file and
map-only output; two guard runs byte-identical; `--census` returns counts on a
synthetic root. The existing literal/import-isolation tests still pass.

**DEV run (guard, whole-file context).** `python -m tools.titleblock_shadow --map
<dev_pages.tsv> --out <temp> --mode guard` → 101 mapped pages, 36 files,
**834 context pages added**, **11.388 s**; one 340-page file was capped: 300
pages in page-index order plus the 1 mapped page beyond the cap (**301 of 340**
pages read, reported as capped). Context pages per family: case-USK23020107 30,
case-USK23070155 33, case-USK24020089 7, case-USK24100226 18, i1-f01 360,
i1-f07 32, i1-f08 57, i1-f12 2, i1-f16 41, i2-f04 23, i2-f05 15, i2-f06 14,
i2-f10 165, i2-f12 5, i2-f13 32.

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
| project correct | >= 40 | **40** | pass |
| project wrong / correct->wrong | 0 / 0 | **0 / 0** | pass |
| non-drawing pages with number or project | 0 | **0** (of 18) | pass |
| determinism | 2 runs byte-identical | **equal SHA-256** | pass |
| whole-file vs map-only on fully mapped files | agree | **0 differing rows** (101 mapped pages; 10 fully mapped files) | pass |

Number conversions: 37 correct->correct, **17 wrong->silent**, 29 silent->silent.
Title: 11 correct / 3 wrong (the engine's own) / 69 silent. Revision: 25
correct / 1 wrong / 3 false positive / 36 ok-absent / 17 silent / 1 unscored
(all identical to the baseline). Project: 40 correct / 0 wrong / 22 ok-absent /
21 silent (21 silent->correct, 5 correct->silent).

**Ablation on DEV** (whole-file context in every variant; number states):

| Variant | correct | wrong | silent | conversions vs baseline | families losing |
|---|---:|---:|---:|---|---|
| `engine_constants_only` (default) | 37 | 0 | 46 | 17 wrong->silent | none |
| `engine_plus_shadow_constants` | 37 | 0 | 46 | 17 wrong->silent | none |
| `no_digit_overlap` | 37 | 0 | 46 | 17 wrong->silent | none |
| `no_project_role` | 37 | **3** | 43 | 14 wrong->silent, 3 wrong->wrong | none |
| `full` | 37 | 0 | 46 | 17 wrong->silent | none |

The four constant-bearing variants produce **identical prediction rows on every
mapped page**; only `no_project_role` differs (3 wrong numbers stay). Default =
`engine_constants_only`, structurally: with whole-file context the denominator
is the file's own number-bearing pages, so the engine's own repeated number is
directly measurable; the shadow constant set (derived from the shadow reader's
candidate machinery, which this phase cuts elsewhere) adds **one** extra
rejection over all 17 census roots and **nothing** on the labelled dev pages;
`full` (22) against the default (21) on the census is that one page (i2-f04),
unlabelled. `no_project_role` is not eligible (it keeps 3 wrong). `GuardOptions()`
itself remains the full guard, as ordered.

**Guard versus composed** (class-level, dev): guard forces 8 composed
silent->correct numbers and 17 composed silent->correct titles back to silent
(the cut fallbacks) and turns 2 composed wrong numbers silent; 5 pages where
composed kept a correct project are silent under guard, all because the guard's
tighter drawing gate (engine number or a shadow drawing-number cell; no shadow
number) does not classify them as drawing pages — these are drawing pages with
neither an engine number nor a number label.

**Census** (`--census`, every page of every root the dev map names; 17 roots):

| Pool | Value |
|---|---:|
| pages / files | 1,073 / 58 |
| pages with an engine sheet number | 217 |
| rejected by the default guard | **21** (16 constant, 5 project role) |
| rejected by `engine_plus_shadow_constants` / `full` | 22 / 22 |
| rejected by `no_digit_overlap` / `no_project_role` | 22 / 19 |
| files with >= 3 number-bearing pages | 14 |
| files where the default guard fires | **2** (distinct engine numbers in them: 37; pooled 37) |
| pages silent after the guard | 21 |
| silent pages whose shadow reader holds a labelled sheet-number cell (not emitted) | **19** (3 of them also hold a readable value) |
| unreadable pages | 0 |

Per family (pages / engine numbers / rejected): case-USK23020107 39 / 15 / 0;
case-USK23070155 75 / 38 / 0; case-USK24020089 31 / 16 / 16; case-USK24100226
76 / 0 / 0; i1-f01 407 / 0 / 0; i1-f07 44 / 39 / 5; i1-f08 68 / 61 / 0; i1-f10
5 / 2 / 0; i1-f12 5 / 0 / 0; i1-f16 46 / 0 / 0; i2-f04 26 / 1 / 0 (full: 1);
i2-f05 18 / 1 / 0; i2-f06 17 / 0 / 0; i2-f07 1 / 0 / 0; i2-f10 171 / 0 / 0;
i2-f12 9 / 9 / 0; i2-f13 35 / 35 / 0.

**Full gates.** Isolated Python runner (`tools/run_suite_isolated.py`, one file
per fresh process): **298 files / 3,646 passed / 27 skipped / 18 failed / 0
errors / 0 crashes / 0 timeouts**; the 18 failures are only the three named
pre-existing baseline files (13 OCR-worker, 3 raster-stack, 2 Verkis).
`desktop`: `npm run typecheck` pass, `npm run test:layout` **147/147**, `npm run
test:analysis` pass. `desktop/src-tauri`: `cargo test` **191 unit + 3
integration** (1 ignored) pass. All four packaging guards
(`workspace_paths`, `release_publish`, `qualification`, `toolchain`) pass.
Composed output was re-run after the tool change and is **byte-identical** to
the EV-9C-F composed predictions.

## 5. Not verified / limitations / assumptions

* **DEV is regression data only.** It was used to tune the reader and to choose
  the variant. No number here is evidence of generalisation; the post-hoc
  narrowing (cutting the two fallbacks) has **never been tested on unseen data**.
  The 46 EV-9C-F holdout pages are spent and were not opened.
* The phase's "title/revision byte-identical" assertion is verified against the
  dev baseline by a private script (**0 and 0 differing rows**); the committed
  test asserts the module rule (the engine's exact bytes, including a double
  space) because the dev export is outside the repository.
* The guard trusts the engine's project cell for the project-role rule: a
  wrong-but-number-shaped project value could silence a correct sheet number.
* The project condition is met exactly (40): 5 dev pages where composed kept a
  correct project are silent because the phase's drawing gate excludes pages
  with neither an engine number nor a shadow number label.
* **"The shadow reader's labelled project" is read as the shadow reading's
  project field (the composed rule), not literally only a labelled project cell.**
  Measured on dev: of the 21 projects the guard recovers from the shadow, **20
  come from the shadow's per-file constant path and 1 from a labelled project
  cell**. Restricting the guard to the labelled path alone would leave 20 correct
  projects and fail the phase's own "project correct >= 40" condition. This is
  the only place where a literal reading of the phase is not implementable
  without failing a pre-registered condition.
* One non-drawing page still emits the engine's own **title** (the scorer counts
  it as `false_positive_nondrawing` = 1); title/revision are deliberately not
  gated, and the phase forbids only number/project there.
* The guard inherits the engine's wrong titles (3) and revision (1) on dev by
  design.
* The 340-page file is bounded, so a per-file constant for a file larger than
  the cap is measured on 300 pages plus mapped pages beyond it. No dev root
  exceeds the cap elsewhere.
* The census is a count only; it does not adjudicate whether the 21 silenced
  numbers were genuinely wrong outside the labelled sample.
* Native GUI, installed app and independent adversarial review not performed.

## 6. Engineering-claim audit

None: infrastructure and measurement. No user-visible or report-facing product
statement is added; the reader is inert and unwired. The report's numbers rest
on the reviewer's frozen dev labels and `baseline_dev_predictions.tsv` (states),
the persisted engine rows read by the tool, and the tool's own counts; no claim
of correctness beyond those labels is made.

## 7. Documentation updated

* `CHANGELOG.md` — new heading `EV-9C-G - GUARD READER: ENGINE VALUE KEPT,
  SHADOW FALLBACKS CUT`.
* `TESTING.md` — row `EV-9C-G guard reader, whole-file context and ablation`.
* `ARCHITECTURE.md` — new §2a-7g paragraph after §2a-7f.
* `AGENTS.md` — one line under `## Latest slice state (kept inline)`.
* `snapshots/ev11/results_9c.json` — appended `guard_ev9cg`.

## 8. Version/schema changes and pinned tests updated

`TITLEBLOCK_SHADOW_VERSION` 1.1.0 -> **1.2.0** only. No schema, index, rule-set,
coverage, contract, report or assistant version changed; no migration. No test
pinned the shadow version, so no pinned assertion needed updating.

## 9. Observations and risks

* Fixed in this phase: the EV-9C-F guard looked only at mapped pages (fault 1,
  now whole-file), never separated the engine-only effect (fault 2, now the
  ablation), and had no feasibility check (fault 3; this phase's dev baseline
  makes the conditions checkable before a holdout, which the reviewer owns).
* The guard's value is narrow: 2 files fire over 17 dev roots; 21 of 217
  engine-number pages change state. Its worth is that it removes a false
  duplicate-sheet/convention mechanism with no correct number lost on dev.
* `full` versus the default differ on one unlabelled page (i2-f04); a future
  reviewer may prefer the extra suppression there. It was not chosen because
  the phase prefers the smallest variant that reproduces the measured removals.
* The DEV map names roots with many unlabelled pages (407, 171, 76), so the
  census denominator is much larger than the labelled sample; that is expected
  and is why the census is reported separately from the scored conditions.

## 10. Confirmation

No production data was opened or changed; no installed data, no
`%LOCALAPPDATA%\Teikningayfirferd`, no MAIN/PILOT data. The held-out family
`case-USK23080234` was not indexed, opened or counted; the 46 spent holdout pages
were not opened. No network, provider or OCR call; no installer or build; nothing
committed, pushed, tagged or published; no other queue entry started.

VERDICT: PASS

self-acceptance only, not independent review
