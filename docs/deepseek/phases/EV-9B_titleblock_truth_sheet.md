# EV-9B — Prepare the title-block truth sheet (read-only; the reviewer labels it)

**Why (reviewer + advisor).** Title-block identity is what the cross-sheet checks (R-E1, R-H1, R-A1, R-D1)
key on, and it is the main generalisation risk: on the 12 blind families the extractor found a drawing
number on 131 of 626 pages, with four families at 87 % and four at 0 %. The reviewer confirmed that on the
failing layouts the number IS native text in the title block (for example a "Blað:" field, a "Teikninganúmer:"
label with the value printed before it), so this is a locator/label-vocabulary problem, not an OCR problem.
The reviewer also found extraction errors that become false accusations: a project number plus a digit
extracted as a drawing identifier on two sheets (R-E1 warning), a revision field filled with an address.
Nothing yet measures correctness, only extraction rate. To measure a better reader (EV-9C, an inert shadow)
a hand-labelled truth table is needed. This entry prepares the sheets; it does not label or judge.

**Depends on:** EV-8A accepted. Read-only on the disposable roots and the original PDFs. No production
change, no network/provider/OCR. Held-out family excluded. **Sealed blind families (i1-f02, i1-f04, i1-f05,
i1-f06) are excluded entirely**: not sampled, not printed, not counted beyond what EV-8A already published.

**Allowed new files only:** `snapshots/ev9/tools/ev9b_truth_sheet.py`, one unit test file,
`snapshots/ev9/results_9b.json` (counts and class names only), `docs/deepseek/reports/EV-9B.md`. Private
sheet under `%TEMP%\kilo\ev9b\` only. Tool/report output: counts and class names only.

## Steps

1. **Stratified sample, 120 pages, deterministic (sorted keys, fixed seed), spread over families and files:**
   40 pages where the current extractor returned NO drawing number, 40 where it returned one, 20 where the
   returned value is shared by two or more pages in the same file (R-E1 candidates), and 20 where the
   current revision field is non-empty. Use the 10 known native families and the 8 open blind families
   (i1-f01, f03, f07, f08, f10, f12, f13, f16); cap 12 pages per family; include every layout/producer you
   can distinguish (report the number of distinct title-block layouts covered as a class count, determined
   from native label-word sets, never from names). Non-drawing pages (specification text, registers) must
   be represented by at least 10 pages so the truth can say "not a drawing".
2. **For each sampled page write, to the PRIVATE sheet only (`truth_sheet.tsv`):** sample id, family, file
   index, page index, page size, the native words (text only, reading order, with a coarse x/y bucket, 0-9
   each) of the lower-right 35 % x 35 % region and of the full-height right-hand 25 % strip, the label words
   found there (from a fixed IS/EN list), and the CURRENT extracted fields: number, title, revision, project
   number, identifier source. Leave empty columns `truth_number`, `truth_title`, `truth_revision`,
   `truth_project`, `truth_is_drawing` for the reviewer. No images are needed.
3. **Frame/native guard:** the words must come from the same coordinate frame the engine persisted;
   report counts of pages whose region contained no native text (candidate raster/outlined text) as a
   class, not as an error.
4. **Public result** `results_9b.json`: stratum sizes and actual counts, per-family sample counts, number
   of distinct label-word-set layouts, number of pages with no native text in the region.
5. **Tests** on synthetic PDFs in `tmp_path`: deterministic sampling; sealed families excluded even if
   passed by mistake; region extraction returns the expected words; privacy scan of `results_9b.json`.
6. **Report** in the 10 headings. Do not label, describe or judge any page and do not propose a reader.

## Done when

`results_9b.json`, the report and the private sheet (120 rows or the explained shortfall) exist. No
commit/push/tag. Do not start any other entry. The reviewer fills the truth columns and will then order
EV-9C (the inert shadow reader scored against it).
