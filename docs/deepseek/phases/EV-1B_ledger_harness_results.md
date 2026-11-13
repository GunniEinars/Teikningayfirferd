# EV-1B — Mutation ledger, harness and results (recall / blindness / noise)

**Why.** Measure, per kind of printed identity, how many planted single-value errors the
product actually shows to the reviewer, how many it cannot see by design, and how much noise it
produces on an unmutated set. These numbers decide the next engineering capability.

**Depends on:** EV-0B accepted and EV-1A accepted with a non-BLOCKED verdict. If either is
missing or BLOCKED, set this entry BLOCKED and stop.

**Allowed new files only:** `snapshots/ev1/tools/*` (ledger builder, harness, classifier + unit
tests), `snapshots/ev1/results.json` (counts only), `docs/deepseek/reports/EV-1B.md`. No
production source change.

**Rules that matter most:** privacy (counts, class names, booleans; never drawing text, titles,
numbers or file names; the ledger itself lives under `%TEMP%\kilo\ev1\` and you do not open it),
disposable copies only, held-out family `case-USK23080234` EXCLUDED, no network/provider/OCR,
fresh-process focused tests.

## Steps

1. **Ledger (tool output goes to a file you do not read).** For each present, non-held-out
   family choose up to 30 numeric printed values stratified over the EV-0B classes: element-mark
   dimension, named level, property-statement value, schedule/table value, chain member,
   unlabelled dimension. A mutation is `detectable_in_principle` only if EV-0B's census shows the
   same identity (or chain/page structure) printed with a value on another sheet; otherwise it is
   `undetectable_by_design`. Plant BOTH kinds and keep them separate. Mutation types: plausible
   single-value drafting errors only (digit transposition, +-1 in the last digit, 2000 -> 2100,
   3.20 -> 3.02); never absurd values. Mutations in the same run must be on different pages AND
   different identities; at most 8 per run.
2. **Harness.** For each batch: apply mutations with `mutate_pdf.py` to a copy; run the PRODUCTION
   native full-review equivalent into an isolated data root (same CLI and flags EV-0A used); also
   run the UNMUTATED copy once as BASELINE (reuse EV-0A's data root when identical). Classify
   each mutation with a classifier you unit-test on synthetic DB rows:
   - `CAUGHT`: a NEW current finding, or a comparison whose outcome changed to different/open,
     that cites the mutated page and whose evidence location overlaps the mutated bbox (or the
     counterpart's bbox) within 30 pt, and that is absent from the baseline;
   - `SHOWN_AS_QUESTION`: a new open question/inquiry/limitation citing the mutated page that is
     not a finding (counted separately, not as caught);
   - `MISSED`: neither. For every MISSED mutation record the engine's own persisted reason
     (not extracted / no subject / refused / not compared / no counterpart) and group them;
   - `NOISE`: new current findings in a mutated run not attributable to any mutation; plus the
     baseline's current findings per 100 sheets (unadjudicated).
3. **Results** (`results.json` + report, counts only): table per class — planted,
   detectable_in_principle, caught, shown_as_question, missed (+ reason histogram),
   undetectable_by_design. Recall = caught / detectable_in_principle (print numerator and
   denominator; no bare percentages). Blindness = undetectable_by_design / planted. Noise per 100
   sheets.
4. **Gate recommendation** (plain, short): which class has the largest recall gap and what the
   missed-reason histogram says the cause is; which next capability the numbers support
   (properties/tables, register, change control, reviewer-confirmed links) and whether each is
   `evidence-backed` or `bet`; and one honest sentence per class on whether the product currently
   finds cross-drawing errors of that kind. State what is NOT established: sample size, known
   (non-blind) sets, mutation realism, no human adjudication.
5. **Tests:** unit test for the ledger builder (stratification, detectable/undetectable
   labelling, distinct pages/identities per batch) and for the classifier. Fresh process each.

## Done when

`results.json` and the report exist with counts only, including the gate recommendation and the
"not established" list.

## Report: `docs/deepseek/reports/EV-1B.md` (10 headings). Verdict `PASS` / `PASS WITH DEFECTS` /
`BLOCKED`. Do not start any later entry; the reviewer decides the next pillar (EV-G1).

## Findings from EV-1A that change this phase (reviewer note, binding)

- **Identity control instead of plain baseline.** For each batch also produce an IDENTITY copy: the same
  `replace_native_text` pipeline applied to the same spans with `new_text == old_text`. Run production on it. A
  mutation is `CAUGHT` / `SHOWN_AS_QUESTION` only relative to the identity copy (new current finding or changed
  comparison that is absent from the identity run). This removes any effect of the redaction/reinsertion itself
  (24/315 EV-1A attempts changed pixels far from the target for an unknown reason). The unmutated EV-0A baseline is
  kept only for the noise-per-100-sheets figure. Report how many findings/comparisons the identity run differs from
  the unmutated baseline by (a measure of edit side effects, counts only).
- **Pixel-clean stratum.** Record `pixels_only_in_region` per mutation. Exclude pages with the pixel failure from the
  recall denominator (report them separately as `edit_unclean`), do not hide them. Do not use case-USK24030047
  mutations except on pages where the check passed.
- **Record `font_source` per mutation** and report recall by font stratum (base14_same_family / metric_compatible /
  fallback). If recall differs by stratum, say so; do not pool silently.
- **Magnitudes relative to tolerance.** The engine's dimension admission tolerance is about 2 %. Plant each
  detectable mutation at TWO magnitudes where the value allows it: one inside and one outside the relevant tolerance
  (for example 2000 -> 2020 and 2000 -> 2100; level +0.01 and +0.10), on different pages/identities per the existing
  distinctness rule, and report recall per magnitude. Inside-tolerance misses are expected and are NOT a defect;
  say so in the report.
- Use `engine_text_found` from EV-1A as a precondition: if the production extractor does not read the new value,
  the mutation is `edit_unclean`, not MISSED.
