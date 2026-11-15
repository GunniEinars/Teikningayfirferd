# EV-15B-3b — PDF reports in English, part 2: comparison text and the technical report body

**Why.** Continuation of EV-15B-3a for the English PDF reports.

## Scope
Converts `_comparison_state_counts` ... `_cmp_detail_pairs` (comparison reading, side labels, duplicate-submission and
grid-correspondence text, location, basis and detail pairs; lines ~1869-2276) and `render_report` (the technical report body;
lines ~2637-3402). New catalogue files `messages/cat_report_comparison.py`, `cat_report_body.py`; tests `tests/test_ev15b3b_*`.
Comparison wording is CLAIM-BEARING: a comparison that is only an advisory/type-level indication must stay exactly that
in English (never 'confirmed', 'proves' or 'error' where the Icelandic says 'possible', 'indication' or 'not a confirmed
design error').

## Read first
`docs/deepseek/reports/EV-15B-3a.md` (the infrastructure, helper names, goldens and what worked), the conversion guide, the
design doc. Read `report_pdf.py` in windows of at most 200 lines.

## Method, done means, stop conditions
Exactly as EV-15B-3a: golden = extracted text of the standard fixture reports in `locale="is"` captured BEFORE editing and
identical after; `locale="en"` sections contain no Icelandic-only letters outside declared data; claim-bearing sentences listed
by key; existing report tests green (list with counts); no layout/font change; no `REPORT_VERSION` change in this entry (3a
bumped it once for the whole English report). Report any Icelandic string you could not convert (file:line, reason).
