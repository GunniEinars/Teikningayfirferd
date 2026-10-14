# Phase 5F — Practical user evaluation procedure (engineering user)

Purpose: measure the *practical usability* of Teikningayfirferð on one Windows
computer with a real, non-confidential project folder. This is a **procedure to
run**, not results. Timings below are **PENDING** until a genuine human session
is observed; no timing here is invented or estimated.

## Setup

1. Launch the installed app (`bim-teikningar.exe`).
2. Settings → confirms the Python interpreter is found and the engine reports OK.
3. AI key (if using the assisted features): Settings → paste key → *Prófa
   tengingu* (connection test). Record the first-run error message text if the
   key is absent (it must be clear Icelandic).

## Workflow to exercise (record wall-clock time for each step)

| # | Step | What to capture | Status |
|---|------|-----------------|--------|
| 1 | Select and register a project folder | time from click to "registered" | PENDING |
| 2 | Create + confirm AI-assisted project metadata | time; number of edits/rejections | PENDING |
| 3 | Run analysis | wall-clock duration; progress states seen | PENDING |
| 4 | Count findings requiring manual verification | number of findings surfaced | PENDING |
| 5 | Average human review time per finding | time per confirm/reject decision | PENDING |
| 6 | Rejected / incorrect suggestions | count + short reason per rejection | PENDING |
| 7 | Generate and inspect a PDF report | time; save-dialog behaviour | PENDING |
| 8 | Failures, confusing states, unnecessary clicks | free-text notes per occurrence | PENDING |

## Measurements to report (denominators matter)

- **Time to register a project folder** — PENDING.
- **Time to create/confirm AI-assisted metadata** — PENDING.
- **Analysis duration** — PENDING.
- **Findings requiring manual verification** — PENDING (these are *candidate*
  findings until a human confirms; they are **not** independently confirmed
  engineering errors).
- **Average human review time per finding** — PENDING.
- **Rejected / incorrect suggestions** — PENDING.
- **Time to generate and inspect a PDF report** — PENDING.
- **Failures / confusing states / unnecessary clicks** — PENDING.

## Rules for this session

- Use a **non-confidential** folder only.
- Do not infer accuracy from step counts: a folder with few findings proves
  nothing about real-world engineering accuracy.
- Record actual denominators (how many drawings, how many findings, how many
  were human-confirmed).
- Any step not observed stays **PENDING** — never promoted to "passed".
- The OS-native save dialog is a **human-verified** item; if it is not exercised
  in front of a person, it stays **PENDING**.
