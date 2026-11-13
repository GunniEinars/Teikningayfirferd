# EV-2D — Rebuild the chain from the persisted extension-line geometry (value-free), then re-measure recall and noise (read-only)

**Why (reviewer finding on EV-2C, reproduced on the EV-2B roots).**
EV-2C concluded that the pre-typo extent is not persisted on any of the 7 extent-shifted plants.
That is wrong. EV-2C looked only at `candidate_selection.plausible_extents` and `alternatives_json`.
The reviewer opened the persisted `termination_json` of the three extent-shifted EV-2B plants that
still had their roots and found:

| Persisted field | Identity row | Mutated (typo) row |
|---|---|---|
| `termination_json.boundary_basis` | `dimension_line_termination` | `dimension_line_stroke` |
| `termination_json.ends[*]` (two `extension_line` entries with full segment coordinates `x0,y0,x1,y1`, path ids) | present | **present and identical** |
| `termination_json.stroke_span_pt` | the span between the extension lines | 0 |
| `boundary0/1` (selected) | the extension-line positions | the dimension-line STROKE endpoints (overshoot, about 3-4 pt outward each side) |

So the mechanism is now established, not hypothesised: the production annotation code measures a
dimension between the real terminations only when the termination span reproduces the printed
value (the CORE-Q1 rule, `DIMENSION_ANNOTATION_VERSION` 2.7.0, 2 % tolerance); when a typo breaks
that agreement it silently falls back to the dimension-line stroke endpoints. Those endpoints no
longer touch the neighbouring chain members, so the chain breaks. The pre-typo extent IS
persisted in the typo row, as the coordinates of the two persisted extension-line segments, and it
does not depend on the printed value.

EV-2D therefore repeats the placement test using THAT anchor set. It also corrects EV-2C's wrong
headline.

**Depends on:** EV-2C reviewed (this entry). Reuse `snapshots/ev1/tools/*` and the existing private
roots (`%TEMP%\kilo\ev2a\`, `%TEMP%\kilo\ev2b\`, mutated and identity databases); no re-planting.
If a root is missing, re-create only that batch with the EV-2B planner.

**Allowed new/changed files only:** `snapshots/ev1/tools/ev2d_termination_extent.py`, one unit test,
`snapshots/ev1/results_2d.json` (counts and buckets only), `docs/deepseek/reports/EV-2D.md`, and an
appended `## Correction (EV-2D)` section in `docs/deepseek/reports/EV-2C.md` (do not delete the
original text). Private artifacts only under `%TEMP%\kilo\ev2d\`. No production source, schema,
flag or engine change. Rules as EV-2A/2B/2C: counts and class names only; never print drawing
text, numbers, titles, file names, identifier text or coordinates; geometry shifts and magnitudes
only as buckets; read-only on every database; held-out excluded; no network/provider/OCR.

## Steps

1. **Correction.** Append `## Correction (EV-2D)` to the EV-2C report: withdraw "the pre-typo
   extent is not persisted on any of the seven extent-shifted typos"; state that the persisted
   `termination_json.ends[*].segment` coordinates carry it; keep EV-2C's step-1 counts (they are
   correct for the fields it checked) and say which fields it did not check.
2. **Is the ends-derived extent a faithful, value-free source?** Define `ends_extent(row)`: for a
   row whose `termination_json.ends` holds exactly two entries with `kind = extension_line` and
   segments perpendicular to the dimension line, the two coordinates of those segments along the
   dimension axis (x for orientation H, y for V), sorted. Report, on the 10 unmutated families:
   (a) rows with `boundary_basis = dimension_line_termination`: how many have `ends_extent` equal
   to the selected boundaries within 0.01 pt (expected: all; report any exception by class);
   (b) rows with `boundary_basis = dimension_line_stroke`: how many have `ends_extent` available
   and how many differ from the selected boundaries (bucketed); (c) rows with other bases or no
   ends. State, in one sentence, whether `ends_extent` ever depends on the printed value (it
   should not: it is a copy of persisted geometry; check that identity and mutated rows of the 16
   plants carry the same ends coordinates).
3. **Re-run the reconstruction with `ends_extent`.** Extend the EV-2A reconstruction so that a row's
   boundaries are `ends_extent(row)` whenever it exists, for EVERY row regardless of status or
   basis (uniform, never conditional on the printed value); fall back to the selected boundaries
   only when no `ends_extent` exists. Everything else (grouping, contiguity, overall rule,
   signature clauses, the engine's refusals) stays as in EV-2A.
4. **Re-measure.**
   a. Planted recall on the 16 EV-2A/EV-2B plants: signature count with the original boundaries
      (EV-2C: 5 of 12 eligible) and with `ends_extent`, per family and per drift class; list the
      plants that remain without the signature and the structural reason (qualification lost,
      overall not corroborated, other member uncorroborated, not in a chain).
   b. Noise on the 10 unmutated families (497 pages): signature count and per 100 sheets with
      the original boundaries (2) and with `ends_extent`; with the extra gate
      `plausible_geometry_count = 1` and `geometry_stable = true` on the contradicted member; how
      many chains and how many contradicted rows change class, by class pair. This is the
      false-positive pressure of the new anchor source.
   c. Targetable population with `ends_extent`: all-members-agree chains and targetable members
      per family compared with EV-2B (110 members in 53 chains).
5. **Separation statement.** One paragraph with the numbers: per family and combined, is the
   signature separable from untouched sheets (yes/no/inconclusive), and the largest defensible
   one-sentence claim. Name any remaining structural limit (for example the share of plants that
   lose millimetre qualification). Do not recommend building anything.
6. **Report** in the 10 headings; heading 3 carries the step-2 faithfulness counts, the step-4
   tables and the separation paragraph.
7. **Tests** on synthetic data in `tmp_path`: `ends_extent` extraction for H and V, refusal when
   not exactly two perpendicular extension-line entries, independence from the printed value
   (change the value, same extent), reconstruction uses `ends_extent` uniformly, privacy scan of
   `results_2d.json` (no coordinates, no exact percentages).

## Done when

The EV-2C correction is appended, `results_2d.json` and the report exist with counts and buckets
only, the faithfulness counts, recall and noise with and without `ends_extent` (and with the gate)
and the separation paragraph are present. Do not start any other entry.
