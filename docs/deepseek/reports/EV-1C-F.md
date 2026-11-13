# EV-1C-F — Fix the R-J1 plants, re-plant in the admissible window, correct the report

## 1. Phase and goal

Correct the EV-1C R-J1 mutation plans (their realised change was 40–98 %, not the planned
0.17 %/3.1 %), add a realised-delta guard, measure the engine's real R-J1 firing window, re-plant
at three window-derived magnitudes, and report R-J6 attribution strictly as well as with the rank
fallback.

## 2. Files changed and files deliberately left untouched

Changed (only the paths the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev1c_diagnose.py` | Root-cause fix in `build_rj1_plans`; production-derived window helpers; realised-delta guard; three R-J1 magnitudes; window census; strict/rank split of R-J6 attribution; corrected `assemble` method text. |
| `snapshots/ev1/tools/test_ev1c_diagnose.py` | 6 new tests: guard accept/reject (including the EV-1C leak shapes and level mm), guard split, empty/non-empty window and magnitudes, strict R-J6 attribution, counts-only scan of both published JSON files. |
| `snapshots/ev1/results_1c.json` | Regenerated counts-only with the corrected step 3 (guard, window census, three magnitudes, strict R-J6). |
| `docs/deepseek/reports/EV-1C.md` | Appended `## Correction (EV-1C-F)`; original text preserved. |
| `docs/deepseek/reports/EV-1C-F.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-1C-F Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; schema; rule set;
comparator; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`; existing `snapshots/**` evidence; `dist/`; installers; the installed 0.9.7
application; `%LOCALAPPDATA%\Teikningayfirferd`; the held-out family (not copied, indexed, counted
or named). The EV-1B ledger, results and tools were read only, not modified. Private ledgers and
disposable roots are under `%TEMP%\kilo\ev1c-f\` and were not read into this report.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

**Cause of the wrong plan (one sentence).** `build_rj1_plans` built each plan in a second selection
loop that reused the loop-local `value` left over from the candidate-enumeration loop instead of
recomputing it from the selected `segment.printed_text`; `_replace_number_matching` then found no
token equal to that stale value, fell back to the segment's only token, and wrote
`stale_value + delta` into it — the stale value was the last enumerated candidate's number, so a
roughly constant absolute number was injected into segments of different size (a smaller segment
rose by +92 %/+98 %, a larger one fell by −42 %/−41 %), which is why the plan text and the plan delta
disagreed. The identity and mutated rows shared one line and one span, as the reviewer found; the
text itself was wrong, not the geometry.

**Window (step 3).** Production constants are imported read-only (`SCALE_AGREEMENT_TOLERANCE` =
0.02; `_rounding_allowance_mm` = `max(precision, 0.5·(n+1)·precision)`). On the 10 unmutated native
families there are **138 persisted R-J1 chains: 114 with a non-empty window `(allowance, 2 % of the
segment]`, 24 with an empty window** (82.6 % / 17.4 %); 242 of 387 segment slots have a non-empty
window (62.5 %). Per family with chains: `bench-wcu` 8/8, `case-USK24030047` 0/2, `set-a` 90/108,
`set-b` 16/20; the other six unmutated families have no persisted R-J1 chain. The window exists only
where the integer-millimetre rounding allowance is smaller than 2 % of the segment — for a typical
2-segment integer chain the allowance is 1.5 mm, so a 2 mm change is already a disagreement while a
3–5 % change is refused at admission. This count bounds how often R-J1 can fire on a one-segment
typo.

**Re-plant (step 4).** 5 batches (no synthetic multiplication), 0 batch errors, 0 identity delta
(findings 0, comparisons 0). 16 plans planted and 16 clean (12 R-J1 + 4 R-J6); the realised-delta
guard rejected **0** plans (every planned delta reproduced within half a printed step). Four `set-a`
chains had a non-empty window and were used; all four were exactly consistent before planting
(difference 0), so a planted change maps one-to-one onto the chain outcome.

| R-J1 magnitude | planted / clean | CAUGHT | SHOWN_AS_QUESTION | MISSED | engine evidence |
|---|---:|---:|---:|---:|---|
| `within_allowance` (one printed step, ≤ allowance) | 4 / 4 | 0 | 0 | 4 | no new finding; the mutated batch has 108 chains, 103 exact + 5 rounding, **0 disagreements** |
| `admissible_window` (between 1.2× allowance and 1.8 %) | 4 / 4 | **4** | 0 | 0 | 4 new R-J1 findings; the mutated batch has **4 disagreements** |
| `above_admission` (4 % of the segment) | 4 / 4 | 0 | 0 | 4 | refused at admission by design: 3 `ambiguous_value_contradicts_span_scale`, 1 `ambiguous_scale_or_view_unresolved`; the 4 chains drop out (104 chains, 0 disagreements) |

So inside its real window R-J1 caught **4/4**; a change that stays inside the integer rounding is
equal by design (0/4); a change above the 2 % admission band never reaches the chain check (0/4, the
designed refusal, not a recall miss). These are tiny numbers and indicative only.

**EV-1B ledger delta audit.** Of the 50 EV-1B plans, 6 property-statement plans are `single_digit`
code changes with no declared relative delta; the other 44 reproduce their declared relative delta
within half a printed step. Three plans nevertheless exceed the 2 % admission band while labelled
`inside`/`single_digit` — this is the label that is wrong, not the planted text: **1 unlabelled
dimension** (realised 2.38 %) and **2 property-statement values** (3.33 % each), all three MISSED in
EV-1B. Consequence: if the outside-tolerance class were selected by realised change, the dimension
count would rise from 18 to 19; the two property statements have no dimension-admission tolerance,
so no engine count changes from them. No EV-1B conclusion weakens — the direction is **more** misses,
not fewer. (EV-1B's published results and ledger were not modified.)

**R-J6 attribution (step 5).** 4 planted/clean (2 × 20 mm, 2 × 100 mm). With the rank fallback,
**2/4 caught** (one `inside`, one `outside`); **strict marker-bbox attribution is 0/4 — both
"caught" findings survive only through the rank fallback.** Both rank-only findings do carry the
mutated millimetre value in their persisted `source_mm`/`target_mm`, so they are not arbitrary
findings, but the **current R-J6 finding payload contains no marker bbox at all**
(`source_marker`/`target_marker` are absent), so a strict marker-citation rule cannot be satisfied
from the persisted payload by any finding. Rank order changed for the 1 plan whose adjacent gap was
smaller than the change.

**Corrected record.** The EV-1C statements that "a 1 mm change became ambiguous" and that "the changed
value selects a different plausible extent" are withdrawn: the planted change was never 1 mm and the
geometry selection was identical. The EV-1C recommendation that "admission/value-driven selection is
the evidence-backed prerequisite" is restated in the correction section: the measured limit is the
narrow `(allowance, 2 %]` window itself, not value-driven geometry selection; whether those two
engine thresholds should change is an owner policy decision and is not supported by these plants.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev1c_diagnose.py` | OK |
| Unit tests (all EV-1 tools) | `python -m pytest snapshots\ev1\tools\test_ev1c_diagnose.py snapshots\ev1\tools\test_ev1c_shadow_count.py snapshots\ev1\tools\test_ev1b_classifier.py snapshots\ev1\tools\test_ev1b_ledger.py snapshots\ev1\tools\test_mutate_pdf.py -q` | **34 passed** (6 new) |
| Planner validation (read-only) | `build_rj1_plans(inventory, ["set-a"], max_chains=4)` | 12 plans, 12 accepted, 0 rejected; every realised delta = planned within half a step |
| Re-plant | `ev1c_diagnose.py plant --inventory snapshots\ev0\inventory.json --work-root %TEMP%\kilo\ev1c-f\plant3 --out %TEMP%\kilo\ev1c-f\step3.json` | 5 batches, 0 errors, 16 planted, 0 guard rejections; R-J1 within 0/4, window 4/4, above 0/4; R-J6 rank 2/4, strict 0/4 |
| Chain outcomes in the mutated batches (read-only) | `detect_dimension_chains` on each `set-a` mutated DB | within: 0 disagreements; window: 4 disagreements; above: 0 disagreements with 4 chains dropped |
| R-J6 payload shape (read-only) | read the persisted `R-J6` `comparison_json` | no `source_marker`/`target_marker`; mutated mm value present in `source_mm`/`target_mm` for 3 of 4 plans (both rank-only caught ones) |
| EV-1B delta audit (read-only) | compare `old_text`/`new_text`/`relative_delta` in the preserved EV-1B ledger | 44 delta plans match; 3 label mismatches (1 unlabelled dimension 2.38 %, 2 property statements 3.33 %) |
| Assemble | `ev1c_diagnose.py assemble --step1 … --step2 … --step3 … --shadow … --out snapshots\ev1\results_1c.json` | written; privacy 49 strings / 0 suspicious; step 3 carries the guard, windows and strict block |
| Privacy test | `pytest …::test_published_results_files_are_counts_only` | both `results.json` and `results_1c.json` contain no numeric-only string and no `N mm` string |

## 5. Not verified / limitations / assumptions

- The re-plant uses 4 chains from one family (`set-a`) and only the 3 magnitudes the phase defines;
  the sample is tiny and non-blind. No human adjudicated any mutation.
- R-J6 is planted on one family only. Strict marker attribution cannot be earned because the
  persisted payload carries no marker bbox; the "0/4 strict" figure is a payload-shape limitation,
  not evidence that the two rank-fallback findings are wrong.
- The window census counts chains on the unmutated EV-0A disposable runs; it is a property of those
  runs, not of a new analysis.
- Step 4 of `results_1c.json` (contradiction shadow) was not re-measured; its numbers come from the
  EV-1C runs and were not affected by this correction.
- No production build, native UI, installed application, full Python suite, Rust or desktop suite was
  run; no OCR, provider, VLM, network or installer was used.

## 6. Engineering-claim audit

None. No new user-visible engineering statement, finding, comparison, subject, review decision or
authority tier was created. Every number above rests on persisted disposable rows:

| Statement | Stored evidence |
|---|---|
| "The plan's realised delta equals its plan" | The guarded plan's `old_text`/`new_text` numeric tokens and `delta`/`relative_delta`; guard rejects otherwise, 0 rejected |
| "R-J1 fired / stayed equal / was refused" | The mutated run's own `dimension_chains` outcome counts and `dimension_annotations.status`/`evidence_json`; 4 new `R-J1` findings with `difference_mm > rounding_allowance_mm` |
| "A chain has a non-empty window" | The unmutated run's persisted chain segment values plus the production precision and allowance |
| "R-J6 was caught strictly / only by rank" | The mutated run's current `R-J6` findings: page pair, rank, `difference_mm`, and (absent) marker bboxes |
| "The EV-1B label is wrong" | The preserved EV-1B ledger's `old_text`/`new_text`/`relative_delta`/`magnitude` |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

`docs/deepseek/reports/EV-1C.md` — appended `## Correction (EV-1C-F)` (anchor phrase: the section
heading). No `CHANGELOG.md`/`TESTING.md`/`AGENTS.md` line: no behaviour changed and the phase limits
the file set. Only the queue status cell was edited.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version or
pinned test string changed. No production test was modified. The disposable databases are the
production v18 schema created by the ordinary scan/extract/index/detect path.

## 9. Observations and risks

- **The real R-J1 limitation is the narrow firing window (evidence-backed).** A one-segment change
  is detectable only between the integer-millimetre rounding allowance and the 2 % admission band;
  114 of 138 persisted chains offer such a window, but on a 2-segment integer chain the allowance is
  1.5 mm, so a 2 mm arithmetic error is already outside the rounding while a 3–5 % error is refused
  at admission. R-J1 works as designed; the design leaves little room.
- **The EV-1B outside-tolerance selection is label-based, not realised-delta-based (out of scope,
  not modified).** 3 plans labelled `inside`/`single_digit` realise more than 2 %; one is a dimension
  plan (18 → 19), two are property text with no admission tolerance. A later EV-1B correction should
  derive the tolerance class from the realised delta, and the EV-1C-F guard is the reusable check.
- **R-J6 has no marker-level provenance in its finding payload (out of scope).** The reader
  `r_j6_findings`/`r_j6_finding_at` expects `source_marker.bbox`/`target_marker.bbox`, but the
  current `level_consistency` payload persists only values, ranks and page uids. Strict attribution
  is therefore impossible from the payload; the rank fallback (and the value in
  `source_mm`/`target_mm`) is what remains. This is the same payload-shape gap EV-1C's classifier
  observation pointed at.
- **EV-1B `single_digit` property plans can change a non-value token.** In 3 of the 6 multi-token
  property plans the changed token is not the last/primary value token; their realised relative
  change is therefore measured on a secondary number. Not modified (EV-1B is accepted), but a future
  ledger should change the token the plan intends.
- **No new authority tier, schema or scoring rule is warranted.** The ten-family sample and the
  absence of human adjudication still forbid treating any figure as a product guarantee.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-1C-F's was edited.

VERDICT: PASS WITH DEFECTS (pre-existing, not introduced by this diff: EV-1B's published
outside-tolerance count is label-based and under-counts at least one real dimension plan, and the
R-J6 finding payload carries no marker bbox so strict attribution is 0/4 by construction; the
corrected R-J1 plants are 0/4 within the allowance, 4/4 inside the admissible window and 0/4 above
admission by design, on a tiny non-blind sample) — self-acceptance only, not independent review.
