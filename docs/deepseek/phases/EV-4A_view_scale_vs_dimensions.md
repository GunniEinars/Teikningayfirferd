# EV-4A — Does a view's declared scale contradict its own dimensions? (read-only shadow count + owner locator)

**Why.** Reviewer count over the 10 native families (extension-line extents, stored frame): among
views with at least 3 dimensions that have a usable extension-line pair, 7 views carry a consistent
ratio between printed values and drawn lengths that is NOT 1 (6 of them in set-a; the implied scale
is a standard scale in 6 of the 7). That is the signature of a wrong scale label (or a view whose
scale was assigned from another view): several independent dimensions agree with each other and
disagree with the declared scale by the same factor. It is a different, stronger class than a
single odd value, and it needs no chain. Unknown: how many of the 7 are real drafting issues
versus engine view/scale assignment mistakes, mixed-scale views, "not to scale" views or details.
This phase measures; it does not build.

**Depends on:** EV-3B reported. Read-only. Reuse `snapshots/ev1/tools/*` and the existing
disposable roots; no re-indexing.

**Allowed new files only:** `snapshots/ev1/tools/ev4a_view_scale.py`, one unit test,
`snapshots/ev1/results_4a.json` (counts and buckets only), `docs/deepseek/reports/EV-4A.md`.
Private locator file under `%TEMP%\kilo\ev4a\` ONLY (page file name and boxes), never opened by you
and never in the repo. No production source, schema, flag or engine change. Counts and class names
only; never print drawing text, numbers, titles, file names, identifier text or coordinates, in
probes either. Held-out excluded. No network/provider/OCR.

## Steps

1. **Define the candidate (value-free structure first).** A view (page uid + view key + declared
   scale) with at least 3 readings that each have a usable stored-frame extension-line pair
   (`ends_extent`, EV-2D-F) and are native millimetre linear dimensions. For each reading compute
   ratio = printed value / (extension-line span x declared scale factor). Candidate when at least 60 %
   of the readings (and at least 3) agree with each other on one ratio within 2 % and that ratio
   differs from 1 by more than 5 %. Report whether the implied scale (declared scale divided by the
   ratio) is within 3 % of a standard scale (1:1, 1:2, 1:5, 1:10, 1:20, 1:25, 1:50, 1:75, 1:100,
   1:125, 1:150, 1:200, 1:250, 1:500). The printed values must not influence which extension lines
   are used.
2. **Population and noise on the 10 families:** views examined, views with >= 3 usable readings,
   views all-agree (ratio within 2 % of 1), candidates, candidates with a standard implied scale,
   mixed views, per family and per 100 sheets. Also: how many candidate views are page-scope
   assigned versus local-declaration assigned (a page-scope scale on a multi-scale page is the
   likeliest engine artefact), and how many readings per candidate.
3. **Plant test (production pipeline on disposable copies, EV-1A in-place edit).** On up to 6 views
   that are all-agree with >= 4 readings, change the declared scale text of the view by one standard
   step (for example 1:50 to 1:100) with the realised change asserted; identity control unchanged.
   Report whether the candidate appears (yes/no) and whether the engine's own output changes
   (counts only). Realised-delta guard as in EV-1B.
4. **Locator.** Write the candidate views' page locators privately for the owner.
5. **Separation statement.** One paragraph: candidates per 100 sheets, planted recall, the largest
   defensible claim. If candidates are all page-scope on multi-scale pages, say so. Do not recommend
   building.
6. **Report** in the 10 headings; heading 3 carries the tables and the separation paragraph.
7. **Tests** on synthetic data in `tmp_path`: all-agree negative; consistent-wrong-ratio positive;
   mixed negative; fewer than 3 readings negative; standard-scale test; independence from the printed
   value for the extent; privacy scan of `results_4a.json`.

## Done when

`results_4a.json`, the report and the private locator exist; counts and the separation paragraph are
present. Do not start any other entry.
