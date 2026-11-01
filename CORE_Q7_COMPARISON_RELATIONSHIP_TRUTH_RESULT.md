# CORE-Q7 — Comparison Relationship Semantics and Evidence Truth

**Date:** 2026-11-01
**Scope:** one bounded evidence-truth correction to how a persisted comparison and
the read-only review contract distinguish *where a reading was observed* from
*which views were independently related*.
**Status:** implemented in source, committed locally (`1c99a91` implementation,
`5307d60` documentation/evidence), unreleased, not independently reviewed. This
is a builder's self-report, not a certification.
**Artifacts:** `snapshots/core_q7/`.
**No** schema, comparator/admission, provider, OCR-model, VLM, scheduler,
installer, release, push or installed-data change was made. The previously
Defender-flagged WP9-R binary was not executed.

---

## A. Verified source baseline

| Item | Value |
|---|---|
| Repository | authoritative working tree (`git rev-parse --show-toplevel`) |
| Starting HEAD | `967eaeb5a116ddb24227dfea8aff12bf3b3632ab` |
| Starting tree | `18037b225933df5595a7de4de4a46a791878c3af` |
| Ending HEAD (implementation) | `1c99a913fa884ff495b95d5b94cbca152f76f81e` |
| Ending tree (implementation) | `5530271832f196ced5697b73dbca7edd26e9c0fd` |
| Final HEAD (documentation/evidence) | `5307d60271fd936c6f38b7f288f38078f222a8fd` |
| Final tree (documentation/evidence) | `f083742d7223da670842555ccb8d5a3069b1f1e8` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Worktree at start | clean |
| SQLite schema | 18 |
| `INDEX_RULE_VERSION` | 2.7.4 |
| `CONTRACT_VERSION` before | 1.31.0 |
| `NATIVE_DIMENSION_COMPARISON_VERSION` before | 1.13.0 |
| `VIEW_REFERENCE_BINDING_VERSION` | 1.0.0 |

The 44-sheet reference run used for the before/after comparison is a
**read-only disposable copy** of the previously recorded real reference run
(`run-20261101-172443-343a0a4b`). Installed user data
(`%LOCALAPPDATA%\Teikningayfirferd` / `.teikningayfirferd`) was not modified,
migrated, resumed or used as evidence. No client drawing or identifier is
recorded in this report or its artifacts.

---

## B. Focused capability inventory

| # | Capability | Production owner | Status before CORE-Q7 | Relevant tests |
|---|---|---|---|---|
| 1 | Native comparison record construction | `native_dimension_comparison._comparison_record` | IMPLEMENTED | `test_core3a_cross_view.py`, `test_core3b_cross_revision.py`, `test_stage4b2_native_dimension_comparison.py` |
| 2 | `source_view_key` / `target_view_key` | `_comparison_record` (persisted `deterministic_json`); `_enrich_candidate` (finding `comparison_json`) | INCOMPLETE — same names, two meanings | `test_core3a_cross_view.py`, `test_core3ar_correction.py` |
| 3 | `cross_view` metadata | `cross_view_comparison.py`; `_comparison_record` | IMPLEMENTED for same-sheet only | `test_core3a_cross_view.py` |
| 4 | `relationship` metadata | `_edge_subjects`, `_shared_section_context_pairs`, `_view_reference_evidence` | IMPLEMENTED | CORE-Q1..Q6 suites |
| 5 | Comparison `scope` | `_comparison_record` | IMPLEMENTED in the payload; **not projected** by the contract item | contract suites |
| 6 | Type-level subject identity | `skill_dimension.dimension_subject`, `profiles.norm_identifier` | IMPLEMENTED | CORE-Q1..Q6 |
| 7 | Body-mention and shared-section relations | `cross_drawing` graph, `_shared_section_context_pairs` | IMPLEMENTED, page-level only | CORE-Q6 audit |
| 8 | View-reference subject gating | `_view_reference_subject_gate` | IMPLEMENTED (CORE-Q5) | `test_core_q5_cross_drawing_binding.py` |
| 9 | SQLite comparison persistence | `visual_store.record_comparison_once`, `_persist_record` | IMPLEMENTED, schema 18 | CORE 3A/3B suites |
| 10 | Review-contract comparison serialization | `review_contract._comparisons` | IMPLEMENTED; did not expose `scope`, `relationship` or view fields | contract/PDF suites |
| 11 | Coverage | `analysis_coverage`, `detection._cross_view_coverage_limitations` | IMPLEMENTED | CORE 3A-F, WP6, PDF truth |
| 12 | Management / detailed PDF | `report_pdf` | IMPLEMENTED; cross-view section is finding-based | `test_core3a_cross_view.py`, `test_core3bp_pdf_truth.py` |
| 13 | Review assistant | `review_assistant.retrieve_facts` / `answer_question` | IMPLEMENTED; does not assert view correspondence | `test_wp6_review_assistant.py` |
| 14 | Review-decision persistence | `VisualStore.set_visual_finding_review` | IMPLEMENTED, untouched | CORE 3A/3B suites |

**Reuse decision:** the correction reuses the existing comparison record, the
existing `visual_comparisons` row, the existing `relationship`/`cross_view`
evidence and the existing read-only contract. No parallel evidence store,
comparison pipeline, schema table or finding lifecycle was added.

---

## C. Reproduced semantic defect

The defect was reproduced from the **actual production pipeline output** of the
real 44-sheet reference run, not from a hand-written result object.

Every one of the 13 persisted comparisons had this shape:

| Field | Observed value |
|---|---|
| `scope` | `type_level` (13/13) |
| `cross_view` | `null` (13/13) |
| `relationship.edge_basis` | `shared_section_reference_context` (13/13) |
| `relationship` view keys | absent |
| `source_view_key` / `target_view_key` | populated from each reading's own observed view (13/13) |
| Validated view-to-view relationship | none |

The corresponding review-contract comparison item exposed neither `scope` nor
`relationship`, and the raw deterministic record (available through
`provenance_variants[].deterministic`) exposed the observation keys under the
relationship field names.

**Root cause:** `_comparison_record` populated `source_view_key` /
`target_view_key` from `DimensionObservation.view_key` unconditionally.
`_enrich_candidate` used the same field names for the validated same-sheet
cross-view pair only (and emitted `null` otherwise). Thus one field name meant
"observation location" on the persisted comparison and "validated relationship
view" on the finding projection. A consumer reading the persisted record could
not tell the difference, and the contract did not expose the distinction.

This is a genuine semantic misrepresentation of the *authority* of the fields,
not merely a harmless location field: the names assert a view relationship that
the record does not own.

**Consumer trace before the correction:**

| Consumer | Behaviour before | Misrepresentation? |
|---|---|---|
| Review contract item | did not expose view keys, `scope` or `relationship` | no false claim, but the distinction was unavailable |
| `provenance_variants[].deterministic` | exposed observation keys under relationship names | **ambiguous** |
| Management PDF | cross-view section is finding-based | no false claim |
| Detailed PDF | shows drawing/page/location and authority | no false claim |
| Results UI | uses `evidence_authority`/`classification` | no false claim |
| Review assistant | uses counts/classification | no false claim |

No consumer currently printed a false cross-view statement. The defect is the
**contract and persisted payload** that invited one. CORE-Q7 corrects the
source of the ambiguity and completes the read-only projection.

---

## D. Evidence-authority contract

The corrected contract separates five distinct facts:

1. **Observation view** — `source_observation_view_key` /
   `target_observation_view_key` (also per-side in the anchor evidence). This is
   where one reading was observed. It proves no correspondence.
2. **Drawing / view relationship** — `relationship` (`kind`, `edge_basis`,
   `binding_status`, `correspondence_basis`). A printed callout, an explicit
   drawing mention or a shared section/detail context may relate pages or a
   source/target view; this alone does not identify a physical subject.
3. **Type-level subject relationship** — `scope=type_level` plus
   `(element_identifier, property_name, direction)`. It is a common printed type
   designation and property, not a uniquely identified instance.
4. **Validated view relationship** — only two paths populate comparison-level
   `source_view_key` / `target_view_key` and set
   `view_relationship_established=true`:
   - same-sheet CORE 3A cross-view evidence (`scope=same_sheet_distinct_views`);
   - an **admitted** CORE-Q5 printed view reference
     (`relationship.kind=cross_drawing_view_reference`,
     `binding_status=admitted`).
   A refused, ambiguous or unresolved reference never promotes its reported
   views to relationship evidence.
5. **Comparison authority** — `comparison_pipeline`, `correspondence_basis`,
   `classification`, `scope`, `relationship` and `evidence_authority` describe
   the exact admission path. `view_relationship_established` is the single
   derived boolean for "was a view-to-view correspondence actually established".
6. **Advisory finding** — a finding keeps its type-level/advisory wording,
   `cross_view` only for same-sheet CORE 3A evidence, `revision_pair` only for
   CORE 3B evidence, and never asserts a physical-instance discrepancy without
   instance-level evidence.

No existing field was renamed. `source_view_key`/`target_view_key` keep their
names but now carry only the meaning their names assert. The observation location
is additive and explicitly named.

---

## E. Adversarial fixtures

All fixtures are synthetic PDFs driven through the production pipeline
(extraction → indexing → reference resolution → detection → native comparison →
review contract). No fixture writes an expected comparison, view or finding into
the database.

| # | Case | Observation view keys | Relationship view keys | Admission | Finding | Consumer wording |
|---|---|---|---|---|---|---|
| 1 | Type-level comparison with an independent body-text relationship | present, one per side | none | yes (different) | type-level advisory, `cross_view=null` | "milli teikninga (gerðarstig …)"; no view/instance claim |
| 2 | Same pair with an ambiguous printed callout | present | none | yes (the mention keeps the page-level comparison) | type-level advisory, `cross_view=null` | same as #1; the callout is never inherited as view authority |
| 3 | Valid uniquely resolved cross-view comparison | present | exact validated views (same-sheet or admitted view reference) | yes | advisory; `cross_view` present only for same-sheet CORE 3A | "milli sjónarhorna á sömu teikningu (gerðarstig)" for same-sheet; view-reference wording stays type-level |
| 4 | Same mark/property in two physically different instances | present | none (shared-section page relation) | yes (equal on the real set) | none | type-level; explicitly no physical-instance continuity |
| 5 | Valid value-independent dimensional discrepancy | present | exact admitted view reference | yes (different) | type-level advisory, `cross_view=null` | "milli teikninga (gerðarstig …)"; advisory, not a design defect |
| 6 | Equal values for unrelated physical subjects | present or absent | none | no (different printed marks) | none | no comparison is claimed |
| 7 | Missing view identity for one observation | null | null | depends on the non-view evidence; no view claim | revision/advisory only if otherwise admitted | no invented view or instance continuity |
| 8 | Conflicting observation-view and referenced-view evidence | present | null (refused) | no (`view_reference_subject_outside_view`) | none | refusal reason, no view claim |
| 9 | Cross-revision comparison with valid revision identity | null (these sheets have no view identity) | none | yes (`cross_revision_type_level`) | `revision_change`, `revision_pair` present | revision-change wording; never a design defect |
| 10 | Comparison correctly refused by CORE-Q5 | present | null (`view_reference_ambiguous`) | no | none | refusal reason, no view claim |
| 11 | Candidate-only `view_references` relationship | candidate evidence only | not admitted | no comparison writer | none | projection candidate only; `comparison_admitted=false` |
| 12 | Page-level advisory finding with no cross-view authority | present | none | yes | type-level advisory, `cross_view=null` | PDF/assistant add no cross-view claim |

The new suite `tests/test_core_q7_comparison_relationship_truth.py` covers cases
1, 2, 3, 5, 7, 8, 9, 10, 12 and all legacy/read-side cases end to end. Cases 4
and 6 are evidenced by the real regression and the existing CORE-Q5/Q6 suites.

---

## F. One bounded production correction

Exactly one correction was implemented, at the narrowest authoritative layer:

1. **`native_dimension_comparison._comparison_record`** — the per-reading view is
   now stored as `source_observation_view_key` / `target_observation_view_key`.
   Comparison-level `source_view_key` / `target_view_key` are populated only
   from:
   - the matched same-sheet `cross_view` evidence, or
   - an admitted CORE-Q5 relationship evidence payload
     (`kind=cross_drawing_view_reference`, `binding_status=admitted`).
   A page-level mention/shared-section relation therefore has no comparison-level
   view keys. Comparison identity (`comparison_key`) is unchanged: the key still
   includes view keys only for the same-sheet cross-view claim.
2. **`_persist_record`** — writes the two observation fields into the existing
   `completeness_json`; no schema change.
3. **`_enrich_candidate`** — the finding comparison uses the record's
   relationship-only keys and carries the observation keys separately, so the
   finding projection has the same meaning as the persisted row.
4. **`review_contract._comparison_view_authority` / `_comparisons`** — one shared
   read-side projection exposes `scope`, `correspondence_basis`, `relationship`,
   validated relationship view keys, observation view keys and
   `view_relationship_established`. Legacy rows (no explicit observation fields)
   are normalized on read: the old value is treated as observation location
   unless a validated relationship independently supplies the relationship view.
   Persisted rows are never rewritten.

Versions advanced only where the contract or payload semantics changed:

| Version | Before | After | Reason |
|---|---|---|---|
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.13.0 | 1.14.0 | persisted comparison payload semantics |
| `CONTRACT_VERSION` | 1.31.0 | 1.32.0 | additive comparison authority fields |
| `VIEW_REFERENCE_BINDING_VERSION` | 1.0.0 | 1.0.0 | admission rule unchanged |
| `INDEX_RULE_VERSION` | 2.7.4 | 2.7.4 | extraction/index unchanged |
| SQLite schema | 18 | 18 | no schema change |

**Comparison admission did not change.** No comparator, gate, threshold,
subject rule or relationship rule was modified. The correction changes how an
already-admitted comparison is labelled and read.

---

## G. Native comparison invariance

The 44-sheet reference run was re-executed with the corrected code in an isolated
disposable data directory. The 13 comparison keys and every engineering field
were compared against the pre-change run:

| Invariant | Before | After |
|---|---|---|
| Comparison keys | 13 | 13 |
| Keys only in before | 0 | — |
| Keys only in after | — | 0 |
| Field mismatches (outcome, scope, element, property, direction, values, pages) | — | 0 |
| Equal comparisons | 13 | 13 |
| Different comparisons | 0 | 0 |
| Dimension findings | 0 | 0 |
| Annotations total / supported | 2,983 / 1,602 | 2,983 / 1,602 |

No comparison acquired a stronger engineering authority because a field was
clarified. The real comparisons remain type-level, equal and advisory-free.

---

## H. Downstream consumer truth verification

| Consumer | Verification | Result |
|---|---|---|
| SQLite `visual_comparisons.deterministic_json` | inspected new and legacy rows | new rows write relationship-only view keys + explicit observation keys; legacy rows are unchanged on disk |
| Review contract `_comparisons` | 13 real items + synthetic scenarios | every item has `scope`, `relationship`, relationship view keys (or null), observation keys, `view_relationship_established` |
| Coverage | real run contract | `engineering_rules=complete`, `V1 gerðarstigur — Full`, no cross-view gap introduced |
| Management PDF | rendered from the real run (5 pages) | no cross-view section; type-level comparison summary; no design-defect claim |
| Detailed PDF | rendered from the real run (40 pages) | comparison authority `native_mark_association_candidate`; no "milli sjónarhorna" claim |
| Review assistant | real contract, `comparisons.list` | 13 current / 13 equal / 0 different; no "sjónarhorn" wording |
| Review decision persistence | synthetic cross-view finding accepted | review status and note retained after contract rebuild; cross-view evidence retained |
| Legacy read-side normalization | 13 legacy rows | relationship keys null, observation keys preserved, `view_relationship_established=false`, DB not rewritten |

A consumer that was already truthful (PDF cross-view section, assistant) was left
untouched. The Results UI type contract gained optional fields for the new
projection; no UI behaviour or label was changed because no UI surface printed
the ambiguous keys.

**Upgrade path verified on a disposable copy of the legacy reference database.**
Before a fresh comparison pass the 13 legacy rows are projected as
`current_count=0`, `stale_count=13` under the established version-freshness rule.
Running detection again on the same database inserts 13 new comparison rows and
0 findings; the contract then reports 13 current items, 13 `type_level`, 0
relationship view keys, 13 observation view keys and 2 provenance variants per
item. The new truthful row is canonical (higher `comparison_id`); the old raw
payload remains an audit variant. No duplicate comparison item is created and
the database is rewritten only by the normal comparison pass, never by the
read-only projection.

---

## I. Independent-relation safety results

The CORE-Q6 finding is preserved: an independent body-text mention may enable a
type-level advisory comparison even when a printed callout is ambiguous. CORE-Q7
does **not** introduce a broad callout-veto rule.

Verified on the production mention fixture:

- the result is `scope=type_level`;
- `relationship={}` and `cross_view=null`;
- comparison-level view keys are empty;
- both observation views are preserved and different;
- the advisory finding's `cross_view` is null and its
  `advisory_authority` is `advisory_type_level_printed_mark_association`;
- no view continuity, instance identity or callout authority is inherited.

No genuinely unsafe comparison was found after the correction. The documented
page-level nature of the mention/shared-section exemption remains a limitation
of *subject continuity*, not a new view or instance claim.

---

## J. Real reference regression

| Metric | Before | After |
|---|---|---|
| Pages / identities | 44 / 44 | 44 / 44 |
| Annotation rows | 2,983 | 2,983 |
| Supported annotations | 1,602 | 1,602 |
| Ambiguous / observed / partial / refused | 997 / 217 / 5 / 162 | 997 / 217 / 5 / 162 |
| Subject rows (native adapter) | 55 observations / 6 distinct type-level identities | 55 observations / 6 distinct type-level identities |
| Comparisons recorded | 13 | 13 |
| Current comparisons | 13 | 13 |
| Equal / different | 13 / 0 | 13 / 0 |
| Dimension findings | 0 | 0 |
| Cross-view pairs admitted | 0 | 0 |
| View-reference subject pairs considered | 0 | 0 |
| Comparison keys changed | — | 0 |
| Engineering field mismatches | — | 0 |

Contract-level metadata changes (reported separately from engineering changes):

- all 13 items now expose `scope=type_level`;
- all 13 carry observation view keys explicitly;
- 0 expose relationship view keys (none is justified for a shared-section pair);
- all 13 have `view_relationship_established=false`;
- `source_view_key`/`target_view_key` are null at comparison level.

Native comparison runtime on the real set: 0.4 s (detection stage, isolated run).

---

## K. Automated tests and outstanding failures

### Focused tests actually run

| Suite | Result |
|---|---|
| `tests/test_core_q7_comparison_relationship_truth.py` (new) | 17 passed |
| `tests/test_core_q5_cross_drawing_binding.py` | passed |
| `tests/test_core_q6_view_reference_consistency.py` | passed |
| `tests/test_core3a_cross_view.py` | passed |
| `tests/test_core3ar_correction.py` | passed |
| `tests/test_stage4b_p1_provenance.py` | passed (stale version expectation updated through the legitimate contract test-maintenance path) |
| `tests/test_core3a_v1_v2_materialization.py` | passed |
| `tests/test_stage4b2_native_dimension_comparison.py`, `test_stage4b2r_remediation.py` | passed |
| `tests/test_general_annotation_comparison.py`, `test_member_profile_binding.py` | passed |
| `tests/test_core3bp_pdf_truth.py` | passed |
| `tests/test_wp6_review_assistant.py` | passed |
| V2 comparison/contract suites (`test_v2_comparison_pipeline.py`, `test_v2_native_level_comparison.py`, `test_v2_native_specification_comparison.py`, `test_v2_phase6_status_vs_coverage.py`, `test_v2_corrective_localized_contract.py`) | 77 passed |
| Desktop `npm run typecheck` | passed |
| Desktop `test:layout` / `test:analysis` / `test:analysis-copy` | 128/128 layout checks, 5 analysis states, 11 analysis-copy strings passed |
| Rust `cargo test` (desktop) | 170 passed, 1 ignored, 3 integration passed |
| `tests/test_wp2a_rotation_geometry.py` with `BIM_REAL_17184_ROOT` | 21 passed |
| Real 44-sheet production run and both PDFs | passed (see J) |

### Known failures investigated

- **`run_liveness.py: socket`** — the pre-existing `test_detection.py` audit
  failure was not "fixed" by weakening the security rule. The isolated suite
  result is recorded as-is.
- **Environment-only frozen/OCR suites** — `test_installer_phase1_frozen_ocr.py`,
  `test_installer_phase1s_frozen_authority.py`, `test_ocr_stage3_real.py`,
  `test_offline_core1_real.py`, `test_offline_core2_real.py` and
  `test_wp1_project_metadata_ocr_real.py` skip in the
  ordinary source environment because
  they require the frozen engine and/or the OCR packages and external fixtures
  (`BIM_FROZEN_ENGINE`, `rapidocr`, `onnxruntime`). Pytest reports exit 5 when
  every test in a file is skipped; these are environment constraints, not
  CORE-Q7 failures.
- **`test_stage4b_p1_provenance.py`** — contained a stale pinned
  `CONTRACT_VERSION == "1.30.0"`. It was updated to the current contract
  (`1.32.0`) with the legitimate contract-version comment; the rest of the test
  still proves the evidence contract and serialization.
- **Single-process full suite** — the established WP7-R native-access risk
  (`0xc0000005` in a long-lived CPython process) is unchanged. The suite was run
  per-file in fresh processes; that is not a claim that one long-lived process is
  safe.

### Isolated broader suite

`tools/run_suite_isolated.py` completed the whole Python test tree (235 files,
33.5 minutes wall time) with **2,723 passed, 9 skipped, 1 failed, 0 errors, 0
crashed, 0 timed out**. The single failure is the pre-existing
`tests/test_detection.py::test_package_has_no_network_or_ai_imports`
(`run_liveness.py: socket`). Six files collected no tests because their
environment is absent (frozen engine / OCR packages / external real fixture);
the runner correctly treats them as environment skips, not failures. The exact
per-file result is in `snapshots/core_q7/suite-isolated.json`.

This is fresh-process per-file coverage. It is **not** a single-process
full-suite pass and does not prove long-lived native-process safety.

---

## L. Remaining engineering limitations

1. The synthetic fixtures prove admission and projection semantics, not
   real-world drawing accuracy.
2. The real 44-sheet set has no validated cross-view subject pair; the CORE 3A
   and CORE-Q5 paths are proven on synthetic production-pipeline fixtures and
   existing suites, not on this collection.
3. A body mention or shared-section relation still provides only page-level
   relatedness. It cannot prove physical-subject continuity; CORE-Q7 makes that
   limitation visible, not smaller.
4. The pre-existing `run_liveness.py: socket` audit test failure is unrelated and
   was not weakened.
5. The established long-lived CPython native-access risk is contained by the
   isolated runner, not fixed.
6. No installed/UI runtime change was made. The Results UI type contract gained
   optional fields, but no rendered UI label was added for the new fields; the
   UI already made no false cross-view claim.
7. The native comparison version advance marks pre-change comparison containers
   as stale until a fresh comparison pass runs (the established freshness rule
   for any comparison-version change). Persisted history is preserved, and a
   re-run restores current status. No installed data was migrated or rewritten.
8. A CORE-Q5 cross-drawing finding keeps `cross_view=null` because that finding
   field is reserved for same-sheet CORE 3A evidence. Its validated relationship
   views are exposed on the comparison item (`source_view_key` /
   `target_view_key` plus `relationship`), not duplicated on the finding. This is
   a deliberate boundary, not an unproven claim.
9. `provenance_variants[].deterministic` preserves raw historical payloads,
   including the old observation-under-relationship names for pre-change rows.
   The canonical comparison-item fields are the authoritative normalized
   projection; a raw variant is audit evidence and must not be read as
   relationship authority.

---

## M. Single recommended next bounded development task

**Do not start automatically.** A candidate next slice is a bounded
**comparison-authority presentation** task: surface the new `scope`,
`view_relationship_established` and observation-view fields in the Results
comparison detail and the PDF technical appendix so a human reviewer can see,
without reading raw JSON, that a type-level advisory comparison is not a
validated cross-view or physical-instance comparison. It must not change
admission, counts, findings or any persisted record, and it requires its own
authorization and independent review.

A separate, already-documented engineering constraint remains: the
`SPATIAL_GEOMETRY`/subject-association recovery is limited by the persisted
native geometry, not by this contract correction. It is not part of CORE-Q7.

---

## Verification classification

**PROVEN**

- The pre-change comparison record exposed observation view keys under
  relationship names for 13/13 real type-level comparisons with
  `cross_view=null`.
- The same field names had different meanings in the persisted record and the
  finding projection.
- The correction writes relationship-only view keys and explicit observation
  keys; real comparison identity and engineering fields are unchanged.

**IMPLEMENTED**

- `native_dimension_comparison` record/payload correction and version 1.14.0.
- `review_contract` `_comparison_view_authority` projection and version 1.32.0.
- 17 new CORE-Q7 tests (production pipeline plus legacy read-side normalization)
  and 3 version-expectation updates.

**VERIFIED**

- Real 44-sheet run: 2,983 / 1,602 / 55 / 13 / 0 / 0 preserved; 13 identical
  comparison keys and engineering fields; 0 dimension findings.
- Both PDFs and the assistant on the real run make no cross-view claim.
- CORE-Q5 admitted/refused, CORE 3A cross-view, CORE 3B revision, body-mention
  and legacy-normalization cases.
- Desktop typecheck and the focused Python suites listed in K.

**NOT VERIFIED**

- The complete single-process Python suite (not run; native-access risk).
- Any installed/UI runtime or native Save As (no installed-data change and no
  installed build was exercised).
- Independent review or human certification.

**BLOCKED**

- None for the authorized CORE-Q7 scope.

---

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
