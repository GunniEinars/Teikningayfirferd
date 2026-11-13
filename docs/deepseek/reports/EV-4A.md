# EV-4A — Does a view's declared scale contradict its own dimensions? (read-only shadow count + owner locator)

## 1. Phase and goal

Measure, read-only and with counts only, whether a view whose printed dimensions consistently
disagree with its declared scale by one factor is a separable structural signature, what its
untouched background is on the 10 native families, and whether a one-step planted scale-label
change reproduces it while an identity edit does not.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev4a_view_scale.py` | New measurement tool. Imports `ev2a_chain_contradiction`, `ev2c_recover_drift`, `ev2d_termination_extent`, `ev1b_harness`, `ev1b_classifier` and `mutate_pdf` read-only. Subcommands: `census` (steps 1/2 + private locator), `plant` (step 3), `assemble` (counts-only result). |
| `snapshots/ev1/tools/test_ev4a_view_scale.py` | 13 synthetic unit tests: all-agree negative, consistent-wrong-ratio positive, mixed negative, fewer-than-three negative, two-agreeing-of-three negative, 60-percent-at-one versus 60-percent-at-a-wrong-ratio, standard-scale tolerance, ratio buckets, value-independent extent, zero-span refusal, consistency with `ev2d.ends_extent`, and the privacy scan. |
| `snapshots/ev1/results_4a.json` | Published result: per-family counts, class names, ratio/reading-count buckets and plant totals only. Privacy scan: 58 strings, 0 suspicious, 0 percent figures, 0 file-like. |
| `docs/deepseek/reports/EV-4A.md` | This report. |

Edited: `docs/deepseek/QUEUE.md`, the EV-4A Status cell only (`READY` → `IN_PROGRESS` →
`AWAITING_REVIEW`).

Deliberately untouched: every production Python/Rust/TypeScript file and test under
`bim_review_engine/` and `desktop/`; schema v18; rule set, comparator, contract, coverage,
report and assistant versions; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`,
`AGENTS.md`, `README.md`, `ARCHITECTURE.md`; the existing EV evidence (`inventory.json`,
`results.json`, `results_1c.json`, `results_2a.json`, `results_2b.json`, `results_2c.json`,
`results_2d.json`) and the EV-1/2A/2B/2C/2D tools and tests (imported read-only); the rest of
`snapshots/**`; `dist/`; installers; the installed 0.9.7 application;
`%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB. The held-out family was not copied, indexed,
counted or named.

New private artefacts live only under `%TEMP%\kilo\ev4a\`: the candidate locator
(`locator.json`, 8 records with page file name and boxes) and the plant ledger
(`plants\plant_ledger.json`, planted text, pages and boxes). Neither was opened by this
session; the disposable databases of the EV-0A roots and the planted mini-roots were read
through `mode=ro` connections. No private root contains a database of the installed app.

## 3. Behaviour

**None: measurement only.** No production behaviour, API, schema, rule, version, contract, PDF,
assistant or UI string changed. Nothing is presented to a user and nothing is recommended for
building.

### Definition used (step 1)

A view is `(page_uid, view_key, declared_scale_denominator)`. A reading is a native millimetre
linear dimension with an explicit view scale, a resolved view assignment and a usable
stored-frame extension-line pair from `ev2d.ends_extent` (EV-2D-F). The ratio is

```
ratio = printed_value / (extension_span_pt * 25.4/72 * declared_scale_denominator)
```

so `1.0` means the drawn geometry matches the label. The extension lines are the persisted
`termination_json.ends` extension-line coordinates; the printed value never selects them. A
candidate has at least 3 readings, at least 3 agreeing readings covering at least 60 percent of
the readings on one ratio within 2 percent, and that ratio differs from 1 by more than
5 percent. The implied denominator is `declared_scale_denominator * ratio` (the phase's
"declared scale / ratio" in fractional form) and is standard when it is within 3 percent of
1:1, 1:2, 1:5, 1:10, 1:20, 1:25, 1:50, 1:75, 1:100, 1:125, 1:150, 1:200, 1:250 or 1:500.

### Population and noise on the 10 native families (step 2)

Views with at least three usable readings are the classification denominator; views with one or
two usable readings are counted separately. The family order is the inventory order.

| Family | Pages | Annotations | Included readings | Readings with usable ends | Views examined | Views with ends | Views ≥3 | All agree | Mostly agree | Mixed | Candidates | Candidates, standard implied | Candidates /100 sheets |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 1,073 | 362 | 351 | 60 | 58 | 34 | 16 | 12 | 5 | 1 | 0 | 2.0 |
| case-USK23020107 | 39 | 112 | 28 | 28 | 4 | 4 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| case-USK23050295 | 2 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 1,731 | 47 | 43 | 7 | 7 | 4 | 0 | 0 | 4 | 0 | 0 | 0 |
| case-USK23100364 | 45 | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 161 | 9 | 9 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 3.2 |
| case-USK24030047 | 20 | 252 | 45 | 44 | 8 | 8 | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| case-USK24100226 | 76 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 116 | 3,279 | 2,688 | 2,685 | 347 | 347 | 252 | 198 | 48 | 0 | 6 | 6 | 5.2 |
| set-b | 44 | 3,040 | 2,157 | 883 | 205 | 113 | 46 | 18 | 21 | 7 | 0 | 0 | 0 |
| **Total** | **497** | **9,683** | **5,336** | **4,043** | **632** | **538** | **344** | **239** | **81** | **16** | **8** | **7** | **1.6** |

The four disjoint view categories sum to the 344 views with at least three readings:
all-agree 239 (69.5 percent), mostly-agree 81 (23.5 percent), mixed 16 (4.7 percent),
candidate 8 (2.3 percent). The 1,293 included readings without a usable extension-line pair are
the same fallback population EV-2D-F reported (4,043 applied / 1,293 fallback).

Candidate details, aggregated only (no page, file name or coordinate is published):

| Bucket | Candidates |
|---|---:|
| ratio under 0.5 | 1 |
| ratio 0.5–0.8 | 2 |
| ratio 0.8–0.95 | 0 |
| ratio 0.95–1.05 | 0 |
| ratio 1.05–1.25 | 0 |
| ratio 1.25–2.0 | 4 |
| ratio over 2.0 | 1 |
| readings 3 / 4–5 / 6–10 / over 10 | 2 / 1 / 4 / 1 |
| page-scope assignment / local declaration / other | 1 / 7 / 0 |
| `scale_authority` page declaration / view declaration | 1 / 7 |
| page-scope candidate on a page with more than one declared scale | **0** |
| page-scope candidate on a page with one declared scale | 1 |

The 7 standard-implied candidates reproduce the reviewer's count exactly: 6 in set-a and 1 in
`case-USK24020089`. The additional candidate is the page-scope bench-wcu view; it is the only
non-standard implied scale and the only page-scope assignment. It is **not** on a page with
more than one declared scale, so the phase's suspected page-scope-on-a-multi-scale-page
artefact is not present in this population. All 7 standard-implied candidates come from a local
view declaration (`view_declaration`), not from a page-wide declaration.

No candidate occurs in set-b even though it has 46 views with at least three readings
(18 all-agree, 21 mostly-agree, 7 mixed): its readings do not form one coherent non-1 ratio at
the view level. That is the same set whose per-row extent selection EV-2A/EV-2B/EV-2D-F showed
to be coupled to the printed value.

### Plant test (step 3)

Eligible population: all-agree views with at least 4 usable readings, one editable `1:NN`
declaration on a single-view page, and a declared scale in the standard list. There are
**43** eligible views: 42 at 1:50 and 1 at 1:100. Six were selected deterministically by
family round-robin; all six are 1:50 views, so the exercised transition is 1:50 → 1:75
(ratio 2/3). The plant test therefore proves one standard step in one direction, not both.

Each plant was applied in place to a disposable one-PDF source copy through the EV-1A
`replace_native_text` path, with a same-text identity control through the same pipeline and a
fresh production `scan → extract → index → detect --native-dimension-comparison` run for each.
"Realised change" required the old declared scale to be absent from the page, the new one
present, at least one original reading matched by its persisted extent, and every matched
reading carrying the new scale; identity required the same matched readings to remain all-agree
and never candidate.

| Plant | Family | Scale step | Readings | Realised change | Candidate after | Identity control |
|---:|---|---|---:|---|---|---|
| 1 | case-USK23020107 | 1:50 → 1:75 | 18 | yes (14 matched) | **yes** | all-agree, not candidate |
| 2 | set-a | 1:50 → 1:75 | 11 | yes (11 matched) | **yes** | all-agree, not candidate |
| 3 | set-b | 1:50 → 1:75 | 21 | yes (20 matched) | **yes** | all-agree, not candidate |
| 4 | case-USK23020107 | 1:50 → 1:75 | 6 | yes (6 matched) | **yes** | all-agree, not candidate |
| 5 | set-a | 1:50 → 1:75 | 4 | yes (4 matched) | **yes** | all-agree, not candidate |
| 6 | set-b | 1:50 → 1:75 | 8 | yes (8 matched) | **yes** | all-agree, not candidate |
| **Total** | | | **68** | **6 / 6** | **6 / 6** | **6 / 6 all-agree, 0 / 6 candidate** |

Engine output changes (counts only, identity versus mutated over the six mini-runs):
findings **30 → 30**, comparisons **0 → 0**, annotation statuses `supported` **133 → 32**,
`ambiguous` **6 → 103**, `observed` **125 → 125**, `refused` **13 → 17**. The planted label
change does not create a finding or a comparison; it demotes the view's readings to
`ambiguous` through the engine's own admission gate. This is the mechanism EV-1C/EV-G1 named,
now reproduced with a clean identity control.

### Separation statement (step 5)

On 497 untouched native sheets, 8 views carry the signature, i.e. 1.6 candidates per 100
sheets: set-a 5.2, bench-wcu 2.0, case-USK24020089 3.2, the other seven families 0. Seven of
the eight have an implied scale within 3 percent of a standard scale, and six of those seven
are in one 116-sheet set. The plant test reproduces the signature in 6 of 6 selected views with
a realised one-step label change, while the same-text identity edit is all-agree and not a
candidate in 6 of 6. The largest defensible claim is: **"A view whose several dimensions agree
with each other but not with the declared scale is a stable structural signature, separable
from the edit pipeline and from ordinary all-agree views; in this population it occurs at about
1.6 views per 100 untouched sheets, 7 of 8 with a standard implied scale, and one standard-step
label change reproduces it 6 of 6."** It is not a claim that any specific candidate is a
drafting error: one candidate is a page-scope declaration with a non-standard implied scale and
is the likeliest engine artefact, and no candidate has been adjudicated. Candidates are not all
page-scope on multi-scale pages — the opposite is measured. No build is recommended.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile snapshots\ev1\tools\ev4a_view_scale.py` | OK |
| New unit tests | `python -m pytest snapshots\ev1\tools\test_ev4a_view_scale.py -q` | **13 passed** |
| EV regression | the new file plus `test_ev2d_termination_extent`, `test_ev2c_recover_drift`, `test_ev2b_targeted_plants`, `test_ev2a_chain_contradiction`, `test_ev1c_diagnose`, `test_ev1c_shadow_count`, `test_ev1b_classifier`, `test_ev1b_ledger`, `test_mutate_pdf` | **110 passed** |
| Census (steps 1/2) | `python snapshots\ev1\tools\ev4a_view_scale.py census --inventory snapshots\ev0\inventory.json --locator %TEMP%\kilo\ev4a\locator.json --out %TEMP%\kilo\ev4a\census.json` | 497 pages / 632 views examined / 538 with ends / 344 with ≥3 / all-agree 239 / mostly 81 / candidates **8** / standard implied **7** / mixed 16; privacy 24 strings, 0 suspicious |
| Plant (step 3) | `… plant --inventory … --work-root %TEMP%\kilo\ev4a\plants --limit 6 --out %TEMP%\kilo\ev4a\plant.json` | selected 6 / edit saved 6 / realised 6 / candidate after **6** / identity candidate **0** / identity all-agree 6; privacy 34 strings, 0 suspicious |
| Assemble | `… assemble --census … --plants … --out snapshots\ev1\results_4a.json` | privacy **58 strings / 0 suspicious / 0 percent figures / 0 file-like**; separation block written |
| Scope | `git status --porcelain -- docs/deepseek snapshots/ev1 bim_review_engine desktop src-tauri` | only the queue cell and the three new EV-4A files; no production path changed |
| Read-only guarantee | every SQLite open uses `file:…?mode=ro`; the census roots are the EV-0A disposables and the plants are fresh mini-copies | no write to any existing database |
| Private artefacts | `Test-Path %TEMP%\kilo\ev4a\locator.json`, `…\plants\plant_ledger.json` | both exist (5,565 and 2,572 bytes); neither opened by this session |

## 5. Not verified / limitations / assumptions

- **No human adjudication.** Every candidate is a structural signature, not a confirmed drafting
  error. A legitimate mixed-scale view, a "not to scale" statement, a detail whose scale was
  assigned from another view, or a real wrong label all look the same here.
- **Small, non-blind population.** 497 sheets on 10 known native families; 8 candidates, 6 of
  them in set-a. This is indicative, not statistical. Three families contribute no readings.
- **Extent selection is not shown to be value-blind.** `ends_extent` is a value-free copy of
  persisted `termination_json.ends`, but the selector that chose those terminations may have
  used the printed value (the EV-2A/CR18 line-selection caveat). The ratio is therefore not
  fully independent of the printed value at the selection layer.
- **Plant coverage is one transition.** 42 of the 43 eligible views are 1:50 and the selected
  six are all 1:50 → 1:75; no downward step, no doubling and no 1:100 view were exercised. The
  result is 6 of 6 for that one step, not a recall figure across scale steps.
- **Mini-root plants.** Each plant runs a one-PDF source root, so cross-page and whole-set
  effects are absent. The identity control is a same-text edit through the same pipeline, not
  the untouched family root; it shows the edit pipeline does not create the candidate, not that
  the full-family run is unchanged.
- **The 7 standard-implied candidates reproduce the reviewer's count, not necessarily the
  reviewer's exact view list.** The reviewer's locator was not available and the new private
  locator was not opened by this session; matching is at the level of the count and the
  standard-implied split (6 set-a + 1 other).
- **Candidate thresholds are untuned.** The 2 percent agreement, 60 percent share, 5 percent
  deviation and 3 percent standard-scale tolerances are the phase's; no sensitivity analysis
  was run.
- **The one page-scope, non-standard candidate is unadjudicated.** It is the likeliest engine
  artefact (page-wide declaration, >10 readings, implied scale not standard), but it is on a
  single-declaration page, so it is not the multi-scale-page artefact class the phase named.
- No production build, native UI, WebView2, PDF, assistant, Rust or desktop test was run. No
  OCR, provider, VLM, network or installer was used.

## 6. Engineering-claim audit

No new user-visible engineering statement, finding, comparison, subject, review decision,
authority tier or question was created; nothing was implemented. Every report number rests on
persisted disposable rows:

| Statement | Stored evidence |
|---|---|
| "N views have at least three usable readings and M are candidates" | `dimension_annotations` rows via `ev2a.reading_from_row` (native, millimetre, explicit scale, resolved view, two real terminations) plus `ev2d.ends_extent` from `termination_json.ends`; grouped by `page_uid`, `view_key`, `declared_scale_denominator` |
| "The ratio is printed / (drawn span × scale)" | `printed_value`, the persisted extension-line coordinates, `declared_scale_denominator`, and the engine's own `25.4/72` conversion |
| "The candidate's implied scale is standard" | `declared_scale_denominator × ratio` compared with the standard list at 3 percent |
| "7 are local declarations and 1 is page-scope" | `dimension_annotations.view_assignment` and `scale_authority` on the candidate readings |
| "0 page-scope candidates are on a page with more than one declared scale" | `drawing_views.scale_declarations_json` denominators on the candidate page, compared with the candidate's `view_assignment`/`scale_authority` |
| "The planted label change is realised" | the mutated run's `drawing_views.scale_declarations_json` (old denominator absent, new present) and the matched readings' `declared_scale_denominator` |
| "The identity control is all-agree and not a candidate" | the identity mini-run's own persisted rows, classified by the same function |
| "The engine's findings and comparisons do not change; annotations are demoted to ambiguous" | `findings`, `visual_comparisons` and `dimension_annotations.status` counts in the six identity and six mutated mini-runs |

No row from this phase is presented as an engineering defect.

## 7. Documentation updated

None beyond this report and the queue row. No behaviour changed, so no `CHANGELOG.md`,
`TESTING.md`, `AGENTS.md`, `README.md` or `ARCHITECTURE.md` line is required; the phase permits
only the tool, its test, `results_4a.json`, this report and the queue cell. Queue anchor:
`docs/deepseek/QUEUE.md` → the `EV-4A` `Status` cell.

## 8. Version/schema changes and pinned tests updated

None. No production version constant, schema, migration, `INDEX_RULE_VERSION`, rule-set version,
comparator, contract, report or assistant version changed. No production test was modified. The
disposable databases are the ordinary v18 roots and were not re-indexed.

## 9. Observations and risks

- **The reviewer's 7 standard-implied views are reproduced exactly by count** (6 in set-a, 1 in
  `case-USK24020089`), which is a strong consistency check on the definition, even though the
  reviewer's per-view list was not available.
- **The suspected artefact class is not the one present.** The only page-scope candidate is on a
  page with a single declared scale; all multi-scale pages produced no page-scope candidate. The
  one page-scope candidate is still the strongest artefact candidate because its implied scale
  is the only non-standard one.
- **set-b is a clean negative.** It has the most views per sheet and 46 views with ≥3 readings but
  no candidate; its per-row scale/extent coupling (EV-2A..EV-2D-F) appears to prevent a coherent
  view-level ratio. EV-4A therefore does not rescue set-b.
- **The plant test shows the engine's admission gate, not a new finding path.** A one-step label
  change leaves findings and comparisons unchanged while moving `supported` 133 → 32 and
  `ambiguous` 6 → 103. A future user-visible statement would therefore be a read-side question,
  not a finding; this phase does not build or recommend one.
- **The candidate direction is not uniform.** Four of eight candidates have a ratio between 1.25
  and 2.0 (the drawn view is smaller than the label implies), one is over 2.0, one is under 0.5
  and two are 0.5–0.8. A product statement must not assume a single direction.
- **Population size.** About 1.6 candidates per 100 sheets, concentrated in one set, is a small
  and set-specific population. The per-candidate reading counts (2 with 3 readings, 1 with 4–5)
  mean several candidates rest on the minimum evidence the phase allows.
- **Scope discipline.** The 1,293 included readings without a usable ends pair and the 194 views
  with only 1–2 usable readings are outside the signature by construction; that is a
  population limit, not an engine defect.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed
up. The held-out family was excluded entirely (not copied, indexed, counted or named). No
network call, provider request, OCR inference or model ran. No installer was built, installed or
validated; no push, tag, commit or stage occurred. No other queue entry was started, and no
queue status other than EV-4A's was edited. No file name, drawing text, identifier text,
coordinate or printed dimension value was printed in any probe, command output or published
file. The private locator and plant ledger were written and not opened.

VERDICT: PASS (the view-scale signature is defined value-free from persisted extension-line
geometry; 8 candidates on 497 untouched sheets, 7 with a standard implied scale and 6 of them in
set-a; the reviewer's 7 standard-implied views are reproduced by count; a one-step planted label
change produces the candidate in 6 of 6 selected views with 6 of 6 realised changes and 0 of 6
identity candidates; the one page-scope non-standard candidate is not on a multi-scale page;
limits are the small non-blind population, one planted transition, selector-chosen terminations
and no human adjudication) — **self-acceptance only, not independent review**.
