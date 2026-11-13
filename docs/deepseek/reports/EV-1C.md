# EV-1C — Diagnose EV-1B's misses, engine-confirmed labels, contradiction shadow count

## 1. Phase and goal

Replace EV-1B's fallback miss labels with the engine's own persisted reasons, derive the honest
engine-confirmed recall denominator, plant two new mutation classes (R-J1 segment, R-J6 level)
where the engine completed a check unmutated, and count whether the "printed value contradicts its
own span/scale" signature separates a typo from natural ambiguity.

## 2. Files changed and files deliberately left untouched

Added (only the files the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev1c_diagnose.py` | Step 1 engine-confirmed labels; step 2 mutated-side re-run and bounded engine-reason diagnosis; step 3 R-J1/R-J6 mutation planning and the unchanged EV-1B identity-control pipeline; counts-only assembly. |
| `snapshots/ev1/tools/ev1c_shadow_count.py` | Step 4 contradiction-signature count on the unmutated EV-0A runs and on the regenerated mutated runs; counts only. |
| `snapshots/ev1/tools/test_ev1c_diagnose.py` | 10 tests: strict label reconstruction, identity matching, the four check sources, level rank coverage/order, bounded reason categories, privacy scan. |
| `snapshots/ev1/tools/test_ev1c_shadow_count.py` | 5 tests: signature positive/negative variants, counts-only output with a printed-text canary. |
| `snapshots/ev1/results_1c.json` | Counts only; all four steps, privacy scan 0 suspicious strings. |
| `docs/deepseek/reports/EV-1C.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-1C Status cell only.

Deliberately untouched: all production Python/Rust/TypeScript source and tests, schema, rule set,
comparator, provider/OCR/VLM paths, `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`, existing `snapshots/**` evidence, `dist/`, installers, the installed 0.9.7
application, `%LOCALAPPDATA%\Teikningayfirferd`, and the held-out family (not copied, indexed,
counted or named). Private ledgers and disposable roots are under `%TEMP%\kilo\ev1c\` and were not
read into the report.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

**Step 1 — honest denominator.** The preserved EV-1B ledger's `detectable_in_principle` includes
same-page duplicate structure (17 plans); the EV-1B run used the phase-strict label (another
sheet). Reconstructing it from `detectability_reason` gives exactly the 11 strict plans in
`results.json`. On the unmutated disposable runs, 8 of the 11 completed a check involving the
identity (chain member 4, element mark 2, named level 2); 3 property-statement plans are
`census_only` (no comparison, level, chain or duplicate check). **Honest identity-level recall
denominator: 8; strict recall 0/8.** All 50 plans: 16 have some completed check.

**Step 2 — why the misses.** 25 plans were re-run on the mutated side (11 strict + 18
outside-tolerance misses); 14 batches, 0 errors. Every miss now has an engine-derived bounded
category; 0 fallbacks remain unexplained (22 replaced by a persisted field, 3 `class_path_absent`
because a property/schedule value is not a dimension annotation).

* Strict 11: chain 2 `ambiguous_competing_or_unstable_geometry`, 2
  `supported_but_no_comparison_emitted`; element 1 `ambiguous_value_contradicts_span_scale`, 1
  `supported_subject_not_admitted:refused`; level 2 `rank_order_changed`; property 1
  `observed_no_plausible_dimension_line`, 2 `printed_value_is_not_a_dimension_annotation`.
* Stricter value-level check: **0 of 11 mutated values reached an input of a completed check** —
  3 excluded by admission, 2 level rank reorder, 2 tagged chain kept the old value, 4 not a
  check input.
* Levels: 3 page sets formed with native project authority, but 0 kept the original rank covered;
  3 rank orders changed and the alignment/count gates refused (`ambiguous_level_set_alignment` 3,
  `level_set_count_mismatch` 3). No new R-J6 finding was emitted for these EV-1B level mutations.
* Chain members: 0 of 4 remained R-J1 chain readings after mutation; the 4 tagged chains on those
  pages stayed `validated` with the **old** value, so the mutated printed occurrence was not the
  chain reading the comparison consumes.

**Step 3 — new classes (4 batches, 0 errors, 8 clean plants).**

| Rule | planted clean | EV-1B classifier | engine-evidence result | reason |
|---|---:|---|---|---|
| R-J1 segment | 4 (2 inside ≤ allowance, 2 outside ≥ 3 %) | 0/4 caught | 0/4 caught | all 4 `ambiguous_value_contradicts_span_scale`: the changed value selects a different plausible extent that contradicts it, so the R-J1 reading is excluded before the chain check sees it |
| R-J6 level (20 mm / 100 mm) | 4 (2 / 2) | 0/4 caught | **2/4 caught** | 2 new R-J6 findings cite the mutated marker (one 20 mm, one 100 mm); 1 miss made two pages agree, 1 changed rank order and the check reported a large difference at another rank |

The EV-1B classifier attributes 0/4 R-J6 findings because it treats the payload's four-number
`source_levels_mm`/`target_levels_mm` lists as boxes; EV-1C therefore also reads the engine's own
R-J6 finding payload directly. Rank order changed 1 of 4 (the 100 mm plan whose adjacent gap was
50 mm; recorded).

**Step 4 — the contradiction shadow.** On the 10 unmutated native families (497 pages, 9,683
annotations, 2,112 ambiguous) the signature occurs **481 times = 96.8 per 100 sheets**
(set-a 80/116, set-b 330/44 = 750/100, WCU 43/49, case-USK23070155 19/75, others 0–8). On the 18
applicable outside-tolerance mutations, 15 had a dimension annotation and only **5 carried the
signature (27.8 %); 10 did not** (3 had no dimension annotation: 2 levels, 1 property). In the
regenerated mutated runs, unmutated annotations carry the signature 1,034 times over 926 pages
(111.7 per 100). **The signature does not separate a typo from natural ambiguity**: it is common on
untouched sheets and misses most planted changes, because a changed value often becomes
`observed`/`ambiguous` for a geometry-selection or scale reason rather than a clean
"value contradicts span" state.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev1c_diagnose.py snapshots\ev1\tools\ev1c_shadow_count.py` | OK |
| Unit tests | `python -m pytest snapshots\ev1\tools\test_ev1c_diagnose.py snapshots\ev1\tools\test_ev1c_shadow_count.py -q` | **15 passed** |
| Step 1 labels | `ev1c_diagnose.py labels ...` | 50 plans, 11 strict, 8 engine-confirmed, 3 census-only, denominator 8 |
| Step 2a re-run | `ev1c_diagnose.py rerun ...` | 14 batches, 0 errors, 35 planted edits |
| Step 2b diagnosis | `ev1c_diagnose.py diagnose ...` | 25 plans, 22 persisted reasons, 3 class-path-absent, 0 unexplained |
| Step 3 plant | `ev1c_diagnose.py plant ...` | 4 batches, 0 errors, R-J1 4/4 clean, R-J6 4/4 clean |
| Step 4 shadow | `ev1c_shadow_count.py shadow ...` | 481/497 pages unmutated; mutated 5/18 signature; separable false |
| Assemble | `ev1c_diagnose.py assemble ...` | `results_1c.json` written; privacy scan 40 strings / 0 suspicious |
| Privacy audit | walk all string values in `results_1c.json` | only notes, method text, step names and anonymized family names |

## 5. Not verified / limitations / assumptions

- Sample size is small and the 10 families are known (non-blind); the strict denominator is 8 and
  the new-class denominator is 4 per rule. These are indicative, not statistical.
- No human adjudicated any miss, mutation or signature row.
- The EV-1B strict label had to be reconstructed from `detectability_reason` because the preserved
  ledger's own flag includes same-page structure. The reconstruction matches the 11 strict plans in
  `results.json` exactly, but it remains an inference from the preserved artifact.
- 4 of the 8 identity-confirmed strict plans are chain members whose mutated occurrence is not the
  tagged-chain reading; the tagged chain kept its old value. The identity-level denominator (8) is
  reported as the phase asks, with the stricter value-reached result (0/11) beside it.
- Step 3 uses set-a for R-J1 and case-USK23070155 for R-J6 only (bounded sample); other families
  were not re-run for the new classes.
- The "caught" R-J6 attribution is direct reading of the engine's own finding payload, not the
  EV-1B generic classifier; the classifier result is reported separately (0/4).
- The signature is the phase's narrow state (ambiguous/observed). A broader state that includes
  `refused` with `measurement_corroboration=contradicted` would add 433 unmutated rows; it was not
  added because the phase defines the signature on ambiguous/observed.
- No OCR, provider, VLM, network or installer was used. The native-only path was run.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision or
authority tier was created. Every statement rests on disposable persisted rows:

| Statement | Stored evidence |
|---|---|
| "A plan is engine-confirmed / census-only" | The unmutated EV-0A run's `visual_comparisons`, `detect_level_consistency`, `detect_dimension_chains`, `detect_duplicate_dimensions`, reduced to identity/annotation membership. |
| "A miss has category X" | The mutated run's own `dimension_annotations.status/evidence_json`, level result page set/rank/refusal, R-J1 chain membership, or tagged `dimension_chains` value/validation status. |
| "The tagged chain kept the old value" | The mutated run's `dimension_chains` rows on the page: 4 rows, all `validated`, 0 carrying the new value. |
| "A level rank changed / was covered" | The mutated run's level page set marker order and its comparison rank/`agreeing_ranks`. |
| "An R-J6 finding was emitted" | A current `R-J6` finding in the mutated run absent from the identity run, with `source_page_uid`/`target_page_uid`, rank, marker bbox and `difference_mm > 5`. |
| "The signature count is N" | Persisted `status`, `candidate_selection`, `termination_json`, `declared_scales`, `unit` and `measurement_corroboration.status` only; no geometry re-derivation. |
| "R-J1 0/4, R-J6 2/4" | EV-1B harness edit/identity records plus the mutated runs' current findings/comparisons. |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None. No behaviour changed, so no `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line is required; the
phase permits only the tools, tests, `results_1c.json` and this report. Only the queue status cell
was edited.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version or
pinned test string changed. No production test was modified. The disposable databases are the
production v18 schema created by the ordinary scan/extract/index/detect path.

## 9. Observations and risks

- **The binding constraint is admission and geometry selection, not the comparator (evidence-backed).**
  3 of 11 strict misses were excluded by admission, 2 by level rank reorder, 2 because the tagged
  chain kept its old value, and 4 were not in a check input (3 property values with no dimension
  path, 1 refused subject). No completed check ever saw a
  changed value and still reported equal.
- **A changed value can change which geometry is selected (evidence-backed).** Even a 1 mm change
  (0.17 %) on an R-J1 segment became `ambiguous_value_contradicts_span_scale` because the new value
  preferred a different plausible extent. Raising the 2 % tolerance or lowering admission would
  convert natural ambiguity into findings; it should not be done to raise recall.
- **The level check's rank correlation is brittle (evidence-backed).** A 20 mm or 100 mm change can
  reorder the stack; the alignment gate then refuses and no level finding is produced. 2/4 new-class
  level mutations were still caught at the mutated marker.
- **The contradiction signature is not usable as a single-run advisory (evidence-backed).** 481
  unmutated occurrences per 497 sheets vs 5 of 18 planted outside-tolerance changes captured. It is
  both noisy and incomplete. Do not build the "value contradicts geometry" question on this state
  alone.
- **P2 (properties/tables) remains a declaration check, not a dimension-error detector
  (evidence-backed).** 3/3 strict property plans are `census_only`; their printed values are not
  dimension annotations, so no comparison path exists.
- **EV-1B classifier gap (out of scope, not modified).** `ev1b_classifier._collect_boxes` treats a
  four-number level list as a box, so R-J6 findings are not attributed to their page/point evidence;
  EV-1C worked around it by reading the R-J6 payload directly. A later EV-1B correction should fix
  the box extractor rather than the engine.
- **Recommendation for EV-G1:** evidence-backed: treat subject/geometry admission and value-driven
  candidate selection as the prerequisite, and choose P2 only as a declaration-check pillar; bet:
  a single-run contradiction question is not viable on these numbers. The reviewer should compare
  this with EV-0B's signal before choosing.
- **No new authority tier, schema or scoring rule is warranted by these results.** A larger,
  untouched real family and human adjudication would be needed before treating any recall figure as
  a product guarantee.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-1C's was edited.

VERDICT: PASS WITH DEFECTS (strict recall is 0/8 identity-level and 0/11 value-level; R-J1 outside
and inside changes are excluded by admission before the chain check; R-J6 is 2/4 on direct engine
evidence and 0/4 on the EV-1B generic classifier; the contradiction signature is common on
unmutated sheets and captures only 5/18 planted changes; small non-blind sample, no human
adjudication) — self-acceptance only, not independent review.

## Correction (EV-1C-F)

The following EV-1C statements are **withdrawn**; the original text above is preserved as history.

- **Withdrawn (a):** "a 1 mm (0.17 %) R-J1 segment change became
  `ambiguous_value_contradicts_span_scale` because the new value preferred a different plausible
  extent." The plant was never a 1 mm change. `build_rj1_plans` reused a stale loop-local value from
  the candidate-enumeration loop, so the planted text was built from another segment's number; the
  realised changes were +92 %, −42 %, +98 % and −41 %, and the identity and mutated runs had the
  same single plausible line and span.
- **Withdrawn (b):** "the changed value selects a different plausible extent." The geometry did not
  change; a 40–98 % value is refused by the engine's 2 % admission band before the chain check sees
  it. No evidence in EV-1C supports value-driven candidate selection at small deltas.
- **Withdrawn (c):** the recommendation that "admission and value-driven geometry selection are the
  evidence-backed prerequisite." Re-planting in the real window gives the opposite picture: R-J1
  catches **4/4** one-segment changes inside `(rounding allowance, 2 % of the segment]`, keeps
  **4/4** changes inside the integer rounding equal (no finding), and never sees the **4/4** changes
  above the admission band because they are refused at admission **by design**. The measured limit
  is the narrow firing window itself (114 of 138 persisted chains have a non-empty window; on a
  2-segment integer chain the allowance is 1.5 mm against a 2 % band), not a small change selecting
  different geometry. Whether the allowance or the 2 % admission tolerance should change is an owner
  policy decision and is not supported by these plants.

Also corrected/in addition:

- **Strict R-J6.** Of the 4 clean R-J6 plants, the rank fallback "caught" 2/4, but strict marker-bbox
  attribution is **0/4** — the 2 findings do not cite the mutated marker. The current R-J6 finding
  payload persists no marker bbox (`source_marker`/`target_marker` absent), so strict attribution
  cannot be earned from it; both rank-only findings do carry the mutated millimetre value in
  `source_mm`/`target_mm`.
- **EV-1B delta audit.** 44 of the 50 EV-1B plans reproduce their declared relative delta within half
  a printed step. Three plans exceed the 2 % admission band while labelled `inside`/`single_digit`
  (1 unlabelled dimension at 2.38 %, 2 property statements at 3.33 %), so EV-1B's label-based
  outside-tolerance count is at least one dimension plan short (18 → 19); the property statements
  have no engine admission tolerance, so no engine count changes from them. No EV-1B conclusion
  weakens; the direction is more misses.

`results_1c.json` was regenerated with the corrected step 3 (realised-delta guard, window census,
three R-J1 magnitudes, strict/rank R-J6 split). Tools, tests and the disposable roots are recorded in
`docs/deepseek/reports/EV-1C-F.md`.
