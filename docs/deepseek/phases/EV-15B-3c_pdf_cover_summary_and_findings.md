# EV-15B-3c — PDF reports in English, part 3: cover, summaries, issue groups, package review and finding blocks

**Why.** Continuation of EV-15B-3a for the English PDF reports.

## Scope
Converts `_cover_branding`, `_cover`, `_finding_counts`, `_comparison_subject*`, `_finding_category_rows`, `_count_is`,
`_issue_group_rows`, `_issue_occurrence_index_section`, `_issue_group_section`, `_package_*` and `_package_review_section`
(lines ~3402-4143) and the finding/evidence blocks `_chain_member_evidence_block`, `_cross_view_evidence_block`,
`_revision_pair_evidence_block`, `_finding_block`, `_evidence_text` (lines ~5317-5812). Category names shown in the report come
from `presentation_is`; add the English counterparts from `desktop/src/presentation_en.json` (the same vocabulary the interface
uses) as a Python catalogue `messages/cat_report_presentation.py` and keep the Icelandic source unchanged. New catalogue
files `cat_report_cover.py`, `cat_report_findings.py`; tests `tests/test_ev15b3c_*`.

## Read first
`docs/deepseek/reports/EV-15B-3a.md` (the infrastructure, helper names, goldens and what worked), the conversion guide, the
design doc. Read `report_pdf.py` in windows of at most 200 lines.

## Method, done means, stop conditions
Exactly as EV-15B-3a: golden = extracted text of the standard fixture reports in `locale="is"` captured BEFORE editing and
identical after; `locale="en"` sections contain no Icelandic-only letters outside declared data; claim-bearing sentences listed
by key; existing report tests green (list with counts); no layout/font change; no `REPORT_VERSION` change in this entry (3a
bumped it once for the whole English report). Report any Icelandic string you could not convert (file:line, reason).
