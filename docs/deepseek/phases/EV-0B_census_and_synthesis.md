# EV-0B — Printed-identity census and yield-gap synthesis (read-only, counts only)

**Why.** Cross-drawing checks need an identity that is printed on two or more sheets together
with a value. This phase counts, per real family and per identity class, how many such
identities exist, how many the engine already compares, and why the rest are not compared. The
result decides which engineering capability can yield at all.

**Depends on:** EV-0A accepted (reads `snapshots/ev0/inventory.json` and the disposable data
roots it names).

**Allowed new files only:** `snapshots/ev0/tools/identity_census.py` (+ one unit test),
`snapshots/ev0/census.json` (counts only), `docs/deepseek/reports/EV-0B.md` (the report AND the
census synthesis). No production source change.

**Rules that matter most:** privacy (counts, class names and identifier PREFIX classes such as
`U`, `K`, `H`, `GK` only; never drawing numbers, titles, file names or text), read-only DB
connections (`file:...?mode=ro`), held-out family excluded, no network/provider/OCR.

## Findings from EV-0A that change this phase (reviewer note)

- Censusable families are the ones with native pages: `set-a`, `set-b`, `bench-wcu`, and the
  corpus families that have `native_pages > 0` in `snapshots/ev0/inventory.json`. Families with
  0 native pages are listed once as `raster_only: not censusable natively` and are EXCLUDED from
  every per-class count (do not report their zeros as findings). Do not run OCR.
- EV-0A found NO strict register page on any set; two structural table-like candidate pages
  exist (set-a, bench-wcu). For the register class report "none found" and the two candidates'
  existence; do NOT read or print their text. Do not spend effort on register counting.
- `set-a` and `set-b` have 0 shared drawing identifiers; do not interpret that as a defect.
- The data roots to read are the `data_root` values in `inventory.json` (read-only).

## Steps

1. **Census tool.** Write `identity_census.py` that opens each family's DB read-only and counts,
   per family and class, how many distinct printed identities occur on exactly one sheet, on
   >= 2 sheets, and — for the >= 2 group — on how many of them a printed VALUE appears on at
   least two of those sheets ("comparable in principle"). Classes (use the engine's own tables,
   find them by Grep; do not re-parse PDFs):
   - element marks: explicit printed marks carried by `dimension_annotations` subjects, tagged
     chains and markers;
   - schedule/table marks: outputs used by `opening_schedule.py` and `foundation_pads.py`;
   - named levels: the inputs `level_consistency.py` reads (kótar with a printed label);
   - printed property statements: concrete class (e.g. C30/37), steel grade, fire rating
     (EI/REI), concrete cover, insulation thickness. Implement a SMALL explicit regex vocabulary
     inside the tool (Icelandic + English), list that vocabulary in the report, and count
     occurrences per sheet and per property;
   - drawing references (callouts and body mentions) with their resolution status;
   - register entries: listed drawings vs imported sheets (only for families EV-0A flagged).
2. **Compared-today counts.** For each class and family: how many of the "comparable in
   principle" identities are already covered by a current comparison/finding
   (`visual_comparisons`, `findings`; current only, not stale). Group the remainder by the
   engine's own persisted refusal/withheld reason; do not invent categories. Report counts per
   reason.
3. **Synthesis in the report** (short, honest, numbers first):
   - table family x class (single / >= 2 sheets / with values both sides / compared today);
   - YIELD GAP per class = comparable in principle minus compared today, with the dominant
     reasons;
   - which class has the largest gap and why (identity missing, value not extracted, refused,
     not implemented);
   - an explicit answer, from the numbers, to: "can this product find cross-drawing DIMENSION
     errors on these sets at all, or is it realistically package QA plus printed-identity
     checks?" ("cannot tell" is allowed if you state what is missing);
   - recommended order for the next capability candidates (properties/tables, register,
     change control between issues, reviewer-confirmed links), each marked `evidence-backed`
     (the census supports it) or `bet` (it does not);
   - limitations: known (non-blind) sets, native only, the regex vocabulary is yours.
4. **Unit test** for the census tool on a synthetic DB in `tmp_path`: counts correct; a write
   attempt on the read-only connection fails.

## Done when

`census.json` and the report exist with counts only; the synthesis answers the questions above.

## Report: `docs/deepseek/reports/EV-0B.md` (10 headings; the synthesis goes under heading 3
"Behaviour" as "Census findings"). Do not start EV-1A.
