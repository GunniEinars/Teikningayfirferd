# EV-9C-F — Fix pass on the shadow title-block reader (dev evidence only; still INERT)

**Why (reviewer, EV-9C review).** EV-9C met only the two zero-conversion conditions. On dev (baseline in brackets)
its net gain is nil: sheet number 37 correct [37] with 8 baseline-correct numbers LOST and 8 gained, project 13
baseline-correct values lost, revision 22 correct [25] (3 lost), title 13 correct [11] with 5 wrong [3] (2 correct
turned wrong). The only real gain is that 15 wrong numbers (per-file constants) became silent. The reviewer did
NOT run the holdout: the pre-registered thresholds would fail and a fail spends the holdout. The reader's own
report also records two claims that need dev evidence, not assertion: "the labelled title path is deliberately
disabled" and "`Útg.`/`Br.` vocabulary measured net-harmful".

**Reviewer correction (information leak, remedy applied).** The EV-9C phase file quoted examples taken from the
unlabelled-to-you holdout families `i2-f06`, `i2-f07` and `i2-f10` (a number split across spans and a number
printed above its label, a dash/placeholder revision cell, a change-list table). Those families therefore stopped
being unseen. Remedy, decided before any holdout score existed: they are now DEV families. The dev export in
`C:\Users\goe\Build\drawing-corpus\truth\dev_export\` has been regenerated (101 pages: 83 drawing + 18
non-drawing; baseline predictions and labels updated; `score_dev.py` now also prints conversions, the families
that lose a baseline-correct number and a title over-capture count). **Re-read the whole export; discard any
cached copy.** The holdout is now the older nine EV-9B holdout families plus `i2-f15` (46 pages); you never see it.
Do not use any example other than dev pages or synthetic fixtures when you explain a rule.

Everything in EV-9C's "Data you may and may not use" and "Allowed new files only" still applies (same module,
tool, test file and results file; this phase edits them in place; plus `docs/deepseek/reports/EV-9C-F.md`).
No other source file, no version constant outside the module, nothing user-visible.

## Required work (dev only; every fix needs a general structural reason)

1. **Diagnose the losses by class.** For the 8 correct→silent numbers, the 13 correct→silent projects and the 3
   correct→silent revisions, give per-class counts (reason codes from your own diagnostics: not admitted by
   grammar, ambiguous candidates, no block found, label not recognised, value split, ...). The existing extractor
   read all of them from native text, so "no native text" cannot explain a loss; say what the baseline extractor
   does that the shadow does not, and recover it where a general rule exists (for example: accept the baseline's
   value when the shadow's own evidence agrees with it, rather than discarding it).
2. **Silent pages with a visible label.** On dev there are drawing pages whose block has printed labels and
   whose value is contiguous in the stored text, yet number or title stays silent (the reviewer found four in the
   two newest Icelandic civil/landscape families). Report them by class and fix by structure, not by family.
3. **Revision vocabulary.** Report, on dev, the before/after of enabling the `Útg.`/`Br.`/`Rev.` label cues by
   class (correct, wrong, false positive). Enable the cues unless dev shows a net harm that survives a structural
   guard (a cell holding only `-`, an empty cell, a placeholder, a date, a change-list row stays silent).
4. **Titles.** Report on dev, by class, what the labelled-title path did before it was disabled and why each wrong
   came out wrong (project caption, firm, address, wrong cell). Re-enable it behind a structural guard if the
   evidence supports one; otherwise keep it off and say so with counts. Title must never over-capture
   (`score_dev.py` reports the count; it must be 0).
5. **Composed reading (new, required).** Add `--mode shadow|composed` to the tool. `shadow` is the current
   behaviour. `composed` emits, per field, the unchanged engine's persisted value (read from the page's persisted
   identity row and title-block field rows, read-only) UNLESS the constant guard rejects it (number, project) or it
   is empty, in which case it emits the shadow reader's value (or stays silent). Report both modes. The
   composed mode is the artifact the reviewer will freeze if it meets the conditions below.
6. **Honest scope.** Keep the file-level constant guard and its tests; add synthetic tests for every new rule
   (including the composed rule and a revision cell holding `-`). No dev identifier, title or number as a
   literal anywhere (the existing grep test stays).

## Conditions (dev, measured with `score_dev.py --baseline baseline_dev_predictions.tsv`, composed mode)

Dev baseline on the 83 drawing pages: number 37 correct / 17 wrong / 29 silent; title 11 / 3 / 69; revision 25
correct, 3 false positive, 1 wrong; project 24 correct, 1 wrong, 3 false positive; non-drawing false positives 1.

* number: correct at least 45, wrong at most 3, ZERO correct→wrong, ZERO silent→wrong, and no family loses a
  baseline-correct number;
* project: correct at least 30, ZERO wrong, ZERO correct→wrong;
* title: correct at least 18, wrong at most 3, over-capture 0;
* revision: correct at least 25, false positives at most 3, wrong at most 1;
* non-drawing pages: false positives 0.

If a condition cannot be met by a general rule, STOP and report exactly which one and which classes block it.
Do NOT add a dev-specific rule to pass it, and do not weaken a condition. Also report the same table for `shadow`
mode (information only).

## Holdout (the reviewer's, unchanged intent, restated for the new split)

On the 46 holdout pages (45 drawing; baseline number 31 correct / 4 wrong / 10 silent; title 14 / 2 / 29;
project 15 correct / 0 wrong / 27 silent; revision 11 correct, 2 false positive, 1 wrong) the frozen composed
reader will have to show: number correct at least 33, wrong at most 2, zero silent→wrong and correct→wrong, no
family loses a baseline-correct number; project correct at least 20 and zero wrong; title correct at least 20,
zero over-capture and wrong at most 2; revision correct at least 11, false positives at most 2; non-drawing false
positives at most 1. A pass authorises only the later sealed test; a fail spends the holdout.

## Report and Done when

Report in the 10 headings. State plainly: shadow only, nothing user-visible, holdout never seen, not
independently reviewed. Run the new tests, the full Python gate (named baselines only), desktop
typecheck/layout/analysis, `cargo test` and the four packaging guards. Documentation current (CHANGELOG, TESTING,
ARCHITECTURE, at most 3 lines in AGENTS.md). Set the EV-9C-F queue status AWAITING_REVIEW. No commit/push/tag. Do
not start any other entry. Do not edit `snapshots/ev9/`, `snapshots/ev10/` or `snapshots/ev11/truth_11x_summary.json`.

**Reviewer amendment (2026-11-14, before any holdout score; baseline-only information).** The engine's own title over-captures on one holdout drawing page and composed mode keeps the engine title, so 'zero over-capture' cannot be met by construction. The holdout title condition is amended to: over-capture count at most 1 and every over-captured title equal to the engine's own title. All other holdout thresholds are unchanged.
