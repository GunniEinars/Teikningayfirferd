# EV-11A — R-D1 "foreign typo" gate and identity-coverage honesty (PRODUCTION CODE)

**Why (EV-10B, blind second intake, reviewer adjudication).** On 8 open unseen families the unchanged app raised
16 findings; every one is `inquiry`. The reviewer looked at 14 of them (the other 2 are R-H1 sheet-convention
notes on a mixed-source set, true but low value):

* 13 of 13 `R-D1` findings are the SAME sub-path, class `foreign_typo` ("reference carries a project number
  that does not match the set"). They were: 5 product/model codes in a fixture schedule (`BP-24-LS/8CS-...`),
  5 references to a sheet SERIES ("refer to A500 SERIES sheets", `E500`, `M500`, `P500`), 1 print-stamp date
  (`11.06.2025 17:18` read as an identifier) and 2 references to a drawing of ANOTHER discipline's set
  (`Sjá teikningu R-002`, the sheet is not in this PDF). **None was a real typo.** Earlier known/blind roots
  have 2 `foreign_typo` findings in total, the 15-finding class has 0 confirmed real ones.
* Mechanism (rules.py, `foreign_typo` branch): a reference prefix is a "typo" when it is within edit distance 1
  of any collection prefix. For 1-3 character prefixes (`BP`, `R`, `A500`-like short codes) almost any prefix
  is within distance 1 of some other short prefix, so the test says nothing.
* A second, quieter problem: family `i2-f10` has 164 drawing pages, **0** extracted sheet numbers and 0
  findings, and its cross-sheet rules are `not_applicable` or evaluated "clean" on zero identities. Nothing in
  the result tells the user that duplicate-number, convention and reference checks could not be assessed.

**Depends on:** EV-10B accepted. Same hard rules as EV-9A-F: no installed data, no network/provider/OCR,
held-out family `case-USK23080234` untouched, no change to identity/title-block extraction, R-E1 logic,
page role or unrelated thresholds. **Sealed families** (`i2-f01`, `i2-f02`, `i2-f03`, `i2-f08`, `i2-f09`,
`i2-f11`, `i2-f14` and intake-1 `i1-f02`, `i1-f04`, `i1-f05`, `i1-f06`): you may re-run the pipeline on their
existing disposable roots to prove the version bump re-queues pages, but report ONLY pooled counts over all
sealed families together (per rule and totals), never per family, never any page/text/identifier/finding, and
never tune on them.

## Blocking requirements

1. **Short-prefix gate for `foreign_typo`.** A reference is classified `foreign_typo` only when the typo
   comparison is meaningful: both the reference prefix and the matching collection prefix have at least 4
   characters after normalisation AND they differ by exactly one edit; otherwise the reference keeps the
   structural class it would have had without the near-match (`external` for an unknown prefix). Choose the
   minimum length from the measurements below and justify it in the report; do not guess. Planted-typo tests
   (synthetic) must still produce `foreign_typo`: a sheet id such as `21031-TC-902-...` referenced as
   `21013-TC-902-...` in a set whose sheets carry `21031` must remain a finding; `BP-24-LS` in a set whose
   sheets are `A-101`, `E-201`, `R1 -11` must NOT.
2. **Series references.** A reference token immediately followed (same run) by `SERIES`/`SERIE`/`SÉRÍA`/
   `SERÍA`/`FLOKKUR` or introduced by `SERIES` is a reference to a group of sheets, not to one sheet: it is
   not extracted as a single-sheet reference. Index-time change (`references.py`).
3. **Date and time stamps are not identifiers.** A token of the form `dd.mm.yyyy`, `dd.mm.yy`, `yyyy-mm-dd`,
   optionally with a time, and a token fused to one (the observed `11.06.202517`) is rejected as a reference.
   Test with both forms and with a real identifier that merely contains digits and dots (kept).
4. **`INDEX_RULE_VERSION` bump** (existing indexes re-queue; precedent 2.9.12 and 2.9.20) and every other
   touched version (`R-D1` rule version, `RULE_SET_VERSION`, `COVERAGE_VERSION`, `CONTRACT_VERSION`, PDF
   `REPORT_VERSION`, assistant version only if its text changes): bump each by exactly one minor step and list
   old -> new in the report. Re-baseline Phase 5H/5I only with the logged generators; update every test that
   pins a changed version. **Prove the re-queue** on a preserved root indexed at the previous index version:
   run the ordinary pipeline without a force flag and show, by counts, that its pages re-queue and
   references are rebuilt (as EV-9A-F did, 49/49).
5. **Identity-coverage honesty.** When the share of drawing pages with an extracted sheet number is below 50 %
   (and the run has at least 5 drawing pages), persist a coverage limitation and a contract state
   `identity_low` for the cross-sheet rules (R-E1 duplicate number, R-H1 convention, R-D1 unresolved
   reference, R-E2 conflicting target): wording in Icelandic, e.g. "Á N af M blöðum fannst ekkert
   teikninganúmer, því var ekki hægt að meta afrit, auðkennavenju og tilvísanir milli blaða". Mirror the
   R-D2 `could_not_check` work: Results, Review/assistant text where the state is shown, both PDFs; key the
   PDF on the contract state, not on a substring. Define "drawing page" with the existing page-role/EV-8A
   rule the app already uses; do not invent a new classifier. A run at or above 50 %, or with fewer than 5
   drawing pages, is unchanged. Report, per root of the 22 earlier + 8 open intake-2 roots, whether the
   limitation fires (counts only) and say plainly how many EXISTING known families would now carry it (the
   9B baseline shows several native families with very low identity rates, so this is expected and must be
   stated, not hidden).
6. **R-D1 "clean" with zero identities.** Read how `i2-f10` reached `evaluated_clean` for R-D1 (5 scopes,
   50 records examined) while no page has an extracted sheet number. If a reference was "resolved" without any
   identity to resolve against, report exactly how; if the clean result cannot be justified, change it to
   `insufficient_evidence` with a reason. If it is justified (for example references resolved to
   non-sheet targets), say so with counts and change nothing.

## Acceptance evidence (counts only; `snapshots/ev11/results_11a.json`, report `docs/deepseek/reports/EV-11A.md`)

* Per-rule before/after finding census on the 22 earlier roots + the 8 open and, pooled only, all sealed roots:
  required outcome: the 15 `foreign_typo` findings leave or are re-classed, nothing is added, every other rule
  count is identical (R-D1 `missing`/`malformed`, R-E1, R-E2, R-H1, R-I1, R-J7). List any other change.
* Persisted `references` row diff (before/after) per guard (short prefix, series, date) on the same roots: number
  of dropped/re-classed rows by label class only; the reviewer will inspect any dropped row of a KNOWN root.
* Planted recall re-run: EV-5A C3 (dead references) 12/12 and C5 (duplicate extents) 9/9, 0 side effects, plus
  the new synthetic typo tests.
* Focused suites, full Python gate (named baselines only), desktop typecheck + layout + analysis +
  assistant-context, `cargo test`, the four packaging guards; documentation gate (CHANGELOG, TESTING,
  ARCHITECTURE/README where text changes, AGENTS.md at most 3 lines).
* Honest boundaries: no native GUI acceptance, no independent review; the 13 adjudicated findings are the
  basis of the gate, so the reviewer will re-judge the survivors on the open roots.

Set the queue status AWAITING_REVIEW. No commit/push/tag. Do not start any other entry. Do not edit
`snapshots/ev9/` or `snapshots/ev10/` files.
