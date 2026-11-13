# EV-6A — Dimension checkability funnel (read-only measurement)

## 1. Phase and goal

Measure, in one place and from persisted rows only, where each of the 9,683 printed
dimension annotations of the 10 native families stops being checkable, assign every
annotation to exactly one first-failing stage, size and rank the losses, and state what
that does and does not establish. No behaviour, schema, rule, contract or user-visible
output changes.

## 2. Files changed and files deliberately left untouched

Changed (all new except the queue cell):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev6a_checkability_funnel.py` | New measurement tool. Reads the EV-0A disposable roots with `mode=ro`, reuses `ev2a`/`ev2c`/`ev2d`/`ev4a`/`ev4b` helpers and the production chain-grouping functions, writes counts only. One subcommand, `census`. |
| `snapshots/ev1/tools/test_ev6a_checkability_funnel.py` | New unit tests (20) on synthetic persisted rows: one annotation per stage, stage order when two reasons apply, sum invariant, value-freedom except corroboration, chain membership/refusal classes, counterfactual geometry requirement, privacy scan, and reconciliation of the published file to 9,683. |
| `snapshots/ev1/results_6a.json` | Published result: per-family and total counts, class names, buckets and parts-per-million shares only. Privacy scan: 34 strings, 0 suspicious, 0 percent figures, 0 file-like, 0 numeric-only, 0 dimension-like, 0 too-long. |
| `docs/deepseek/QUEUE.md` | EV-6A `Status` cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`). |

Private artefact: `%TEMP%\kilo\ev6a\locator.json` (9,417 bytes, 20 records: page location,
view key and text box for each selected `no usable extension-line pair` annotation). It
was written and not opened by this session.

Deliberately untouched: every production Python/Rust/TypeScript source and test; the
schema (v18); rule set, chain, duplicate, contract, coverage, report and assistant
versions; provider/OCR/VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md` and every other document; the existing EV evidence (`inventory.json`,
`results*.json`), the EV-1/2/3/4/5 tools and tests (imported read-only); `dist/`; the
installed 0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB; the
held-out family (not copied, indexed, opened, counted or named).

## 3. Behaviour

None: measurement only. No user sees anything new.

### Funnel table (annotations assigned to exactly one first-failing stage)

Stages, in the phase's fixed order:

- S1 `not_a_linear_dimension`
- S2 `unit_not_millimetre_or_unresolved`
- S3 `no_resolved_view`
- S4 `no_explicit_declared_scale`
- S5 `no_usable_extension_line_pair`
- S6 `not_corroborated`
- S7 `not_in_qualified_chain`
- S8 `qualified_chain` (final)

| Family | Annotations | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-wcu | 1,073 | 192 | 37 | 338 | 0 | 155 | 137 | 196 | 18 |
| case-USK23020107 | 112 | 79 | 0 | 0 | 0 | 5 | 0 | 28 | 0 |
| case-USK23050295 | 7 | 2 | 4 | 0 | 0 | 1 | 0 | 0 | 0 |
| case-USK23070155 | 1,731 | 1,458 | 18 | 0 | 0 | 212 | 33 | 10 | 0 |
| case-USK23100364 | 26 | 14 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 161 | 35 | 117 | 0 | 0 | 0 | 9 | 0 | 0 |
| case-USK24030047 | 252 | 17 | 190 | 0 | 0 | 1 | 9 | 32 | 3 |
| case-USK24100226 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| set-a | 3,279 | 279 | 165 | 0 | 0 | 150 | 497 | 1,999 | 189 |
| set-b | 3,040 | 217 | 633 | 0 | 0 | 1,307 | 425 | 415 | 43 |
| **Total** | **9,683** | **2,293** | **1,178** | **338** | **0** | **1,831** | **1,110** | **2,680** | **253** |

Stage sizes as a share of all 9,683 annotations and of the population entering that stage:
S1 23.7 % / 23.7 %; S2 12.2 % / 15.9 % of 7,390; S3 3.5 % / 5.4 % of 6,212; S4 0 % of
5,874; S5 18.9 % / 31.2 % of 5,874; S6 11.5 % / 27.5 % of 4,043; S7 27.7 % / 91.4 % of
2,933; S8 2.6 % / 8.6 % of 2,933. Total = 9,683; the stage counts are disjoint and add
up exactly.

### Ranked losses (single sub-reasons, all non-final stages)

| Rank | Sub-reason | Count | Share of all | Share of stage input |
|---:|---|---:|---:|---:|
| 1 | `not_a_linear_dimension.unclassified_numeric_annotation` | 2,293 | 23.7 % | 23.7 % |
| 2 | `no_usable_extension_line_pair.arrow_only_no_extension_line` | 1,753 | 18.1 % | 29.8 % |
| 3 | `not_in_qualified_chain.no_parallel_overall_dimension` | 1,430 | 14.8 % | 48.8 % |
| 4 | `not_in_qualified_chain.single_member_run_not_a_chain` | 1,136 | 11.7 % | 38.7 % |
| 5 | `unit_not_millimetre_or_unresolved.unit_unresolved` | 1,095 | 11.3 % | 14.8 % |
| 6 | `not_corroborated.agrees_at_declared_not_independently_established` | 705 | 7.3 % | 17.4 % |
| 7 | `no_resolved_view.view_assignment_unresolved` | 298 | 3.1 % | 4.8 % |
| 8 | `not_corroborated.view_mixed` | 275 | 2.8 % | 6.8 % |
| 9 | `not_in_qualified_chain.competing_chain_candidates` | 87 | 0.9 % | 3.0 % |
| 10 | `unit_not_millimetre_or_unresolved.unit_status_not_millimetre` | 83 | 0.9 % | 1.1 % |
| 11 | `no_usable_extension_line_pair.terminations_missing` | 76 | 0.8 % | 1.3 % |
| 12 | `not_corroborated.agrees_at_none` | 73 | 0.8 % | 1.8 % |
| 13 | `not_corroborated.agrees_at_another_declaration` | 57 | 0.6 % | 1.4 % |
| 14 | `no_resolved_view.view_key_missing` | 40 | 0.4 % | 0.6 % |
| 15 | `not_in_qualified_chain.corroborated_but_not_production_supported` | 20 | 0.2 % | 0.7 % |
| 16 | `not_in_qualified_chain.duplicate_extent_of_qualified_chain` | 7 | 0.1 % | 0.2 % |
| 17 | `no_usable_extension_line_pair.degenerate_pair` | 2 | 0.0 % | 0.0 % |

`one_end_only` and `pair_not_parallel` occur 0 times; `no_explicit_declared_scale`
occurs 0 times because every linear row with a non-explicit scale in this corpus also
fails the earlier unit or view stage. Sum of the ranked sub-reasons = 9,430 =
9,683 − 253 (the final stage).

**Top three sub-reasons:** 2,293 `not_a_linear_dimension`; 1,753 arrow/tick terminators
with no extension-line pair; 1,430 corroborated readings with no parallel overall
dimension.

### Step 3 — are the two largest losses structural or accidental?

Persisted, value-free characteristics of the two largest single sub-reasons:

| Characteristic | Not a linear dimension (2,293) | Arrow/tick only (1,753) |
|---|---:|---:|
| Orientation H / V | 1,557 / 736 | 941 / 812 |
| Page role drawing / schedule-or-notes | 2,169 / 124 | 1,750 / 3 |
| Sole in view / shared / no view key | 24 / 2,142 / 127 | 30 / 1,723 / 0 |
| View dimension count 3 / 4-5 / 6-10 / over 10 / n.a. | 75 / 71 / 81 / 1,939 / 127 | 153 / 110 / 303 / 1,187 / 0 |
| Persisted view class plan / detail / general / none | 21 / 83 / 16 / 2,173 | 36 / 518 / 69 / 1,130 |
| Page also has corroborated readings (yes / no) | 885 / 1,408 | 1,629 / 124 |
| Row geometry present (yes / missing) | 0 / 2,293 | 1,753 / 1,753 |

Reading: the 2,293 are numeric annotations that never received dimension geometry at all
(0 of 2,293 have persisted boundaries and a dimension line; 2,173 of 2,293 are not in a
persisted plan/detail/general view). They are dominated by dense views (over 10
annotations: 1,939) and often sit on pages with no corroborated reading (1,408). That is
consistent with "these are not dimensions" (structural), not with a selector that dropped
a drawn dimension. The 1,753 arrow/tick cases are the opposite: every one has the
selected boundaries and dimension line persisted, 1,629 of 1,753 are on pages that
already have corroborated readings, and 1,723 of 1,753 share their view with other
annotations. They are spread over plan (36), detail (518) and general (69) views (1,130
have no persisted view class), so the natural reading is an extractor/terminator-
convention limitation (accidental), though that is a correlate, not an adjudication.

The phase asks for the top three single sub-reasons; the third, `no_parallel_overall_
dimension` (1,430), is a chain-construction loss: 1,430 corroborated readings form a
contiguous run but no parallel overall dimension spans it.

### Step 5 — recall ceiling (counterfactual, upper bound only)

The largest sub-reason whose rows prove geometry is present is
`arrow_only_no_extension_line` (1,753 annotations, geometry available 1,753 in persisted
rows). If every one became corroborated and chain-eligible with its persisted selected
boundaries:

- qualified chains 73 → **83** (+10); 10 chains contain a rescued member;
- 32 rescued readings become members of a qualified chain;
- R-I1 duplicate-extent groups: **2 joinable**, 214 duplicate extent without a persisted
  footprint, 1,537 not duplicated.

This is an **upper bound, not an estimate**. It assumes the terminator convention can be
accepted, that the persisted selected extent is the right one, and that a geometry replay
equals the production pipeline. It is not a claim that any rescued reading is correct.

### Separation paragraph (step 6)

Of 9,683 persisted dimension annotations, **253 (2.6 %) reach a qualified R-J1 chain**, in
73 chains. The biggest loss is **2,293 annotations that are not linear dimensions at
all**; among actual printed dimensions, the biggest loss is **1,753 readings whose
persisted terminators are a tick or a single extension line while their dimension
geometry is present**. What is not established: the structural-versus-accidental share
beyond the persisted correlates above, whether any rescued reading would be correct, and
whether the 1,753 arrow/tick readings are real dimensions or drafting artefacts. The
single question that would most change the next step is: *are the 1,753 tick-terminated
readings real dimensions whose drawn span is already correctly selected?* A second
question is whether the 1,430 "run with no parallel overall" readings are mostly detail
dimensions that legitimately have no overall. No build is recommended.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Census | `python snapshots\ev1\tools\ev6a_checkability_funnel.py census --inventory snapshots\ev0\inventory.json --locator %TEMP%\kilo\ev6a\locator.json --out snapshots\ev1\results_6a.json` | 9,683 annotations; stages 2,293 / 1,178 / 338 / 0 / 1,831 / 1,110 / 2,680 / 253; 73 qualified chains; privacy 34 strings, 0 suspicious |
| Unit tests | `python -m pytest snapshots\ev1\tools\test_ev6a_checkability_funnel.py -q` | 20 passed |
| Reconciliation | test and direct read of `results_6a.json` | sum of stage counts = 9,683; every family's stage counts equal the total per stage; sum of sub-reasons = 9,430 = 9,683 − 253 |
| Privacy | embedded in the census (EV-2C scanner) | 0 percent figures, 0 file-like, 0 numeric-only, 0 dimension-like, 0 too-long, 0 suspicious |
| Private locator | `Test-Path %TEMP%\kilo\ev6a\locator.json` | exists (9,417 bytes, 20 records); written and not opened |
| Scope | `git status --short` | only `docs/deepseek/QUEUE.md`, `snapshots/ev1/results_6a.json`, the tool and the test |

## 5. Not verified / limitations / assumptions

- No human opened or adjudicated any annotation in this session. The
  "largest accidental sub-reason" is chosen by a persisted-evidence rule (geometry
  present and the page also has corroborated readings), not by review.
- The unit and view stages use the production constants and field tests directly,
  because no standalone production helper exposes those two gates separately from the
  whole reading gate. The chain stage uses `ev2a.build_chains` for membership and its
  own grouping helpers only to attribute a per-reading reason; 0 readings fell through
  to the catch-all reason in this corpus.
- The funnel's final stage is **R-J1 chain membership**. It does not count R-I1
  duplicate-extent groups as checkable (7 duplicate-extent readings are published at
  `not_in_qualified_chain.duplicate_extent_of_qualified_chain`) and it does not apply
  R-J7's additional gate (`plausible_geometry_count = 1`, `geometry_stable = true`), so
  R-J7's reach is a subset of the 253 chain members.
- Chain membership is a read-only replay of the production grouping
  (`ev2a.build_chains` and its helpers), not the production query. The EV reading gate
  additionally requires two terminations and a plausible dimension line; on this corpus
  0 corroborated readings failed that gate, so the chain population equals the
  production-supported population here. That equality is corpus-specific.
- **Premise correction in stage 6.** The phase describes `not_corroborated` as "ends
  present but reading does not agree with its declared scale" and asks for EV-4B's three
  buckets. The persisted data is more specific: of the 1,110 readings, 705 agree
  numerically with the declared scale but fail the independent-extent gate
  (`not_independently_established`), 310 are `contradicted`, and 95
  `not_independently_established` readings do not agree with the declared scale. A
  fourth sub-reason
  (`agrees_at_declared_not_independently_established`, 705) was therefore published
  alongside the three requested buckets (57 agree at another declaration, 275
  view-mixed, 73 agree at none). Without it the stage would have dropped 705 readings.
  This is a data-forced addition, disclosed here rather than hidden.
- `view_mixed` is defined as: the reading agrees at no declaration and another reading
  of the same persisted view and scale does agree with the declared scale. It is an
  overlay, not a claim about the drawing.
- The persisted view class has values `plan`, `detail`, `general` (and absent), not
  `section` or `elevation`; the phase's "detail/section/plan/elevation" is therefore
  reported as the persisted label class only.
- The counterfactual uses the persisted **selected boundaries**, which EV-2A/EV-2D
  showed can be value-influenced in one family; the upper bound is conditional on them.
- Percentages are rounded from integer parts-per-million in the published file; the
  authoritative values are the counts.
- The 20 locator boxes and page locations are private and were not rendered, opened or
  inspected; no drawing text, title, file name, identifier or printed value was printed
  in this session.

## 6. Engineering-claim audit

This phase makes no user-visible or report-statement claim inside the product. Every
published number rests on stored rows:

| Claim | Stored evidence |
|---|---|
| S1 2,293 | `dimension_annotations.annotation_kind` is `unclassified_numeric_annotation` (2,293), never `linear_dimension` |
| S2 1,178 | `unit_status = unresolved` (1,095) or a status outside the production millimetre set (83); printed unit checked |
| S3 338 | `view_assignment` in the production unresolved set or empty `view_key` |
| S4 0 | `view_scale_status != explicit` after earlier stages |
| S5 1,831 | `termination_json.ends` through `ev2d.ends_extent_with_reason` (arrow/tick 1,753, missing 76, zero span 2) |
| S6 1,110 and its four buckets | `evidence_json.measurement_corroboration.status` plus the printed value compared to the declared and other persisted scale declarations (the only value comparison) |
| S7 2,680 and its reasons | `ev2a.build_chains` over corroborated, production-supported readings; same-helper replay for per-reading reasons |
| S8 253 / 73 chains | chain membership over persisted boundaries, dimension lines, scales and extents |
| Step-3 characteristics | `orientation`, `evidence_json.page_role`, `evidence_json.view.scope_kind`, per-view annotation counts, page corroboration presence, persisted boundary/line presence |
| Step-5 ceiling | same geometry, rebuilt with the rescued readings; labelled upper bound |

The only value-dependent stage is corroboration, as the phase permits. Nothing is
inferred from processor text, OCR, models or external services.

## 7. Documentation updated

None, beyond this report and the queue cell. The phase is measurement-only: no behaviour,
command, architecture, version or requirement changed, so no line is added to
`CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md` or `ARCHITECTURE.md`. Queue anchor:
`docs/deepseek/QUEUE.md` → the `EV-6A` `Status` cell.

## 8. Version/schema changes and pinned tests updated

None. No version string (`CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `ASSISTANT_VERSION`, `DIMENSION_CHAIN_MEMBER_
VERSION`, …) changed, no schema change, no production code changed, and no pinned test
assertion needed updating.

## 9. Observations and risks

- The dimension checks' reach is genuinely small on these sets: 2.6 % of annotations are
  in a qualified chain, and even the generous counterfactual for the largest recoverable
  loss adds 10 chains. The largest single loss is not a lost dimension but numbers the
  engine correctly never treated as dimensions.
- The stage-6 composition is the most important correction: most "not corroborated"
  readings agree numerically with their declared scale and fail independence, not
  arithmetic. A future coverage phase that treats `not_corroborated` as "wrong number"
  would be measuring the wrong thing.
- All 338 `no_resolved_view` losses are in one family (bench-wcu), so that stage is a
  family-specific view-assignment limitation, not a general one.
- Arrow/tick terminators are widespread (1,753 readings, 941 horizontal / 812 vertical)
  across plan, detail and general views. Whether accepting architectural ticks is
  engineering-safe is a question for a reviewer, not for this measurement; accepting
  them could also accept a stroke endpoint that is not the true extension point.
- The 20-row private locator is available for the reviewer to open in the source PDFs.
- Any later phase that raises coverage must keep the owner's evidence rule: no
  dimension claim without stored source evidence, and the printed value is never
  authority for the physical comparison.

## 10. Confirmation

No production data, installed application or installed database was opened, modified,
migrated, backed up or reindexed. The held-out family was excluded entirely: not copied,
indexed, opened, counted or named. No network call, provider
request, OCR inference or model ran. No installer was built, installed or validated; no
`build_release.ps1` ran. Nothing was committed, staged, pushed or tagged. The working
tree contains only the four intended paths. No other queue entry was started, and no
queue status other than EV-6A's was edited.

VERDICT: PASS WITH DEFECTS (stage 6's phase premise needed one extra, data-forced
sub-reason: 705 readings agree numerically with the declared scale but fail the
independent-extent gate; disclosed in headings 3 and 5) — self-acceptance only, not
independent review.
