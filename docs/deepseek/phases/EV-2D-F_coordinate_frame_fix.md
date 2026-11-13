# EV-2D-F — Fix the coordinate-frame error in `ends_extent`, re-measure recall, noise and population

**Why (reviewer finding, reproduced on the EV-2A/EV-2B roots).**
EV-2D reports that 4 of the 7 drifted plants "carry diagonal termination strokes" (skew above 5 pt)
that production's anchor rule cannot read, and therefore recovers only 2 of 7. The reviewer opened
the persisted `termination_json.ends[*].segment` of every extent-shifted plant. All seven have two
`extension_line` segments that are exactly perpendicular in the STORED coordinate frame (skew below
0.5 pt). The three plants EV-2D calls diagonal are exactly the ones whose stored frame is rotated
relative to the display frame:

| Field on those rows | Value |
|---|---|
| `dimension_annotations.orientation` (row column, engineering/display orientation) | `H` |
| `termination_json.coordinate_orientation` (stored frame, the one the segment coordinates live in) | `V` |
| `termination_json.engineering_orientation` | `H` |

`ends_extent_with_reason` in `snapshots/ev1/tools/ev2d_termination_extent.py` reads
`row["orientation"]` and so applies the H test (`|x1 - x0| <= 0.6`) to horizontal extension lines
whose constant coordinate is y; their `|x1 - x0|` is the line length (about 25 pt), and they are
labelled "not perpendicular / diagonal". Production's own `_termination_anchor` works in the stored
frame (`coordinate_orientation`). This is the same stored-frame versus display-frame distinction as
WP2A. Consequences: the "diagonal" explanation, the 2-of-7 recovery, the "4 of 7 diagonal" statement,
the step-2 faithfulness counts (3,942 usable / 213 set-b "not perpendicular") and possibly the noise
and population figures are unreliable until re-measured.

Also disclosed in EV-2D: one early private probe printed a locator file name and two raw
coordinates into the session. Nothing reached the repository. Rule restated: never print file names,
identifiers or coordinates, not even in probes.

**Depends on:** EV-2D reviewed (this entry). Reuse `snapshots/ev1/tools/*` and the existing private
roots; no re-planting.

**Allowed new/changed files only:** `snapshots/ev1/tools/ev2d_termination_extent.py` (fix),
`snapshots/ev1/tools/test_ev2d_termination_extent.py` (tests), `snapshots/ev1/results_2d.json`
(regenerate, counts only), `docs/deepseek/reports/EV-2D-F.md`, and an appended
`## Correction (EV-2D-F)` section in `docs/deepseek/reports/EV-2D.md` (do not delete the original
text). Private artifacts only under `%TEMP%\kilo\ev2d\`. No production source, schema, flag or
engine change. Rules as before: counts and class names only; never print drawing text, numbers,
titles, file names, identifier text or coordinates, in any probe either; shifts and magnitudes only
as buckets; read-only on every database; held-out excluded; no network/provider/OCR.

## Steps

1. **Cause and fix.** State the cause in one sentence. Make `ends_extent` use
   `termination_json.coordinate_orientation` (the stored frame) when present and the row column
   only as a fallback; keep the 0.6 pt perpendicularity tolerance and every other refusal. Read
   production `_termination_anchor` (read-only) and state in the report that the fixed rule mirrors
   its frame handling.
2. **Scope of the frame difference.** On the 10 unmutated families report, by family, how many
   rows have `row.orientation != coordinate_orientation` (the rotated-frame rows) and how many of
   those have a usable perpendicular pair after the fix.
3. **Re-measure faithfulness** (EV-2D step 2a-c) with the fix: termination-basis rows with a usable
   pair equal to the selected boundaries; stroke-basis rows with a usable pair that differ (bucketed);
   other bases or no ends; and the "not perpendicular" count, which must now contain only genuinely
   skewed segments (report their skew bucket: `0.6-5 pt`, `> 5 pt`).
4. **Re-measure the 16 plants.** Per plant: usable perpendicular pair on identity and mutated rows
   (yes/no), identical (yes/no), the signature with the original boundaries and with `ends_extent`,
   per family and per drift class; list the plants that still lack the signature and the exact
   reason. Do not write "diagonal" unless the skew bucket is measured above 5 pt in the stored frame.
5. **Re-measure noise and population** (EV-2D step 4b-c): signature count and per 100 sheets with
   the original boundaries and with the fixed `ends_extent`, with and without the gate
   `plausible_geometry_count = 1` and `geometry_stable = true`; chains and contradicted rows that
   change class (by class pair); targetable members and `all_members_agree` chains per family
   against EV-2B (110 members in 53 chains). New set-b chains may now form: say so with counts.
6. **Re-check the two untouched signatures** with the fixed extent: is a usable pair now present
   there, and does either remain a signature, with and without the gate. Counts and class names only.
7. **Separation statement.** One paragraph with the corrected numbers, per family and combined,
   and the largest defensible one-sentence claim; name the remaining structural limits (for example
   millimetre-qualification losses). Do not recommend building anything.
8. **Correction.** Append `## Correction (EV-2D-F)` to the EV-2D report withdrawing "diagonal
   termination strokes" and "2 of 7 recovered", stating the corrected figures, and flagging every
   EV-2D number that changed.
9. **Report** `reports/EV-2D-F.md` in the 10 headings; heading 3 carries the cause, the step 2-6
   tables and the separation paragraph.
10. **Tests** on synthetic data in `tmp_path`: a row with `orientation = H` and
    `coordinate_orientation = V` and horizontal extension lines is recovered; the same row with
    genuinely diagonal segments is refused; a row without `coordinate_orientation` falls back to
    the row column; independence from the printed value; privacy scan of `results_2d.json`
    (no coordinates, no file names).

## Done when

The fix and tests exist, `results_2d.json` and the report carry the corrected counts and buckets,
the EV-2D correction is appended, the frame-scope counts, recall, noise, population and the
untouched-signature recheck are reported, and the separation paragraph is present. Do not start any
other entry.
