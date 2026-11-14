# EV-9C-G-F — Guard reader fix pass (dev regression only; still INERT)

**Why (reviewer, EV-9C-G review).** I re-ran guard mode twice on dev (byte-identical) and scored it: number 37 correct /
0 wrong / 46 silent (17 wrong→silent, nothing lost or gained), title and revision byte-identical to the baseline,
tests pass, scratch holds only dev ids. That part is accepted. Two defects remain; both are in the guard design, and
the first is partly an error in MY phase text.

1. **The guard loses 5 projects the engine had right.** Conversions on dev: project `correct→silent` 5. Guard mode
   uses the gate `engine number OR a drawing-number label cell`. Composed mode (which kept 45 projects, 0 wrong)
   also counted a shadow-read sheet number as sheet-number evidence. My phase text omitted that term, and my
   condition ("project correct at least 40") was too weak to catch the loss. A guard reader must never be worse than
   the engine on a field it did not set out to change. The new condition below is "no baseline-correct project is
   lost".
2. **Two different defaults.** `GuardOptions()` in the module defaults to `shadow_constants=True`, while the tool's
   default variant is `engine_constants_only`. A frozen artefact must have one default. The sealed test will freeze
   the module **and** the tool; they must agree.

Allowed data and files are exactly those of EV-9C-G (same module, tool, tests, `snapshots/ev11/results_9c.json`),
plus `docs/deepseek/reports/EV-9C-G-F.md`. Forbidden data unchanged: only `truth\dev_export\` and the data roots in
`dev_pages.tsv`; the 46 holdout pages and labels stay forbidden. Dev is regression data only.

## Required changes

1. **Project gate.** In `guard` mode the gate for the **project** field is: the engine has a sheet number (even one
   the guard later rejects), OR the shadow read a sheet number, OR a drawing-number/drawing-label cell exists. The
   number field needs no extra gate (it is the engine's value or silent). Title and revision stay the engine's,
   ungated. No other rule changes. Do not touch `shadow` or `composed` behaviour (their outputs must stay byte-stable;
   assert it).
2. **One default.** Make `GuardOptions()` default to the variant the tool uses (`engine_constants_only`, i.e.
   `shadow_constants=False`), keep the other variants reachable only by explicit options, and add a test that
   `GuardOptions()` equals `GUARD_VARIANTS[GUARD_DEFAULT_VARIANT]` and that the tool's default reaches the same
   options object values. Update every test and doc line that assumed the old module default.
3. **Never worse than the engine, asserted.** Add a test (synthetic) and a dev check: for `guard` mode, every field
   of a page is either the engine's value, or silent where the guard rejects it, or (project only) a recovered
   value where the engine had none or an unusable one. A correct engine project must survive on a page with
   engine-number evidence, shadow-number evidence or a number label.

## Conditions (dev regression, `score_dev.py --baseline baseline_dev_predictions.tsv`, whole-file context)

* number: unchanged from EV-9C-G (37 correct, 0 wrong, 17 wrong→silent, 0 correct→wrong, 0 silent→wrong, no family
  loses a correct number);
* title and revision: still byte-identical to the baseline;
* **project: correct at least 45, ZERO wrong, ZERO correct→wrong and ZERO correct→silent** (no baseline-correct
  project lost);
* non-drawing pages: ZERO number or project emitted (all 18); report any page where the gate keeps a project on a
  non-drawing page and why that is impossible by structure, or stop;
* two runs byte-identical; whole-file vs map-only agree on fully mapped files;
* `composed` and `shadow` outputs on dev byte-identical to the EV-9C-F run (hash both and state it);
* all gates as in EV-9C-G: new tests, existing grep and import-isolation tests, full Python gate (named baselines
  only), desktop typecheck/layout/analysis, `cargo test`, four packaging guards.

If the project condition cannot be met without a dev-specific rule, STOP and report the classes. Do not weaken a
condition.

## Report and Done when

Report in the 10 headings; state plainly: shadow only, nothing user-visible, holdout never seen, not independently
reviewed, dev is regression data. Include the project conversion table before/after the gate change, the
non-drawing result, and the hashes. Re-run the census only if a number changed (it should not). `TITLEBLOCK_SHADOW_VERSION`
becomes `1.2.1`. Documentation current (CHANGELOG, TESTING, ARCHITECTURE; at most one changed AGENTS.md line). Set
the EV-9C-G-F queue status AWAITING_REVIEW. No commit/push/tag. Do not start any other entry.
