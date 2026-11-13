# EV-4B — How much engineering coverage does wrong view-to-scale attribution cost? (read-only shadow measurement)

**Why (reviewer finding on EV-4A, verified independently).** EV-4A found 8 views whose dimensions
agree with each other on one ratio that is not 1. The reviewer opened the 7 standard-implied
candidates in the real PDFs (all are A1 sheets, so paper size is not the cause): on EVERY one of
them the page also prints the implied scale as a different declaration (for example a view declared
1:10 whose dimensions agree exactly at 1:20, on a page that also prints 1:20; a view declared 1:50
that agrees at 1:20, on a page that also prints 1:20). Ratios are exact (1.9999, 0.5000, 0.4000).
Conclusion: these are not drafting errors; the engine attached the wrong declaration to a view
(multi-scale sheet). So the product does not need a "scale label wrong" rule; it needs to know how
much it loses to wrong attribution. When a view carries the wrong scale, its readings fail the
scale-corroboration gate (EV-4A plant: supported 133 -> 32, ambiguous 6 -> 103), so they cannot
enter dimension chains (R-J1/R-J7), duplicate-extent checks (R-I1) or type-level comparisons. That is
lost recall in existing, accepted checks. This phase measures the loss; it does not fix it.

**Depends on:** EV-4A accepted. Read-only on the existing disposable roots; no re-indexing, no
production change, no network/provider/OCR. Held-out excluded.

**Allowed new files only:** `snapshots/ev1/tools/ev4b_scale_attribution.py`, one unit test file,
`snapshots/ev1/results_4b.json` (counts and buckets only), `docs/deepseek/reports/EV-4B.md`.
Private locator under `%TEMP%\kilo\ev4b\` only. Tool output: counts and class names only; never
drawing text, numbers, titles, file names, identifiers or coordinates.

## Steps

1. **Define attributable-elsewhere.** For each view (page uid + view key + declared scale) with at
   least 3 readings that have a usable stored-frame extension-line pair (reuse EV-4A's ratio code):
   the view is `elsewhere_consistent` when at least 60 % of its readings (and at least 3) agree with
   each other on one ratio within 2 % AND the implied denominator (declared x ratio) is within 3 % of
   a DIFFERENT scale declaration persisted for the same page (use the persisted view/scale
   declaration rows the engine itself stores, not a text search). Report also `elsewhere_standard_only`
   (implied is standard but no other declaration on the page carries it) and `no_alternative`.
2. **Same test for the 81 mostly-agree and 16 mixed views:** per view, how many of its readings
   agree at the declared scale, how many agree at another persisted declaration of the page, how many
   at none. This measures cross-view bleed (a view boundary containing two scales).
3. **Spatial discriminant (value-free).** For each `elsewhere_consistent` view, record whether the
   alternative declaration's anchor is spatially nearer the view's dimension cluster than the
   assigned one (count yes/no/tie), and whether the two declarations lie inside the same drawing
   group/segment of the page (EV/G4B view segmentation evidence, if persisted). This says whether a
   deterministic, value-independent re-attribution could exist, or whether it would have to use the
   printed values (which is NOT allowed to establish a subject; report that boundary explicitly).
4. **Yield.** Over the 10 native families, per family and total: readings currently not
   scale-corroborated that would be corroborated at the alternative declaration; of those, how many
   would then sit in a complete R-J1 chain (qualified chain candidates: line, two terminations per
   member, overall) and how many would join an R-I1 duplicate-extent group. Counts only; no
   production code, no re-index: compute from the persisted rows with the same helpers EV-2D-F used.
5. **Risk statement.** One paragraph: how many currently corroborated readings could change
   status under a hypothetical re-attribution (should be 0 if the attribution only ever moves
   readings that fail today); say how you checked.
6. **Separation paragraph** (heading 3): the largest defensible claim ("N views / M readings on K
   sheets are lost to attribution; X would enter chains"), what is not established (that the
   alternative declaration is truly that view's), and which part of a fix could be deterministic and
   value-independent. Do not recommend building.
7. **Report** in the 10 headings. **Tests** on synthetic data in `tmp_path`: elsewhere-consistent
   positive; no-alternative negative; mixed view; reading-level counts; nearest-declaration
   discriminant; privacy scan of `results_4b.json`.

## Done when

`results_4b.json`, the report and the private locator exist; heading 3 carries the tables and the
separation paragraph. Do not start any other entry. No commit/push/tag.
