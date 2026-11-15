# EV-15B-3d — PDF reports in English, part 4: AI section, input accountability, the management report and the report footer

**Why.** Continuation of EV-15B-3a for the English PDF reports.

## Scope
Converts `_ai_section`, `_measurement_subject_note`, `_input_accountability_section`, `_management_body` (the management
report; about 725 lines, split your work by sub-section and commit nothing between) and `_finish_report`/footers (lines
~4143-5316), plus the report titles and file-level strings elsewhere in the module that earlier entries did not cover (run a
sweep: list every remaining Icelandic string literal in `report_pdf.py`; the report must end with an empty list or an explicit
reason per entry). New catalogue files `messages/cat_report_ai.py`, `cat_report_management.py`; tests `tests/test_ev15b3d_*`.
The management report is the document handed to management: its summary sentences and the statement that the result does not
confirm the design as a whole are CLAIM-BEARING; the English wording must match the strength of the Icelandic.

## Read first
`docs/deepseek/reports/EV-15B-3a.md` (the infrastructure, helper names, goldens and what worked), the conversion guide, the
design doc. Read `report_pdf.py` in windows of at most 200 lines.

## Method, done means, stop conditions
Exactly as EV-15B-3a: golden = extracted text of the standard fixture reports in `locale="is"` captured BEFORE editing and
identical after; `locale="en"` sections contain no Icelandic-only letters outside declared data; claim-bearing sentences listed
by key; existing report tests green (list with counts); no layout/font change; no `REPORT_VERSION` change in this entry (3a
bumped it once for the whole English report). Report any Icelandic string you could not convert (file:line, reason).
