# EV-16A2 — Drawing Review workspace at the SUPPORTED window sizes (capture and measurement only)

**Why (reviewer + advisor, 2026-11-15).** EV-16A captured 1440x900 and 1024x700. 1024x700 is below the declared minimum window
(`minWidth 1180`, `minHeight 720`) and nobody has looked at the review workspace at the sizes a drafter actually has: a
1920-wide laptop at 125-150 % Windows scaling is 1536 or 1280 logical pixels wide. EV-16A showed that at 1440 each PDF viewer is
about 220 px wide and its toolbar wraps to four rows. This entry measures the width budget at every supported size so the
reviewer can design the fix. NO code, CSS, i18n or test change.

## Isolation
Exactly as `docs/deepseek/phases/EV-16A_ui_capture_and_inventory.md` ("Isolation") and the EV-16A report (recipe, isolated roots
under `%TEMP%\kilo\ev16a2\gui\`, reuse the tools you made in `%TEMP%\kilo\ev16a\tools\`). Same synthetic project and the same
two findings (one with a missing target drawing, one duplicate-sheet finding) plus the previous-decision banner state you
already built. Forbidden: everything the EV-16A isolation lists, the installed 0.10.0, real data, commit, push, build, install.

## Matrix
Sizes (logical viewport, device scale 1): **1180x720, 1280x720, 1366x768, 1536x864, 1920x1080**. Languages: Icelandic and
English. Views: Drawing Review with a finding that HAS a target PDF (create a second finding pair or a synthetic pair so
BOTH viewers show a drawing; if impossible, say so), Drawing Review with a finding whose target drawing is missing, Drawing
Review with the previous-decision banner, Drawing Review empty, Results with findings, Projects with the project page.
Name files `<view>__<lang>__<WxH>.png`.

## Measurements to record per size (a table in the report, from the live DOM, not estimated)
1. Width in px of: the finding list column, the left viewer, the right viewer, the details column, the finding-navigation
   toolbar. Number of text rows (wrapped lines) of each viewer toolbar and of the finding counter.
2. Visible height in px of the PDF canvas area of each viewer (the drawing itself) and what fraction of the viewer it is.
3. Whether the toggle/collapse controls in the viewer header (the chevrons, the layout toggle in the finding-navigation bar)
   work, and what each one changes (describe what the user sees; capture before/after screenshots at 1366x768).
4. Whether a horizontal scrollbar appears anywhere and where.
5. For `test:layout:browser`: which of these sizes it covers today and whether its Review check ever selects a finding.

## Report
Per `WORKFLOW.md` section 7 plus the table above, a ranking of the sizes by how cramped the review workspace is, and one
paragraph stating what a drafter on a 1920x1080 laptop at 125 % scaling (1536x864) sees. Evidence only: no redesign proposal.
