# EV-9A-F — Fix pass after adversarial review of EV-9A (PRODUCTION CODE; builds on the uncommitted EV-9A work)

**Status of EV-9A:** NOT accepted. The reviewer re-ran the 97 touched tests (pass) and read the diff. The
census proved the three known false positives are gone with nothing added, but the diff has holes that the
findings census and the planted-recall re-runs cannot see. Fix them in this entry, on top of the existing
uncommitted EV-9A changes. Do NOT start from scratch, do NOT revert EV-9A, do NOT commit.

**Depends on:** EV-9A work present in the working tree. Same hard rules as EV-9A (no installed data, no
network/provider/OCR, held-out family excluded, **sealed families i1-f02/f04/f05/f06 counts only, never
opened**, no change to identity extraction, R-E1, R-H1, page role or unrelated thresholds).

## Blocking fixes

1. **`INDEX_RULE_VERSION`.** `references.py` runs inside indexing (`indexing.py`), so the R-D1/R-E2 change is a
   persisted-indexing change. Precedent: INDEX_RULE_VERSION 2.9.12 (CONSTRUCTION REVIEW-4, also a references
   change) re-queues pages. Bump to `2.9.20` with the same style of comment (existing indexes re-queue so
   references and anchors are rebuilt; comparator, schema and comparison admission unchanged). Re-baseline
   Phase 5H/5I only with the logged generators and update every test that pins the index rule version.
   **Prove it:** take a copy of an already-indexed disposable root (indexed at 2.9.19), run the ordinary
   pipeline without any force flag and show, by counts, that its pages re-queue and the references/markers are
   rebuilt. State in the report how the "after" roots of the census were indexed (fresh index vs re-queued).
2. **R-D1 drops real references.** `_trailing_cue_has_placeholder_target` returns True when the text after the
   cue is empty. A reference wrapped across runs, for example `sjá teikningu A-101 og teikningu` + next run
   `A-102`, loses A-101 even though A-101 has its own cue before it. Change the rule: the guard applies only
   when the token itself is NOT preceded by a drawing cue in the same sentence AND the slot after the trailing
   cue is an explicit placeholder token (`--`, `-`, `XX`, `TBD`, `N/A`, brackets/underscores). An empty tail is
   NOT a placeholder. Tests (synthetic runs): the legend line `RISER E-1 ON DWG --` is no reference; the wrapped
   `sjá teikningu A-101 og teikningu` + `A-102` keeps A-101; `E-1 ON DWG` + next run `E-101` keeps the E-101
   reference and does not invent E-1 as a reference of E-101.
3. **R-I1 nested exclusion has no floor.** An alternative extent trimmed by just over 0.5 pt at one end is
   currently a "strict sub-interval". C5 planted errors are `half_percent` edits, which at detail scales equal a
   1-3 pt change, so a real two-values-on-one-extent conflict can be hidden. Require ALL of: (a) the alternative's
   drawn length differs from the group extent's length by more than the existing value tolerance (use the value
   tolerance in mm at the declared scale, not the 0.5 pt boundary tolerance); (b) the group extent agrees at
   the declared scale with exactly one of the readings' printed value; (c) the alternative's length at the
   declared scale equals the OTHER reading's value. Add a NEGATIVE test: two values on one extent where the
   other reading has an alternative trimmed by about 1 pt that matches its value (must stay a conflict), and a
   positive test (30+80+30 chain with a 140 overall: no finding). Re-run the EV-5A C5 plants and require 9/9.
4. **Diff the persisted `references` and `markers` rows, not only findings.** A dropped reference that used to
   resolve leaves no finding either way. Over the 22 EV-7A/EV-8A roots (sealed families: counts only) compare
   reference and marker rows before and after: report, per guard (non-drawing label, placeholder trailing cue),
   the number of dropped rows, and for the known and OPEN families list the dropped rows by label class and
   stage only (never text). Then audit the label list: several patterns are unanchored word suffixes
   (`leyfi`, `staður`, `samning`, `job`, `contract`). Require a word boundary before each label word, drop
   `staður`/`sta(d|ð)ur` and any pattern that can end a normal Icelandic word, and add tests that a real
   reference after `verkstaður`, `starfsleyfi`-like words or `SEE CONTRACT DRAWING` is kept. Report any dropped
   row that on inspection was a real reference and fix the guard until none is.
5. **R-D2 on native-only runs.** After EV-9A every native-only set (no raster pages) carries a "not a clean
   result" R-D2 line in Results and both PDFs. That is noise. "Could not check" is only true when the run HAS
   raster/image-only pages that would need OCR documentary evidence and none was examined. For a run with zero
   raster pages persist `not_applicable` (reason: no scanned pages), no coverage limitation line, no PDF line;
   for a run with raster pages and no OCR evidence keep `insufficient_evidence`, the contract state
   `could_not_check`, the limitation and the PDF line. Tests for both. Report the counts per root (22 roots).

## Non-blocking, also do

6. `report_pdf.py` must find the R-D2 limitation from the contract `state` (`could_not_check`), not by matching
   an Icelandic substring.
7. **Prove the 19 failing tests pre-date EV-9A:** create a throw-away `git worktree` of `HEAD` in a temp
   directory, run the 19 failing test ids there, report that they fail identically, then remove the worktree.
8. **The assistant-intent test (17 vs 18).** `test_core_ai_6_context_assistant.py` expects 17 intents; the
   committed source has 18 since the EV-3D `findings.chain_member` intent. This slipped through the reviewer's
   EV-3D acceptance (the reviewer says so). Fix it as its own small change with its own CHANGELOG line, by
   asserting the intent set including `findings.chain_member`, not just a number.

## Acceptance evidence (counts only, in `snapshots/ev9/results_9a_f.json`; report `docs/deepseek/reports/EV-9A-F.md`)

* the re-run of everything EV-9A reported: per-rule before/after finding census on known / open blind / sealed
  groups (still: removed exactly R-D1 1, R-E2 1, R-I1 1; added 0), plus the new reference/marker row diff and
  the R-D2 per-root counts;
* planted recall C3 12/12 and C5 9/9, 0 side effects;
* the focused suites, the full Python gate (named baselines only; 19 failures proven pre-existing or fixed),
  desktop typecheck + layout + analysis + assistant-context, `cargo test`, the four packaging guards;
* documentation gate updated again (CHANGELOG, TESTING, ARCHITECTURE/README where EV-9A text now changes,
  AGENTS.md at most 3 lines);
* honest boundaries: no native GUI acceptance; no independent review.

Set the queue status AWAITING_REVIEW. No commit/push/tag. Do not start any other entry.
