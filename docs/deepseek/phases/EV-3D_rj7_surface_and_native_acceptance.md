# EV-3D — Show R-J7 to the user: Results, Review, both PDFs, assistant, native acceptance

## RESUME (reviewer, 2026-11-13) — read this first

Your first run stopped at the (wrong) cost gate. The reviewer re-ran your surface tests (115
passed), the desktop typecheck and 147/147 layout checks: the surface work is accepted as
implemented. Do NOT redo it. Resume and finish only what is missing, appending to the existing
`docs/deepseek/reports/EV-3D.md` (add a `## Resume` section, keep the first run's text):

1. **Cost gate:** record the waived gate and the new stop rule (item 8 below); one line, no re-measure
   unless a source changed.
2. **Re-prove the detection after your wording change (required by item 7 and not yet evidenced):**
   re-run the EV-3A parity P2-P5 and the EV-3C A1 (10 findings planted, 0 identity) and A2 (0
   untouched, 2 gated_out) with `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.1; report exact counts. If any
   differs, STOP and report.
3. **Native acceptance (items 6 and 9):** do the full native Tauri/WebView2 journey in the source
   app on isolated roots exactly as written, including restart persistence, both PDFs through the
   native Save As dialog, the assistant answer, the identity-control project and the
   scale-mostly-unverifiable family check. Also confirm in the app that the finding text shows whole
   millimetres (no "1300.0"). If the native app cannot be driven, say exactly which step failed and why.
4. **Then** set the queue status to `AWAITING_REVIEW` (or `BLOCKED` with the exact cause).

**Depends on:** EV-3C accepted. **Owner decision (2026-11-13):** the end state is ON for the
normal full review; this entry makes the finding visible and verifies it in the real app.

## Scope

1. **Results and Review.** The R-J7 finding appears in the ordinary findings list and the grouped
   issue view under its category, advisory/inquiry styling, with the Icelandic text approved in
   EV-3C. Opening it in Review shows the two-anchor evidence in the existing viewer: the member's
   text box and the overall's text box highlighted on the page, the drawn extent of the member (the
   two extension lines) marked, and a small evidence block listing the member's printed value, its
   geometric length, the overall's printed value and the geometric sum (the numbers come from the
   contract record; the UI computes nothing). Reuse the existing viewer focus and evidence-marker
   components; no new viewer.
2. **Coverage in Results.** Show the R-J7 coverage block from EV-3C: examined chains and the
   explicit count of members it could not check (gate, no usable extension-line pair, unit lost),
   so "no R-J7 findings" is never presented as "no dimension errors". One sentence of plain
   Icelandic explains the check's limited scope (it inspects only dimensions that form a chain with
   an overall dimension).
3. **Both PDF reports** (management and detailed): the finding in its category section with the
   same evidence and the same advisory wording; the coverage line in the limitations; stale
   findings excluded from confirmed buckets as for other rules. `REPORT_VERSION` bump.
4. **Assistant.** The offline review assistant answers "hvað er R-J7 / hvaða hlutmál stangast á við
   heildarmálið" from the contract (counts, the finding records, the limited scope and the
   advisory status), without inventing which value is right. `ASSISTANT_VERSION` bump. No model,
   provider or network.
5. **Review actions.** Accept/reject/defer/resolve and bulk review work on the new finding like any
   other; previous-decision carry-over (Phase 3A/3C) works for it (derive-on-read, no auto-apply).
6. **Native acceptance in the real source app** (isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/
   `WEBVIEW2_USER_DATA_FOLDER`, WebView2 CDP to the verified application target only, per AGENTS.md
   browser-safety rules): fresh folder import of a disposable copy with ONE planted typo, ordinary
   full review, the finding visible in Results, evidence opened in Review with both boxes painted,
   a review decision saved and surviving an app restart, the assistant answer, both PDFs through
   the native Save As dialog (management and detailed) with the finding and coverage line present,
   and an identity-control project that shows no R-J7 finding. Console/page/request errors must be
   zero.

7. **Number formatting (bounded wording fix).** The accepted R-J7 summary prints the geometric
   length with a float tail (for example "1300.0 mm"). Printed values are whole millimetres; the
   geometric length must be shown as a whole number of millimetres when it is within 0.5 mm of one,
   otherwise with one decimal. This is the ONLY change allowed to `dimension_chain_member.py` in
   this entry (message formatting; patch version bump); re-run the EV-3A parity checks P2-P5 and the
   EV-3C A1/A2 counts afterwards and report that they are unchanged (10 findings on the planted
   roots, 0 identity, 0 untouched).
8. **Cost.** Measure the incremental detect time R-J7 adds on the 116-sheet set (set-a), the
   44-sheet set (set-b) and the 49-sheet WCU set (median of 3 runs each, with R-J7 enabled versus the
   same detect with it skipped via a local test switch that is NOT committed); report seconds.
   Reviewer revision (2026-11-13, after your first run): the 10 % gate was written against detect
   time, which is a few seconds and a small share of a review; it was the reviewer's wrong gate and
   is WAIVED. Your measurement stands (about +0.2 to +2.2 s). The meaningful gate is the share of the
   whole review (extract + index + detect, from `snapshots/ev0/inventory.json`: set-a about 102 s,
   set-b about 45 s, WCU about 63 s) which is about 2 % on set-a, 2-3 % on set-b and under 1 % on
   WCU. New stop rule: stop only if R-J7 adds more than 10 % of the whole-review time or more than 10 s
   on a 116-sheet set. Do not optimise in this entry (your proposal file stays a backlog item).
9. **A family where scale mostly cannot be verified.** Use a disposable copy of the WCU set (or the
   other family with the lowest scale-agreement) to confirm in the native app that Results shows
   the R-J7 coverage block with a large skipped count and an explicit plain-language statement that
   the dimensions could not be checked against the drawing scale, rather than an empty, clean-looking
   section. Never use the held-out family.

## Acceptance

B1 native journey above passes with exact counts and screenshots kept private under `%TEMP%`
(report class names only); B2 TypeScript typecheck, layout and contract tests, Rust tests, Python
focused suites and packaging guards pass (report counts; known baselines named, none new);
B3 localisation contract test covers the new strings; B4 documentation gate (README limitation,
ARCHITECTURE, TESTING, CHANGELOG, AGENTS paragraph <= 12 lines) current. Counts only in anything
published; never print drawing text, numbers, titles, file names or coordinates.

## Hard rules

No provider/OCR/network, no MAIN/PILOT/USB/installed data, no installer, no commit/push/tag.
Do not change R-J7 detection or the frozen definition here; if the UI needs a field the contract
lacks, STOP and report it. Do not start another entry.
