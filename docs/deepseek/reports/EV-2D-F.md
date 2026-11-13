# EV-2D-F — Fix the coordinate-frame error in `ends_extent`, re-measure recall, noise and population

## 1. Phase and goal

Correct the stored-frame versus display-frame error in the EV-2D `ends_extent` helper, then re-measure,
read-only and with counts only, whether the persisted extension-line geometry gives a value-free chain
anchor: faithfulness, planted recall, untouched noise, the targetable population and the two untouched
signatures.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev2d_termination_extent.py` | The fix: the perpendicularity test now uses `termination_json.coordinate_orientation` (the stored frame the segment coordinates live in) with the row column only as a fallback. Adds `ends_extent_detail` (reason + skew bucket + frame source), a separate `zero_span` refusal, frame-scope and skew counters in the faithfulness census, per-plant frame/reason/exclusion detail, and a signature/gate recheck in the untouched verdict. The reported payload gains a `frame_scope` block. |
| `snapshots/ev1/tools/test_ev2d_termination_extent.py` | 4 new synthetic tests (rotated row recovered, genuinely diagonal pair refused in the stored frame, row-column fallback, zero span as its own reason); the existing 11 are unchanged. 15 pass. |
| `snapshots/ev1/results_2d.json` | Regenerated from the corrected step files: counts, class names, booleans and buckets only. Privacy scan: 375 strings, 0 suspicious, 0 percent figures, 0 file-like. |
| `docs/deepseek/reports/EV-2D.md` | Appended `## Correction (EV-2D-F)`; the original text is preserved. |
| `docs/deepseek/reports/EV-2D-F.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-2D-F Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; `dimension_annotations.py`
was read only; schema v18; rule set, comparator, contract, coverage, report and assistant versions;
provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`; the
existing EV evidence (`results.json`, `results_1c.json`, `results_2a.json`, `results_2b.json`,
`results_2c.json`, `inventory.json`, `census.json`); the EV-1/2A/2B/2C tools and tests (imported
read-only); the rest of `snapshots/**`; `dist/`; installers; the installed 0.9.7 application;
`%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB. The held-out family was not copied, indexed, counted
or named.

The existing private roots `%TEMP%\kilo\ev2a\plant3` and `%TEMP%\kilo\ev2b\work2` with their ledgers were
used **read-only**; nothing was re-planted and no private database was modified. New step files and the
summary helper live only under `%TEMP%\kilo\ev2d\fix\`.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string changed.

### Cause (step 1)

`ends_extent` read the row column `dimension_annotations.orientation`, which is the
engineering/display orientation, while `termination_json.ends[*].segment` coordinates are stored in the
unrotated CropBox frame (`termination_json.coordinate_orientation`); on a rotated sheet the display `H`
dimension is measured along y, so the H perpendicularity test was applied to horizontal extension lines,
their `|x1 - x0|` was the line length, and they were refuted as "not perpendicular / diagonal".

Production read-only check: `dimension_annotations._termination_anchor(termination, orientation)` applies
the same 0.6 pt test and receives `_LineCandidate.orientation`, which is `span.orientation`
(`_candidate_lines`) — the stored frame — and the persisted `coordinate_orientation` is written from
`span.orientation` (`dimension_annotations.py`), with `engineering_orientation` recorded separately. The
fixed rule therefore mirrors production's frame handling exactly: stored frame first, row column only
when no stored frame is recorded, same 0.6 pt tolerance, same refusals.

### Scope of the frame difference (step 2)

Rows where `row.orientation != termination_json.coordinate_orientation` (both recorded), and how many of
those now have a usable perpendicular pair:

| Family | Rows | Frame same | Frame not recorded | Frame mismatch | Mismatch usable | Mismatch not two ext-lines |
|---|---:|---:|---:|---:|---:|---:|
| bench-wcu | 1,073 | 727 | 346 | 0 | 0 | 0 |
| case-USK23020107 | 112 | 0 | 79 | 33 | 28 | 5 |
| case-USK23050295 | 7 | 2 | 5 | 0 | 0 | 0 |
| case-USK23070155 | 1,731 | 0 | 1,476 | 255 | 43 | 212 |
| case-USK23100364 | 26 | 0 | 14 | 12 | 11 | 1 |
| case-USK24020089 | 161 | 0 | 35 | 126 | 126 | 0 |
| case-USK24030047 | 252 | 0 | 21 | 231 | 223 | 8 |
| case-USK24100226 | 2 | 0 | 0 | 2 | 2 | 0 |
| set-a | 3,279 | 3,000 | 279 | 0 | 0 | 0 |
| set-b | 3,040 | 2,358 | 274 | 408 | 371 | 37 |
| **Total** | **9,683** | **6,087** | **2,529** | **1,067** | **804** | **263** |

`frame_not_recorded` rows carry no `coordinate_orientation` and fall back to the row column (unchanged
EV-2D behaviour). The 263 unusable mismatch rows are not a frame problem: their terminations are not two
extension lines. The repair recovers exactly 804 rows.

### Faithfulness re-measured (step 3)

| Family | Pages | Rows | Ends usable | Equal | Differ | Ends missing | Not two ext-lines | Not perpendicular | Zero span |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 1,073 | 553 | 385 | 168 | 346 | 174 | 0 | 0 |
| case-USK23020107 | 39 | 112 | 28 | 28 | 0 | 79 | 5 | 0 | 0 |
| case-USK23050295 | 2 | 7 | 1 | 0 | 1 | 5 | 1 | 0 | 0 |
| case-USK23070155 | 75 | 1,731 | 43 | 38 | 5 | 1,476 | 212 | 0 | 0 |
| case-USK23100364 | 45 | 26 | 11 | 6 | 5 | 14 | 1 | 0 | 0 |
| case-USK24020089 | 31 | 161 | 126 | 119 | 7 | 35 | 0 | 0 | 0 |
| case-USK24030047 | 20 | 252 | 223 | 223 | 0 | 21 | 8 | 0 | 0 |
| case-USK24100226 | 76 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 3,279 | 2,811 | 2,801 | 10 | 279 | 189 | 0 | 0 |
| set-b | 44 | 3,040 | 948 | 683 | 265 | 274 | 1,816 | 0 | 2 |
| **Total** | **497** | **9,683** | **4,746** | **4,285** | **461** | **2,529** | **2,406** | **0** | **2** |

- EV-2D's 806 "not perpendicular" rows were frame mislabels; after the fix the count is **0**. No
  extension-line pair in the census is genuinely skewed, so the `0.6-5 pt` and `>5 pt` skew buckets are
  both **0** and the word "diagonal" has no measured support anywhere in this population.
- Two set-b rows are refused with the new `zero_span` reason (both terminations at one coordinate), not
  as perpendicularity failures.
- Every `dimension_line_termination` row with a usable pair still equals the selected boundaries within
  0.01 pt (set-a 10 of 10 rows equal or within storage rounding; set-b 683 equal of 948 usable).
- Stroke-basis rows with a usable pair that differ: 461 (set-a 10, set-b 265, bench-wcu 168,
  USK23050295 1, USK23070155 5, USK23100364 5, USK24020089 7). Side and span buckets: left
  under 1 pt 76 / 1-5 pt 282 / over 5 pt 8; right 71 / 291 / 2; span 48 / 273 / 123. No bucket exceeds
  the drafting-overshoot pattern EV-2D described; the count changed only because 804 more rows now have
  an anchor.

### The 16 plants (step 4)

Usable perpendicular pair on the identity row: **yes 16/16**; on the mutated row: **yes 16/16**;
identical pair on both rows: **15 same, 1 different** (ev2a set-b, extent-shifted, ineligible); no row
refused for skew or missing ends. This withdraws EV-2D's "4 of 7 drifted plants carry diagonal
termination strokes" as a frame artefact.

| Family | Eligible | Signature, selected boundaries | Signature, ends anchor |
|---|---:|---:|---:|
| set-a | 7 | 5 | **5** |
| set-b | 5 | 0 | **5** |
| **Total** | **12** | **5** | **10** |

All 16 plants: 5 → 10. By drift class:

| Drift class | Plants | Base signature | Ends signature |
|---|---:|---:|---:|
| `none` | 7 | 5 | 5 |
| `extent_shifted` | 6 | 0 | **5** |
| `qualification_lost` | 2 | 0 | 0 |
| `both` | 1 | 0 | 0 |

Both gates pass on all 12 eligible plants and on all 10 ends signatures, so neither gate removes a
recovered plant. Plants still without the signature and the exact reason:

- set-a 2 eligible misses (ev2a and ev2b `qualification_lost`): the mutated row's reading is excluded at
  the unchanged reading gate with `unit_not_millimetre`, so the row never enters reconstruction. The
  anchor is available and unused; this is a millimetre-qualification loss, not an anchor failure.
- set-b: zero eligible misses. The three previously called "diagonal" plants are recovered.
- One further extent-shifted plant (ev2a set-b) is ineligible (its identity chain was not
  `all_members_agree`) and its two rows carry different ends coordinates, so the anchor cannot place it.

### Noise, class transitions and population (step 5)

10 untouched native families, 497 pages, 9,683 annotations, 5,336 included readings. The ends anchor
applies to **4,043** readings and the selected boundaries remain for 1,293 (EV-2D: 3,593 / 1,743).

| Family | Pages | Base chains | Ends chains | Signature base | Signature ends | Applied | Fallback |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 9 | 9 | 0 | 0 | 351 | 11 |
| case-USK23020107 | 39 | 0 | 0 | 0 | 0 | 28 | 0 |
| case-USK23050295 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 0 | 0 | 0 | 0 | 43 | 4 |
| case-USK23100364 | 45 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 0 | 0 | 0 | 0 | 9 | 0 |
| case-USK24030047 | 20 | 2 | 2 | 0 | 0 | 44 | 1 |
| case-USK24100226 | 76 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 104 | 103 | 0 | 0 | 2,685 | 3 |
| set-b | 44 | 30 | 30 | 2 | 2 | 883 | 1,274 |
| **Total** | **497** | **145** | **144** | **2** | **2** | **4,043** | **1,293** |

- Untouched rate: 0.402 per 100 sheets in both anchor modes (set-b 4.545, all other families 0).
- Gates: `plausible_geometry_count = 1` 2 → 0, `geometry_stable = true` 2 → 0, both 2 → 0, identical in
  both anchor modes. The two signatures are the same two as before.
- Class transitions (matched by member membership): 145 → 144 chains; the only change is one set-a
  `no_contradiction_other_uncorroborated → chain_disappeared`. No chain appeared anywhere, so **no new
  set-b chains form** (30 → 30) and no chain moves between classes. Contradicted member rows keep their
  class exactly: `signature → signature` 2, `two_or_more_contradicted → two_or_more_contradicted` 19.
- Targetable population, both modes: **110 members in 53 chains** (set-a 90 / 41, set-b 18 / 11,
  case-USK24030047 2 / 1, other seven families 0), reproducing EV-2B. The anchor changes none of it.

### The two untouched signatures (step 6)

Re-checked with the fixed extent against the private locator and the set-b root (counts and class names
only). Both chains: two members present, page located, printed member sum within 0.5 % of the printed
overall, one contradicted member with `plausible_geometry_count = 2` and `geometry_stable = false`,
`boundary_basis = dimension_line_termination`. **No usable ends pair exists on either member**
(`not_two_extension_lines`), so the frame fix changes nothing on these rows: both remain signatures with
the original boundaries and with `ends_extent`, and both are removed by each gate in both modes
(survivors 0 of 2 for `plausible = 1`, 0 of 2 for `geometry_stable`, 0 of 2 combined). Verdict class
unchanged for both: `selection_ambiguity_not_printed_inconsistency`.

### Separation statement (step 7)

| Layer | Eligible planted recall | Untouched signatures | Rate per 100 sheets |
|---|---:|---:|---:|
| set-a | 5 / 7 | 0 / 116 pages | 0 |
| set-b | 5 / 5 | 2 / 44 pages | 4.545 |
| Combined | 10 / 12 | 2 / 497 pages | 0.402 |

The largest defensible one-sentence claim: **"Using the persisted extension-line coordinates uniformly in
the stored frame production itself uses restores 10 of the 12 eligible planted chain-member typos (5 of 7
set-a, 5 of 5 set-b, up from 5 of 12) with no change to any untouched contradicted-row class and with the
two untouched set-b signatures unchanged and still removed only by the two selection gates; the two
remaining misses are millimetre-qualification losses, not anchor failures."**

Remaining structural limits, named: only 4,746 of 9,683 annotation rows (49 per 100) carry two
extension-line terminations and on set-b only 948 of 3,040 (31 per 100); the persisted termination set is
still the one the selector chose, so the copy is value-free but the selection is not shown to be; the
reconstruction is EV-2A's replay, not the production chain set; the sample is small and non-blind; two
untouched set-b signatures remain unadjudicated by a human; the unit gate can still silence a
contradicted member before any geometry anchor is consulted. Nothing is recommended for building.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev2d_termination_extent.py` | OK |
| Unit tests (tool) | `python -m pytest snapshots\ev1\tools\test_ev2d_termination_extent.py -q` | **15 passed** |
| EV regression | new file + `test_ev2c…`, `test_ev2b…`, `test_ev2a…`, `test_ev1c_diagnose`, `test_ev1c_shadow_count`, `test_ev1b_classifier`, `test_ev1b_ledger`, `test_mutate_pdf` | **97 passed** |
| Step 2 faithfulness | `… faithful --inventory snapshots\ev0\inventory.json …` | 9,683 rows / 4,746 usable / 4,285 equal / 461 differ; frame mismatch 1,067 of which 804 usable; plants 15 same, 1 different |
| Step 4a planted | `… planted …` | eligible 12; base 5; ends 10; set-a 5/7, set-b 5/5; gates 10/10 |
| Step 4b/4c noise | `… noise …` | 497 pages; base 2; ends 2; applied 4,043 / fallback 1,293; chains 145 → 144; targetable 110 / 53 both |
| Untouched recheck | `… untouched --signatures %TEMP%\kilo\ev2b\untouched_signatures.json …` | 2 chains, both `selection_ambiguity_not_printed_inconsistency`; signature 2 in both modes; 0 gate survivors |
| Assemble | `… assemble … --out snapshots\ev1\results_2d.json` | privacy **375 strings / 0 suspicious** |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1 bim_review_engine` | only untracked EV paths; no production path changed by this phase |
| Read-only guarantee | every SQLite open uses `file:…?mode=ro`; roots are the existing EV-2A/2B artifacts | no write to any private database |

## 5. Not verified / limitations / assumptions

- Small, non-blind sample: 16 plants on two known families; 10 known native families for the census and
  the noise figure. These are not statistical figures.
- No human adjudicated any mutation, chain or the two untouched signatures.
- `ends_extent` is a value-free copy of persisted geometry; that the **selector chose** that termination
  set without using the printed value is not shown (CR18/CR19 measured value-influenced line selection).
- The EV-2A/2B reconstruction is not the production chain set (145 reconstructed vs 138 engine chains);
  a signature inside a production-refused partition is deliberately not counted.
- The stored-frame orientation is taken from the persisted field; a legacy row without it falls back to
  the row column, which is the EV-2D behaviour and remains a known limitation for such rows (2,529 rows
  carry no `coordinate_orientation`).
- Per-100-sheet figures are count-derived; no percentage of any drawing value is published.
- No production build, native UI, installed application, full Python suite, Rust suite or desktop suite
  was run. No OCR, provider, VLM, network or installer was used.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority tier
or question was created; nothing was implemented. Every number rests on persisted disposable rows:

| Statement | Stored evidence |
|---|---|
| "N rows carry a usable ends extent and M equal the selected boundaries" | `dimension_annotations.termination_json.ends[*].segment` coordinates, the row's `termination_json.coordinate_orientation`, and the row's persisted `boundary0/1`; no PDF geometry re-derived |
| "1,067 rows are rotated-frame rows and 804 now have a usable pair" | `termination_json.coordinate_orientation` versus `dimension_annotations.orientation` on the same row |
| "No refused pair is genuinely skewed" | the 0.6 pt stored-frame skew computed from the two persisted segments; buckets `0.6-5 pt` and `>5 pt` are both 0 |
| "The identity and mutated rows carry the same ends coordinates" | the same field on both runs' rows for the located plant, compared at 0.01 pt |
| "The anchor restores the member and forms a chain" | the mutated run's persisted rows reduced by the unchanged EV-2A grouping with the persisted extent substituted |
| "The signature is present" | the EV-2A chain classes over the reconstructed chains |
| "The two misses are unit-qualification losses" | `reading_from_row` exclusion reason `unit_not_millimetre` on the mutated row |
| "The gates remove both untouched signatures and none of the recovered plants" | `candidate_selection.plausible_geometry_count` and `geometry_stable` on the contradicted member's row, both anchor modes |
| "No contradicted row changes class; one benign chain disappears" | membership-matched chain classes and contradicted-member classes before/after the anchor |
| "Targetable population is 110 / 53 in both modes" | EV-2B's targeting rule over the reconstructed chains |
| "The two untouched chains are selection ambiguities" | `status`, `plausible_geometry_count`, `geometry_stable`, `relative_error_ratio`, `boundary_basis` and the printed sum vs the printed overall on those rows |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report, the EV-2D correction and the queue status cell. No behaviour changed, so no
`CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line is required, and the phase permits only the tool, its
test, `results_2d.json`, this report and the EV-2D correction.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator, contract or pinned test string changed. No production test was modified. The disposable
databases are the production v18 schema created by the ordinary path and were not re-indexed.

## 9. Observations and risks

- **The reviewer's finding is confirmed in full.** The 806 "not perpendicular" rows were frame
  mislabels; in the stored frame every one of the 9,683 rows has perpendicular extension-line ends or
  no two extension lines at all. Under the corrected frame no skew of any size was measured.
- **The correction is material, not cosmetic.** Usable ends rise 3,942 → 4,746 and eligible planted
  recall rises 5 → 10 of 12. EV-2D's conclusion that set-b is not separable was an artefact of the
  frame error: with the fix set-b is 5 of 5 eligible plants, though its untouched background stays 2.
- **The background is unchanged, which is the important negative.** The anchor adds no false-positive
  pressure: no contradicted row changes class, no chain appears, and the two untouched signatures are
  the same two and are still only removed by the two selection gates.
- **Not monotone.** Applying the anchor uniformly still loses one benign set-a chain (145 → 144), as in
  EV-2D. Any future use must not assume "more anchor" only adds structure.
- **The copy is value-free, the selection is not.** The wider CR18/EV-2A result — that the printed value
  can decide which line's geometry is persisted — still applies to the choice of `ends`.
- **The two untouched set-b signatures remain selection ambiguities**, not printed inconsistencies: their
  printed arithmetic is self-consistent within 0.5 %, the contradicted member has two plausible lines and
  carries no usable ends anchor.
- **Scope stays small.** Only 110 of the 5,336 included readings (about 2 per 100) are targetable members
  of an `all_members_agree` chain; the signature can never cover a large share of dimensions.
- Notice: `case-USK24030047` has 223 usable ends after the fix (EV-2D called all 223 diagonal and
  unusable), and WCU (no rotated rows) is unchanged at 553 usable / 168 differing. The 2,529 rows with no
  recorded stored frame fall back to the row column; none of them produced a refusal in this census that
  the frame source alone explains.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up. The
held-out family was excluded entirely (not copied, indexed, counted or named). No network call, provider
request, OCR inference or model ran. No installer was built, installed or validated; no push, tag, commit
or stage occurred. No other queue entry was started, and no queue status other than EV-2D-F's was edited.
No file name, drawing text, identifier text or coordinate was printed in any probe or command output.

VERDICT: PASS (the frame error is fixed and mirrors production's stored-frame anchor; no genuinely skewed
extension-line pair exists in the census; recall rises 5 → 10 of 12 eligible with the untouched background
unchanged at 2 of 497 pages; remaining limits are millimetre-qualification losses, selector-chosen
terminations, the small non-blind sample and no human adjudication) — self-acceptance only, not
independent review.
