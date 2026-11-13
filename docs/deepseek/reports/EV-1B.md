# EV-1B — Mutation ledger, harness and results (recall / blindness / noise)

## 1. Phase and goal

Measure, per printed-identity class, how many planted single-value errors the product actually
shows to the reviewer, how many it cannot see by design, and how much noise it produces on
unmutated sets.

## 2. Files changed (path + reason) and files deliberately left untouched

Added (only files the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev1b_ledger.py` | Builds the stratified mutation ledger, labels `detectable_in_principle` / `undetectable_by_design`, and packs mutations into runs of ≤ 8 with distinct pages and identities. Prints counts only. |
| `snapshots/ev1/tools/ev1b_classifier.py` | Pure classification over persisted rows: `CAUGHT`, `SHOWN_AS_QUESTION`, `MISSED` + reason, `NOISE`. Unit-testable; no writes. |
| `snapshots/ev1/tools/ev1b_harness.py` | Applies mutations with the EV-1A `replace_native_text`, builds the IDENTITY control (`new_text == old_text`), runs the production native full-review equivalent into fresh isolated roots, classifies, and writes `results.json`. |
| `snapshots/ev1/tools/test_ev1b_ledger.py` | Unit test for magnitude generation, stratification, detectability labelling, and page/identity-distinct batches (synthetic production-schema DB). |
| `snapshots/ev1/tools/test_ev1b_classifier.py` | Unit test for current-finding selection, evidence distance, CAUGHT/MISSED/question/noise, and missed reasons. |
| `snapshots/ev1/results.json` | Counts only: per-class planted/detectable/caught/missed, reason histogram, magnitude and font strata, noise, gate, and a same-page sensitivity block. |
| `docs/deepseek/reports/EV-1B.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-1B Status cell only (`IN_PROGRESS` → `AWAITING_REVIEW`).

Deliberately untouched: all production Python/Rust/TypeScript source, all tests under
`bim_review_engine/tests` and `desktop/`, `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`, existing `snapshots/**` evidence, `dist/`, USB/installers, the installed 0.9.7
application, `%LOCALAPPDATA%\Teikningayfirferd`, and the held-out family (not copied, indexed,
counted or named). The ledger (drawing text, boxes, file names) is under `%TEMP%\kilo\ev1\`.
It was read only by a local aggregation script for mutation ids, class names and detectability
labels; no drawing text was read or printed, and nothing from it was copied into this report.
Disposable mutated copies and databases are under `%TEMP%\kilo\ev1b\` and were removed after the
run.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed. The product still returns exactly what it returned before.

**What the harness did.** For each of 10 present native families, a deterministic stratified ledger
selected printed numeric values across six EV-0B classes. Each mutation is planted only if the
EV-1A edit saved, the production extractor still reads the new value, and the text stays at the same
place; pixel-unclean edits are kept in the run but excluded from the recall denominator as
`edit_unclean`. For each batch the same redaction/reinsertion pipeline was applied to the same spans
with `new_text == old_text` (IDENTITY control) and run through the same production pipeline. A
mutation is `CAUGHT` only relative to that identity run.

**Phase-strict detectability.** `detectable_in_principle` is the phase's definition: the same engine
identity, or the same value-blind chain/page structure, printed with a value on **another sheet**.
Same-page duplicate-extent structure is therefore **not** counted in the primary numbers. Because
it produced all 3 catches, `results.json` carries a separate
`sensitivity_extended_same_page_structure` block; this is a phase-premise finding, not a redefinition
of the primary measure.

**Ledger size.** 50 mutation plans: 11 phase-strict `detectable_in_principle`, 39
`undetectable_by_design`; 27 runs (≤ 8 plans, distinct pages and identities); 10 families;
497 pages.

**Identity control.** The identity runs differ from the unmutated EV-0A baseline by **0 current
findings and 0 current comparisons** across all 10 families, so the edit side effects do not explain
the classification.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Ledger + classifier + EV-1A tests | `python -m pytest snapshots\ev1\tools\test_ev1b_ledger.py snapshots\ev1\tools\test_ev1b_classifier.py snapshots\ev1\tools\test_mutate_pdf.py -q` | **13 passed** |
| Compile | `python -m py_compile snapshots\ev1\tools\ev1b_ledger.py snapshots\ev1\tools\ev1b_classifier.py snapshots\ev1\tools\ev1b_harness.py` | OK |
| Ledger build | `python snapshots\ev1\tools\ev1b_ledger.py build --inventory snapshots\ev0\inventory.json --out %TEMP%\kilo\ev1\ledger.json --summary %TEMP%\kilo\ev1\ledger-summary.json --per-family 12 --per-class 2` | 10 families, 50 plans (11 strict detectable / 39 undetectable), 27 batches |
| Full harness | `python snapshots\ev1\tools\ev1b_harness.py run --ledger %TEMP%\kilo\ev1\ledger.json --work-root %TEMP%\kilo\ev1b --out %TEMP%\kilo\ev1b\results-final3.json` | 27/27 batches completed, **0 batch errors**, 497 pages |
| Batch constraints | ledger check over all 27 actual batches | 0 violations: ≤ 8 plans, distinct pages, distinct identities |
| Baseline | same disposable EV-0A roots | 38 current findings, 43 current comparisons, 7.646 findings per 100 sheets |
| Identity vs baseline | same | findings delta 0, comparisons delta 0 |
| Noise | same | 2 unattributed new findings, 0.402 per 100 sheets |
| Privacy | scan of `results.json` string values | only this tool's definition/note strings; no drawing text, drawing number, title, project/client name or file name |

**Per-class results — phase-strict primary** (`results.json`, counts only):

| class | planted | strict detectable clean | caught (all) | caught strict | shown as question | missed | undetectable | edit unclean | edit failed | strict recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| element-mark dimension | 12 | 2 | 1 | 0 | 0 | 7 | 10 | 4 | 0 | 0/2 |
| named level | 4 | 2 | 0 | 0 | 0 | 4 | 2 | 0 | 0 | 0/2 |
| property-statement value | 8 | 2 | 0 | 0 | 0 | 6 | 5 | 2 | 0 | 0/2 |
| schedule/table value | 2 | 0 | 0 | 0 | 0 | 2 | 2 | 0 | 0 | n/a |
| chain member | 4 | 4 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0/4 |
| unlabelled dimension | 20 | 0 | 2 | 0 | 0 | 15 | 20 | 3 | 0 | n/a |
| **total** | **50** | **10** | **3** | **0** | **0** | **38** | **39** | **9** | **0** | **0/10** |

**Phase-strict blindness** = 39 / 50 planted. **Same-page sensitivity** (not phase primary):
16 detectable, 3 caught / 16, 33 / 50 blind.

**Missed-reason histogram (all 38 misses):** `annotation_ambiguous` 12;
`annotation_observed_only` 12; `printed_value_not_a_dimension_annotation` 5;
`level_marker_not_associated_to_a_comparison` 4;
`supported_not_comparison_eligible:scale_or_declaration` 4;
`subject_not_admitted:refused` 1.

**Magnitude:** inside-tolerance plans caught 3, missed 16; outside-tolerance plans caught 0,
missed 18; coded property changes (`single_digit`) missed 4. Inside-tolerance misses are expected
and are **not** a defect: the comparator's 2 % dimension tolerance is supposed to treat those as
equal.

**Font stratum:** all 10 strict-detectable clean mutations used the metric-compatible substitute
(0 caught / 10). There were no strict-detectable clean mutations in `base14_same_family`,
`base14_fallback` or `embedded`, so recall cannot be compared between font strata; the raw
`by_font` status counts are in `results.json` and are not pooled silently.

**What was caught — and the phase-premise contradiction.** All 3 catches are same-page `R-I1`
duplicate-extent findings (`set-a` element-mark and unlabelled, `set-b` unlabelled). Every one is
**without cross-sheet structure**, so the phase-strict definition labels it
`undetectable_by_design`; the sensitivity block records that same-page structure adds 3 catches.
**No cross-sheet comparison caught any planted mutation:** strict recall is 0 / 10. The
element-mark cross-sheet path caught 0 / 2 strict-detectable mutations; its misses were
`annotation_ambiguous` (4), `supported_not_comparison_eligible:scale_or_declaration` (2) and
`subject_not_admitted:refused` (1) over all element-mark plans.

## 5. Not verified / limitations / assumptions

- **The phase's cross-sheet detectability premise is incomplete.** It says anything without a
  counterpart on another sheet is `undetectable_by_design`; the real engine also detects same-page
  duplicate-extent changes (`R-I1`). That structure produced all 3 catches. The primary numbers keep
  the phase definition and the sensitivity block reports the difference; this is a finding for the
  reviewer, not a silent redefinition.
- **Sample size.** 50 planted plans and only 10 phase-strict clean detectable plans. The population
  is known (non-blind); this is indicative, not statistical. EV-0B already warned that the detectable
  population is small.
- **No human adjudication.** No reviewer judged a mutation, a finding or a comparison. The
  classifier is deterministic over persisted rows.
- **Mutation realism.** The EV-1A replacement font is not the original embedded font in any
  mutation; 9 of 50 planted edits were pixel-unclean and excluded from the denominator. No mutation
  changed the number of digits or the unit; values were changed in place.
- **`SHOWN_AS_QUESTION` is unexercised (0).** The V1 native full-review equivalent used here
  persists no separate open-question/limitation rows, so the question category could not occur.
  This does not prove that a V2 run would not show a question.
- **Detectability is a labelling rule, not a proof.** `detectable_in_principle` means EV-0B's
  census supports a counterpart on another sheet. A label can still be wrong; here no phase-strict
  detectable mutation was caught and all 3 catches were outside the strict labels.
- **Cap on schedule/table values.** Only 2 schedule/table plans were planted; neither had a
  same-basis counterpart on another sheet, so its recall denominator is empty. Schedule values are
  reported as blindness, not as a recall test.
- **Chain-member edits failed in an earlier run** because the chain's `tag_bbox` is the element-mark
  tag, not the dimension text. The final ledger locates the dimension text bbox by printed text and
  `text_line`; the final run planted 4/4 chain members with 0 edit failures.
- **No OCR, provider, VLM, network or installer.** The native-only production path was used; no
  `--offline-ocr`, no provider flag. `visual_model_responses` and `ocr_lines` remain empty in the
  disposable roots (the ordinary native path does not write them).
- **No native GUI.** No Tauri/WebView2 session was needed; this phase makes no UI claim.
- The full Python suite, the desktop suites and Rust were not run; this phase changes no production source.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision or
authority tier was created. Every claim below is measurement over disposable persisted rows:

| Statement | Stored evidence |
|---|---|
| "X mutations were planted / caught / missed" | Per-mutation edit record from `replace_native_text` (saved, engine text found, bbox, pixel-clean, font source) plus the classification record written by `ev1b_harness.py`. |
| "A mutation was caught" | A new current finding (latest `detection_runs`) or a comparison changed to different/open, citing the mutated page with evidence within 30 pt of the mutated box, absent from the IDENTITY control. |
| "A miss reason is `annotation_ambiguous` / `annotation_observed_only` / `supported_not_comparison_eligible:…`" | The mutated run's own `dimension_annotations.status`, `comparison_eligible`, `reason` and `evidence_json`; engine reason text is reduced to a bounded category, never copied. |
| "Noise is 2 findings / 0.402 per 100 sheets" | New current findings in mutated runs not attributable to any mutation; baseline current findings and page count from the EV-0A roots. |
| "Identity control differs by 0" | Current finding and comparison counts in the identity run versus the unmutated baseline. |
| "All catches are R-I1 and all are phase-strict undetectable" | The new finding's `rule_id` in the mutated run and the ledger's `detectability_reason` for each caught mutation. |

No finding, comparison, subject or review row from this phase is presented as an engineering defect.

## 7. Documentation updated

None. No behaviour changed, so no `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line is required; the
phase permits only the tools, tests, `results.json` and this report. The queue status cell is the
only edited line.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version or
pinned test string changed. The disposable databases are the production v18 schema created by the
ordinary `scan`/`extract`/`index`/`detect` path.

## 9. Observations and risks

- **The decisive result is that cross-sheet comparison caught nothing.** All 3 catches are the
  same-page `R-I1` duplicate-extent rule; 0 of 10 phase-strict detectable mutations were caught.
  The misses explain why: a value change large enough to exceed the 2 % tolerance no longer agrees
  with the drawn span/declared scale, so the annotation becomes `ambiguous` or is
  `supported_not_comparison_eligible`; the comparator never sees a different value to compare. A
  change inside tolerance is treated as equal by design. This follows from the engine's own
  admission rule, not from a harness defect.
- **Phase-premise contradiction.** The phase labels same-page-only structure
  `undetectable_by_design`; the engine's R-I1 rule does detect it. The primary table keeps the
  phase definition; the sensitivity block reports 3/16 with same-page structure included.
- **Inside-tolerance misses are expected.** 16 inside-tolerance misses are not defects; the
  comparator's tolerance is doing its job. The concerning population is the 18 outside-tolerance
  misses, which are mostly admission refusals rather than comparison mistakes.
- **Property statements have no comparison path.** 5 of 6 property misses are
  `printed_value_not_a_dimension_annotation`; the printed value is not consumed by any comparison.
  This matches EV-0B's finding that only concrete cover has an engine path, and it is a declaration
  check, not a dimension-error detector.
- **Levels are not associated with a comparison.** All 4 level misses are
  `level_marker_not_associated_to_a_comparison`; the rank-correlated level check did not turn a
  changed marker into a reviewable different value.
- **Schedule/table values are unmeasured, not proven safe.** 2 plans, 0 detectable; no same-basis
  counterpart. The product did not compare them.
- **Noise is low on this sample.** 2 unattributed new findings across 497 pages (0.402 per 100
  sheets) against a baseline of 7.646 current findings per 100 sheets. The 2 are in `bench-wcu`;
  they are counted, not investigated as defects.
- **Identity control is clean.** 0 finding/comparison count difference means the redaction and
  reinsertion side effects did not masquerade as detections in this sample.
- **Gate recommendation (counts only).** Largest absolute phase-strict recall gap: chain member
  4/4 missed; then element-mark dimension 2/2, named level 2/2, property statement 2/2,
  unlabelled dimension has no strict denominator. The missed-reason histogram says the dominant
  cause for dimension-like classes is admission: 12 `annotation_ambiguous` + 4
  `scale_or_declaration` + 1 `subject_not_admitted` = 17 of 38 misses. Of the four candidate
  pillars, **properties/tables (P2)** is the only one directly supported by these mutation results
  (`5` `printed_value_not_a_dimension_annotation` plus `1` `annotation_observed_only`), and it is
  evidence-backed **as a declaration check, not as a dimension-error detector**. **Register (P1)**
  is a `bet`: no register page or register mutation was measured here. **Change control (P4)** is
  not measured here; EV-0B found only a small multi-revision population. **Reviewer-confirmed links
  (P5)** is a `bet` for error detection: references are navigation-only and no comparison writer
  was exercised. The numbers do **not** support replacing the comparator or adding a new authority
  tier. If the reviewer wants a dimension-error capability, the measured prerequisite is earlier
  than the comparator: a printed value that contradicts its own drawn span/scale must remain
  observable evidence (an advisory question), rather than being discarded as ambiguous. That is a
  proposal for EV-G1, not an implementation.
- **One honest sentence per class.** Element marks: the product finds same-page duplicate-extent
  changes (1 caught) but no cross-sheet single-value change (0/2 strict). Named levels: no level
  change was caught and no level marker reached a comparison. Property statements: no property
  change was caught because the value is not consumed by a comparison path. Schedule/table: no
  comparable schedule value was planted, and the product did not compare the two that were. Chain
  members: no chain change was caught; all four became ambiguous or non-eligible. Unlabelled
  dimensions: 2 same-page duplicate-extent changes were caught, none cross-sheet.
- **Not established.** Sample size, non-blind known sets, mutation realism (replacement font,
  in-place same-length edits), no human adjudication, no V2 open-question category, no
  schedule-value denominator, no font-stratum recall comparison (all strict-detectable plans were
  metric-compatible), and the phase-premise gap for same-page structure. These are stated, not
  hidden.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-1B's was edited.

VERDICT: PASS WITH DEFECTS (phase-strict cross-sheet recall is 0/10; all 3 catches are same-page
R-I1 duplicate-extent findings that the phase's cross-sheet rule labels undetectable; 38 misses
dominated by ambiguity/admission refusals and class-path gaps; small non-blind sample with no human
adjudication) — self-acceptance only, not independent review.
