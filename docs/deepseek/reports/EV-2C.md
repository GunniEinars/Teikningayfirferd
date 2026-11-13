# EV-2C — Can a typo'd chain member be placed back from persisted evidence? (read-only)

## 1. Phase and goal

Measure, read-only and counts only, whether the durable `dimension_annotations` rows already persist an
alternative extent that would let a contradicted R-J1 chain member be placed back by contiguity with its
neighbours, then re-measure planted recall and untouched noise with and without that placement.

## 2. Files changed and files deliberately left untouched

Added or edited (only the paths the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev2c_recover_drift.py` | Reads the persisted alternative evidence (`candidate_selection.plausible_extents`, `alternatives_json`, `termination_json`), profiles it, compares each plant's identity row with its mutated row, and reconstructs the EV-2A chains with one contiguity-placement pass. Reuses EV-2A/EV-2B read-only. Four subcommands: `census`, `drift`, `planted`, `noise`, `assemble`. |
| `snapshots/ev1/tools/test_ev2c_recover_drift.py` | 16 tests on synthetic data: unique-contiguous placement, two qualifying alternatives, none qualifying, printed value not read, other-line refusal, member already in a chain, persisted-extent profiling and deduplication, gate behaviour, shift buckets/direction, identity-extent membership and the privacy scan of the published file. |
| `snapshots/ev1/results_2c.json` | Counts, classes, booleans and buckets only. Privacy scan: 249 string values, 0 numeric-only, 0 with `%`, 0 two-token `mm`, 0 file-like, 0 over 300 chars, **0 suspicious**. |
| `docs/deepseek/reports/EV-2C.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-2C Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; schema v18; the
rule set, comparator, contract, coverage, report and assistant versions; provider/OCR/VLM paths;
`CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`; the existing EV evidence
(`results.json`, `results_1c.json`, `results_2a.json`, `results_2b.json`, `inventory.json`,
`census.json`); the EV-1/2A/2B tools and tests (imported read-only); the rest of `snapshots/**`;
`dist/`; installers; the installed 0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`;
MAIN/PILOT/USB. The held-out family was not copied, indexed, counted or named.

The existing private roots `%TEMP%\kilo\ev2a\plant3` and `%TEMP%\kilo\ev2b\work2` (mutated and
identity databases), with their matching ledgers, were used **read-only**; no re-planting was needed
and they were not modified. New private step files were written only under `%TEMP%\kilo\ev2c\`.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

### Step 1 — is an alternative extent persisted?

The production annotation code writes, per linear-dimension row:

| Persisted field | Content |
|---|---|
| `evidence_json.candidate_selection.plausible_extents` | up to 8 *real* line candidates carrying two terminations: `dimension_line`, `boundaries`, `reconstruction`, `reconstruction_stable`. |
| `…candidate_selection.plausible_geometry_count` | count of those candidates. |
| `…candidate_selection.geometry_stable`, `geometry_first_applied`, `subject_geometry_qualified` | whether the extent was fixed without the printed value. |
| `…candidate_selection.value_preferred_line/boundaries`, `selected_line/boundaries`, `candidate_count` | which candidate reproduces the printed value and which one was chosen. |
| `alternatives_json` | up to five non-selected `_LineCandidate` records: `dimension_line`, `boundaries`, `span_pt`, `declared_scale`, `scale_agrees`, `scale_error`, `reconstruction`, `geometry_selection_stable`, `boundary_basis`, `stroke_span_pt`, `terminations`, `line_segments`. |
| `termination_json` | the selected line's boundaries, two real terminations, reconstruction and boundary basis — one anchor set, not alternatives. |
| `evidence_json.line_segments`, `text_bbox` | the selected line's segments and text box — one anchor set. |

So the row does persist more than one plausible extent and more than one anchor set. Counts of rows
persisting **more than one distinct persisted extent** (selected + `alternatives_json` +
`plausible_extents`, deduplicated by rounded boundaries) or more than one anchor set
(rounded line + boundaries):

| Set | Rows | >1 distinct extent | >1 anchor set | Has `alternatives_json` | ≥2 plausible extents |
|---|---:|---:|---:|---:|---:|
| set-a | 3,279 | 1,135 | 1,290 | 1,085 | 686 |
| set-b | 3,040 | 1,386 | 1,547 | 1,373 | 1,105 |

By status (rows with >1 distinct extent):
set-a supported 982 / 2,551, ambiguous 105 / 265, refused 47 / 181, partial 1 / 3;
set-b supported 709 / 1,450, ambiguous 625 / 1,153, refused 48 / 159, partial 4 / 4.
`observed` rows (279 set-a, 274 set-b) carry no `candidate_selection` at all.

The 16 EV-2A/EV-2B plants, identity row and mutated row each:

| Row set | Rows | >1 distinct extent | >1 anchor set | Has `alternatives_json` | ≥2 plausible extents |
|---|---:|---:|---:|---:|---:|
| identity rows | 16 | 6 | 6 | 5 | 1 |
| mutated rows | 16 | 6 | 6 | 5 | 1 |

(set-a 9 plants: 5 / 5 / 4; set-b 7 plants: 1 / 1 / 1.)

**Answer to step 1: yes, alternative extents and anchor sets are persisted, on a large share of
rows. The phase is not BLOCKED on absence of persistence.**

### Step 2 — the hypothesis on the drifted plants

Sixteen plants: EV-2A 8 (set-a 4, set-b 4) and EV-2B 8 (set-a 5, set-b 3), all planted and clean in
their own runs. Identity-run chain class (reconstructed): `all_members_agree` on **12 of 16**
(set-a 7, set-b 5; EV-2A 4, EV-2B 8).

Drift, identity row versus mutated row (persisted fields only):

| Drift class | Plants |
|---|---:|
| `none` | 7 |
| `extent_shifted` | 6 |
| `qualification_lost` | 2 |
| `both` (extent + qualification) | 1 |
| `uncomparable` | 0 |

This reproduces the phase's table: set-a 7 kept / 2 moved or lost qualification; set-b 0 kept / 7
moved (all extent moves are on set-b).

**The seven extent-shifted plants** (identity extent in the mutated row's persisted alternatives,
per-side shift bucket and direction):

| Phase | Family | Pos | Planned class | Eligible (identity `all_members_agree`) | Identity extent among mutated alternatives | Left shift | Right shift | Same on both sides | Direction |
|---|---|---|---:|---|---|---|---|---|---|
| ev2a | set-b | 4 | `digit_swap` | yes | **no** | 1-5 pt | <1 pt | no | mixed |
| ev2a | set-b | 5 | `dropped_digit` | no | **no** | 1-5 pt | 1-5 pt | yes | outward both |
| ev2a | set-b | 6 | `extra_zero` | no | **no** | 1-5 pt | 1-5 pt | no | mixed |
| ev2a | set-b | 7 | `wrong_digit` | yes | **no** | 1-5 pt | 1-5 pt | yes | outward both |
| ev2b | set-b | 5 | `mid` | yes | **no** | 1-5 pt | <1 pt | no | mixed |
| ev2b | set-b | 6 | `mid` | yes | **no** | 1-5 pt | 1-5 pt | yes | outward both |
| ev2b | set-b | 7 | `high` | yes | **no** | 1-5 pt | 1-5 pt | yes | outward both |

- The identity row's selected extent appears among the mutated row's persisted alternatives on
  **0 of 7** extent-shifted plants (on these rows the selected extent itself has moved, so any match
  must come from an alternative). On the 9 non-shifted plants it appears on **9 of 9**.
- **4 of 7** moved outward on both sides with a same-bucket shift (both 1-5 pt, within 1 pt);
  **3 of 7** were asymmetric (two moved 1-5 pt left and under 1 pt right; one moved 1-5 pt on both
  sides but by more than 1 pt difference). No plant moved inward.
- Persisted alternatives on the shifted rows: **6 of 7** have no `alternatives_json` entry at all and
  `plausible_geometry_count = 1` — the only plausible extent persisted is the already-drifted one;
  one of these six also lost millimetre qualification and is outside the reconstruction. The
  seventh has three plausible extents (and one `alternatives_json` entry), all on another dimension
  line.

**Qualification-loss plants (reported separately):** 3 plants carry `unit_not_millimetre` on the
mutated row — ev2a set-a 2 (`extra_zero`, eligible, extent stable), ev2b set-a 1 (`mid`, eligible,
extent stable) and ev2a set-b 5 (`dropped_digit`, not eligible, also an extent shift). The two
extent-stable ones still have the identity extent in their alternatives; they are not extent shifts
and cannot be placement candidates because the row no longer passes the reconstruction gate.

**Hypothesis result: not supported.** The persistence exists, but on every extent-shifted plant the
pre-typo extent is not among the mutated row's persisted alternatives: on 6 of 7 the mutated row
persists no alternative at all (only the drifted extent), and on the seventh the extra alternatives
are on another dimension line. There is no read-only path from the persisted row to the pre-typo
extent on these plants.

### Step 3 — contiguity-based placement

Rule implemented (no printed value is read): a contradicted member **outside every base chain** is
considered; each persisted `plausible_extents` alternative with a different extent on the member's own
dimension line (within the production 0.5 pt line tolerance) is substituted in isolation; it qualifies
only when the unchanged production grouping rules form a chain containing the member (0.15 pt
contiguity) with a parallel overall whose endpoints match that run (0.25 pt). Exactly one qualifying
alternative is accepted; none leaves the member out; two or more is `ambiguous_alternative`.
Alternatives on another dimension line are reported but never used.

Planted outcome for the seven drifted plants: **0 placed**. Five have `no_alternative_persisted`
(only the drifted extent is plausible), one `alternative_on_other_line` (the only other plausible
extents are on another line) and one is outside the reconstruction (millimetre qualification lost).

Untouched sheets: **8 contradicted rows were placed** (all on set-b). Every one of the eight landed in
a chain classified **`two_or_more_contradicted`**; none produced the signature. `dropped_on_rebuild`
= 0.

Placement outcome counts over the 5,336 included readings of the 10 untouched families (contradicted
members only): `in_base_chain` 21, `no_alternative_persisted` 524, `no_qualifying_alternative` 120,
`alternative_on_other_line` 87, `placed` 8.

### Step 4a — planted recall with and without placement

Restricted to the 12 eligible plants (identity-run class `all_members_agree`):

| Family | Eligible | Signature without placement | Signature with placement | Signature with `plausible_geometry_count=1` | Signature with `geometry_stable=true` |
|---|---:|---:|---:|---:|---:|
| set-a | 7 | 5 | 5 | 5 | 5 |
| set-b | 5 | 0 | 0 | 0 | 0 |
| **Total** | **12** | **5** | **5** | **5** | **5** |

Placement changes nothing: no eligible plant was placed. Set-a's two eligible misses are
`unit_not_millimetre` qualification losses; set-b's five eligible plants all missed because their
extent moved. None is a placement failure — placement had no qualifying alternative to use. The extra
gate also changes nothing on the planted side: the contradicted member of every eligible plant has
`plausible_geometry_count=1` and `geometry_stable=true`, because none of these plants drifted.

### Step 4b — untouched noise with and without placement

10 untouched native families, 497 pages, 9,683 annotations, 5,336 included readings (identical
population to EV-2A/2B).

| Family | Pages | Signature, no placement | Signature, with placement | Per 100 sheets (both) |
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

The extra gate on the contradicted member:
`plausible_geometry_count = 1` removes both signatures (2 → 0);
`geometry_stable = true` removes both (2 → 0); both together also remove both (2 → 0).
**Survival of the two unmutated set-b signatures: placement 2 of 2; each gate 0 of 2.**

### Step 4c — false-positive pressure of placement

8 untouched contradicted rows were newly placed into a chain; all 8 sit in
`two_or_more_contradicted` chains (set-b: `two_or_more_contradicted` 8 → 16 at the chain-class level).
0 new signatures; the total signature count stays 2. No placement disappeared on rebuild.

### Step 5 — separation statement

Neither placement nor the extra gates make the chain-localised signature separable.

| Layer | Eligible planted recall | Untouched signatures | Untouched rate |
|---|---:|---:|---:|
| set-a (extent-stable plants) | 5 / 7 | 0 / 116 pages | 0 |
| set-b (extent-moving plants) | 0 / 5 | 2 / 44 pages | 4.545 per 100 sheets |
| Combined | 5 / 12 | 2 / 497 pages | 0.402 per 100 sheets |

On set-a the signature fires 5 of 7 eligible plants with no untouched occurrence, but the two misses
are qualification losses and the family is small. On set-b the signature fires 0 of 5 eligible plants
against two untouched occurrences — worse than the untouched background. Placement adds nothing on
either side: the pre-typo extent is simply not persisted on any drifted plant, and the eight
untouched placements only create two-or-more-contradicted chains.

The largest defensible claim, in one sentence: **"The pre-typo extent is not among the persisted
alternatives on any of the seven extent-shifted planted typos, so a read-only contiguity placement
recovers none of them; where the extent does not move (set-a) the signature already fires on 5 of 7
eligible plants and placement adds nothing, and on untouched sheets placement adds 8 chains that
contain two or more contradicted members and no new signature."**

Targetable fraction (from EV-2B's population, unchanged): 110 targetable members in 53 chains among
5,336 included readings — set-a 90 / 2,688, set-b 18 / 2,157, case-USK24030047 2 / 45; the other
seven families carry 0. Only 110 of the 5,336 included readings (about 2 per 100) are even eligible to
show the signature.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev2c_recover_drift.py` | OK |
| Unit tests (new) | `python -m pytest snapshots\ev1\tools\test_ev2c_recover_drift.py -q` | **16 passed** |
| EV regression | new file + `test_ev2a…`, `test_ev2b…`, `test_ev1b_classifier`, `test_ev1b_ledger`, `test_ev1c_diagnose`, `test_ev1c_shadow_count`, `test_mutate_pdf` | **82 passed** |
| Step 1 census | `… census --inventory snapshots\ev0\inventory.json …` | set-a 3,279 rows / 1,135 >1 extent; set-b 3,040 / 1,386; 16 plants / 6 identity and 6 mutated rows with >1 extent |
| Step 2 drift | `… drift …` | 16 plants / 12 eligible; 7 extent-shifted / 2 qualification / 1 both / 7 none; identity extent in mutated alternatives **0 / 7** shifted, 9 / 9 non-shifted |
| Step 4a planted | `… planted …` | eligible 12; base signature 5; placed signature 5; gate signature 5 |
| Step 4b/4c noise | `… noise …` (2.5 s) | 497 pages; base 2; placed 2; placements 8; placed rows 8; gate survivors 0 |
| Assemble | `… assemble … --out snapshots\ev1\results_2c.json` | privacy **249 strings / 0 suspicious** |
| Reproducibility | second full pipeline into a fresh `%TEMP%` folder, compared field by field | **identical except `generated_at`** |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1` | only the untracked EV paths; no production path changed |
| Read-only guarantee | all SQLite opens use `file:…?mode=ro`; mutated/identity roots are copied EV-2A/EV-2B artifacts | no write to any private database |

## 5. Not verified / limitations / assumptions

- The sample is small and non-blind: 16 plants on two known families, 10 known native families for
  the census and the noise figure. These are not statistical figures.
- No human adjudicated any mutation, chain or the two untouched set-b signatures.
- Placement is a read-only reconstruction of the engine's grouping rules, not a production detector;
  a placed chain is not evidence that a real drawing is wrong.
- The mechanism by which the printed value moves the persisted extent or removes the millimetre
  qualification is **not established**; only the persisted association is measured.
- The statement "the mutated row persists no alternative on 6 of 7 shifted plants" is read from
  `alternatives_json` / `candidate_selection.plausible_extents` on the persisted rows, not from
  instrumenting the selector.
- Only one plant had three distinct persisted extents; all were on another dimension line.
- The per-100-sheets rates are count-derived; no percentage of any drawing value is published.
- No production build, native UI, installed application, full Python suite, Rust suite or desktop
  suite was run. No OCR, provider, VLM, network or installer was used; the native-only path was run.
- The EV-2A reconstruction is not the production chain set (145 reconstructed vs 138 engine chains);
  the signature inside a production refused partition is deliberately not counted, exactly as in
  EV-2A/2B.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority
tier or question was created; nothing was implemented. Every number rests on persisted disposable
rows:

| Statement | Stored evidence |
|---|---|
| "N rows persist more than one extent / anchor set" | The EV-0A and EV-2A/2B runs' persisted `boundary0/1`, `alternatives_json.boundaries`, `candidate_selection.plausible_extents.boundaries`, deduplicated by rounded bounds; no geometry re-derived from a PDF |
| "The identity extent is absent from the mutated alternatives" | The identity run's persisted selected boundaries compared with the mutated run's persisted selected/alternative/plausible boundaries for the same source page |
| "The extent moved by bucket X on side Y" | The two runs' persisted `boundary0`/`boundary1` for the same located annotation; only bucketed shifts are published |
| "A member was placed / not placed" | The mutated run's persisted rows reduced by the unchanged EV-2A grouping rules plus the persisted alternative substitution |
| "The signature is present" | The mutated run's persisted rows reduced by the EV-2A reconstruction and its chain classes |
| "The gate removes the untouched signatures" | `candidate_selection.plausible_geometry_count` and `geometry_stable` on the contradicted member's persisted row |
| "Placement creates only two-or-more-contradicted chains" | The placed reconstruction's chain classes for the 8 newly placed rows |
| "Placement did not change planted recall" | The EV-2A/2B mutated runs' persisted rows with and without the placement substitution |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report and the queue status cell. No behaviour changed, so no `CHANGELOG.md`,
`TESTING.md` or `AGENTS.md` line is required, and the phase permits only the tool, its test,
`results_2c.json` and this report.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator, contract or pinned test string changed. No production test was modified. The disposable
databases are the production v18 schema created by the ordinary path and were not re-indexed.

## 9. Observations and risks

- **The persistence exists but not where it is needed.** 1,135 set-a and 1,386 set-b rows persist
  more than one distinct extent, yet the seven extent-shifted plants do not persist their pre-typo
  extent. A future idea that assumes "CR18/CR19 persisted the alternative" is false for the case
  that matters; it must verify the alternative contains the original extent, not merely that any
  alternative exists.
- **Placement is not a free win.** It placed 8 untouched contradicted rows into
  `two_or_more_contradicted` chains and created no additional signature, but those chains are new
  structural states that the production check never forms; they would need their own truth rules
  before any use.
- **The extra gate is fatal to the only real-world signature.** `plausible_geometry_count = 1` and
  `geometry_stable = true` both remove the two untouched set-b signatures, while neither removes any
  planted recall (the non-drifting plants already satisfy them). The gate cannot separate the
  signature.
- **Set-b is where the whole limit lives.** All extent movement and qualification loss is on set-b;
  set-a keeps its extent and shows the signature 5 of 7. The difference is family-specific, as
  EV-2B found, and is not explained by these rows alone.
- **The two untouched set-b signatures remain unadjudicated** and may be natural ambiguity; nothing
  in EV-2C changes that.
- **Scope of any chain-localised idea is small.** Only 110 of the 5,336 included readings (about 2 per
  100) are eligible to show the signature at all; even a perfect signature would cover a small share of
  dimensions.
- Notice: the four `observed` rows with no `candidate_selection` in the census are the only rows where
  alternative persistence is structurally absent; the 279/274 `observed` rows are otherwise omitted
  from the alternative counts (they have no geometry).

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-2C's was edited.

VERDICT: PASS WITH DEFECTS (small non-blind sample of 16 plants; no human adjudication; the
alternative extent is not persisted on any of the 7 extent-shifted plants, so placement recovers none
and adds 8 two-or-more-contradicted chains on untouched sheets with no new signature; the mechanism
by which the printed value moves extent or qualification is not established) — self-acceptance only,
not independent review.

## Correction (EV-2D)

**The step-2 headline is withdrawn.** EV-2C's claim that "the pre-typo extent is not persisted on
any of the seven extent-shifted typos" is false. EV-2C checked `candidate_selection.plausible_extents`
and `alternatives_json`; it did not check `termination_json.ends`. That field persists, on both the
identity row and the mutated row, the two real `extension_line` terminations of the selected
dimension line, each with a full segment (`x0,y0,x1,y1`, path/item ids). On the same private roots
EV-2D read the raw segment coordinates of those ends for all 16 plants:

| Comparison of `termination_json.ends` segments | Plants |
|---|---:|
| both rows carry the ends and the two segments are identical to 4 dp | 15 |
| both rows carry the ends but they differ (a different dimension line was selected) | 1 |
| absent on one or both rows | 0 |

For the seven extent-shifted plants the split is **6 identical / 1 different**; the different one is
`ev2a` set-b `extra_zero`, whose mutated row also moved its dimension line by more than 5 pt. So the
pre-typo extent **is** persisted as value-free geometry on six of the seven, and the reviewer's
mechanism (CORE-Q1 falls back to the stroke endpoints when the termination span stops reproducing the
printed value, while the termination coordinates stay in the row) is confirmed. The EV-2C verdict
sentence quoted above is superseded by this section; the rest of the EV-2C text is left as written.

**What stands from EV-2C step 1.** The counts for the fields it actually read are correct: 1,135
set-a and 1,386 set-b rows persist more than one distinct extent in
`plausible_extents`/`alternatives_json`; only 1 of the 16 mutated rows persists a second plausible
extent on its own line; and the identity extent is absent from the mutated row's
`plausible_extents`/`alternatives_json` on all seven shifted plants. Those statements are about a
different field set and remain true. What EV-2C did not check is `termination_json.ends` and the
`boundary_basis`/`stroke_span_pt` pair inside it.

**Usability is not the same as persistence.** EV-2D's anchor rule (the phase's rule, and production's
`dimension_annotations._termination_anchor`) accepts an extension line only when it is perpendicular
to the dimension line within 0.6 pt. Four of the seven shifted plants carry termination segments
that are diagonal by more than 5 pt, so no along-axis coordinate can be read from them by that rule;
those four are `ev2a` set-b `dropped_digit`, `ev2a` set-b `wrong_digit`, `ev2b` set-b `mid` (position
6) and `ev2b` set-b `high`. Applying the strict rule therefore restores 2 of the 7 drifted plants,
not 7. A line-intersection anchor built from the same persisted segments was outside this phase and
was not evaluated; nothing in this correction recommends it.

See `reports/EV-2D.md` for the re-measured recall, noise, class transitions and the untouched-signature
verdict.
