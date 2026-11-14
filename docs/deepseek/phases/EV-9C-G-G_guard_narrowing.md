# EV-9C-G-G — Narrow two guard rules before the freeze (dev regression only; still INERT)

**Why (reviewer, pre-freeze check for the sealed test).** The guard reader was accepted on dev (EV-9C-G-F), but before the
one-shot sealed test I examined which rules can silence a CORRECT sheet number on data the reader has not seen.
Two rules reject by *containment* of digits, which is wider than the failure they were built for:

1. `_is_the_project_number` rejects any numeric-only engine sheet number whose digits CONTAIN the project digits. On
   dev, all five rejections have exactly two shapes (digits replaced by 9): `9999999` equal to the project (3 pages)
   and `9.999.999 9` = the project followed by one stray digit after a whitespace gap (2 pages, both engine-wrong).
   A real sheet number of the form job number + hyphen/slash + sequence (`9999999-1`, `9999999/01`) would also be
   silenced by "contains", and offices do number sheets that way. Dev has no such case, so dev cannot protect
   against it.
2. `digit_overlap` (a numeric engine number that contains a long numeric per-file constant) changes **no** dev row
   (EV-9C-G ablation: `no_digit_overlap` identical to the default) and has the same failure mode. A rule with no
   measured effect and a known risk must not be frozen on.

Allowed data and files are exactly those of EV-9C-G-F (same module, tool, tests, `snapshots/ev11/results_9c.json`) plus
`docs/deepseek/reports/EV-9C-G-G.md`. Only `truth\dev_export\` and the data roots in `dev_pages.tsv` may be read; the 46
holdout pages and every sealed family stay forbidden (a new `data_dir` outside the map is still refused).

## Required changes (guard mode only; `shadow` and `composed` must stay byte-identical, assert it)

1. **Project-role rule, exact shapes only.** An engine sheet number is rejected as the page's project number when,
   after collapsing whitespace, EITHER its digits equal the project digits (separators `.`, `-`, `/` ignored, project
   digits at least 6 as today), OR its whitespace-separated tokens are `[first, d1, d2, ...]` where the digits of
   `first` equal the project digits and every remaining token is a SINGLE digit (the stray trailing digit shape).
   Any other containment (`9999999-1`, `9999999/01`, `9999999A`, a longer digit run) is NOT a project-role match.
2. **`digit_overlap` off by default.** `GuardOptions()` becomes `digit_overlap=False`. The variants keep it
   reachable explicitly (`digit_overlap_on` in the tool; rename or add as needed) so the ablation can still be
   reproduced. `GuardOptions()` must still equal `GUARD_VARIANTS[GUARD_DEFAULT_VARIANT]` (test), and the tool default
   must reach the same values.
3. **Synthetic tests** (no real text): the exact shape rejected; the stray-digit shape rejected; `job-1`,
   `job/01`, `jobA` and a longer digit run kept; a numeric constant plus suffix kept when `digit_overlap` is off;
   the variant that turns `digit_overlap` on rejects it; `GuardOptions()` equals the tool default.

## Conditions (dev regression, `score_dev.py --baseline baseline_dev_predictions.tsv`, whole-file context)

* guard output on the 101 dev pages **byte-identical to the EV-9C-G-F guard output** (sha256 `9f9748ac…`; state the full
  hash before and after). If any row changes, STOP and report by class; do not "fix" it;
* number 37 / 0 / 46, 17 wrong->silent, 0 correct->wrong, 0 silent->wrong; title and revision byte-identical to the
  baseline; project 45 / 0 with no correct->silent; non-drawing 0 number or project;
* census: re-run it; report rejected-by-default (expected still 21) and, new, how many engine numbers across the 17
  roots would have been rejected by the OLD containment rule but are kept by the new one (expected 0; if not 0,
  report the shapes with digits replaced by 9);
* two runs byte-identical; whole-file vs map-only identical; composed and shadow byte-identical to EV-9C-F;
* gates as before: tests (existing grep and import-isolation included), full Python gate (named baselines only),
  desktop typecheck/layout/analysis, `cargo test`, four packaging guards.

If a condition cannot be met by a general rule, STOP and report. No dev-specific rule; no weakened condition.

## Report and Done when

10 headings; state plainly: shadow only, nothing user-visible, holdout and sealed families never seen, not
independently reviewed, dev is regression data. `TITLEBLOCK_SHADOW_VERSION` becomes `1.2.2`; documentation current
(CHANGELOG, TESTING, ARCHITECTURE; at most one changed AGENTS.md line). Set the EV-9C-G-G queue status
AWAITING_REVIEW. No commit/push/tag. Do not start any other entry.
