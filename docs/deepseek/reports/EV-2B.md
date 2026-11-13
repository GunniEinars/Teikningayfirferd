# EV-2B — Targeted chain-member plants: does the signature fire when it can, and does a typo move its own geometry?

## 1. Phase and goal

Measure, read-only and counts only, the population of R-J1 chain members that the phase's targeting
rule admits, then plant eight targeted typos in the 3-10 %, 10-100 % and above-100 % ranges to see
whether the EV-2A chain-localised signature fires when the chain can show it, and whether a planted
typo moves its own persisted extent or qualification relative to the identity run.

## 2. Files changed and files deliberately left untouched

Added (only the paths the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev2b_targeted_plants.py` | Targeting census, targeted plant planner, drift classifier, private locator and counts-only assembler. Reuses the EV-1B harness and the EV-2A reconstruction read-only. |
| `snapshots/ev1/tools/test_ev2b_targeted_plants.py` | 20 synthetic tests: targeting rule (accepts `all_members_agree`, rejects the other classes and each rule condition), drift classifier (`none` / `extent_shifted` / `qualification_lost` / `both` / `uncomparable`), magnitude buckets, the realised-delta guard per bucket, plan selection (aims, distinct chains), privacy scan and a synthetic population census. |
| `snapshots/ev1/results_2b.json` | Counts and bucket names only; privacy scan 65 strings / 0 suspicious; no numeric-only string, no percentage figure, no `mm` string, no file name. |
| `docs/deepseek/reports/EV-2B.md` | This report. |
| `docs/deepseek/reports/EV-2A.md` | Appended `## Correction (EV-2B)`; original text untouched. |

Edited: `docs/deepseek/QUEUE.md`, the EV-2B Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; schema; rule set;
comparator; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`; the existing EV evidence files (`results.json`, `results_1c.json`,
`results_2a.json`, `inventory.json`, `census.json`); the EV-1/2A tools (imported read-only); the rest
of `snapshots/**`; `dist/`; installers; the installed 0.9.7 application;
`%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB. The held-out family was not copied, indexed,
counted or named.

Private artifacts live only under `%TEMP%\kilo\ev2b\`: the disposable mutated and identity source
copies and databases, the private ledger, the population and planted step files, and the
untouched-signature locator. None of them was read into this report. The locator file was written
and never opened in this session; its existence is the only statement made here.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

### Step 2 — population that can ever be targeted

Rule: a member of a reconstructed chain whose identity-run class is `all_members_agree`, whose own
identity row is `status=supported`, corroboration `corroborated`, `geometry_stable=true` and
`plausible_geometry_count=1`.

| Family | Pages | Annotations | Reconstructed chains | `all_members_agree` chains | Chains with a targetable member | Targetable members | Value-free members |
|---|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 1,073 | 9 | 6 | 0 | 0 | 0 |
| case-USK23020107 | 39 | 112 | 0 | 0 | 0 | 0 | 0 |
| case-USK23050295 | 2 | 7 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 1,731 | 0 | 0 | 0 | 0 | 0 |
| case-USK23100364 | 45 | 26 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 161 | 0 | 0 | 0 | 0 | 0 |
| case-USK24030047 | 20 | 252 | 2 | 1 | 1 | 2 | 2 |
| case-USK24100226 | 76 | 2 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 3,279 | 104 | 44 | 41 | 90 | 90 |
| set-b | 44 | 3,040 | 30 | 12 | 11 | 18 | 18 |
| **Total** | **497** | **9,683** | **145** | **63** | **53** | **110** | **110** |

Every targetable member is value-free under the EV-2A definition, so the eligible population is not
limited by a value-dependent subject geometry. The population is concentrated: three families carry
all 110 targetable members, and the other seven carry none. The reconstructed-chain total (145) is
the EV-2A read-only replay, not the production engine's own chain list (138); the same deviation is
reported there and is unchanged here.

Shape availability inside the eligible population: all 110 admit a `mid` and a `high` candidate; 53
admit a `swap` candidate (49 on set-a, 4 on set-b). The aim of 4 `mid` / 2 `high` / 2 `swap` is
therefore attainable, and it was attained.

### Step 3 — planted typos

Eight plans in one planting invocation, two batches (one per family), five plants on set-a and three
on set-b, on eight distinct eligible chains and eight distinct pages. All eight edits are
pixel-clean; the realised-delta guard rejected none; no batch error occurred. The identity control
delta against the unmutated EV-0A run is **0 findings / 0 comparisons**, so no observed difference
is an edit side effect.

The planted value is asserted from the mutated run's own persisted row, not from the plan text:
**8 of 8** mutated rows carry exactly the planned printed text, and **8 of 8** realised changes fall
in the planned bucket, with 0 mismatches. A second independent run (the phase's maximum of two)
reproduced every aggregate and every per-plant state of the first run exactly; the assertion fields
above were added in the second run.

Per-magnitude table (realised change, bucketed):

| Magnitude bucket | Planted | Clean | Signature present | R-J1 caught | Shown anywhere | Missed |
|---|---:|---:|---:|---:|---:|---:|
| 2-3 % | 0 | 0 | 0 | 0 | 0 | 0 |
| 3-10 % (`mid`) | 4 | 4 | **1** | 0 | 0 | 4 |
| 10-100 % (`high`) | 3 | 3 | **2** | 0 | 0 | 3 |
| > 100 % (`swap`) | 1 | 1 | **1** | 0 | 0 | 1 |
| **Total** | **8** | **8** | **4** | **0** | **0** | **8** |

Per planned class:

| Planned class | Planted | Signature | Drift `none` | Drift `extent_shifted` | Drift `qualification_lost` |
|---|---:|---:|---:|---:|---:|
| `mid` | 4 | 1 | 1 | 2 | 1 |
| `high` | 2 | 1 | 1 | 1 | 0 |
| `swap` | 2 | 2 | 2 | 0 | 0 |
| **Total** | **8** | **4** | **4** | **3** | **1** |

The engine's own R-J1 pass reports 0 disagreements in the identity runs and 0 in the mutated runs;
the generic EV-1B classifier also shows no new finding or question citing any mutated page
(0 caught, 0 shown anywhere, 8 missed).

### Step 4 — per-plant drift

Drift is classified from the persisted identity row and the persisted mutated row only. `extent_shifted`
means `boundary0`, `boundary1` or `span_pt` differs by more than 0.01 pt. `qualification_lost` means
the mutated row no longer passes the EV-2A reconstruction gate (its view/scale/view/unit
qualification changed). A plain status change from `supported` to `ambiguous`, which every
contradicted row shows, is reported separately and is not counted as drift.

| Drift class | Plants | Signature present | Text length preserved |
|---|---:|---:|---:|
| `none` | 4 | **4** | 4 |
| `extent_shifted` | 3 | 0 | 3 |
| `qualification_lost` | 1 | 0 | 1 |
| `both` | 0 | 0 | 0 |
| `uncomparable` | 0 | 0 | 0 |
| **Total** | **8** | **4** | **8** |

Text length is preserved on **8 of 8** plants and on **4 of 4** drifting plants. The three extent
shifts therefore happen at unchanged text width, exactly the EV-2A observation, now measured on
targeted mid and high plants as well.

Drift by magnitude bucket:

| Drift class | 3-10 % | 10-100 % | > 100 % |
|---|---:|---:|---:|
| `none` | 1 | 2 | 1 |
| `extent_shifted` | 2 | 1 | 0 |
| `qualification_lost` | 1 | 0 | 0 |

Field-level changes between the identity row and the mutated row:

| Field | Plants changed |
|---|---:|
| `status` (always `supported` -> `ambiguous`) | 8 |
| `measurement_corroboration` | 8 |
| `view_scale_status` | 1 |
| `view_assignment` | 1 |
| `unit_status` | 1 |
| `candidate_selection` (`geometry_stable` / `plausible_geometry_count`) | 0 |
| `dimension_line` (beyond 0.01 pt) | 0 |

Mutated-member state: 7 of 8 mutated rows remain reconstruction-eligible and are `contradicted`; 1
is outside the reconstruction entirely (the `qualification_lost` plant). The four non-drifting
mutated members each sit in a reconstructed chain whose class is the full signature. The four
drifting members sit in no reconstructed chain at all.

### Step 5 — untouched signatures (owner aid)

The two unmutated set-b signature chains of EV-2A are reproduced read-only and their locator (file
name, page index, chain extent and member/overall bounding boxes) is written to a private file under
`%TEMP%\kilo\ev2b\` only. The file exists with **2** chain entries. No locator, file name or bounding
box is written into the repository or this report, and the file was not opened in this session. The
chains remain unadjudicated.

### Step 6 — separation statement

Among the eligible plants that did **not** drift, the signature fires on **4 of 4**. Among the four
eligible plants that did drift (3 extent shifts, 1 qualification loss), it fires on **0 of 4**,
because the mutated member is no longer part of any reconstructed chain. So the signature's own
arithmetic clause is not the limiting factor in this sample: when the chain still contains the
contradicted member, the signature appears every time. The limiting factor is upstream. The identity
control is clean, the text length is preserved, `candidate_selection` flags are unchanged, and the
only difference between the identity row and the mutated row is the printed value — yet **4 of 8**
targeted typos moved the persisted extent or lost the view/scale/unit qualification. That is direct
evidence, for these eight rows, that the printed value influences the engine's extent and
qualification selection upstream of chain membership. The mechanism is not established, and the
sample is too small to generalise; on this evidence the answer to "does the printed value influence
chain membership upstream" is **yes for the observed plants, inconclusive as a general rule**. No
recommendation is made.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev2b_targeted_plants.py` | OK |
| Unit tests (new) | `python -m pytest snapshots\ev1\tools\test_ev2b_targeted_plants.py -q` | **20 passed** |
| Unit tests (all EV tools) | `python -m pytest snapshots\ev1\tools\test_ev2a_chain_contradiction.py test_ev1b_classifier.py test_ev1b_ledger.py test_ev1c_diagnose.py test_ev1c_shadow_count.py test_mutate_pdf.py -q` plus the new file above | **46 passed** + **20 passed** = 66 |
| Population census | `ev2b_targeted_plants.py population --inventory snapshots\ev0\inventory.json …` | 10 families / 497 pages / 9,683 annotations; 145 reconstructed / 63 `all_members_agree` / 53 chains with a targetable member / **110 targetable / 110 value-free** |
| Plant run 1 | `ev2b_targeted_plants.py plant --families set-a,set-b …` | 8 plans / 2 batches / 8 planted / 8 clean / 0 batch errors; signature **4/8**; R-J1 0/8; shown 0/8; missed 8/8; identity delta 0/0 |
| Plant run 2 | same command, fresh roots | identical on every pre-existing aggregate and every per-plant state; **8/8** planned text and **8/8** planned bucket confirmed from the mutated run's persisted rows |
| Run 1 vs run 2 | scripted comparison of both step files | differing keys: only the four assertion fields added in run 2 |
| Private locator | `ev2b_targeted_plants.py locate --inventory snapshots\ev0\inventory.json …` | `{"written": 2}`; file under `%TEMP%\kilo\ev2b\`, not read |
| Assemble | `ev2b_targeted_plants.py assemble … --out snapshots\ev1\results_2b.json` | written; privacy **65 strings / 0 suspicious** |
| Published-file audit | unit test walks every string in `results_2b.json` | 0 numeric-only, 0 containing `%`, 0 two-token `mm`, 0 file-like; `privacy.suspicious = 0` |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1` | only the untracked EV evidence paths; no production path changed |

## 5. Not verified / limitations / assumptions

- The sample is small and non-blind: 10 known native families for the census and 8 targeted plants on
  two of them (set-a, set-b). Eight mutations per run is the phase's cap; two runs were used. These
  are not statistical figures.
- No human adjudicated any mutation, chain or the two untouched signatures.
- The mechanism by which the printed value moves the persisted extent or removes the view/scale/unit
  qualification is **not established**. Only the association within these persisted rows is measured.
- One plant (`qualification_lost`) left the reconstruction entirely, so it has no corroboration class
  and no chain class; it is counted as drift and as no-signature.
- The reconstruction is a read-only replay of the engine's grouping rules (145 chains) and is not the
  engine's own chain list (138). A signature inside a production refused partition is not counted,
  exactly as in EV-2A.
- R-J1 cannot fire on these plants by construction: a contradicted member does not satisfy
  `status='supported'` or `scale_agreement`, so 0 caught and 0 shown anywhere is an admission
  property, not a detector failure of a check that was reached.
- The two untouched set-b signatures remain structurally clean but unadjudicated; they may be real
  drafting inconsistencies or natural ambiguity.
- No production build, native UI, installed application, full Python suite, Rust suite or desktop
  suite was run. No OCR, provider, VLM, network or installer was used; the native-only path was run.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority
tier or question was created; nothing was implemented. Every number rests on persisted disposable
rows:

| Statement | Stored evidence |
|---|---|
| "N chains/members can be targeted" | The EV-0A runs' persisted `dimension_annotations` fields reduced by the EV-2A reconstruction rules; no geometry re-derived from a PDF |
| "The typo is clean / realised the planned bucket" | The EV-1B edit records, the pixel-clean stratum, the identity control, and the mutated run's own persisted `printed_text` |
| "The mutated row drifted / did not drift" | The identity-run and mutated-run `dimension_annotations` rows (`status`, `boundary0/1`, `span_pt`, `dimension_line`, `view_scale_status`, `view_assignment`, `unit_status`, `evidence_json`) for the same source page and annotation |
| "The signature is present" | The mutated run's persisted rows reduced by the EV-2A reconstruction and its chain classes |
| "R-J1 did not fire" | 0 `arithmetic_disagreement` chains in every mutated and identity run |
| "The identity control is clean" | Identity-run findings/comparisons minus the unmutated EV-0A baseline = 0 / 0 |
| "The untouched-signature locator exists" | 2 chain entries written to the private file; the file was not read |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report, the appended EV-2A correction and the queue status cell. No behaviour
changed, so no `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line is required, and the phase permits
only the tool, its test, `results_2b.json`, this report and the EV-2A correction.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator or pinned test string changed. No production test was modified. The disposable databases
are the production v18 schema created by the ordinary scan/extract/index/detect path.

## 9. Observations and risks

- **The signature itself is not blind when the chain survives.** 4 of 4 non-drifting plants show it.
  This is the first measurement in the EV track where the chain-localised signature fires on every
  plant it can structurally reach.
- **The binding constraint is upstream and now measured on correct plants.** 4 of 8 targeted typos
  (2 `mid`, 1 `high`, 1 `mid` qualification loss) moved the persisted extent or lost the view/scale/
  unit qualification, with a clean identity control, preserved text length and unchanged
  `candidate_selection` flags. This supports the EV-1C hypothesis on plants that are not targeting
  failures; the exact code path that lets the printed value influence selection is unknown and was
  not investigated here.
- **The gap below 25 % is closed for drift measurement.** EV-2A could not say whether a
  middle-magnitude typo reaches the drift failure mode; two of the four `mid` plants (3-10 %) shifted
  extent, and a third lost qualification. A typo does not need to be large to move its own geometry.
- **All eight mutated rows are seen as contradictions by the engine** (7 `contradicted`, 1 outside the
  reconstruction), so the engine is not blind to the changed value; it is the chain structure that
  does not survive.
- **The two untouched set-b signatures are now locatable for the owner** but remain unadjudicated.
  They are the only real-world instance of the signature found so far (2 occurrences on 497 untouched
  sheets, after EV-2A).
- **`candidate_selection` does not expose the dependence.** The persisted `geometry_stable` and
  `plausible_geometry_count` did not change on any drifting plant, so a reader of those flags alone
  would call the selection value-free. This is a risk for any future work that treats those flags as
  sufficient evidence.
- **No new authority tier, schema, scoring rule or finding type is warranted.** A larger untouched
  real family with human adjudication would be needed before treating any figure as a product
  guarantee.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-2B's was edited.

VERDICT: PASS WITH DEFECTS (small non-blind sample of 8 targeted plants on two known families; the
mechanism by which the printed value moves extent or qualification is not established; one plant left
the reconstruction entirely) — self-acceptance only, not independent review.
