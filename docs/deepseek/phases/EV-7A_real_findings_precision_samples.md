# EV-7A — Do the app's real findings on untouched drawings read as right? (evidence overlays for reviewer adjudication)

**Why (owner question 2026-11-13: "does anything in the real outputs read as wrong to a drafter?").** The
owner cannot judge it. EV-5A showed what the app catches when an error is planted; EV-6B showed (by eye,
reviewer) that the persisted dimension-geometry layer is unreliable on tick/arrow dimensions and that a
standalone dimension-contradiction rule would have ~0 precision. Nobody has yet looked at the findings the
app ALREADY produces on the real, unplanted sets. Before building anything further the reviewer must see
whether those findings are right. This phase only PRODUCES the evidence; it does not judge and changes
nothing.

**Depends on:** EV-6B accepted. Read-only on the EV-0A disposable roots and the original PDFs; no re-index, no
production change, no network/provider/OCR. Held-out family excluded (not opened, counted or named).
Reuse the EV-6B renderer, frame guard and private-index pattern (`snapshots/ev1/tools/ev6b_overlay_samples.py`);
import it, do not copy it. Use `runs.source_root` (the inventory `source_root` is stale for 3 families).

**Allowed new files only:** `snapshots/ev1/tools/ev7a_findings_samples.py`, one unit test file,
`snapshots/ev1/results_7a.json` (counts, rule ids, family codes, severities only),
`docs/deepseek/reports/EV-7A.md`. Images and the sample index go ONLY under `%TEMP%\kilo\ev7a\`. Tool/report
output: counts and rule ids only; never drawing text, printed values, titles, file names, identifiers or
coordinates.

## Steps

1. **Census (public).** For each of the 10 native families, take the latest completed analysis run's
   persisted findings and comparison/visual-finding signals. Report per rule id (and visual-finding
   category) and severity: total findings, and how many have at least one persisted evidence box on a
   page of the source PDF. Include the review status (all expected `unreviewed`). Totals must reconcile.
2. **Deterministic stratified sample (private).** Sort keys, fixed seed. All findings of any rule with 10 or
   fewer findings in total (this must include every project-number / project-identity inquiry, every R-J6,
   every R-I1 and every R-J7 finding); otherwise up to 6 per rule per family and at most 12 per rule,
   spread across families and distinct pages. Cap the whole sample at 140 findings; report stratum sizes.
3. **Render one annotated PNG per sampled finding** (same renderer): crop around the union of the finding's
   persisted evidence boxes (cap 700 pt per side; if the evidence spans two pages or far-apart boxes, render
   one image per evidence page, at most 3, named `-a/-b/-c`), evidence boxes in distinct colours, a small
   private legend with the rule id, severity and the finding's own stored message/summary text (allowed in the
   PRIVATE image only). Same frame guard as EV-6B (non-empty native text under at least the first evidence
   box where that box was derived from text); report `frame_ok` / `frame_failed` per rule; stop a rule and
   report the failure class if more than 5 % fail.
4. **Private index** `%TEMP%\kilo\ev7a\index.json`: sample id, rule id, family, severity, page locators, image
   paths, the stored finding fingerprint. The reviewer opens the images; DeepSeek does not classify them.
5. **Public result** `results_7a.json`: census table, stratum sizes, sampled counts, `frame_ok`/`frame_failed`
   per rule. Nothing else.
6. **Tests** on synthetic data in `tmp_path`: census reconciles; sampling is deterministic, takes all
   findings of a small rule, never two from one page for a large rule; frame guard passes/fails as expected; a
   two-page finding produces two images; privacy scan of `results_7a.json`.
7. **Report** in the 10 headings; heading 3 carries the census and stratum tables only. No judgement of
   what the images show; do not recommend building.

## Done when

`results_7a.json`, the report, the private index and the images (or an explained `frame_failed` shortfall)
exist. No commit/push/tag. Do not start any other entry. Do not open or describe the images in the report.
