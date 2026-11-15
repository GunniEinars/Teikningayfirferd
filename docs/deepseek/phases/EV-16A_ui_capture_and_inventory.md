# EV-16A — UI capture and defect inventory (both languages, two window sizes); capture and diagnosis only

**Why (reviewer + advisor, 2026-11-15).** The owner asked whether the UI is as good as it can be. The reviewer cannot judge
what has not been looked at in a systematic way. Known open items: Icelandic review pane titles are clipped (only a tooltip
exists), `npm run test:layout:browser` has 3 known failures on the project page, case 14 (a failed-removal discard does not
survive a page reload). This entry produces the evidence; it changes NO product code. The reviewer decides what to fix in EV-16B.

## Isolation (non-negotiable)
Follow exactly the recipe of `docs/deepseek/reports/EV-15A-N.md` / `docs/deepseek/phases/EV-15A-N_native_dev_acceptance.md`
("Isolation"): source app (dev server `http://127.0.0.1:1420/`), NEW isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`,
`WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev16a\gui\`, attach only to the verified application target, prove the data
directory is under `%TEMP%\kilo\ev16a\`, no network/provider/OCR, disposable synthetic drawings only (reuse the EV-15A-N
generators under `%TEMP%\kilo\ev15\` or the `drawing_pdf` test helper). Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`, the
installed 0.10.0 application, real projects/drawings, the USB, any held-out family, commit, push, build, install.
Screenshots and logs go to `%TEMP%\kilo\ev16a\shots\` (never into the repo; the reviewer will open them).

## Part 1 — screenshot matrix
For EACH reachable production view (Projects list, new-project wizard, project page, Results with findings, Drawing Review
with a finding selected, previous-decision banner when constructible, Settings drawer, dialogs and toasts you can trigger,
empty states) capture a full-window screenshot in each of the 4 combinations:
Icelandic 1440x900, Icelandic 1024x700, English 1440x900, English 1024x700.
Name files `<view>__<lang>__<WxH>.png`. Keep a table in the report: view, combination, file, "looks clean" or the defect.
A defect is: clipped/overflowing/overlapping text, truncated labels without a tooltip, misaligned controls, unreadable
contrast, a control that is unreachable at 1024x700, scroll traps, inconsistent spacing between the same component on two
views, a visible untranslated or mixed-language string that is NOT engine-written text.

## Part 2 — root causes (read-only)
1. Run `npm run test:layout:browser` and report the 3 failing cases: for each, the exact assertion, what a user would actually
   see (reproduce it in the app and capture it), and the root cause in the source (file and selector, no fix).
2. The Icelandic review pane titles (`review.left`, `review.right` and the `.pane-title` rule): measure available width versus
   text width at both sizes, state what a user sees, and list two candidate fixes with their trade-offs (do not apply either).
3. Case 14: reproduce it, state the exact user-visible consequence (what is lost, and when), and say whether it can happen with
   ordinary use or only when storage is denied.

## Part 3 — usability observations (no judgement calls, evidence only)
Record, with a screenshot each, anything that would slow down or confuse a first-time user (the intended user is a technical
drafter opening the app for the first time and running new project -> full analysis -> review -> report): unclear next step,
missing progress feedback during a long analysis, dead ends, jargon, destructive actions without clear confirmation, controls
whose purpose is not obvious. Do not propose redesigns; list the observation and its location.

## Out of scope
Any code change, any fix, i18n edits, CSS edits, test edits. Noticed problems go in the report under Observations.

## Report
Per `WORKFLOW.md` section 7, plus: the screenshot table (Part 1), the three root causes (Part 2), the observation list
(Part 3, ranked by how likely a first-time user is to hit it). Counts and file names only for synthetic data are fine.
