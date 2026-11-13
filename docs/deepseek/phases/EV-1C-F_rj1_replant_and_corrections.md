# EV-1C-F — Fix the R-J1 plants, re-plant in the admissible window, correct the report

**Why (reviewer finding, reproduced read-only on the EV-1C temp roots).**
The EV-1C report says a 1 mm (0.17 %) R-J1 segment change "became
`ambiguous_value_contradicts_span_scale` because the new value selects a different plausible
extent". That is false. For all 4 R-J1 plants the identity run and the mutated run have the SAME
single plausible line, the SAME span and `geometry_stable=true`; the difference is that the
planted text is not a small change at all. Realised numeric change of the planted segment text
versus the planned `relative_delta`:

| planned relative_delta | realised change of the printed number |
|---:|---:|
| 0.0017 | +92 % |
| 0.0017 | −42 % |
| 0.0313 | +98 % |
| 0.0313 | −41 % |

(`pv_id/old_text = 1.0` and `pv_mut/new_text = 1.0` in all four: the engine read exactly what was
planted; the plan itself was wrong.) A value 40–98 % off its drawn span is correctly refused at
admission, so the R-J1 result says nothing about small errors. The other 46 ledger plans match
their planned delta within tolerance (3 mismatches to identify, see step 4).

**Reviewer's own phase-design flaw (owned).** EV-1C step 3 defined the "outside" magnitude as
"≥ 3 % of the segment". The engine's admission tolerance is 2 %, so anything ≥ 3 % is excluded
before the chain check BY DESIGN, and anything inside the integer-mm rounding allowance is equal
BY DESIGN. The window where R-J1 can actually fire — a segment error larger than the rounding
allowance but smaller than the admission tolerance — was never planted. That window is the real
question.

**Depends on:** EV-1C reviewed (this entry). Reuse `snapshots/ev1/tools/*`.

**Allowed new/changed files only:** `snapshots/ev1/tools/ev1c_diagnose.py` (fix the R-J1 planner
and add the realised-delta guard), `snapshots/ev1/tools/test_ev1c_diagnose.py` (new tests),
`snapshots/ev1/results_1c.json` (regenerate counts-only), `docs/deepseek/reports/EV-1C-F.md`, and
the corrected text of `docs/deepseek/reports/EV-1C.md` (append a `## Correction (EV-1C-F)`
section; do not delete the original text). No production source, schema or engine flag.
Rules as EV-1B/EV-1C: counts and class names only, never print drawing text or numbers,
held-out excluded, no network/provider/OCR, at most 8 mutations per run on different pages and
identities.

## Steps

1. **Find the cause.** Identify in `build_rj1_plans` why `new_text` was not
   `old_text × (1 + relative_delta)` (candidates: delta applied to the chain overall or in the
   wrong unit; sibling value substituted; rounding of a 3-digit integer). State the cause in one
   sentence in the report.
2. **Realised-delta guard (all classes).** Before a plan is accepted, assert
   `|new/old − 1|` equals the planned relative delta within the integer-rounding of the text
   (and for levels, the planned mm delta). A plan that fails is dropped and counted as
   `plan_rejected_realised_delta`, never planted. Unit-test it with a deliberately wrong plan.
3. **Window.** Read the engine's own R-J1 constants (rounding allowance rule and the admission
   scale tolerance) from the production code, read-only, and derive per persisted R-J1 chain the
   admissible window for one segment: `(allowance, 2 % of segment]` in mm. Report, on the 10
   unmutated families, how many persisted R-J1 chains have a NON-EMPTY window (a segment large
   enough that 2 % exceeds the allowance) versus an empty one. This count alone is a result:
   it bounds how often R-J1 can ever fire on a single-segment typo.
4. **Re-plant, three magnitudes per chosen chain, measured against the SEGMENT:**
   - `within_allowance`: change ≤ rounding allowance (expected: equal, no finding);
   - `admissible_window`: change between 1.2× the allowance and 1.8 % of the segment, only where
     the window is non-empty (expected: reaches R-J1 → advisory inquiry);
   - `above_admission`: 3–5 % of the segment (expected: refused at admission; record as the
     designed refusal, not as a recall miss).
   Use the EV-1B pipeline unchanged (identity control, pixel-clean stratum, font source). Choose
   up to 4 chains with a non-empty window if available; if fewer exist say so. Report, per
   magnitude: planted / clean / CAUGHT / SHOWN_AS_QUESTION / MISSED with engine reasons read from
   persisted fields. Expect tiny numbers; say so. If NO chain has a non-empty window, state that
   plainly and stop that step (do not plant).
   Also identify the 3 EV-1B ledger plans whose realised delta mismatches (1 unlabelled
   dimension, 2 property statement) and state whether any outside-tolerance count in EV-1B
   changes.
5. **R-J6 attribution.** In `r_j6_finding_at` the `rank == plan rank` fallback accepts a new
   finding that does not cite the mutated marker. Report R-J6 twice: strict (marker bbox within
   tolerance only) and with the rank fallback; list how many of the 2 "caught" survive the strict
   rule. Keep the rank-only result separate, not merged.
6. **Correct the record.** Append `## Correction (EV-1C-F)` to the EV-1C report: withdraw the
   statements (a) "a 1 mm change became ambiguous" and (b) "the changed value selects a different
   plausible extent", (c) the recommendation that admission/value-driven selection is the
   evidence-backed prerequisite — restate (c) from the new numbers. Regenerate
   `results_1c.json` with the corrected step 3.
7. **Report** `reports/EV-1C-F.md` in the 10 headings. Heading 3 must answer: cause of the wrong
   plan; window size counts; R-J1 results per magnitude; strict R-J6; whether any earlier EV-1B
   conclusion changes.
8. **Tests:** the realised-delta guard (accept right, reject wrong), window derivation on a
   synthetic chain (empty and non-empty), privacy scan of both JSON outputs.

## Done when

The R-J1 plants have realised deltas equal to their plans (asserted), the window counts exist,
the re-plant results are reported per magnitude with engine reasons, the R-J6 strict figure is
reported, the earlier report is corrected in place by an appended section, and `results_1c.json`
has counts only. Do not start EV-G1 or any other entry.
