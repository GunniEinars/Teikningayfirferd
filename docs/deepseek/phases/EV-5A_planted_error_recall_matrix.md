# EV-5A — Which kinds of real drafting error does the app catch, and which does it miss? (planted-error recall matrix)

**Why (owner question, 2026-11-13: "which error did the app miss on a real set?").** The owner cannot
name a miss and asked for it to be measured. Instead of asking for a human example, plant single,
realistic errors of several different kinds in disposable copies of real drawings, run the ordinary
production pipeline, and record per error class: planted, caught, missed, and why. R-J1/R-J7
(dimension chain) already have this evidence (EV-1C-F, EV-3C A1: 10 of 12) and are NOT repeated; this
phase covers the other classes so the product has an honest recall table.

**Depends on:** EV-3D accepted (done). Reuse `snapshots/ev1/tools/mutate_pdf.py`
(`replace_native_text`, realised-delta and outside-region-identical guards) and the EV-3C A1 driver
pattern (`%TEMP%\kilo\ev3c\a1_replant.py`: disposable roots, ordinary full-review profile, no OCR, no
provider). Work only on disposable copies under `%TEMP%\kilo\ev5a\`. Held-out family excluded. No
network/provider/OCR. No change to any production source, flag, schema or version.

**Allowed new files only:** `snapshots/ev1/tools/ev5a_recall_matrix.py`, one unit test file,
`snapshots/ev1/results_5a.json` (counts and class names only), `docs/deepseek/reports/EV-5A.md`.
Private ledger (page, original/changed text, class) under `%TEMP%\kilo\ev5a\` ONLY, never printed
into a report or the repo. Tool output: counts and class names only, never drawing text, numbers,
titles, file names, identifiers or coordinates (in probes either).

## Error classes to plant (one single-token edit each; native text only)

| Class | Edit | Expected catching rule(s) |
|---|---|---|
| C1 duplicate drawing number | change a sheet's printed title-block drawing number to the printed number of another sheet in the same set | R-E1/R-E2 |
| C2 foreign project number | change one sheet's printed title-block project number to a different plausible number | project-identity inquiry |
| C3 dead cross-reference | change the target token of a printed drawing reference/callout to an identifier that exists nowhere in the set | R-D1 |
| C4 level contradiction | change one printed finished-floor/tagged level value on a sheet that has a same-series partner sheet with the same level set | R-J6 / project-property |
| C5 duplicate extent, two values | on a pair of readings that measure the same extent (R-I1 population), change one | R-I1 |
| C6 undefined type mark | change a door/window type mark on an elevation/plan to a mark the schedule does not define | R-J3 |
| C7 revision letter | change one sheet's printed revision to a different letter where the same drawing number appears twice | cross-revision / R-E-class |
| C8 title/scale text | change a printed scale label (for example 1:50 to 1:100) on a view that has at least 3 dimensions | none expected today (EV-4A is measuring the shadow); record as expected-miss, not as a defect of this phase |

For each class choose eligible plant sites by VALUE-FREE persisted evidence only (the persisted
rows that the production rule itself reads), never by printed value. If a class has no eligible site
in any of the 10 non-held-out families, record `no_eligible_site` (that is a finding about coverage
of the corpus, not a pass).

## Steps

1. **Inventory eligible sites per class per family** (counts). Cap at 6 plants per class per family
   and 24 per class overall; spread over families; deterministic selection (sorted keys, fixed seed).
2. **Plant** with `replace_native_text`; keep a plant only if the realised-delta and
   outside-region-identical guards pass and the production extractor re-reads the changed token as
   native text at the same place. Count `mutation_failed` per class with its failure class.
3. **Run the ordinary production pipeline** (scan, extract, index, detect, normal full-review
   profile) on each planted copy AND on an identity-control copy of the same set (no edit). One batch
   per (family, class) is acceptable; batch several plants of one class only when they are on
   different pages and different drawings.
4. **Score** per class: `caught_expected` (a NEW finding of an expected rule whose evidence
   references the planted page), `caught_other` (a new finding of another rule referencing the
   planted page), `missed`, and `side_effect_findings` (new findings NOT on a planted page; counts
   only, identity-control diff). Never count a finding that already exists in the identity control.
5. **Classify every miss** by the first stage that lost the signal, using persisted evidence only:
   `not_extracted`, `not_indexed_as_class` (the engine does not model this token as that class),
   `rule_not_selected_by_plan`, `rule_refused_by_gate` (name the gate), `rule_ran_no_signal`,
   `finding_suppressed_or_grouped`. Counts per class and cause. Do NOT change any rule or tolerance.
6. **Locator for the owner:** write the missed plants' page locators privately under
   `%TEMP%\kilo\ev5a\` so the owner can look at a few.
7. **Separation paragraph** (heading 3): per class recall with the denominator, the share of misses
   by cause, and the single largest defensible claim (for example "of N planted duplicate numbers the
   app caught k"). State plainly where the sample is tiny. Do not recommend building; list the
   missed classes ordered by how common that error is in practice (a drafting judgment: label it as
   an opinion, not a measurement).
8. **Report** in the 10 headings; heading 3 carries the table and the separation paragraph.
9. **Tests** on synthetic data in `tmp_path`: eligibility selection is value-free; a planted
   duplicate number on a two-sheet synthetic set is scored `caught_expected`; an unplanted control
   scores zero; a plant that the engine cannot see scores `missed` with the right cause; privacy scan
   of `results_5a.json` (counts and class names only).

## Done when

`results_5a.json`, the report and the private locator exist; every class has planted/caught/missed
counts and each miss has a cause. Do not change production code. Do not start any other entry.

## Hard rules

No provider/OCR/network, no MAIN/PILOT/USB/installed data, no installer, no commit/push/tag. The
held-out family stays untouched. If more than a quarter of plants fail the mutation guards in a class,
STOP that class and report `mutation_failed` counts rather than loosening a guard.
