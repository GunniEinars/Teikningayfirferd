# EV-2A — Chain-localised contradiction: is a large single-segment typo separable?

## 1. Phase and goal

Test, read-only and with counts only, whether a chain-localised contradiction signature (exactly
one R-J1 geometry-chain member whose printed value contradicts its own drawn span × scale above 2 %,
the other members corroborated, and the overall matching the geometric sum) is rare on untouched
sheets and fires on realistic planted large typos, before anything is built.

## 2. Files changed and files deliberately left untouched

Added (only the paths the phase allows):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev2a_chain_contradiction.py` | Read-only signature reconstruction over persisted `dimension_annotations`; unmutated shadow count; typo planting through the unchanged EV-1B harness (identity control, realised-delta guard, pixel-clean stratum); counts-only assembly. |
| `snapshots/ev1/tools/test_ev2a_chain_contradiction.py` | 12 tests on synthetic data: signature positive; negatives (two contradicted, overall mismatch, all agree, contradicted member not value-free, non-contiguous chain); realised-delta guard for all four typo shapes plus the EV-1C stale-value shape; counts-only/privacy checks. |
| `snapshots/ev1/results_2a.json` | Counts only; privacy scan 25 strings / 0 suspicious; no numeric-only string, no `mm` string. |
| `docs/deepseek/reports/EV-2A.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-2A Status cell only.

Deliberately untouched: every production Python/Rust/TypeScript file and test; schema; rule set;
comparator; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`; existing `snapshots/**` evidence (the EV-1 tools were imported read-only, not
modified); `dist/`; installers; the installed 0.9.7 application;
`%LOCALAPPDATA%\Teikningayfirferd`; the held-out family (not copied, indexed, counted or named).
Private ledgers and disposable mutated roots are under `%TEMP%\kilo\ev2a\` and were never read
into this report.

## 3. Behaviour

None: measurement only. No production behaviour, API, schema, rule, version, contract or UI string
changed.

### Step 1 — is the signature expressible from the engine's own persisted rows?

**How a qualified R-J1 chain is assembled (production `dimension_chain.py`, read-only).** At read
time the rule loads `dimension_annotations` rows for the run that satisfy **all** of: `status =
'supported'`, `annotation_kind = 'linear_dimension'`, millimetre unit status, printed unit empty or
`mm`, `view_scale_status = 'explicit'`, a resolved `view_assignment`, a non-empty `view_key`,
orientation H or V, native evidence origin, a positive printed value, non-null
`boundary0`/`boundary1`/`dimension_line`, a positive `declared_scale_denominator` and a negative-free
span. It then groups by `(page_uid, view_key, orientation, declared_scale_denominator, authority)`,
clusters rows whose `dimension_line` agrees within 0.5 pt, deduplicates identical extents (two
different values over one extent is a refusal), forms contiguous runs (0.15 pt), requires at least
two members, and finds a parallel overall dimension on a different line whose two endpoints coincide
with the run's first and last boundary within 0.25 pt. Only after that structure is qualified are the
printed values summed and compared with the printed overall.

**Can a chain form when one member is `ambiguous`/contradicted? No.** Two independent production
gates exclude it: the query keeps only `status = 'supported'`, and `_eligible_reading` also requires
a truthy `scale_agreement`. On the two planted families every contradicted row is
`status=ambiguous` or `status=refused` with `scale_agreement=0` (set-a 104 + 141 rows, set-b 529 +
23 rows), so a contradicted member can never enter a production chain, and the engine's own chain
result can never show this signature.

**Is the signature nevertheless expressible from persisted rows? Yes — read-only.** The geometry
(`dimension_line`, `boundary0/1`, `span_pt`, `declared_scale_denominator`), the two real
terminations (`termination_json.ends`), the selection qualification
(`evidence_json.candidate_selection.subject_geometry_qualified/geometry_stable/
plausible_geometry_count`) and the value/geometry verdict
(`evidence_json.measurement_corroboration.status/relative_error_ratio`) are all persisted for
ambiguous and refused rows. The tool therefore applies the engine's own grouping rules verbatim over
**every** persisted status instead of only `supported`, and re-derives no geometry from a PDF. This
is the only deviation from the production chain set and it is deliberate; its effect is reported
below.

### Step 2 — unmutated shadow count (noise)

10 unmutated native families, 497 pages, 9,683 annotations (the same population as EV-1C step 4).

| Family | Pages | Annotations | Engine R-J1 chains | Reconstructed chains | Signature | Signature / 100 sheets | All agree | No contradiction, other uncorroborated | 1 contradicted + other uncorroborated | 1 contradicted + overall mismatch | 2+ contradicted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 1,073 | 8 | 9 | 0 | 0 | 6 | 2 | 0 | 0 | 1 |
| case-USK23020107 | 39 | 112 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23050295 | 2 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 1,731 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23100364 | 45 | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 161 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24030047 | 20 | 252 | 2 | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| case-USK24100226 | 76 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 3,279 | 108 | 104 | 0 | 0 | 44 | 60 | 0 | 0 | 0 |
| set-b | 44 | 3,040 | 20 | 30 | **2** | **4.545** | 12 | 8 | 0 | 0 | 8 |
| **Total** | **497** | **9,683** | **138** | **145** | **2** | **0.402** | **63** | **71** | **0** | **0** | **9** |

The engine count of 138 reproduces EV-1C-F's persisted-chain census exactly (108 + 20 + 8 + 2).

**The two signatures** are both on set-b, both two-member vertical chains, both with the contradicted
member `status=ambiguous`, `subject_geometry_qualified=true` and `plausible_geometry_count=2` (two
plausible lines over the identical extent). They are 0.402 per 100 sheets, about 240× rarer than
EV-1C's single-annotation signature (96.8 per 100 sheets) but not zero.

**Is that rare?** For a reviewer-facing question, 2 occurrences across 497 untouched sheets (2 on the
44-sheet set, 0 on the other nine families) is small enough that one reviewer could read both. It is
therefore rare by the "a reviewer could read through it" test — but it is a non-zero background, not
a clean separation.

**Reconstruction deviation (transparency).** The reconstruction is not a strict superset of the
engine chain set: set-a yields 104 chains where the engine yields 108 (31 competing-partition
refusals and 11 same-extent conflicts appear once ambiguous members are admitted), set-b yields 30
where the engine yields 20, WCU 9 vs 8. The engine's competing-partition and same-extent refusals are
kept unchanged, so a signature hidden inside a refused partition is deliberately not counted. The
figures are an indicative shadow count, not a second engine.

### Step 3 — planted large typos (recall)

Unchanged EV-1B pipeline: identity control (`old_text → old_text`), realised-delta guard, pixel-clean
stratum; 2 batches, one per family, 4 mutations per family on 8 distinct pages/identities (the
phase's maximum is 8 per run). All 8 plans were planted and all 8 were pixel-clean; the identity
control delta versus the unmutated EV-0A run was **0 findings / 0 comparisons**; 0 plans were rejected
by the realised-delta guard. Each plan's realised relative change equals its declared change within
half a printed step (bucketed: digit swap > 100 %, dropped digit 10–100 %, extra zero > 100 %, wrong
digit 10–100 %); no shape produced a change inside the 2 % admission tolerance, so no plan was
rejected for that reason.

| Shape | Planted | Clean | Signature present | R-J1 caught (expected 0) | Shown anywhere today | Missed |
|---|---:|---:|---:|---:|---:|---:|
| `digit_swap` | 2 | 2 | **1** | 0 | 0 | 2 |
| `dropped_digit` | 2 | 2 | 0 | 0 | 0 | 2 |
| `extra_zero` | 2 | 2 | 0 | 0 | 0 | 2 |
| `wrong_digit` | 2 | 2 | 0 | 0 | 0 | 2 |
| **Total** | **8** | **8** | **1** | **0** | **0** | **8** |

**Why the other seven do not carry the signature** (from the mutated runs' persisted rows):
6 mutated members are `contradicted` and `subject_geometry_qualified=true`; 2 mutated members are no
longer reconstruction-eligible because the mutated row itself persists
`view_scale_status=ambiguous`, `view_assignment=ambiguous_local` and `unit_status=unresolved` (the
identity control is clean at run level, so this is an edit side effect and not a value-semantics
difference; the exact mechanism was not established); 3 eligible contradicted
members sit in a group that does not re-form a chain (one alone on its line after selection, one
non-contiguous pair, one full run without an accepted parallel overall/partition); of the 5
contradicted members that do sit in a reconstructed chain, 2 chains have another
non-corroborated (`not_independently_established`) member, so the "other members agree" clause
fails, and 1 chain is a full signature. The engine emitted no R-J1 disagreement in any mutated run
(0 vs 0 in the identity run) and no new finding/question cites any mutated page.

These are tiny non-blind numbers and indicative only.

### Step 4 — separation statement

**No — on these numbers the chain-localised signature does not separate a planted realistic typo from
untouched sheets.** It is much rarer than the single-annotation signature, but it still occurs twice
on untouched sheets while firing on only 1 of 8 clean planted typos; the confidence interval around
1/8 includes missing most large typos, and 7 of the 8 failures are structural (two mutated members
lose their view/unit qualification, three do not re-form a chain, two chains contain another
non-corroborated member) rather than failures of the signature's own arithmetic clause. A
reviewer-facing question built on this state would therefore both raise a small number of
background questions and remain blind to most realistic large typos.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev2a_chain_contradiction.py` | OK |
| Unit tests (new) | `python -m pytest snapshots\ev1\tools\test_ev2a_chain_contradiction.py -q` | **12 passed** |
| Unit tests (all EV tools) | `python -m pytest snapshots\ev1\tools\test_ev2a_chain_contradiction.py test_ev1b_classifier.py test_ev1b_ledger.py test_ev1c_diagnose.py test_ev1c_shadow_count.py test_mutate_pdf.py -q` | **46 passed** |
| Unmutated shadow | `ev2a_chain_contradiction.py shadow --inventory snapshots\ev0\inventory.json --out %TEMP%\kilo\ev2a\shadow.json` | 10 families / 497 pages / 9,683 annotations; 138 engine chains / 145 reconstructed; **2 signatures, 0.402 per 100 sheets** |
| Planted typos | `ev2a_chain_contradiction.py plant --families set-a,set-b --per-family 4 …` | 2 batches, 0 errors, 8 planted / 8 clean, 0 guard rejections, identity delta 0/0, **signature 1/8, R-J1 0/8, shown 0/8**; reproduced identically in a second independent run (plant2/plant3) |
| Assemble | `ev2a_chain_contradiction.py assemble --shadow … --planted … --out snapshots\ev1\results_2a.json` | written; privacy 25 strings / 0 suspicious; `separates=false` |
| Published-file text audit | walk every string in `results_2a.json` | 25 strings, 0 numeric-only, 0 containing `mm`, max length 258 (method prose), 0 suspicious |
| Production files untouched | `git status --porcelain -- docs/deepseek snapshots/ev1` | only the untracked EV evidence paths; no production path changed |

## 5. Not verified / limitations / assumptions

- The sample is small and non-blind: 10 known native families and 8 planted mutations on two of them
  (`set-a`, `set-b`). The 8-mutation cap is the phase's own limit. These are not statistical figures.
- No human adjudicated the two unmutated signatures or any planted mutation. They are single-run
  states, not proof that a printed value is wrong.
- The reconstruction is a read-only replay of the engine's grouping rules, not the engine's own chain
  list; it differs from the engine's own chain count (104 vs 108 on set-a, 30 vs 20 on set-b, 9 vs 8
  on WCU; 145 reconstructed vs 138 engine chains in total). A signature inside a production refused
  partition is not counted by design.
- The signature's recall is bounded by upstream admission: two mutated members lost their view/unit
  qualification on the mutated row (the exact mechanism was not established), which is an edit side
  effect that a real drafting typo could also cause. Those two are not failures of the arithmetic
  clause but they do bound what any chain-localised question could ever see.
- `digit_swap` is the only shape that produced a signature (1 of 2); with n = 2 per shape this says
  nothing about shape-specific behaviour.
- No production build, native UI, installed application, full Python suite, Rust suite or desktop
  suite was run. No OCR, provider, VLM, network or installer was used; the native-only path was run.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision, authority
tier or question was created; nothing was implemented. Every number rests on persisted disposable
rows:

| Statement | Stored evidence |
|---|---|
| "A chain cannot form through a contradicted member" | Production `dimension_chain._load_readings` filters `status='supported'` and `_eligible_reading` requires `scale_agreement`; every contradicted row on the two planted families is `ambiguous`/`refused` with `scale_agreement=0` |
| "The signature occurs N times on untouched sheets" | The EV-0A runs' persisted `dimension_annotations` fields (`dimension_line`, `boundary0/1`, `span_pt`, `declared_scale_denominator`, `termination_json`, `candidate_selection`, `measurement_corroboration`) reduced by the production grouping rules; no geometry re-derived from a PDF |
| "A planted typo is clean / carries the signature / was caught" | The EV-1B edit and identity records, the mutated run's current findings/comparisons, its persisted annotation row and the reconstructed chain containing it |
| "R-J1 did not fire" | 0 `arithmetic_disagreement` chains in every mutated and identity run |
| "The identity control is clean" | Identity-run findings/comparisons minus the unmutated EV-0A baseline = 0 / 0 |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report and the queue status cell. No behaviour changed, so no `CHANGELOG.md`,
`TESTING.md` or `AGENTS.md` line is required, and the phase permits only the tool, its test,
`results_2a.json` and this report.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator or pinned test string changed. No production test was modified. The disposable databases
are the production v18 schema created by the ordinary scan/extract/index/detect path.

## 9. Observations and risks

- **The signature does not separate (evidence-backed).** 2 occurrences on 497 untouched pages and 1
  of 8 clean planted typos. Do not build the reviewer-facing question on this state; it would be both
  noisy (small background) and blind (most realistic large typos). This is the third single-run
  contradiction variant tested (EV-1C single annotation: 481/497 and 5/18; this one: 2/497 and 1/8).
- **The binding constraint for large typos is upstream of any such signature.** Two mutated members
  lost their view/unit qualification and three did not re-form a chain; two chains already contained
  a `not_independently_established` member. Any future large-typo idea that reads chain structure
  inherits these admission and value-free-selection limits.
- **The unmutated signatures are not adjudicated.** They are structurally clean (one contradicted
  member, others corroborated, overall restored by geometry) and both on set-b, but whether they are
  real drafting inconsistencies or natural ambiguity is unknown.
- **If the signature did separate** (it does not on these numbers), the user-facing question would
  read, in one sentence: "Þessi hlutmálsvídd stangast á við teiknaða lengd sína og við heildarmálið —
  er prentaða gildið ranglega skrifað?" No such question was implemented.
- **Reconstruction deviation is a design choice.** Keeping the engine's competing-partition and
  same-extent refusals makes the shadow count conservative; a later slice that admits refused
  partitions would change the noise figure and is not supported by these numbers.
- **No new authority tier, schema, scoring rule or finding type is warranted.** A larger untouched
  real family and human adjudication would be needed before treating any figure as a product
  guarantee.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-2A's was edited.

VERDICT: PASS WITH DEFECTS (the chain-localised signature is rare but not clean — 2 occurrences on
497 untouched sheets — and fires on only 1 of 8 realistic planted typos, with 0/8 caught or shown by
any existing check; 7 of 8 failures are upstream structural/admission limits rather than the
signature's arithmetic clause; the read-only reconstruction yields 145 chains against the
production engine's 138 and does not count a signature inside a production refused partition; small
non-blind sample, no human adjudication) — self-acceptance only, not independent review.

## Correction (EV-2B)

The reviewer's row-level check of the EV-2A plants (identity row versus mutated row, persisted
fields only) supersedes three statements in section 3 above. The original text is preserved; this
section is the correction.

1. **"Edit side effect" is withdrawn.** The two mutated members that lost their view/scale/unit
   qualification did not do so because of the edit mechanism. The identity control is clean at run
   level (0 findings / 0 comparisons) and the text was replaced in the same box with the same
   length, so the only difference between the identity row and the mutated row is the printed
   value. The correct description is that the engine's view/scale qualification and extent
   selection depend on the printed value on those rows. EV-2B measures this directly and finds
   the same dependence on 4 of 8 targeted plants (3 extent shifts, 1 qualification loss).
2. **"5 contradicted members sit in a reconstructed chain" should read 3** (6 contradicted minus
   3 outside a chain).
3. **Headline corrected:** the signature was present on **1 of 4 eligible plants** (the 4 plants
   whose identity-run chain was `all_members_agree`), **4 of 8 plants were targeting failures**
   (their identity-run chain could never show the signature), and **5 of 8 mutated rows changed
   geometry or qualification relative to their identity row** (the reviewer's row-level comparison
   over all eight plants).

The EV-2A section-3 sentence "7 of the 8 failures are structural (two mutated members lose their
view/unit qualification, three do not re-form a chain, two chains contain another
non-corroborated member)" remains numerically consistent but its stated cause is corrected by
point 1: the lost qualification is printed-value-dependent selection, not an edit artifact.

