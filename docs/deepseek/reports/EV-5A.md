# EV-5A — Planted-error recall matrix across non-chain classes

Measurement slice. No production rule, schema, contract, UI or report code was
changed. The result is evidence about where the ordinary pipeline loses planted
non-chain errors, not a release and not a certification.

## 1. Goal and scope

Measure, per class, whether a single planted printed-token error produces its
intended production signal in the ordinary review pipeline, and where the first
persisted stage loses it. This answers the owner's "known miss" question by
measurement rather than by assumption.

- Population: the 10 non-held-out native families in the EV-0A inventory.
  The held-out family was not opened for the matrix.
- Every drawing-set database was opened read-only. All edits were made on
  disposable copied source folders under `%TEMP%`.
- The installed application, `%LOCALAPPDATA%\Teikningayfirferd`, the EV-0A data
  roots and the held-out family were not modified.
- This is one non-blind planted sample, not a statistical error model. A caught
  plant is a new production signal, not a human-confirmed drafting defect.

## 2. Method

Reused, unmodified: `snapshots/ev1/tools/mutate_pdf.py` (single-span edit and
guards) and `snapshots/ev1/tools/ev1b_harness.py` (copy, edit, production run).
New orchestrator: `snapshots/ev1/tools/ev5a_recall_matrix.py`.

Classes and expected production signal (as fixed by the phase):

| Class | Intended error | Expected signal |
|---|---|---|
| C1 | duplicate drawing number | R-E1 (R-E2 allowed) |
| C2 | foreign project number | `conflicting_project_identity` (R-J4 allowed) |
| C3 | dead cross-reference | R-D1 |
| C4 | level contradiction | R-J6 |
| C5 | duplicate extent, two values | R-I1 |
| C6 | undefined opening type mark | R-J3 |
| C7 | revision letter | R-E1 / cross-revision |
| C8 | printed scale label | none in production; expected miss |

Selection and controls:

1. **Value-free eligibility.** Sites are selected only from persisted rows the
   rule itself reads (title-block fields, resolved references, level sets,
   corroborated duplicate-extent groups, opening-schedule occurrences, scale
   declarations). Ordering is by family page count, then candidate count, then
   family code. No printed value is used to choose or rank a site.
2. **One single-span edit per site**, on a distinct page within a batch, with at
   most 6 plants per family/class and 2 families per class.
3. **Guards, never loosened.** A candidate is kept only when the realised delta
   (the production extractor re-reads the changed token as `engine_text_found`,
   and the PyMuPDF bounding box closes within 2 pt as `bbox_close`) and the
   outside-region-identical pixel guard both pass. A candidate that fails is
   counted as `mutation_failed` with its failure class and is not planted.
4. **Identity control.** For every batch, the same pipeline runs on a copy with
   `new_text == old_text` on the same pages. A signal is "new" only relative to
   that control.
5. **Scoring.** New findings by finding fingerprint; new visual findings by
   category + source page location (visual fingerprints embed `page_uid`, which
   changes when a page is re-saved); new or newly-signalling comparisons by
   comparison key. A signal must cite the planted page. `caught_expected` is an
   expected-label signal on the planted page; `caught_other` is another label;
   otherwise `missed`.
6. **Miss cause** is the first persisted stage that lost the plant:
   `not_extracted`, `not_indexed_as_class`, `rule_not_selected_by_plan`,
   `rule_refused_by_gate:<engine gate>`, or `rule_ran_no_signal[:detail]`.
7. **Public/private split.** `results_5a.json` carries counts, family/class
   codes and cause classes only. Page indices, spans, boxes and printed text
   exist only in the private ledger `%TEMP%\kilo\ev5a\ledger.json` and the
   missed-plant locator. The tool fails closed if a public result would contain
   a path, a long digit run or forbidden keys.

Run size: 13 mutated batches and 13 identity batches, 66 kept plants, 8
candidates rejected by the mutation guards, all 8 classes addressed.

## 3. Per-class recall

| Class | Families used | Planted | Caught expected | Caught other | Missed | Recall |
|---|---|---:|---:|---:|---:|---:|
| C1 duplicate drawing number | set-b, case-USK23020107 | 11 | 11 | 0 | 0 | 11/11 |
| C2 foreign project number | set-b, case-USK23070155 | 12 | 5 | 0 | 7 | 5/12 |
| C3 dead cross-reference | set-b, set-a | 12 | 12 | 0 | 0 | 12/12 |
| C4 level contradiction | case-USK23070155 | 1 | 1 | 0 | 0 | 1/1 |
| C5 duplicate extent, two values | set-b, set-a | 9 | 9 | 0 | 0 | 9/9 |
| C6 undefined opening type mark | case-USK23070155 | 6 | 6 | 0 | 0 | 6/6 |
| C7 revision letter | case-USK24020089 | 6 | 0 | 0 | 6 | 0/6 |
| C8 printed scale label | set-b, case-USK23020107 | 9 | 0 | 0 | 9 | 0/9 |
| **Total** | 5 families | **66** | **44** | **0** | **22** | **44/66** |

All C1, C3, C5 and C6 catches are the intended rule on the planted page
(R-E1 11, R-D1 12, R-I1 9, R-J3 6). C4 is a single clean target and was caught
by R-J6. C2's five catches are new `conflicting_project_identity` records whose
source page is the planted page. No `caught_other` survived the final scoring.

## 4. Miss causes at the first lost stage

- **C2 — 12 plants, 7 misses.** Six are
  `rule_refused_by_gate:project_no_strict_majority`: the series prints more than
  one project number and no value holds a strict majority (or the series is too
  small), so `resolve_project_scopes` refuses the scope. The page itself is
  native and resolved; the gate is the collection-level majority rule. One is
  `rule_ran_no_signal`: the rule ran and produced no new conflict on that page
  (the planted value did not change the dominant relation or the conflict was
  already present in the identity control).
- **C7 — 6 plants, 6 misses.** All six are
  `rule_refused_by_gate:set_identity_scope`: the repeated drawing number carries
  distinct secondary sheet codes, which is deliberately exempt from R-E1 as a
  repeated-set identity. No cross-revision finding is produced, so changing one
  revision letter on that repeated number is invisible.
- **C8 — 9 plants, 9 misses.** All are
  `rule_ran_no_signal:no_scale_label_rule`: no production rule consumes the
  printed view-scale label. R-I1, R-J6 and the other rules were evaluated; none
  has a class for a changed scale label. This is the expected miss recorded by
  the phase; EV-4A measured only the shadow.
- **C4 — no missed plant in the matrix.** The single clean target was caught.
  Eligibility is narrow: the only level family has 8 level pages; only one
  non-datum level token is unique on its sheet, carries a same-level-set
  partner, and sits in the modal count/signature group. Two other pages were
  rejected because the non-datum token is printed more than once (a one-token
  edit would change the level count and trip R-J6's count gate), two because
  their level count is non-modal, and three because no modal-set partner exists.
  This is a corpus-coverage limitation, not a pass.
- **Guard failures — 8 candidates, none planted.** All eight are in
  `case-USK24030047` (C1 3, C3 3, C8 2) and all failed the
  outside-region-identical guard (`outside_region_diff`) under a
  metric-compatible font substitution; the guard was not loosened. Rates:
  C1 3/14 (21.4%), C3 3/15 (20.0%), C8 2/11 (18.2%); all other classes 0%.
  None exceeds the phase's quarter-failure stop threshold.
- No `not_extracted`, `not_indexed_as_class` or `rule_not_selected_by_plan`
  remained in the final run. An earlier trial classified some misses as
  `not_extracted` because the cause classifier compared the persisted span box
  at 2 pt; the production extractor rebuilds the same token with slightly
  different bounds. The cause check now uses 12 pt for that first-stage
  distinction only; the mutation guard itself still uses 2 pt. The final
  numbers above are from the corrected run.

## 5. Separation

- **Side effects:** exactly 1 new signal on a page the plant did not touch (C1);
  0 in every other class. Total `caught_other` = 0.
- **Denominator:** 305 pages in the 5 accepted families, 48 unique planted
  pages, so 257 unique untouched pages. The single side effect is 1/257 =
  0.39% per untouched page. Across the 13 mutated runs the denominator is 720
  untouched page-instances, 1/720 = 0.14%.
- **Interpretation:** note-level noise is not the explanation for the 22 misses.
  Each miss has a named persisted gate or an absent rule, not a same-page false
  positive.
- The identity control produced no new signal on an untouched page in any batch
  other than the one C1 effect.

## 6. Engineering-claim audit

| Claim | Stored evidence checked |
|---|---|
| C1 caught 11/11 | `findings` R-E1 fingerprints present in mutated and absent in identity; `finding_evidence.page_uid` translates to the planted page. |
| C2 caught 5/12 | `visual_findings` category `conflicting_project_identity`; stable key (category, source page location) absent in identity; source location is the planted page. The five are not pre-existing conflicts on that page. |
| C3 caught 12/12 | `findings` R-D1 with `finding_evidence` on the planted page; R-D1 itself required the planted reference to be unresolved. |
| C4 caught 1/1 | `findings` R-J6 with `finding_evidence` on the planted page; the identity control produced no R-J6 finding there. |
| C5 caught 9/9 | `findings` R-I1 with `finding_evidence` on the planted page; R-I1 itself required the changed reading to remain an admitted, grouped reading. |
| C6 caught 6/6 | `findings` R-J3; `detect_opening_schedule` occurrence mark equals the planted new mark; the mark is not in the schedule's defined set. |
| C7 0/6 | No new R-E1. The duplicate `drawing_identities` rows carry `set_identity_scope = repeated_drawing_number_with_distinct_sheet_codes`; R-E1 is exempt, and no cross-revision finding is produced. |
| C8 0/9 | No rule id consumes `drawing_views.scale_declarations_json`; the planted label is persisted there, and the ordinary rules ran without a class for it. |
| 8 guard failures | `MutationResult.pixels_only_in_region` false / `outside_diff_pixels > 0`; the candidates were not planted and are counted under `mutation_failed`. |
| Public privacy | `privacy_violations(results_5a.json)` returns 0 paths; the file has no `rel_path`, printed text, box, `page_uid` or identifier value. |

Visual findings are compared by category + source page location because their
fingerprint embeds `page_uid`, and the persisted dominant/target representative
can switch between two runs. Before that correction, four pre-existing C8
project-identity conflicts and one C2 conflict looked "new"; the final run
counts none of them.

No user-visible UI, PDF-report or assistant claim is made in this slice; native
UI acceptance is therefore not applicable. The counts come from the ordinary
production pipeline (`scan -> extract -> index -> detect` with native dimension
comparison), not from mocks.

## 7. Documentation updated

- `docs/deepseek/QUEUE.md`: EV-5A status set to `AWAITING_REVIEW`.
- `docs/deepseek/reports/EV-5A.md`: this report.
- No production documentation changed: this slice changes no behaviour,
  command, architecture, version or requirement, and the phase's allowed-file
  list excludes `README.md`, `ARCHITECTURE.md`, `BUILD.md`, `RELEASING.md`,
  `TESTING.md` and `CHANGELOG.md`. They remain accurate because nothing they
  describe changed.

## 8. What is not established

- This is a single non-blind sample over known families. It is not a
  statistical error model and does not estimate real drafting-error prevalence.
- No catch or miss was human-adjudicated. A caught plant is a new signal, not a
  confirmed defect; a missed plant is a loss in this pipeline and corpus, not
  proof of a wrong rule.
- One plant per page per batch: cross-class interactions and multi-error pages
  are not measured; this is not an all-pairs test.
- Sample sizes are small where the corpus is narrow: C4 n=1, C2 n=12 with 6
  gate misses, C7 n=6 all scope-gated, C8 has no rule at all.
- C8 has no real positives in the corpus (EV-4A: 0/497 shadow candidates were
  real drafting errors), so C8 "recall" is not a real-positive rate.
- The mutation tool cannot cleanly substitute a metric-compatible title-block
  font on `case-USK24030047`; those 8 candidates are excluded, not repaired.
  The tool was not changed and the guard was not relaxed.
- No claim is made that the C2 majority gate, the C7 set-identity exemption or
  the missing C8 rule is a defect. The matrix records where the loss happens;
  deciding whether to change a gate is a separate slice.
- No installed application, production data, held-out family, provider or cloud
  transmission was involved.

## 9. Files touched

New:

- `snapshots/ev1/tools/ev5a_recall_matrix.py`
- `snapshots/ev1/tools/test_ev5a_recall_matrix.py`
- `snapshots/ev1/results_5a.json`
- `docs/deepseek/reports/EV-5A.md`

Edited:

- `docs/deepseek/QUEUE.md` (EV-5A status only)

No production source, schema, contract, rule-set, coverage, report, assistant,
bridge, Rust, packaging or installed-data file changed. Private artifacts
(`ledger.json`, `missed_locator.json`, batch copies) remain under
`%TEMP%\kilo\ev5a` and are not committed.

## 10. Reviewer checklist

1. Run the unit tests:
   `python -m pytest snapshots/ev1/tools/test_ev5a_recall_matrix.py -q`
   (5 tests: value-free selection, caught-expected scoring, unplanted control,
   unseen plant -> `not_extracted`, privacy scan).
2. Reproduce the inventory:
   `python snapshots/ev1/tools/ev5a_recall_matrix.py inventory --out $env:TEMP\inventory.json`
   The totals are the eligible-site counts by family/class; no drawing text is
   printed.
3. Reproduce the matrix (long; read-only on EV-0A, disposable copies):
   `python snapshots/ev1/tools/ev5a_recall_matrix.py run --out snapshots/ev1/results_5a.json`
   Expect 66 kept plants, 44 caught expected, 0 caught other, 22 missed,
   8 guard-failed candidates.
4. Re-derive the C1/C3/C5/C6 catches from `findings` plus `finding_evidence`;
   C2 from `visual_findings` with a category + source-page key; C4 from one
   R-J6 finding on the planted page; C7 from the `set_identity_scope` evidence;
   C8 from the absence of any scale-label rule.
5. Confirm the C4 denominator is 1 and the C2/C7/C8 gates are named in
   `missed_causes`, not hidden in a generic miss.
6. Run `privacy_violations` on `results_5a.json` and confirm 0 paths; confirm
   no drawing text, path, box or identifier appears in the public file.
7. Confirm `git status` contains only the four new files and the one-line queue
   status edit; no production source or installed data changed.
8. Confirm the held-out family and the installed data root were not touched.
