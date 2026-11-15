# EV-14A — Independent adversarial review of the engine changes since 0.9.7

## 1. Phase and goal

Read-only, non-author adversarial review of the decision-affecting engine diff
`git diff 943586d..HEAD -- bim_review_engine/bim_engine` (29 files, +7,105 / −54)
to find, reproduce and rank defects before the authorised 0.10.0 release review,
without fixing anything.

## 2. Files changed and files deliberately left untouched

Changed (allowed only):

* `bim_review_engine/tests/test_ev14a_review_probes.py` — new. Sixteen probes:
  two confirmed defects asserted as strict `xfail` (so the suite is green and the
  marker fails when the defect is fixed) and fourteen passing regressions for
  claims that were attacked and held.
* `docs/deepseek/reports/EV-14A.md` — this report.
* `docs/deepseek/QUEUE.md` — the EV-14A status cell only (IN_PROGRESS → AWAITING_REVIEW).
* `CHANGELOG.md` — one entry, anchored before `## EV-13B-R`.

Deliberately untouched: every production source file, every existing test and
fixture, all version constants, schema DDL, `AGENTS.md`, `ARCHITECTURE.md`,
`TESTING.md`, `RELEASING.md`, `README.md`, `snapshots/`, `dist/`, installed
applications and `%LOCALAPPDATA%\Teikningayfirferd`. Nothing was staged,
committed, pushed or tagged.

## 3. Behaviour

None: measurement only. No production code, message, version or schema changed.
The only repository behaviour change is the new test file and the documentation
entries.

## 4. Verified

Baseline before adding the probe file (the phase's mandated set; this tree has no
`tests/test_ev9a_*.py`, so the four files that exist were run):

```
python -m pytest tests/test_ev9e_identity_scope.py tests/test_ev9f_identity_guard.py \
  tests/test_ev3c_chain_member_rule.py tests/test_review_carry.py -q
→ 62 passed in 18.05s
```

After adding the probe file:

```
python -m pytest tests/test_ev9e_identity_scope.py tests/test_ev9f_identity_guard.py \
  tests/test_ev3c_chain_member_rule.py tests/test_review_carry.py \
  tests/test_ev14a_review_probes.py -q
→ 76 passed, 2 xfailed in 21.70s

python -m pytest tests/test_ev14a_review_probes.py -q
→ 14 passed, 2 xfailed in 3.61s

python -m pytest tests/test_ev11a_rd1_typo_gate.py tests/test_references.py -q
→ 29 passed in 1.32s
```

The two strict xfails fail for exactly the claimed reasons (checked with
`--runxfail`): the same wildcard page pair appears in 2 R-E1 findings, and a
1000-vs-900 duplicate-extent pair with only the overall's 900 mm alternative is
`nested_extent_relation` with `conflicting_groups == 0`.

Synthetic probes under `%TEMP%\kilo\EV-14A\` (counts only, not committed):

* **R-J7 fuzz:** 220 rows in the committed test plus 400 exploratory rows (fixed
  seed 14) with malformed `termination_json` (`ends` missing/one-element/empty/
  non-list/junk, non-numeric and NaN/∞ coordinates, zero/negative spans, missing
  keys), malformed `evidence_json` and bad scale/unit values → **0 exceptions**.
* **Determinism:** all 17 rules evaluated twice with `identities`, `refs`,
  `markers` and `run_pages` shuffled → identical candidate fingerprints and
  identical evaluation sets (scope, outcome, examined, applicable) for every rule.
* **Legacy rows:** every rule evaluated with `identity_guard` and
  `set_identity_scope` stripped from `evidence_json` and the project fields
  deleted → **0 exceptions**; both project maps empty (no scoping, recall kept).
* **Guard cost and inertness:** one 50-page synthetic set — `read_document`
  called **once per complete set**, 0 further calls from detect or coverage;
  annotate-only 0.098 s for 50 pages (≈0.002 s/page); whole index 0.505 s.
  Import graph: `import bim_engine` and `import bim_engine.rules` do **not**
  import `bim_engine.titleblock_shadow`; `bim_engine.detection` and
  `bim_engine.indexing` do, through `identity_guard` (the only intentional user).
* **Guard legitimate and project-shaped numbers:** a multi-page file whose every
  page really prints `A-101` and whose own labelled number cell confirms it →
  **0 rejections** (the constant is legitimate and must not be silenced); a sheet
  number equal to the printed project number (`77031`) on every page → 4
  `per_file_constant` rejections and one truthful coverage limitation stating
  that the read number was not used as a sheet number. The first is
  `test_legitimate_confirmed_per_file_number_is_not_silenced`; the second was a
  probe (no test added).
* **Re-queue:** a run whose `index_states.rule_version` is `2.9.21` re-queues
  4/4 pages under `2.9.22`; a second run in the same database stays at 0 pending
  and its `index_states` rows are byte-identical after the other run is indexed.
* **Storage backup:** old (v17) database → exactly one verified backup and
  `migrated_from_version == 17`; second open writes none; five backup creations
  retain 3; a v99 database is refused with no backup; the post-lock loser path
  returns `(None, None)` and the file stays at v18; a read-only file refuses
  before the DDL and stays at v17 (the successful pre-DDL backup remains).
  The backup code contains no DDL; `SCHEMA_VERSION` stays 18.
* **R-D1 gate (predicate-level before/after count on synthetic prefixes):** old
  predicate 4 near-matches `{21001, A500, BQ, R}` → new predicate 2
  `{21013 (adjacent transposition), 21001}`. The gate removes the short/4-character
  false classes and adds the transposition that the phase's own real typo needs.
* **Identity readers:** every reader listed in §9 was checked. All pairing
  decisions (detection context, reconcile, view references, native comparison,
  grid correspondence, drawing-set review, bulk document roles, duplicate
  submission, coverage) use the effective view or `guard_reason`; the raw readers
  are labels/metadata or the documented `project_property_consistency` exception.
* **Review state:** grep for writes to `findings` / `review_events` /
  `review_status` finds only `findings_store` (detection upsert),
  `review_mutation` (the existing review path) and `visual_store` (the existing
  visual path). The new modules write no review state; `identity_guard` writes
  only `drawing_identities.evidence_json`.

## 5. Not verified / limitations / assumptions

* Synthetic data only. The **frequency** of F1 and F2 on real drawing sets is
  not measured; the review proves they are constructible from ordinary persisted
  evidence, not that they occur often.
* Two-process migration concurrency was exercised at the post-lock function
  boundary (`_prepare_migration_backup` after another process committed), not
  with two OS processes racing.
* The read-only-file backup attack was a probe, not a test (platform-dependent);
  no full-disk simulation was attempted.
* A changed-file re-index with a genuinely changed title block was not run; the
  withdrawal/restore path was exercised through `mark_pending`/`mark_indexed`.
* No native GUI, PDF, contract, assistant or desktop surface was exercised
  (EV-14B/EV-14C). No OCR interpreter, provider or network was used.
* The fuzz covers malformed shapes, not every possible JSON structure; a
  non-raising wrong classification remains possible.
* The phase names `tests/test_ev9a_*.py`; no such file exists in this tree.
  The four existing mandated files were run instead.

## 6. Engineering-claim audit

No new user-visible or report statement was added (no production change): **none
for implementation claims**. The review's claims and their stored evidence:

| Claim | Evidence |
|---|---|
| F1 duplicate wildcard pair | `test_f1_re1_wildcard_pair_is_reported_once`, synthetic `drawing_identities` + R-E1 findings |
| F2 inverted nested-relation evidence | `test_f2_ri1_nested_relation_needs_the_member_alternative`, synthetic `dimension_annotations` rows |
| R-J7 tolerates malformed rows | `test_rj7_fuzz_malformed_rows_do_not_raise` (220 rows, seed 14) |
| Rules deterministic | `test_rules_are_deterministic_under_shuffled_rows` (17 rules) |
| Legacy rows degrade | `test_all_rules_degrade_on_legacy_rows` (17 rules) |
| Guard one whole-set read, inert | `test_shadow_guard_runs_once_per_complete_set`, `test_shadow_module_is_not_imported_by_the_package_or_rules` |
| Guard withdraw/restore | `test_guard_withdrawn_on_partial_and_restored_on_complete` |
| Legitimate constant kept | `test_legitimate_confirmed_per_file_number_is_not_silenced` |
| Re-queue scoped to its run | `test_requeue_of_an_old_index_version_is_scoped_to_its_own_run` |
| Backup lifecycle | `test_migration_backup_lifecycle`, `test_newer_schema_is_refused_and_not_backed_up`, `test_loser_of_the_migration_lock_applies_nothing` |
| References survive suppression | `test_reference_extraction_normal_forms_still_work` |
| R-I1 conflict without alternatives | `test_ri1_same_extent_without_alternatives_is_a_conflict` |
| Real duplicate inside one project | `test_re1_duplicate_inside_one_project_still_reported` |

## 7. Documentation updated

* `CHANGELOG.md` — new section `## EV-14A - INDEPENDENT ENGINE RELEASE REVIEW …`,
  anchored immediately before `## EV-13B-R - REVIEW AND RELEASE DECISION`.
* `docs/deepseek/QUEUE.md` — EV-14A status cell only.

No other documentation was edited, per the phase's anchored-edit limit.

## 8. Version/schema changes and pinned tests updated

None. `INDEX_RULE_VERSION` 2.9.22, `SCHEMA_VERSION` 18,
`RULE_SET_VERSION` 3.19.1, `IDENTITY_GUARD_VERSION` 1.0.0,
`TITLEBLOCK_SHADOW_VERSION` 1.2.2, `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.1 and
`DUPLICATE_DIMENSION_VERSION` 1.2.0 are unchanged. No pinned assertion or Phase
5H/5I registry hash was touched.

## 9. Observations and risks

* **O1 — accepted R-H1 trade-off, not a defect.** EV-9E-R1 deliberately keeps
  pages with no project/discipline reading in their own scope because a wildcard
  variant added 10 inquiries on 26 real roots. The residual cost is reproducible:
  with 4 ARK + 4 RAF pages and 2 pages whose discipline is unread, R-H1 produces
  one inquiry in scope `|discipline:?` on a page whose structure matches the set.
  Recorded as the known cost of that decision; no test asserts the undesired
  behaviour.
* **O2 — raw identity readers used as labels.** `cross_drawing._drawing_nodes`,
  `drawing_model._identity`, `drawing_evidence._identity_map`,
  `native_evidence`, `semantic_corroboration`, `specialist_planning` (through the
  CollectionModel) and the visual planner/controller keep the printed value, as
  do report/contract labels per the documented EV-9F limit; the `native_*` and
  visual readers use it only as `source_identifier` metadata. No pairing decision
  reads raw. A rejected number can therefore still appear as a *label* in the
  CollectionModel/cross-drawing projection while it is blank in every rule. This
  matches the documented limit but is not separately documented for those two
  projections; consider a comment like the one in
  `project_property_consistency._identity_rows`.
* **O3 — backup WAL sidecars.** A read-only/failed migration leaves the verified
  `.bak` plus SQLite `-shm`/`-wal` sidecars beside it (observed in a temp
  directory). No data effect; rotation counts only `*.bak`.
* **O4 — date-shaped identifiers.** The EV-11A date gate also drops tokens such
  as `01-02-0003`. The identity layer refuses the same token shape (probe: no
  sheet identity is extracted from a title block printing it), so no *admitted*
  sheet identity is lost; recorded as held, not a defect.
* **O5 — F1 fix direction (not implemented).** Give the wildcard pages their own
  single duplicate scope (or include them once in a shared scope) instead of
  appending them to every project group; the fingerprint currently includes the
  project scope, so the same pair also produces two independent review
  fingerprints.
* **O6 — phase premise.** The phase's mandated `tests/test_ev9a_*.py` do not
  exist; the reference tests for that change live under other names (e.g.
  `test_ev11a_rd1_typo_gate.py`, `test_references.py`, which were also run).

## Findings

| id | severity | module | one-line summary | reproduction test id |
|---|---|---|---|---|
| F1 | S2 | `rules.py` R-E1 3.3.1 `_scoped_identifier_groups` | Two pages with no printed project are appended to every project group, so the same page pair is reported once per project scope (2 findings; different fingerprints for the same pair). | `test_f1_re1_wildcard_pair_is_reported_once` |
| F2 | S1 | `duplicate_dimension.py` R-I1 1.2.0 `_nested_overall_relation` (lines 288–355) | The nested overall/member classification reads alternative extents from any reading *other than* the one whose printed value they match, so a member's own alternative can never establish the relation and the overall's alternative can suppress a genuine duplicate-extent conflict. | `test_f2_ri1_nested_relation_needs_the_member_alternative` |

F2 severity rationale: the outcome is a lost duplicate-extent finding from
ordinary persisted evidence (S1 by outcome); the real-set frequency of the
triggering configuration is not measured.

## 10. Confirmation

No production data was opened or modified; `%LOCALAPPDATA%\Teikningayfirferd`,
the installed applications, MAIN/PILOT data and the USB installer were not
touched. The held-out family `case-USK23080234` and the sealed families were
never indexed, opened or counted. No network, provider, OCR interpreter,
installer, `build_release.ps1`, commit, push, tag or publish was used. No other
queue entry was started.

This is a review by a non-author. It is read-only, contains no fix, and is not
itself independently reviewed.

VERDICT: 2 defects (S1 1, S2 1); 14 claims held — self-acceptance only, not independent review.
