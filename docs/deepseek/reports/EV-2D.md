# EV-2D — Rebuild the chain from the persisted extension-line geometry (read-only)

## 1. Phase and goal

Measure, read-only and with counts only, whether the termination geometry already persisted on every
linear-dimension row gives a value-free anchor that places a drifted R-J1 chain member back in its
chain, then re-measure planted recall and untouched noise with that anchor, and correct EV-2C's
withdrawn headline.

## 2. Files changed and files deliberately left untouched

Added or edited (only the paths the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev2d_termination_extent.py` | New read-only tool. Defines `ends_extent` from `termination_json.ends`, applies it uniformly to every reconstructed row, re-runs the unchanged EV-2A grouping, and measures faithfulness, planted recall, untouched noise, class transitions and the untouched-signature verdict. Subcommands `faithful`, `planted`, `noise`, `untouched`, `assemble`. |
| `snapshots/ev1/tools/test_ev2d_termination_extent.py` | 11 tests on synthetic rows: H and V extraction, refusal for tick/one/three/diagonal terminations, printed-value independence, uniform reconstruction with a real chain recovered, class-transition matching, privacy scan of the published file. |
| `snapshots/ev1/results_2d.json` | Counts, class names, booleans and buckets only. Privacy scan: 295 string values, 0 numeric-only, 0 with `%`, 0 two-token `mm`, 0 file-like, 0 over 300 chars, **0 suspicious**. The only floats are the per-100-sheet rates; no coordinate, dimension value or exact ratio is published. |
| `docs/deepseek/reports/EV-2C.md` | Appended `## Correction (EV-2D)`; the original text is preserved. |
| `docs/deepseek/reports/EV-2D.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-2D Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; schema v18; the rule
set, comparator, contract, coverage, report and assistant versions; provider/OCR/VLM paths;
`CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`; the existing EV evidence
(`results.json`, `results_1c.json`, `results_2a.json`, `results_2b.json`, `results_2c.json`,
`inventory.json`, `census.json`); the EV-1/2A/2B/2C tools and tests (imported read-only); the rest of
`snapshots/**`; `dist/`; installers; the installed 0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`;
MAIN/PILOT/USB. The held-out family was not copied, indexed, counted or named.

The existing private roots `%TEMP%\kilo\ev2a\plant3` and `%TEMP%\kilo\ev2b\work2` (mutated and
identity databases) with their matching ledgers were used **read-only**; no re-planting was needed and
they were not modified. New private step files and probes were written only under
`%TEMP%\kilo\ev2d\`.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

### Step 2 — is the ends-derived extent a faithful, value-free source?

`termination_json.ends` on a stroke-basis row still holds the selected candidate's two real
terminations, each a full segment. `ends_extent` reads the constant coordinate of the two
`extension_line` entries along the dimension axis (x for H, y for V) and refuses unless exactly two
entries exist, both are `extension_line`, and both are perpendicular within 0.6 pt — the same rule
production's `dimension_annotations._termination_anchor` uses.

**(a) Rows with `boundary_basis = dimension_line_termination`.** Every row with a usable pair has
`ends_extent` equal to the selected boundaries within 0.01 pt: set-a 2 of 2, set-b 109 of 109. The
exceptions are not mismatches: those rows simply have no usable pair (set-b 213 not perpendicular,
491 not two extension lines; set-a none).

**(b) Rows with `boundary_basis = dimension_line_stroke`.** set-a: 2,809 usable, 2,799 equal,
10 differ. set-b: 468 usable, 324 equal, **144 differ**. The differences are on one or both sides and
fall in the 1-5 pt bucket (186 left / 183 right across all families), with 40+48 under 1 pt and 8+2
over 5 pt — the drafting overshoot the reference producer draws past the extension lines.

**(c) Other rows and per-family table.**

| Family | Pages | Rows | Ends usable | Equal | Differ | Ends missing | Not two ext-lines | Not perpendicular |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 1,073 | 553 | 385 | 168 | 346 | 174 | 0 |
| case-USK23020107 | 39 | 112 | 0 | 0 | 0 | 79 | 5 | 28 |
| case-USK23050295 | 2 | 7 | 1 | 0 | 1 | 5 | 1 | 0 |
| case-USK23070155 | 75 | 1,731 | 0 | 0 | 0 | 1,476 | 212 | 43 |
| case-USK23100364 | 45 | 26 | 0 | 0 | 0 | 14 | 1 | 11 |
| case-USK24020089 | 31 | 161 | 0 | 0 | 0 | 35 | 0 | 126 |
| case-USK24030047 | 20 | 252 | 0 | 0 | 0 | 21 | 8 | 223 |
| case-USK24100226 | 76 | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| set-a | 116 | 3,279 | 2,811 | 2,801 | 10 | 279 | 189 | 0 |
| set-b | 44 | 3,040 | 577 | 433 | 144 | 274 | 1,816 | 373 |
| **Total** | **497** | **9,683** | **3,942** | **3,619** | **323** | **2,529** | **2,406** | **806** |

The eight families with no usable ends are dominated by tick-only terminations, a single termination
or a missing termination payload; `case-USK24030047` has 223 diagonal candidates that production
itself refuses as anchors.

**Does `ends_extent` depend on the printed value?** No: it is a copy of persisted segment
coordinates. On the 16 plants, both rows carry the ends on all 16; the two segments are identical to
4 dp on **15** plants (9 of 9 set-a, 6 of 7 set-b) and differ on **1** (`ev2a` set-b `extra_zero`),
where the mutated row anchored on a different dimension line more than 5 pt away. Under the strict
perpendicular rule 11 plants have a usable identical pair and 4 set-b plants have diagonal segments
on both rows.

### Step 3 — reconstruction with `ends_extent`

Every reading uses `ends_extent` when it exists; the selected boundaries are the fallback only when
no usable pair exists. The span is re-derived from the applied extent so the geometric length and the
boundaries describe the same anchor set. Nothing is conditional on status, basis or printed value.
Grouping, contiguity (0.15 pt), overall endpoints (0.25 pt), chain signature clauses and production
refusals are exactly EV-2A's.

### Step 4a — planted recall

| Family | Eligible | Signature, selected boundaries | Signature, ends anchor |
|---|---:|---:|---:|
| set-a | 7 | 5 | 5 |
| set-b | 5 | 0 | **2** |
| **Total** | **12** | **5** | **7** |

All 16 plants: 5 → 7. By drift class:

| Drift class | Plants | Base signature | Ends signature |
|---|---:|---:|---:|
| `none` | 7 | 5 | 5 |
| `extent_shifted` | 6 | 0 | 2 |
| `qualification_lost` | 2 | 0 | 0 |
| `both` | 1 | 0 | 0 |

The gain is exactly the two drifted plants whose extension lines are perpendicular and identical:
`ev2a` set-b `digit_swap` and `ev2b` set-b `mid` (position 5). Plants still without the signature and
their structural reason:

- set-a 2 eligible misses (`ev2a` set-a `extra_zero`, `ev2b` set-a `mid`): `unit_not_millimetre` on
  the mutated row, so the row is outside the reconstruction; anchors were available but unused.
- set-b 3 eligible misses (`ev2a` set-b `wrong_digit`, `ev2b` set-b `mid` position 6, `ev2b` set-b
  `high`): both termination segments are diagonal by more than 5 pt, so no perpendicular anchor
  exists and the member keeps its drifted stroke extent.
- One further drifted plant (`ev2a` set-b `extra_zero`) is not eligible (its identity chain was not
  `all_members_agree`) and its mutated row selected a different dimension line, so the ends anchor
  cannot restore it either.

The two gates do not remove any of the seven: all 12 eligible plants pass
`plausible_geometry_count = 1` and `geometry_stable = true` on the contradicted member, and the
signature survives 7 of 7 with each gate.

### Step 4b — untouched noise and class transitions

10 untouched native families, 497 pages, 9,683 annotations, 5,336 included readings. The ends anchor
is applied to **3,593** readings and the selected boundaries are used for 1,743.

| Family | Pages | Signature, selected | Signature, ends | Per 100 sheets (both) |
|---|---:|---:|---:|---:|
| bench-wcu | 49 | 0 | 0 | 0 |
| case-USK23020107 | 39 | 0 | 0 | 0 |
| case-USK23050295 | 2 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 0 | 0 | 0 |
| case-USK23100364 | 45 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 0 | 0 | 0 |
| case-USK24030047 | 20 | 0 | 0 | 0 |
| case-USK24100226 | 76 | 0 | 0 | 0 |
| set-a | 116 | 0 | 0 | 0 |
| set-b | 44 | **2** | **2** | **4.545** |
| **Total** | **497** | **2** | **2** | **0.402** |

The extra gate on the contradicted member removes both signatures in both anchor modes:
`plausible_geometry_count = 1` 2 → 0, `geometry_stable = true` 2 → 0, both together 2 → 0.

Class transitions, matched by member membership: reconstructed chains 145 → 144. One set-a chain
(`no_contradiction_other_uncorroborated`) disappeared and no chain moved to a different class. The
21 contradicted member rows keep their class exactly: `signature → signature` 2,
`two_or_more_contradicted → two_or_more_contradicted` 19. No contradicted row changed class, so the
anchor adds no false-positive pressure on this population — but it is not monotone: a benign set-a
chain is lost.

### Step 4c — targetable population

| Family | Targetable members (selected) | Chains with a targetable member | Targetable members (ends) |
|---|---:|---:|---:|
| set-a | 90 | 41 | 90 |
| set-b | 18 | 11 | 18 |
| case-USK24030047 | 2 | 1 | 2 |
| other seven families | 0 | 0 | 0 |
| **Total** | **110** | **53** | **110** |

This reproduces EV-2B's 110 members in 53 chains and is unchanged by the ends anchor.

### Step 5 — separation statement

| Layer | Eligible planted recall | Untouched signatures | Rate per 100 sheets |
|---|---:|---:|---:|
| set-a | 5 / 7 | 0 / 116 pages | 0 |
| set-b | 2 / 5 | 2 / 44 pages | 4.545 |
| Combined | 7 / 12 | 2 / 497 pages | 0.402 |

Set-a remains separable (5 of 7 with no untouched occurrence). Set-b is **not** separable: the anchor
lifts recall from 0 of 5 to 2 of 5 but the untouched background is unchanged at 2, and both untouched
signatures survive the anchor and are removed only by the two selection gates. Combined, the result is
inconclusive-to-negative.

The largest defensible claim, in one sentence: **"The extension-line coordinates are persisted and
identical between the identity and mutated rows on 6 of the 7 drifted plants, and using them uniformly
restores 2 of the 5 eligible set-b plants (recall 5 → 7 of 12) while changing no untouched
contradicted-row class and leaving both untouched set-b signatures in place; the gain is confined to
plants whose termination strokes are perpendicular, and 4 of the 7 drifted plants carry diagonal
termination strokes that the production anchor rule cannot read."**

Remaining structural limits: only 3,942 of 9,683 rows (41 per 100) carry two usable
extension-line terminations, and on set-b only 468 of 1,953 stroke-basis rows (24 per 100); the
persisted termination set is still the one the selector chose, so the copy is value-free but the
selection is not shown to be.

### Owner-requested verdict on the two untouched set-b signatures

Both records in the EV-2B private locator resolve to real rows. Each is the same shape: one
contradicted member, `status=ambiguous`, `plausible_geometry_count=2`, `geometry_stable=false`,
relative error in the (2 %, 5 %] band, `boundary_basis=dimension_line_termination`; the other member
and the overall are corroborated with one plausible line; the printed member values **sum to the
printed overall within 0.5 %**; the selected extents are contiguous and match the overall; no usable
ends anchor exists on these rows (the persisted terminations are not two perpendicular extension
lines).

Verdict, published as class `selection_ambiguity_not_printed_inconsistency` for both: the printed
arithmetic is self-consistent, and the "contradiction" is a two-plausible-line measurement ambiguity
on one member. Neither signature is evidence of a printed-value typo and neither should be treated as
an engineering finding. They remain unadjudicated by a human and are not a claim that the drawn
geometry is correct.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev2d_termination_extent.py` | OK |
| Unit tests (new) | `python -m pytest snapshots\ev1\tools\test_ev2d_termination_extent.py -q` | **11 passed** |
| EV regression | new file + `test_ev2c…`, `test_ev2b…`, `test_ev2a…`, `test_ev1c_diagnose`, `test_ev1c_shadow_count`, `test_ev1b_classifier`, `test_ev1b_ledger`, `test_mutate_pdf` | **93 passed** |
| Step 2 faithfulness | `… faithful --inventory snapshots\ev0\inventory.json …` | 9,683 rows / 3,942 usable / 3,619 equal / 323 differ; plants 11 same, 1 different, 4 both-unavailable under the strict rule |
| Step 4a planted | `… planted …` | eligible 12; base 5; ends 7; set-a 5/5, set-b 0/2; gates 7 of 7 |
| Step 4b/4c noise | `… noise …` | 497 pages; base 2; ends 2; applied 3,593 / fallback 1,743; chains 145 → 144; targetable 110 / 53 both |
| Untouched verdict | `… untouched --signatures %TEMP%\kilo\ev2b\untouched_signatures.json …` | 2 chains / 2 `selection_ambiguity_not_printed_inconsistency` |
| Assemble | `… assemble … --out snapshots\ev1\results_2d.json` | privacy **295 strings / 0 suspicious** |
| Reproducibility | full pipeline into a fresh `%TEMP%\kilo\ev2d\repro`, compared field by field | **identical except `generated_at`** |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1 bim_review_engine` | only untracked EV paths; no production path changed |
| Read-only guarantee | every SQLite open uses `file:…?mode=ro`; roots are the existing EV-2A/2B artifacts | no write to any private database |

## 5. Not verified / limitations / assumptions

- The sample is small and non-blind: 16 plants on two known families, 10 known native families for the
  faithfulness census and the noise figure. These are not statistical figures.
- No human adjudicated any mutation, chain or the two untouched signatures.
- `ends_extent` is a value-free copy of persisted geometry; that the **selector chose** that
  termination set without using the printed value is **not** shown here (CR18/19 measured value-
  influenced selection for dimension lines).
- Four of the seven drifted plants cannot be anchored at all under the phase's perpendicular rule;
  an intersection anchor built from the same diagonal segments was outside the phase and was not
  evaluated.
- The EV-2A/2B reconstruction is not the production chain set (145 reconstructed vs 138 engine
  chains); the signature inside a production-refused partition is deliberately not counted.
- Per-100-sheet figures are count-derived; no percentage of any drawing value is published.
- No production build, native UI, installed application, full Python suite, Rust suite or desktop
  suite was run. No OCR, provider, VLM, network or installer was used.
- **Privacy deviation (disclosed).** One early private probe printed the locator record's file name
  and two raw geometry coordinates into this session's tool output before the output was restricted
  to classes and buckets. Nothing was copied into `results_2d.json`, the reports or `snapshots/`; the
  probe is session-only. The manual's rule (tool output = counts/classes only) remains in force and
  the rest of this phase complied with it.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority
tier or question was created; nothing was implemented. Every number rests on persisted disposable
rows:

| Statement | Stored evidence |
|---|---|
| "N rows carry a usable ends extent and M equal the selected boundaries" | `dimension_annotations.termination_json.ends[*].segment` coordinates compared with the row's persisted `boundary0/1`; no PDF geometry re-derived |
| "The identity and mutated rows carry the same ends coordinates" | The same field on both runs' rows for the located plant, compared at 4 dp |
| "The anchor restores the member and forms a chain" | The mutated run's persisted rows reduced by the unchanged EV-2A grouping with the persisted extent substituted |
| "The signature is present" | The EV-2A chain classes over the reconstructed chains |
| "The gates remove both untouched signatures" | `candidate_selection.plausible_geometry_count` and `geometry_stable` on the contradicted member's row |
| "No contradicted row changes class; one benign chain disappears" | Membership-matched chain classes and contradicted-member classes before/after the anchor |
| "Targetable population is 110 / 53 in both modes" | EV-2B's targeting rule over the reconstructed chains |
| "The two untouched chains are selection ambiguities" | `status`, `plausible_geometry_count`, `geometry_stable`, `relative_error_ratio`, `boundary_basis` and the printed sum vs the printed overall on those rows |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report, the EV-2C correction and the queue status cell. No behaviour changed, so no
`CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line is required, and the phase permits only the tool, its
test, `results_2d.json`, this report and the EV-2C correction.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator, contract or pinned test string changed. No production test was modified. The disposable
databases are the production v18 schema created by the ordinary path and were not re-indexed.

## 9. Observations and risks

- **Persistence is confirmed; usability is the bottleneck.** The reviewer's mechanism is right and
  EV-2C's headline was wrong: the termination coordinates are in the row on both runs. But the
  production anchor rule only accepts perpendicular extension lines, and 4 of the 7 drifted plants
  carry diagonal termination strokes. That is why 2 of 7, not 7 of 7, are recovered.
- **The anchor is not monotone.** Applying it uniformly removes one benign set-a chain (145 → 144).
  Any future use must not assume that "more anchor" only adds structure.
- **The copy is value-free, the selection is not.** EV-2D measures the former. The wider CR18/EV-2A
  result — that the printed value can decide which line's geometry is persisted — still applies to
  the choice of `ends`.
- **The untouched set-b signatures are not printed inconsistencies.** Their printed arithmetic is
  self-consistent within 0.5 % and the contradicted member has two plausible lines. They are
  measurement ambiguities of the kind the two selection gates already remove.
- **Scope stays small.** Only 110 of the 5,336 included readings (about 2 per 100) are targetable
  members of an `all_members_agree` chain; the signature can never cover a large share of dimensions.
- Notice: `case-USK24030047` has 223 diagonal termination candidates and no usable ends at all, so
  that family is entirely outside the anchor method; the WCU imperial set has 553 usable ends and 168
  differences, i.e. the same overshoot convention as set-b.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no queue status other than
EV-2D's was edited.

VERDICT: PASS WITH DEFECTS (the phase's premise is confirmed as persistence — the termination
coordinates are identical on 6 of the 7 drifted plants — but the strict perpendicular anchor is usable
on only 2 of them, so recall moves 5 → 7 of 12 eligible and the untouched set-b background stays at 2;
4 of 7 drifted plants carry diagonal termination strokes; the persisted termination set is still
selector-chosen; one benign chain is lost; small non-blind sample, no human adjudication) — self-
acceptance only, not independent review.

## Correction (EV-2D-F)

The reviewer reproduced a coordinate-frame error in `ends_extent` and re-measured every figure. The
original text above is preserved; this section states what changed and withdraws what is false.

**Cause.** `ends_extent_with_reason` applied the perpendicularity test with `row["orientation"]`, the
engineering/display orientation, while `termination_json.ends[*].segment` coordinates are stored in the
unrotated CropBox frame recorded as `termination_json.coordinate_orientation`. On rotated sheets an H
display dimension is measured along y, so horizontal extension lines had `|x1 - x0|` about their own
length and were labelled "not perpendicular / diagonal". Production's `_termination_anchor` is called
with `_LineCandidate.orientation = span.orientation`, i.e. the stored frame. On the EV-2A/EV-2B roots the
three plants called diagonal are exactly the rows whose two orientations differ.

**Withdrawn.**

- "4 of the 7 drifted plants carry diagonal termination strokes" — **false**. All 16 plants carry two
  extension-line segments exactly perpendicular in the stored frame (skew ≤ 0.6 pt); the strict
  `0.6-5 pt` and `>5 pt` skew buckets are **both 0** across all 9,683 rows. No "diagonal" refusal exists
  in this population.
- "2 of 7 recovered" / "recall 5 → 7 of 12" — **false**. With the fixed frame, eligible planted recall is
  **5 → 10 of 12** (set-a 5 of 7, set-b **5 of 5**); all 10 survive both selection gates.
- "The gain is exactly the two drifted plants whose extension lines are perpendicular and identical" —
  the gain is every extent-shifted plant that keeps millimetre qualification.
- "`case-USK24030047` has 223 diagonal termination candidates and no usable ends at all" — it has **223
  usable ends** and 0 diagonal candidates.

**Corrected numbers (EV-2D value → EV-2D-F value).**

| Quantity | EV-2D | EV-2D-F |
|---|---:|---:|
| Rows with a usable ends pair | 3,942 | **4,746** |
| Equal to the selected boundaries | 3,619 | **4,285** |
| Differ | 323 | **461** |
| Not two extension lines | 2,406 | 2,406 |
| Ends missing | 2,529 | 2,529 |
| Not perpendicular | 806 | **0** (plus 2 new `zero_span` refusals) |
| Rotated-frame rows / usable after fix | not measured | 1,067 / **804** |
| Left / right / span difference buckets | 186/183, 40+48 under 1 pt, 8+2 over 5 pt | left 76 under 1 / 282 (1-5) / 8 over 5; right 71 / 291 / 2; span 48 / 273 / 123 |
| Plants with a usable pair on both rows | 11 identical, 4 both-unavailable | **16 usable, 15 identical, 1 different** |
| Eligible planted signature (ends anchor) | 7 of 12 | **10 of 12** |
| Drift `extent_shifted` ends signature | 2 of 6 | **5 of 6** |
| Drift `qualification_lost` / `both` | 0 / 0 | 0 / 0 |
| Untouched readings using the ends anchor | 3,593 | **4,043** (fallback 1,743 → 1,293) |
| Untouched signatures (both modes) | 2 | 2 (0.402 per 100 sheets; set-b 4.545) |
| Reconstructed chains (base → ends) | 145 → 144 | 145 → 144 |
| Targetable members / chains | 110 / 53 | 110 / 53 |
| Test file | 11 passed | **15 passed** (4 added for the frame fix) |

**Unchanged conclusions.** The untouched background stays at 2 set-b signatures and both are removed only
by the two selection gates; no contradicted row changes class; one benign set-a chain is lost (145 → 144);
no new set-b chain forms (30 → 30); the targetable population is 110 members in 53 chains; and the two
untouched signatures remain `selection_ambiguity_not_printed_inconsistency` (their printed sum agrees
within 0.5 %, the contradicted member has two plausible lines, and neither member carries a usable ends
pair, so the fixed extent changes nothing there).

**Remaining misses.** The two eligible set-a misses are `unit_not_millimetre` on the mutated row — the
reading never enters reconstruction because of the unchanged unit gate, not because of the anchor.

**Persisting EV-2D limitations.** The copy of the termination geometry is value-free but the selector that
chose it is not shown to be; only 49 rows per 100 carry two extension-line ends (set-b 31 per 100); the
sample is small and non-blind; no human adjudicated the signatures. See `EV-2D-F.md` for the full
re-measurement.
