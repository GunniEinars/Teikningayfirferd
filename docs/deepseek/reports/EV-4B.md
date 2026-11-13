# EV-4B — How much engineering coverage does wrong view-to-scale attribution cost? (read-only shadow measurement)

## 1. Phase and goal

Measure, read-only and counts only, how many views carry a scale their own persisted dimensions contradict, whether an alternative declaration persisted on the same page matches the implied scale, whether a value-free spatial rule could re-attribute it, and how many readings would then enter an R-J1 chain or an R-I1 duplicate-extent group — and how many correctly scaled readings a re-attribution would disturb.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev4b_scale_attribution.py` | New measurement tool. Imports `ev4a_view_scale`, `ev2d_termination_extent`, `ev2c_recover_drift`, `ev2a_chain_contradiction` and the production `duplicate_dimension` boundary/footprint helpers read-only. One subcommand, `census`. |
| `snapshots/ev1/tools/test_ev4b_scale_attribution.py` | 21 synthetic unit tests: elsewhere-consistent positive, standard-only and no-alternative negatives, material-declaration guard, reading buckets and a mixed view, implied reading denominator, nearest matching declaration, nearer/tie/unknown discriminant, distance-ratio buckets, segment classes, R-I1 join/no-footprint/not-duplicated, after-correction corroboration, chain completeness, privacy scan of a results-shaped payload and of a synthetic `results_4b.json` in `tmp_path`. |
| `snapshots/ev1/results_4b.json` | Published result: per-family counts, class names and buckets only. Privacy scan: 29 strings, 0 suspicious, 0 percent figures, 0 file-like. |
| `docs/deepseek/reports/EV-4B.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-4B Status cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`).

Deliberately untouched: every production Python/Rust/TypeScript file and test under `bim_review_engine/` and `desktop/`; schema v18; rule set, comparator, chain, duplicate, contract, coverage, report and assistant versions; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`; the existing EV evidence (`inventory.json`, `results.json`, `results_1c.json`, `results_2a.json`, `results_2b.json`, `results_2c.json`, `results_2d.json`, `results_3a.json`, `results_3b.json`, `results_4a.json`, `results_5a.json`) and the EV-1/2/3/4A/5A tools and tests (imported read-only); the rest of `snapshots/**`; `dist/`; installers; the installed 0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB. The held-out family was not copied, indexed, counted or named.

New private artefact: `%TEMP%\kilo\ev4b\locator.json` (5,446 bytes, one record per elsewhere-consistent view with page location, view key, scale denominators, distances and boxes). It was written and not opened by this session. Every SQLite connection used `file:…?mode=ro`; the roots are the EV-0A disposable copies, not an installed database.

## 3. Behaviour

**None: measurement only.** No production behaviour, API, schema, rule, version, contract, PDF, assistant or UI string changed. Nothing is presented to a user and nothing is recommended for building.

### Definition inherited from EV-4A (step 1)

A view is `(page_uid, view_key, declared_scale_denominator)`. A reading is a native millimetre linear dimension with an explicit view scale, a resolved view assignment and a usable stored-frame extension-line pair from `ev2d.ends_extent` (EV-2D-F). The ratio is

```
ratio = printed_value / (extension_span_pt * 25.4/72 * declared_scale_denominator)
```

so `1.0` means the drawn geometry matches the label. A candidate view has at least 3 readings, at least 3 agreeing readings covering at least 60 percent on one ratio within 2 percent, and that ratio differs from 1 by more than 5 percent (EV-4A's definition). The implied denominator is `declared x ratio`. `elsewhere_consistent` means the implied denominator is within 3 percent of a materially different scale declaration persisted for the same page. Persisted declarations are read from `drawing_views.scale_declarations_json` and, when the engine deliberately excluded them from view attribution, from the persisted `drawing_views.evidence_json.excluded_declarations` (title-block and scale-bar tokens). `elsewhere_standard_only` means the implied scale is standard but no other declaration on the page carries it; `no_alternative` means neither holds.

### Population and step 1 (10 native families)

| Family | Pages | Included readings | Views ≥3 | Candidates | Elsewhere-consistent | Standard-only | No alternative |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 362 | 34 | 1 | 0 | 0 | 1 |
| case-USK23020107 | 39 | 28 | 3 | 0 | 0 | 0 | 0 |
| case-USK23050295 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 47 | 4 | 0 | 0 | 0 | 0 |
| case-USK23100364 | 45 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 9 | 1 | 1 | 1 | 0 | 0 |
| case-USK24030047 | 20 | 45 | 4 | 0 | 0 | 0 | 0 |
| case-USK24100226 | 76 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 2,688 | 252 | 6 | 6 | 0 | 0 |
| set-b | 44 | 2,157 | 46 | 0 | 0 | 0 | 0 |
| **Total** | **497** | **5,336** | **344** | **8** | **7** | **0** | **1** |

The 8 candidates and the 7 standard-implied reproduce EV-4A exactly. The eighth is the bench-wcu page-scope candidate with a non-standard implied scale (27.09) and no other declaration on its page.

There are **26 matching declaration records** behind the 7 elsewhere-consistent views: 17 `view_declaration`, 6 `title_block`, 3 `scale_bar`. Six of the seven views have more than one matching declaration (set-a). The nearest matching declaration chosen for the spatial test is another view's declaration in 6 views and a title-block declaration in 1. **One of the seven (case-USK24020089) is supplied only by excluded title-block declarations**: the view is declared 1:20, its dimensions agree at 49.53, and the page prints 1:50 only in the title-block strip. That is the reviewer's printed-page finding, but re-attributing it would require promoting a deliberately excluded title-block token to a view scale.

### Step 2 — declared, another declaration, or neither (per view category)

| Category | Views | Readings | Declared only | Alternative only | Both | Neither | Views with an alternative | Views with a neither |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All agree | 239 | 1,905 | 1,905 | 0 | 0 | 0 | 0 | 0 |
| Mostly agree | 81 | 1,533 | 1,364 | 9 | 0 | 160 | 2 | 79 |
| Mixed | 16 | 253 | 110 | 6 | 0 | 137 | 2 | 16 |
| Candidate | 8 | 72 | 4 | 42 | 0 | 26 | 7 | 1 |
| **Non-candidate total** | **336** | **3,691** | **3,379** | **15** | **0** | **297** | **4** | **95** |

Cross-view bleed at another persisted declaration is rare: **15 of 3,691** non-candidate readings (about 0.4 percent), all in set-b mostly/mixed views plus one bench-wcu mixed reading. It is never a "both" reading. A larger group, **297 of 3,691** (about 8 percent), agrees at **no** declaration on the page; 160 of them are in mostly-agree views and 137 in mixed views (all 16 mixed views have at least one). Within the 7 elsewhere-consistent views the split is clean and opposite: **42 readings agree only at the alternative, 4 only at the declared scale, 0 at neither**. The 26 "neither" candidate readings all belong to the single bench-wcu candidate that has no alternative.

### Step 3 — spatial discriminant (value-free)

| Outcome | Count |
|---|---:|
| Assigned declaration nearer to the dimension cluster | **7** |
| Alternative declaration nearer | **0** |
| Tie | 0 |
| Unknown | 0 |

Distance-ratio buckets (alternative distance ÷ assigned distance): over 5× **5**, 1–2× **1**, assigned box contains the cluster **1**, alternative not farther **0**, unknown 0. The chosen alternative is a `view_declaration` in 6 cases and a `title_block` in 1; it is never a second declaration of the candidate's own view (`same_view` 0). Segment membership is **unknown in 7 of 7**: the persisted view evidence carries no segmentation `cluster_id` on either side of these pairs (0 assigned, 0 alternative), so the persisted EV/G4B evidence cannot say whether the two declarations lie in one drawing group. It is not measured as "different"; it is unanswerable from the stored rows.

Conclusion: a **nearest-declaration re-attribution does not exist on this population**. In every case the declaration the engine assigned is the spatially nearest one; the implied scale is only reachable from the printed value against the drawn span.

### Step 4 — yield over the 10 native families

"Rescued" = a reading that is **not** scale-corroborated today and would be corroborated if its view carried the chosen alternative declaration (within 2 percent). Chain membership is the reconstructed geometry the R-J1 gate needs: contiguous runs, two persisted extension lines per member and a parallel overall, computed uniformly from `termination_json.ends` (EV-2D-F) and also from the selected boundaries as a control. "Complete after correction" requires every member and the overall corroborated at the alternative.

| Family | Elsewhere views | Readings in them | Rescued | Rescued in an ends chain | Rescued in a selected-boundary chain | Complete chain after correction | R-I1 joinable | R-I1 duplicate, no footprint | R-I1 extent not duplicated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23020107 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23050295 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23100364 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 1 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 9 |
| case-USK24030047 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24100226 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 6 | 37 | 33 | 0 | 0 | 0 | 0 | 2 | 31 |
| set-b | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **7** | **46** | **42** | **0** | **0** | **0** | **0** | **2** | **40** |

The zero chain yield is not a reconstruction artefact of one anchor. In set-a the ends reconstruction produces 103 chains (104 with the selected-boundary control), and exactly one ends chain lies inside one of the six candidate views: an all-members-agree chain of two members plus an overall that is made of the **declared-scale** readings and contains none of the rescued readings. The other five candidate views produce no chain; in case-USK24020089 the chain builder refuses 7 single-member runs and 1 run without a parallel overall. No rescued reading is a chain member under either anchor. R-I1 is equally empty: the two duplicate-extent cases have no closed-footprint association, so no group would form.

### Step 5 — risk statement

A re-attribution would be a whole-view operation, because a scale is a view property. In the 7 views, **4 readings are corroborated at the declared scale today**; all 4 are in set-a, 0 are corroborated at both scales, and **all 4 would be demoted** by a whole-view re-attribution. No non-corroborated reading in those views would remain uncorroborated. The answer is therefore **not 0**: the assumption "attribution only ever moves readings that fail today" is false for one of the seven views, which contains a genuine two-member chain at the declared scale and further readings at the alternative.

How checked: every one of the 46 readings in the 7 views was enumerated from its persisted row; its implied denominator was recomputed from the persisted ends extent (never from the label); a reading counts as corroborated after the correction only when that implied denominator is within 2 percent of the chosen alternative. The 4 readings agree at the declared scale and disagree at the alternative, so a whole-view change would flip them from corroborated to ambiguous.

### Step 6 — separation paragraph

The largest defensible claim is: **"On 497 untouched native sheets, 7 views (46 readings) carry a scale their own persisted dimensions contradict, every one has an alternative scale declaration persisted on the same page within 3 percent of the implied scale, and 42 of the 46 readings would be corroborated there. In this population that loss costs no measured chain or duplicate-check recall — none of the 42 would enter an R-J1 chain and none would join an R-I1 group — so the cost is the corroboration/coverage status of 42 readings, not lost findings."** What is not established: that the alternative declaration is truly that view's scale (no adjudication; for one of the seven it is only a title-block token); that a whole-view change is safe (it would demote 4 correctly scaled readings); and that the result generalises beyond 7 views. The deterministic, value-free part of a fix is **empty on this evidence**: the assigned declaration is spatially nearer in 7 of 7, the alternative is more than five times farther in 5 of 7, and no persisted segmentation cluster links either pair. Any rule that identifies the implied scale has to use the printed values, which the evidence rule does not allow to establish a subject; that boundary is decisive, and no build is recommended.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev4b_scale_attribution.py` | OK |
| New unit tests | `python -m pytest snapshots\ev1\tools\test_ev4b_scale_attribution.py -q` | **21 passed** |
| EV regression | the new file plus `test_ev4a_view_scale`, `test_ev2d_termination_extent`, `test_ev2c_recover_drift`, `test_ev2b_targeted_plants`, `test_ev2a_chain_contradiction`, `test_ev1c_diagnose`, `test_ev1c_shadow_count`, `test_ev1b_classifier`, `test_ev1b_ledger`, `test_mutate_pdf` | **130 passed** |
| Census (steps 1-5) | `python snapshots\ev1\tools\ev4b_scale_attribution.py census --inventory snapshots\ev0\inventory.json --locator %TEMP%\kilo\ev4b\locator.json --out snapshots\ev1\results_4b.json` | 497 pages / 632 views examined / 538 with ends / 344 with ≥3 / candidates 8 / elsewhere-consistent **7** / no-alternative **1** / rescued **42** / chain **0** / R-I1 joinable **0** / demoted **4**; privacy 29 strings, 0 suspicious |
| Population cross-check | the same run | pages, annotations, included readings, ends readings, views ≥3 and the four view categories (239 / 81 / 16 / 8) equal EV-4A's table |
| Privacy scan of the published file | `ev2c.published_privacy_scan(results_4b.json)` | 0 suspicious / 0 percent figures / 0 file-like / 0 numeric-only strings |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1 bim_review_engine desktop src-tauri` | only the queue cell and the three new EV-4B files; no production path |
| Read-only guarantee | every SQLite open uses `file:…?mode=ro`; no write, re-index or migration | no disposable or installed database modified |
| Private artefact | `Test-Path %TEMP%\kilo\ev4b\locator.json` | exists (5,446 bytes); not opened by this session |

## 5. Not verified / limitations / assumptions

- **No human adjudication.** The alternative declaration is not shown to be the view's true scale. The reviewer's PDF check of the 7 standard-implied views is the real-world support, but it is a separate manual observation and is not reproduced here; one of the seven is supplied only by excluded title-block tokens.
- **Excluded declarations are included as alternatives.** The phase says "persisted view/scale declaration rows, not a text search"; title-block and scale-bar tokens are persisted in `drawing_views.evidence_json.excluded_declarations` but deliberately excluded from view attribution. Including them makes the count 7, matching the reviewer's printed-page count. With view declarations only, the count is 6 elsewhere-consistent plus 1 standard-only.
- **The yield is a geometry counterfactual, not a production re-run.** No production chain/R-J1/R-I1 pipeline was executed. The chain membership uses the reconstructed geometry and the same persisted terminations the production gate consumes, and the "complete" test requires corroboration after correction, but production rounding, overall selection and rule-time refusals were not replayed.
- **The R-I1 join test uses production boundary and footprint helpers only.** It does not replay the production conflict/value logic, the proximity rule or the page-selection predicate; after correction the rescued reading agrees with its scale, so the proximity rule would not exclude it, but that is an argument, not a run.
- **Whole-view counterfactual.** A scale is a view property, so a fix cannot be per reading; the 4 demotions are therefore a real property of any whole-view re-attribution, not an artefact of the test design.
- **Spatial segment question is unanswerable here.** No `cluster_id` segmentation evidence is persisted on either side of the 7 pairs, so "same segment" is `unknown` in 7 of 7. Bbox distance is the only persisted spatial signal; it was measured from the union of the view's dimension text boxes.
- **Small, non-blind population.** 7 views on 497 known native sheets, 6 of them in set-a, 1 in `case-USK24020089`; three families contribute no readings. The thresholds are EV-4A's untuned ones.
- **The ends extent was selected by the engine's own selector.** It is a value-free copy of persisted terminations, but the selector that chose them may have used the printed value (the EV-2A selection caveat); the ratio is not fully independent of the value at the selection layer.
- **Candidate views are not homogeneous.** One set-a view contains 10 readings: a three-reading all-members-agree chain at the declared scale plus seven readings at the alternative. The EV-4A "candidate" label hides this internal mixture; the 4 corroborated readings are exactly this reminder.
- No production build, native UI, WebView2, PDF, assistant, Rust or desktop test was run. No OCR, provider, VLM, network or installer was used.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority tier, question or coverage sentence was created; nothing was implemented. Every published number rests on persisted disposable rows:

| Statement | Stored evidence |
|---|---|
| "N views have at least three usable readings and M are candidates" | `dimension_annotations` rows via `ev2a.reading_from_row` (native, millimetre, explicit scale, resolved view, two real terminations) plus `ev2d.ends_extent` from `termination_json.ends`, grouped by `page_uid`, `view_key`, `declared_scale_denominator` |
| "The implied scale matches a declaration persisted on the page" | `drawing_views.scale_declarations_json` and the persisted `evidence_json.excluded_declarations` denominators; 3 percent tolerance |
| "The assigned declaration is spatially nearer" | persisted declaration boxes and the union of the view's `text_bbox_json` boxes; distance classes only, no coordinates published |
| "42 readings would be corroborated at the alternative" | each reading's own `printed_value` and persisted ends extent, the implied denominator and the 2 percent agreement tolerance |
| "R-I1 would not form a group" | `association_json` closed-footprint status and `boundary0`/`boundary1` within the production 0.5 pt tolerance, same page/view/orientation |
| "4 corroborated readings would be demoted" | persisted `evidence_json.measurement_corroboration.status` in the 7 views, recomputed at the alternative denominator |

No row from this phase is presented as an engineering defect, and no statement is emitted to a user.

## 7. Documentation updated

None beyond this report and the queue row. The phase is measurement-only: no behaviour, command, architecture, version or requirement changed, so no `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md` or `ARCHITECTURE.md` line is required; the phase permits only the tool, its test, `results_4b.json`, this report and the queue cell. Queue anchor: `docs/deepseek/QUEUE.md` → the `EV-4B` `Status` cell.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version, comparator, chain, duplicate, contract, report or assistant version changed. No production test was modified. The disposable databases are the ordinary v18 roots and were not re-indexed.

## 9. Observations and risks

- **The reviewer's printed-page finding is reproduced 7 of 7, but not all as view declarations.** Six views are re-attributable to another view's persisted declaration; one (`case-USK24020089`, declared 1:20, implied 49.53) is re-attributable only to excluded title-block `1:50` tokens. A product fix would have to decide whether a title-block scale may ever become a view scale; this phase does not.
- **The expected lost recall is not present in this population.** EV-4A's plant (supported 133 → 32) showed the corroboration loss; EV-4B shows that the demoted readings are not chain or duplicate-group members, so the measured downstream cost is 0 chain readings and 0 R-I1 readings. The cost is the 42 readings' corroboration/coverage status. This corrects the "the real cost is lost recall" framing for the untouched population.
- **A value-free spatial re-attribution has no support.** Assigned nearer 7 of 7; alternative farther by more than 5× in 5 of 7; no persisted segmentation cluster. Any deterministic rule that finds the implied scale must read the printed values, which the owner's evidence rule forbids for establishing a subject. That is the boundary to report, not a reason to weaken the rule.
- **Whole-view re-attribution is unsafe as stated:** 4 correctly scaled readings in the 7 views would be demoted. One set-a view is internally mixed (a declared-scale chain plus alternative-scale readings), so the unit of a correct fix is smaller than a view, which the current data model does not express.
- **Cross-view bleed is rare.** Only 15 of 3,691 non-candidate readings (0.4 percent) agree at another declaration, and none agree at both. The mostly-agree and mixed categories are dominated by readings that agree at no declaration (297 of 3,691, 8 percent), which points at extent selection or geometry qualification rather than a view boundary containing two scales.
- **The bench-wcu page-scope candidate remains the likeliest engine artefact** (non-standard implied 27.09, single declaration page, 26 readings, no alternative). It contributes all 26 "neither" candidate readings.
- **Scope discipline.** Views with 1–2 usable readings, the 1,293 included readings without a usable ends pair and readings whose unit is not millimetre are outside this measurement by construction; that is a population limit, not an engine defect.
- **Possible next measurement, not authorised here:** whether a read-side "scale could not be verified" coverage statement would be worth building for the 42 readings. This phase does not recommend it and the queue must decide.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up. The held-out family was excluded entirely (not copied, indexed, counted or named). No network call, provider request, OCR inference or model ran. No installer was built, installed or validated; no push, tag, commit or stage occurred. No other queue entry was started, and no queue status other than EV-4B's was edited. No file name, drawing text, identifier text, coordinate or printed dimension value was printed in any probe, command output or published file; the published payload contains family codes, counts, class names and buckets only. The private locator was written and not opened.

VERDICT: PASS (7 of 8 candidate views are elsewhere-consistent — 6 via another view's persisted declaration and 1 via excluded title-block tokens; 42 of their 46 readings would be corroborated at the alternative; the measured downstream yield is 0 R-J1 chain readings and 0 R-I1 group readings, so the cost is 42 readings' corroboration/coverage, not lost findings; a whole-view re-attribution would demote 4 correctly scaled readings; no value-free spatial rule selects the implied scale — assigned nearer 7 of 7, alternative over 5× farther in 5 of 7, no persisted cluster evidence; limits are the small non-blind population, the title-block case, the counterfactual chain/R-I1 computation and no human adjudication) — **self-acceptance only, not independent review**.
