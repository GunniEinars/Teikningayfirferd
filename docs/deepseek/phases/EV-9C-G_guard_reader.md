# EV-9C-G — Guard reader: keep the engine's value, remove its proven failure, recover only what is safe (dev only; still INERT)

**Why (reviewer, after the EV-9C-F holdout).** The composed reader passed every dev condition and FAILED the
one-shot holdout. Reading the recorded conversions per component (no new holdout run was made):

| Component | Dev | Holdout (46 pages) | Decision |
|---|---|---|---|
| Rejecting the engine's own wrong sheet number (per-file constant, number equal to the page's project) | 15 wrong→silent, 0 correct lost | 3 of 4 wrong→silent, 0 correct lost | **keep** |
| Shadow project-number recovery | +21 correct, 0 wrong | +7 correct, 0 wrong | **keep** |
| Shadow sheet-number fallback | +8 correct | +1 correct, **+1 wrong** | **cut** |
| Shadow title fallback | +17 correct | +3 correct, **+1 wrong** | **cut** |

Both new holdout wrongs come from the two fallbacks that are now cut. This narrowing is a **post-hoc** choice made
after seeing holdout conversions, so the 46 holdout pages are spent and the narrowed reader has not been tested on
unseen data. This phase builds the narrowed reader on dev and fixes the three design faults below. A later,
reviewer-owned sealed test is the first honest test of it. Nothing here is shown to a user.

**Faults to fix (all three are in the EV-9C-F design, found by the reviewer):**

1. The per-file constant guard looked only at the pages that were in the map, not at the whole file. A guard that
   changes with how many pages someone sampled is not a guard; production would see the whole file.
2. The guard rested on shadow-reader evidence as well as engine evidence; its engine-only effect was never measured
   separately, so nobody knows which part does the work.
3. Pre-registered conditions were never checked for feasibility from baseline data before being fixed.

**Depends on:** EV-9C-F accepted (dev) and committed. Allowed data, forbidden data, and "Allowed files" are exactly
those of EV-9C and EV-9C-F: the same module, tool, test file and `snapshots/ev11/results_9c.json`; this phase edits
them in place and adds `docs/deepseek/reports/EV-9C-G.md`. You may read only `truth\dev_export\` and the data roots
named in `dev_pages.tsv`. The 46 holdout pages and their labels remain forbidden. Dev is now **regression data
only** (it was used to tune the reader); no number you obtain on it is evidence of generalisation, and the report
must say so.

## What `--mode guard` must do (new; `shadow` and `composed` stay unchanged and byte-stable)

Per mapped page, output `number`, `title`, `revision`, `project`:

* **number** = the unchanged engine's persisted sheet number, UNLESS a structural guard rejects it, in which case the
  field is **silent**. There is **no shadow number fallback**: guard mode never emits a sheet number the engine did
  not persist.
* **title, revision** = the engine's persisted values, unchanged (empty stays empty). Guard mode never invents or
  alters either.
* **project** = the engine's persisted project when it is project-shaped and is not the page's sheet number
  (as in `composed`); otherwise the shadow reader's labelled project; otherwise silent.
* **drawing gate** (number and project only): emit nothing on a page with no sheet-number evidence (engine number,
  or a drawing-number/drawing-label cell found by the shadow). Title and revision are not gated (they are the engine's).
* The guard rules for number are exactly the two that did the work in composed mode: (a) the engine number is a
  per-file constant; (b) the engine number equals / contains the page's project number. Nothing else is added.

## Whole-file context (required; fixes fault 1)

* For every file that has at least one mapped page, the tool loads **all persisted pages of that file** (same
  database, same `sha256`, latest run that owns each page; read-only) as **context pages**, builds the same
  `PageInput` for each, runs the reader over context + mapped pages together, and **emits only the mapped rows**.
  Context pages never appear in the output file or in any count that is compared with labels.
* The tool must still refuse any `data_dir` that is not in the map, and must open no database outside the roots the
  map names. Report the number of context pages added per family and the wall-clock time; if a file has more than
  300 pages, say how you bounded it (a bound must be deterministic, e.g. all pages in page-index order up to the
  cap, and the file must be reported as capped).
* The per-file constant for engine numbers is computed over **all number-bearing pages of the file** (context +
  mapped), with the same `CONSTANT_MIN_PAGES` / `CONSTANT_MIN_SHARE` rule as before. Do not change those constants
  in this phase; if you believe they should change, report the dev evidence and stop.
* Add a synthetic test: a 6-page file in which only 2 pages are mapped and the repeated engine number sits on 5
  pages → the repeated value is rejected on the 2 mapped pages although they alone would not reach the minimum;
  a 2-page file → unaffected; two pages of a 6-page file with the same genuine number (the rest distinct) → kept.

## Ablation (required; fixes fault 2)

Add a frozen `GuardOptions` dataclass (module-level, default = the full guard) and a `--guard-variant NAME` option
on the tool. Report, on dev, for each variant, number states (correct / wrong / silent) and conversions against the
baseline, whole-file context in all variants:

1. `engine_constants_only` — constant measured only on engine numbers;
2. `engine_plus_shadow_constants` — engine constants plus the shadow's own per-file constant set (the EV-9C-F rule);
3. `no_digit_overlap` — the contains-a-long-numeric-constant rule switched off;
4. `no_project_role` — the number-equals-project rule switched off;
5. `full` — the default.

State which variant is the default and why, in structural terms. Prefer the **smallest** variant that loses no
baseline-correct dev number and removes at least the wrong numbers the larger variants remove; if a larger variant
only removes one more page than a smaller one, say so and keep the smaller. Do not choose by maximising the dev
score on single pages.

## Census (required; the reviewer needs it before any production decision)

Over **all** pages of **every data root named in `dev_pages.tsv`** (not just the labelled sample; read-only; no
labels needed), report per family and pooled, counts only: pages with an engine sheet number; engine numbers
rejected by each guard element and by `full`; files with at least 3 number-bearing pages; files in which the guard
fires and how many distinct engine numbers those files carry; pages that become silent because of it. Add the
number of **drawing pages whose engine number is silent after the guard but whose shadow reader holds a labelled
sheet-number cell** (information for the production phase; do NOT emit them).

## Conditions (dev regression; measured with `score_dev.py --baseline baseline_dev_predictions.tsv`)

Dev baseline on 83 drawing pages: number 37 correct / 17 wrong / 29 silent.

* number: correct **exactly 37** (no baseline-correct number lost; there is no fallback so none can be gained),
  wrong **at most 2**, ZERO silent→wrong, ZERO correct→wrong, no family loses a baseline-correct number;
* title and revision: the output for every mapped page is **byte-identical** to `baseline_dev_predictions.tsv`
  (assert it in a test and in the report);
* project: correct at least 40 and ZERO wrong, ZERO correct→wrong;
* non-drawing pages: ZERO number or project emitted;
* determinism: two runs byte-identical; whole-file context run and a map-only run agree on every mapped page where
  the file is fully mapped (report any difference by class);
* tests: all new rules covered by synthetic tests, plus the existing grep test (no dev identifier, title or number
  as a literal) and the import-isolation test.

If a condition cannot be met by a general rule, STOP and report which one and why; do not add a dev-specific rule
and do not weaken a condition. If a dev-correct number is lost, STOP: report the class.

## What happens next (reviewer-owned; not your work)

The reviewer will re-run the tool, commit and freeze at a recorded SHA, then run the frozen guard reader once on a
sample of the sealed families (the sealed promotion protocol in `docs/deepseek/corpus/INTAKE2_SOURCES.md`) and on
any unseen drawings the owner supplies, with thresholds registered only after a baseline-only feasibility check.
Only a pass there leads to a production phase (wiring the guard into the identity/index layer with a findings
census). Do not begin that phase and do not touch production code.

## Report (10 headings) and Done when

State plainly: shadow only, nothing user-visible, holdout never seen, not independently reviewed, dev is
regression data. Include the ablation table, the census, the context-page counts and timing, and the condition
table. Run the new tests, the full Python gate (named baselines only), desktop typecheck/layout/analysis,
`cargo test` and the four packaging guards. Documentation current (CHANGELOG, TESTING, ARCHITECTURE, at most 3 lines
in AGENTS.md). `TITLEBLOCK_SHADOW_VERSION` becomes `1.2.0`; no other version constant changes. Set the EV-9C-G
queue status AWAITING_REVIEW. No commit/push/tag. Do not start any other entry. Do not edit `snapshots/ev9/`,
`snapshots/ev10/`, `snapshots/ev11/truth_11x_summary.json` or `snapshots/ev11/results_9c_holdout.json`.
