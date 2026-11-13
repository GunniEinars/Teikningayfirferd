# EV-9A — Rule-layer precision fixes that do not depend on the identity layer (PRODUCTION CODE)

**Why (reviewer, from adjudicated evidence).** EV-7A and EV-8A showed three clear false positives on real,
untouched sets and one misleading-clean pattern. Each has a deterministic cause in the rule layer and none
needs new technology or a change to title-block extraction (that is EV-9B/EV-9C; R-E1/R-H1 scoping waits
for it). This entry fixes only these four defects and one investigation:

1. **R-I1 interval identity.** On a real detail the engine reported "the same measured interval is marked
   with two different values, 80 mm and 140 mm". Reviewer's reading of the sheet: the 140 is the OVERALL of a
   30 + 80 + 30 chain and the 80 is the MIDDLE member, so they are different intervals (nested/overall
   relation), not a duplicate extent with two values. EV-5A planted recall for R-I1 is 9/9, so the existing
   admission is sound for true duplicates; the missing test is that two readings of one chain whose
   extents are nested (one contains the other, or one equals the sum of members) are never a duplicate-extent
   conflict. Diagnose from the persisted rows first (which test declared the extents "the same"), then add
   the narrowest identity test that excludes nested/overall relations.
2. **R-D1 placeholder.** A legend line of the form "RISER E-1 ON DWG --" (blank placeholder after the
   drawing marker) produced "reference to a drawing that is not in the delivered set". A reference whose
   target slot is an explicit placeholder (`--`, `-`, `XX`, `XXX`, `TBD`, empty after the marker) is not a
   reference. Diagnose where the token E-1 was taken from, and fix it at the earliest stage that owns the
   decision.
3. **R-E2 non-drawing identifier tokens.** A title-block field "Review ID: 24-28777-01A" was treated as a
   drawing reference ("matches 9 sheets", warning). A token printed directly after an explicit
   non-drawing field label (review ID, submittal/permit/contract/job number, phone, fax, kt., VAT, address)
   must not become a drawing reference. Use a small, documented Icelandic and English label list, applied
   at the reference-extraction stage; do not hard-code any file, family or token value.
4. **R-D2 misleading clean.** On every one of 12 blind families R-D2 is reported clean with 0 records
   examined (the rule needs OCR evidence that does not exist in the normal offline profile). A rule that
   examined nothing must be reported as "could not check" (insufficient/not applicable evidence) in the
   persisted evaluation, the coverage contract and the Results/Report coverage wording, never as a clean
   result. Findings do not change.
5. **R-J6 stray evidence box (investigate; fix only if proven).** One real R-J6 finding (a ~20 mm GK level
   difference between two sheets) carries three evidence boxes; one shows an unrelated level value (+34,05)
   that is not part of the claim. Determine from the persisted evidence rows whether this is a wrongly
   attached box, a valid third member of the level set, or a rendering/ordinal mix-up. If wrong, fix the
   evidence builder; if valid, state why in the report and change nothing.

**Depends on:** EV-8A accepted. **Production code changes are allowed in this entry only for these five
items.** Install nothing, build no installer, touch no installed data, no network/provider/OCR. Held-out
family excluded. Do NOT touch `drawing_identity.py`, `titleblock.py`, `identity.py` or any identity
extraction; do NOT change R-E1, R-H1, page role, indexing of dimensions, or any threshold of an unrelated
rule.

## Method (per item, in order)

* **Diagnose first, read-only:** on the disposable EV-0A/EV-8A roots, print counts and rule/stage names only
  (never drawing text, values, file names or coordinates) to show the stage that makes the wrong decision.
  The three known false positives live in family `bench-wcu` (R-E2, R-D1 placeholder) and `set-b` (R-I1);
  locate them by rule id and persisted row, not by printed value.
* **Fix narrowly and deterministically.** No per-family or per-value special cases. Each fix gets its own
  test (positive: the real pattern is no longer a finding; negative: the nearest true case still is a
  finding) on synthetic data in `tmp_path`.
* **Versions:** bump the owning `*_VERSION` constants honestly (`RULE_SET_VERSION`, any rule version,
  `COVERAGE_VERSION`, `CONTRACT_VERSION` only if the projection changes, `INDEX_RULE_VERSION` only if
  persisted indexing semantics change, with the migration/backfill consequence stated). Re-baseline the
  Phase 5H/5I registry hashes only with the logged generators, never by hand.
* **UI/strings:** the R-D2 "could not check" wording needs Icelandic text, i18n contract coverage and the
  existing layout/analysis-copy tests; no other UI change.

## Acceptance evidence (all counts only, in `snapshots/ev9/results_9a.json` and the report)

1. **Before/after census per rule** on three groups, with the before numbers taken from the committed
   EV-7A/EV-8A results: (a) the 10 known native families, (b) the 8 OPEN blind families
   (i1-f01, f03, f07, f08, f10, f12, f13, f16), (c) the 4 SEALED blind families (i1-f02, f04, f05, f06):
   **counts only; do not render, open or describe any overlay or finding for the sealed families.**
2. **No collateral change:** for every rule not named above, the set of finding fingerprints is byte-identical
   before and after on all three groups. For the touched rules the only findings that disappear are the
   known false positives (R-E2 1, R-D1 placeholder 1, R-I1 1; R-D2 reports 12 clean-with-0-examined -> 12
   "could not check"), and NO new finding appears anywhere. Any other difference: STOP and report.
3. **Planted recall re-run** for each touched rule on the same plants as EV-5A (C3 for R-D1, C5 for R-I1;
   R-E2 and R-D2 have no EV-5A class, so use the synthetic tests) with the identity controls: caught counts
   must equal EV-5A's (12/12 and 9/9) with no new side effects.
4. **Full gate suites** exactly as listed in AGENTS.md: `python -m pytest bim_review_engine/tests -q`,
   `npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy`, `test:assistant-context`,
   `cargo test`, the four packaging `.tests.ps1` scripts. Report counts and name the known historical
   baselines; none may be new.
5. **Documentation gate:** README limitation if user-visible, ARCHITECTURE, TESTING, CHANGELOG, and at most
   3 lines under "Latest slice state" in AGENTS.md. State what is not verified.
6. **Native acceptance is NOT required** in this entry (no new surface); say so, and say that R-D2's new
   wording was verified by contract/layout tests only.

Report in the 10 headings; heading 3 carries the diagnosis per item (stage names only), the before/after
census table and the separation paragraph (largest defensible claim; not established: the three fixed
findings are single instances; no claim about unseen layouts). Set the queue status AWAITING_REVIEW. No
commit/push/tag. Do not start any other entry.
