# Adaptive Engine-1 evidence

This directory contains sanitized evidence for the ADAPTIVE ENGINE-1 source
slice (2026-11-08). No client drawing content, project number, source path or
review ledger is stored here. The real-corpus evaluation used disposable copies
of the installed databases; the installed data was never modified.

Contents:

* `real_44_evaluation.json` — aggregate planner/R-I1/detection result on a
  disposable copy of the preserved 44-sheet reference database.
* `real_116_evaluation.json` — aggregate planner/R-I1/detection result on a
  disposable copy of the preserved 116-sheet structural database.
* `synthetic_families.json` — eight production-shaped synthetic families run
  through the canonical extract → index → detect path, with before/after R-I1
  outcomes.
* `tools/evaluate_adaptive.py` — read-only evaluator for a run database; refuses
  `--detect` against the installed application data directory.
* `tools/build_synthetic_families.py` — builds and evaluates the synthetic
  families with the canonical controllers.

The real evaluation is **non-blind**: the 44/116 collections were used to tune
earlier slices. The synthetic families are independent of that tuning but are
still synthetic, not unseen real drawings.
