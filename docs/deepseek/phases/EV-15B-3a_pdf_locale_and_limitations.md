# EV-15B-3a — PDF reports in English, part 1: locale infrastructure, findings text, limitations and execution status

**Why.** Both PDF reports (`report_pdf.py`, 268 KB, ~1,190 Icelandic strings) must be producible in English. It is too large
for one entry; EV-15B-3a builds the infrastructure inside the report module and converts the first sections; 3b-3d convert
the rest. `ReportOptions.locale` ("is"/"en", default "is") already exists (EV-15B-2-0) and is passed from the app's setting.

## Read first
The conversion guide, the design doc, EV-15B-2 report, `report_pdf.py` in windows of at most 200 lines (use Grep for function
names; the file map is in `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md` section 4 plus your own `grep -n "^def \|^class "`).

## Scope
1. **Infrastructure (do this first, test it, then convert).**
   - `collect_report_data(db, run_id, options)`: resolve English finding text through `EnglishResolver(db.conn)` and add
     `title_en`/`summary_en`/`detail_en`/`uncertainty_en` (and `reviewer_action_en` if the module prints it: add the
     resolver mapping for that field) to every finding dict, exactly as `review_contract._attach_english_text` does. In the
     PDF, a finding block prints the English text when `options.locale == "en"` and a stored message exists; otherwise the
     Icelandic text, and the report states once, near the findings heading, how many findings are shown in Icelandic
     because they were analysed before English text existed (use the same counts as the contract's `english_text`).
   - A tiny helper `_t(options_or_data, message)` (or equivalent) so section functions render `message.render(locale)`.
   - Page text language marker: the PDF metadata `lang` entry (`/Lang`) follows the locale if the module sets one; if it does
     not set one, do not add it.
2. **Sections converted in 3a:** `_limitations`, `_v1_visual_limitation_lines`, `_provider_limitation_lines` (lines ~695-1250),
   `_execution_status_projection`, `_v1_visual_callout`, `_provider_mode_label`, `_source_verification_callout` (lines
   ~2277-2640).
3. New catalogue files `messages/cat_report_limitations.py`, `cat_report_status.py`; tests `tests/test_ev15b3a_*`.
Not allowed: layout changes, font changes, any change to the Icelandic report output (it must stay byte-identical in
extracted text), version bumps other than `REPORT_VERSION` (bump it once, by one patch level, because the English report now
exists: state the new value and update the tests that pin it, Grep first).

## Method
Golden = the extracted text (all pages, in order) of the standard fixture reports in `locale="is"`: use the same fixtures the
existing report tests use (`tests/test_phase5d_report.py`, `tests/test_core3b_cross_revision.py::test_contract_and_both_pdfs_expose_revision_meaning`,
`tests/test_core3bp_pdf_truth.py`); capture BEFORE editing; after, `locale="is"` text must be identical except the sections
you have not converted do not change either. For `locale="en"`: the text of the converted sections contains no
Icelandic-only letters outside declared data (drawing names, user-entered metadata). Claim-bearing sentences (limitations,
what was not examined, "does not confirm") are listed by key for the reviewer.

## Done means
Icelandic report text 0 differences on all fixtures; English sections green; existing report tests green (list with counts);
`REPORT_VERSION` bumped once and its pins updated; report lists keys, untouched sections and anything unconverted with file:line.
