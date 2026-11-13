# EV-6A — Where do dimension readings stop being checkable? (read-only funnel measurement)

**Why (reviewer, after EV-3C/3D, EV-4B and EV-5A).** The dimension checks (R-J1 chain, R-J7 member
contradiction, R-I1 duplicate extent, type-level comparison) are the app's main engineering value
and they already work where they apply (planted recall 10/12, 9/9). But they apply to only a small
share of the printed dimensions: R-J7 covers about 2 % of readings; EV-4B found 9,683 annotations,
5,336 "included" readings, 4,043 with a usable extension-line pair, and of the 3,691 non-candidate
readings that have one, 297 (8 %) agree with no scale declaration at all. Nobody has yet measured, in
one place, WHY each dimension stops being checkable. Without that, the next engineering step
(raising coverage) would be a guess. This phase is the funnel; it changes nothing.

**Depends on:** EV-4B accepted. Read-only on the EV-0A disposable roots; no re-index, no production
change, no network/provider/OCR. Held-out family excluded (not opened, counted or named).

**Allowed new files only:** `snapshots/ev1/tools/ev6a_checkability_funnel.py`, one unit test file,
`snapshots/ev1/results_6a.json` (counts, family codes, class names and buckets only),
`docs/deepseek/reports/EV-6A.md`. Private locator under `%TEMP%\kilo\ev6a\` only. Tool output:
counts and class names only; never drawing text, printed values, titles, file names, identifiers or
coordinates.

## Steps

1. **Funnel over ALL persisted dimension annotations of the 10 native families.** Each annotation
   is assigned to exactly ONE first-failing stage, in this fixed order (name the stages in the
   report exactly; reuse the production/EV helpers that already decide each stage, do not
   re-implement them): not a linear dimension (angle/radius/level/other) → unit not millimetre /
   unit unresolved → no resolved view → view has no explicit declared scale → no usable
   extension-line pair (`termination_json.ends`; sub-reasons: terminations missing, one end only,
   arrow-only/no extension line, pair not parallel/degenerate) → ends present but reading does not
   agree with its declared scale (`not_corroborated`; keep EV-4B's three buckets: agrees at another
   declaration / agrees at none / view-mixed) → corroborated but not in any qualified R-J1 chain
   (sub-reasons from the production chain builder: single-member run, no parallel overall,
   run not contiguous, gate refusal named) → corroborated and in a qualified chain. Report counts
   per family and total; every annotation counted once, totals must equal 9,683.
2. **Size and rank the losses.** For each non-final stage give the count, the share of all
   annotations and the share of the stage's input. State the top three single sub-reasons by count.
3. **Is the loss structural or accidental?** For the two largest sub-reasons, report value-free
   characteristics from persisted rows only: dimension orientation, stage of the page (sheet role
   if persisted), whether the annotation is the sole one in its view, view dimension count bucket,
   whether the view/sheet is a detail/section/plan/elevation (persisted label class), and whether
   the same page also has corroborated readings. Purpose: tell "this drawing type does not draw
   extension lines" (structural, not our problem) from "the extractor/selector dropped geometry that
   is drawn" (accidental, our problem). Do NOT use printed values to decide anything.
4. **Probe the accidental candidates visually, privately.** For up to 20 `no usable extension-line
   pair` annotations spread over families (deterministic selection by sorted key), write their page
   locators and boxes to the private locator only, so the reviewer can open them. Do not render or
   print them in the report.
5. **Recall ceiling (counterfactual, counts only).** If every annotation in the largest accidental
   sub-reason became corroborated and chain-eligible, how many additional qualified R-J1 chains and
   R-I1 groups would be possible (use the same geometry helpers as EV-4B step 4). Label it an upper
   bound, not an estimate.
6. **Separation paragraph** (heading 3): the largest defensible claim ("of N annotations, k reach a
   checkable chain; the biggest loss is X at n"), what is not established (structural vs accidental
   share, whether any recovered reading would be correct), and the single question that would most
   change the next step. Do not recommend building.
7. **Report** in the 10 headings; heading 3 carries the funnel table (per family and total), the
   rank table and the separation paragraph. **Tests** on synthetic rows in `tmp_path`: each stage
   gets one annotation and lands in the right bucket; every annotation counted exactly once (sum
   invariant); ordering of stages is respected when two reasons apply; value-free (changing the
   printed value never changes the stage except in the corroboration stage, which is the only stage
   allowed to compare the value to the scale); privacy scan of `results_6a.json`.

## Done when

`results_6a.json`, the report and the private locator exist; the totals reconcile to 9,683; the ranked
loss table and separation paragraph are in heading 3. No commit/push/tag. Do not start any other entry.
