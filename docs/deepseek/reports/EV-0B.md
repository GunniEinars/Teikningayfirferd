# EV-0B — Printed-identity census and yield-gap synthesis (read-only, counts only)

## 1. Phase and goal

Count, per real native family and per printed-identity class, how many distinct printed identities occur on one sheet and on two or more sheets, how many of the multi-sheet identities carry a printed value on at least two of those sheets, how many are already covered by the current comparison/finding projection, and why the remainder is not covered — then synthesise the yield gap.

## 2. Files changed and files deliberately left untouched

Added (the only allowed new files):

| Path | Reason |
|---|---|
| `snapshots/ev0/tools/identity_census.py` | Read-only census tool. Reuses the engine's own read-only detectors for levels, opening schedules and foundation pads; parses persisted annotation/chain evidence and a small explicit property regex vocabulary. Opens every family database with `file:...?mode=ro` + `PRAGMA query_only`. |
| `snapshots/ev0/tools/test_identity_census.py` | One pytest on a production-schema synthetic database in `tmp_path`: class counts, current-comparison coverage, and a failed write on the read-only connection. |
| `snapshots/ev0/census.json` | Counts, class names and engine reason codes only. No drawing text, drawing number, title, project/client name or file name. |
| `docs/deepseek/reports/EV-0B.md` | This report (report + census synthesis). |

Edited: `docs/deepseek/QUEUE.md`, the EV-0B Status cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`).

Deliberately untouched: all production Python/Rust/TypeScript source, all tests under `bim_review_engine/tests` and `desktop/`, `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`, existing `snapshots/**` evidence (including `inventory.json` and the EV-0A tool/test), `dist/`, USB/installers, the installed 0.9.7 application and `%LOCALAPPDATA%\Teikningayfirferd`, and the held-out family (not opened, indexed, counted or named). No family database was migrated or written.

## 3. Behaviour

None: measurement only. No user-visible behaviour, API, schema, rule, version or UI string changed. The product still returns exactly what it returned before; this phase only measures what it can yield.

### Census findings

Scope: 10 censusable families (7 corpus families with native pages, `set-a`, `set-b`, `bench-wcu`). 11 corpus families with 0 native pages are excluded and listed once as `raster_only: not censusable natively`; 8 non-indexed benchmark/working-copy entries are listed as skipped. No OCR was run.

**Class table.** "Single" = identity on exactly one sheet; "multi" = on ≥ 2 sheets; "value2" = a printed value on ≥ 2 of those sheets; "comparable" = comparable in principle; "compared" = covered by a current comparison/finding. Families with no identity of a class are omitted (their zeros are in `census.json`, not treated as findings).

| family | class | single | multi | value2 | comparable | compared |
|---|---|---|---:|---:|---:|---:|---:|
| set-a | element mark | 3 | 1 | 1 | 1 | 0 |
| set-b | element mark | 5 | 3 | 3 | 3 | 3 |
| case-USK24030047 | element mark | 1 | 0 | 0 | 0 | 0 |
| bench-wcu | element mark | 1 | 0 | 0 | 0 | 0 |
| case-USK23070155 | opening schedule mark | — | 11 | — | 11 | 0 (128 checks) |
| set-a | foundation pad type mark | — | 2 | — | 2 | 0 (34 checks) |
| case-USK23070155 | named level | 1 | 7 | 7 | 7 | 1 (4 checks) |
| set-a | printed property statement | 3 | 5 | 5 | 5 | 0 |
| set-b | printed property statement | 2 | 5 | 5 | 5 | 0 |
| case-USK23070155 | printed property statement | 1 | 2 | 2 | 2 | 0 |
| set-a | drawing reference | 36 | 72 | — | 51 | 0 |
| set-b | drawing reference | 5 | 31 | — | 30 | 0 |
| bench-wcu | drawing reference | 7 | 4 | — | 3 | 0 |
| case-USK23020107 | drawing reference | 5 | 4 | — | 1 | 0 |
| case-USK24030047 | drawing reference | 12 | 0 | 0 | 0 | 0 |
| set-b | grid-axis-span subject (extra class) | 0 | 10 | 10 | 10 | 5 |
| **total** | **element mark** | **10** | **4** | **4** | **4** | **3** |
| **total** | **opening schedule mark** | — | **11** | — | **11** | **0 (128 checks)** |
| **total** | **foundation pad type mark** | — | **2** | — | **2** | **0 (34 checks)** |
| **total** | **named level** | **1** | **7** | **7** | **7** | **1 (4 checks)** |
| **total** | **printed property statement** | **9** | **12** | **12** | **12** | **0** |
| **total** | **drawing reference** | **65** | **111** | — | **85** | **0** |
| **total** | **grid-axis-span subject** | **0** | **10** | **10** | **10** | **5** |

Per-family numeric detail, all withheld/refusal reason counts and the engine's own comparison refusal reasons are in `snapshots/ev0/census.json`. The property vocabulary is `concrete_class`, `steel_grade`, `fire_rating`, `concrete_cover`, `insulation_thickness` (patterns recorded with the census).

**Current projection actually measured.** 43 current comparison records and 38 current findings across the 10 families (current = the latest V1 comparison container only when its persisted pass report is `completed`; findings whose `last_seen_detection_id` is the latest detection pass). All 43 comparisons are equal; 0 different, 0 incompatible. By kind/property: 12 level, 8 concrete cover, 2 cross-section width, 2 cross-section depth (`set-a`); 12 marked-element extent, 5 grid span, 1 member transverse extent (`set-b`); 1 duplicate-submission layout correspondence (`case-USK23070155`). The 38 findings are dominated by documentary rules: 25 R-D1, 9 R-E1, 1 R-E2, 1 R-H1, 1 R-I1, 1 R-J6.

**YIELD GAP per class** (comparable in principle minus compared today):

| class | comparable | compared today | yield gap | dominant reason |
|---|---:|---:|---:|---|
| element marks | 4 | 3 | 1 | 1 admitted multi-sheet mark in `set-a` has no current comparison (no persisted geometric subject); `set-b` is fully covered (3/3) |
| opening schedule marks | 11 | 0 | 11 | 128 completed checks exist; only differences persist as findings. Consistent checks are not persisted per identity, so the gap is mostly a persistence/reporting gap, not a missing rule |
| foundation pad type marks | 2 | 0 | 2 | 34 completed type-vs-occurrence checks; 0 differences, so no finding and no per-identity comparison row |
| named levels | 7 | 1 | 6 | 4 completed checks, 1 persisted R-J6 inquiry; consistent level checks are not persisted per identity |
| printed property statements | 12 | 0 | 12 | **not implemented**: the engine compares only tagged levels and concrete cover; 11 of 12 comparable statement identities have no comparison path (concrete class, steel grade, fire rating, insulation). The 1 concrete-cover identity is comparable but prevented by a project-identity conflict in `set-b` |
| drawing references | 85 | 0 | 85 | navigation-only class: no comparison writer. 1,376 occurrences resolve uniquely, 612 targets absent, 13 ambiguous |
| grid-axis-span subjects | 10 | 5 | 5 | 5 admitted multi-sheet span identities are not covered by the 5 grid comparisons (direction/axis-pair coverage) |

**Largest gap.** By identity count the largest gap is drawing references (85) — but that class is navigation evidence, not a value comparison, and its "gap" is by design. By engineering value the largest genuine gap is **printed property statements (12 comparable identities, 0 compared)**, because the printed value *is* extracted into a property statement but no comparison path exists for 11 of the 12; the remaining 1 is blocked by project-identity authority. The second is **named levels (6)**, which is a persistence/reporting gap rather than a missing capability. Element marks show the smallest gap (1) — that path is largely implemented; its bottleneck is subject association, not the comparator.

**Subject association is the binding constraint.** Across the 10 families, 4,240 supported annotation observations carry no printed element mark, 2,112 are `ambiguous`, 702 are `refused`, 13 `partial`, 2,529 `observed`; 9 observations have an ambiguous competing printed mark and 1 is `not_overall`. In `set-a`, 301 of 304 related page pairs have no qualified subject on at least one side (284 both pages, 17 one page). The engine's own persisted reasons are those codes; no category was invented.

**Answer to the phase's explicit question.** On these sets the product does execute real dimension comparisons (43 current comparisons, 162 schedule/table completed checks, 4 level checks) but every current comparison is an equality, and most are **type-level or project-property** claims, not physical-instance dimension checks. The 38 current findings are overwhelmingly documentary (35 of 38 are reference/document-completeness rules). One real cross-document dimension equality (a duplicate-submission pair) is admitted. Therefore: it can find *some* cross-drawing dimension agreements and any admitted different value would become an advisory inquiry, but on this evidence it is realistically **package QA plus printed-identity checks**, not yet a reliable cross-drawing dimension-error detector. Whether it would find injected dimension errors at a useful rate is **cannot tell from this census**: no real set produced a genuine different-value cross-drawing dimension. That is exactly what the EV-1B mutation harness would measure.

**Recommended order of the next capability candidates:**

1. **Reviewer-confirmed links (P5)** — `evidence-backed`: 85 comparable multi-sheet reference identities and 1,376 unique resolutions, with 0 comparison writer. Caveat: a link is navigation evidence, never a subject identity; confirmation-first only.
2. **Properties/tables (P2)** — `evidence-backed`: 12 comparable property-statement identities, 21 total, 0 compared; 11 have no engine comparison path. Mostly documentary/type-level value, not a dimension-error detector.
3. **Change control between issues (P4)** — `evidence-backed but small`: EV-0A found 1 identifier with multiple revisions, 8 shared identifiers in one family and 1 in the benchmark; the duplicate-submission path already admits 1 real equality. The volume is small in this corpus.
4. **Register (P1)** — `bet`: 0 strict register pages on any set; 2 structural table-like candidates (`set-a`, `bench-wcu`) that are not confirmed registers. The census does not support it.
5. **Generalised dimension-error detection** — `evidence-backed` as the largest *value* gap but not a standalone next step: it depends on the subject-association layer (element-mark gap 1, grid gap 5, levels gap 6, properties no path) and needs EV-1B to measure recall/noise. Do not treat this census as proof that real dimension defects would be found.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Census unit test | `python -m pytest snapshots/ev0/tools/test_identity_census.py -q` | 1 passed (synthetic production-schema DB: counts, coverage, read-only write refusal) |
| Census run, all native families | `python snapshots/ev0/tools/identity_census.py --inventory snapshots/ev0/inventory.json --out snapshots/ev0/census.json` | 10 families censused, 11 raster-only listed, 8 non-indexed skipped; totals: 43 current comparisons, 38 current findings |
| Census JSON loads | `python -c "import json; json.load(...)"` (performed by the summary check) | Valid JSON, 2,189 lines |
| Privacy scan | check for space-containing string values in `census.json` | Only this tool's own note/definition/status strings; no drawing text |
| Read-only DB contract | `Database.open_readonly` used by the tool and asserted in the unit test | `mode=ro` + `PRAGMA query_only`; a write attempt raises `sqlite3.OperationalError` |
| Detector reuse | engine `detect_level_consistency`, `detect_opening_schedule`, `detect_foundation_pads` called read-only | Counts match the engine's persisted evidence (for example 128 opening occurrences, 34 pad checks, 4 level checks) |

No full Python suite, desktop suite or Rust suite was run: this phase changes no production source and the manual forbids the full suite in one process. The production bridge was not invoked.

## 5. Not verified / limitations / assumptions

- **Non-blind evaluation.** These are the already known corpus families and sets; no untouched real professional family exists on this host. Counts describe known data only.
- **Native only.** 11 corpus families (307 pages) are raster-only and were not censused; their zeros are not reported as findings. No OCR was authorized or run.
- **Property statements use my own regex vocabulary.** The vocabulary is explicit and listed in `census.json`; it is a measurement instrument, not an engine rule. A different vocabulary would change those counts. It reads native `text_spans` only.
- **`compared_today` can undercount classes whose consistent checks are not persisted.** For schedule/table marks and levels, the engine currently persists only differences (findings), so I separately report `completed_checks_today` by re-running the engine's read-only detector. The two numbers must not be added.
- **Reason attribution.** Where the engine has no per-identity reason (admitted multi-sheet identities that simply have no current comparison), the reason comes from the identity's own persisted evidence stage or is stated as `not_persisted_per_identity` / `navigation_only_no_comparison_writer`. Pair-scoped engine reasons from the persisted comparison report are reported separately in `comparison_reasons`; they are not per-identity reasons.
- **Identity units.** Element/component identities use the engine's own `subject_identifier`; chain-derived element marks use `TYPELEVEL:<mark>`. A leader-bound component identity is view-scoped. A mark appearing in different identity forms (for example a chain mark and an equal annotation mark with a different prefix) is not merged beyond the engine's own normalization.
- **Register.** Per EV-0A there is no strict register page; the 1 table-like candidate in `set-a` and 1 in `bench-wcu` are recorded as candidates only. Their text was never read or printed.
- **Held-out family.** Excluded entirely; not opened, indexed or counted.
- **No mutation.** This census cannot tell how many *injected* dimension errors the engine would find; it measures only what already exists and what is already compared.
- **Disclosed verification incident (privacy).** While validating assumptions I ran a throwaway read-only probe outside the repository whose output printed up to 12-character prefixes of element/property identifiers from the disposable EV-0A databases (for example category words of column-type/cover/level subjects). No drawing numbers, titles, file names, project/client names or page content were printed, no held-out family was touched, and the probe files were deleted immediately. This is a deviation from the phase's counts-only privacy rule for tool output; `census.json` itself was re-checked and contains only counts, class names and engine reason codes.

## 6. Engineering-claim audit

| Statement in this report | Stored evidence it rests on |
|---|---|
| "N distinct printed identities on N sheets" | Persisted `dimension_annotations` evidence (`mark_association`, `geometric_subject`), `dimension_chains`, `references`, `text_spans` regex matches, and the engines's read-only level/opening/foundation detectors over the same database. Counts only; no identity is written to `census.json`. |
| "X current comparisons / Y current findings" | `visual_comparisons` rows in the latest completed V1 comparison container and `findings` rows whose `last_seen_detection_id` equals the latest `detection_runs` row (the review contract's own currentness rule). |
| "YIELD GAP = comparable − compared" | Arithmetic over the two counted values; no engineering claim. |
| "subject association is the binding constraint" | Persisted annotation statuses and association/refusal statuses; persisted `related_page_pairs_without_subject_by_reason` in the comparison event; no interpretation of drawing content. |
| "no engine comparison path for concrete class / steel grade / fire rating / insulation" | `project_property_consistency.py` admits only `level` and `concrete_cover`; the census found 0 current comparisons for the other vocabulary properties. |
| "register not evidence-backed" | EV-0A strict register-like page count 0; 2 structural table-like candidates; this census did not read their text. |

No new comparison, finding, subject, authority tier, schema row or review decision was created by this phase.

## 7. Documentation updated

None. This phase changes no behaviour and permits only the tool, its test, `census.json` and this report. No `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line was added because there is no behaviour change; the detail lives here. No version constant changed.

## 8. Version/schema changes and pinned tests updated

None. No schema, migration, version constant or pinned test string changed. The family databases are the production v18 schema created by EV-0A; they were opened read-only and not migrated.

## 9. Observations and risks

- **The census says the engineering bottleneck is subject identity, not the comparator.** 4,240 supported annotations without a printed element mark, 2,112 ambiguous and 702 refused observations dwarf the 43 current comparisons.
- **Persisted currentness undercounts consistent schedule/level checks.** For example `set-a` has 34 completed foundation-pad checks and `case-USK23070155` 128 completed opening checks, but no per-identity comparison row exists for a consistent check; only differences become findings. Any future "coverage" claim must use `completed_checks_today`, not `compared_today`.
- **The property class is an unlocked, value-bearing identity family.** 12 comparable printed-property identities exist and only 1 (concrete cover) has an engine path; this is a candidate with real coverage, but it is a declaration check, not a dimension-error detector.
- **References are the largest identity class (176 distinct, 111 multi-sheet) but are navigation-only.** 1,376 unique resolutions and 612 absent targets are a strong package-QA signal; they must not be promoted to subject identity or engineering comparison.
- **One family has a project-identity conflict** (`set-b`: 4 conflicting project identities, 40/44 pages scoped) that prevented its concrete-cover property comparisons; this is a real coverage limitation already persisted by the engine.
- **Privacy incident** disclosed in §5: a throwaway probe printed short identifier prefixes. It is the only privacy deviation; the deliverable is counts-only.
- **Disposable data ownership.** All databases and copies are under `%TEMP%\kilo\ev0\` and are not release evidence; cleanup may delete them.
- Nothing outside scope was changed. The dirty working tree was preserved (no reset, checkout, stash, clean or delete), and only the EV-0B status cell was edited in the queue.

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up. The held-out family was excluded entirely (not opened, indexed, counted or named). No network call, provider request, OCR inference or model ran. No installer was built, installed or validated; no push, tag, commit or stage occurred. No other queue entry was started, no status other than EV-0B's was edited, and no `ACCEPTED`/`READY` status was set.

VERDICT: PASS WITH DEFECTS (privacy: a throwaway read-only probe printed up to 12-character identifier prefixes; no drawing numbers, titles, file names, project/client names or page content; probe deleted; deliverable `census.json` re-checked as counts-only) — self-acceptance only, not independent review.
