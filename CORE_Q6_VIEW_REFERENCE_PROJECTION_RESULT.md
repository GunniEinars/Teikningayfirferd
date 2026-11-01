# CORE-Q6 — View Reference Projection Consistency & Cross-Drawing Evidence Audit

Date: 2026-11-01
Repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
Slice: CORE-Q6 (read-only projection consistency correction + bounded independent-relation audit)

Status: **implemented in source, committed locally (implementation commit
`b39dab1`), unreleased, not pushed, not independently reviewed.** No installer,
packaging, tag, push or distribution was performed.

---

## A. Verified repository baseline

| Item | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Starting HEAD | `622fd34dff75294b0dea96cc5d458e77d55842d9` |
| Starting tree | `acae778279d93d05a995e13d8ae681d896667ef6` |
| Worktree at start | clean |
| CORE-Q5 implementation commit | `08026c93820a8d16919390f83e4329aa429fd54e` |
| Schema | 18 (`PRAGMA user_version`) |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.13.0` |
| `VIEW_REFERENCE_BINDING_VERSION` | `1.0.0` |
| `CONTRACT_VERSION` | `1.31.0` |
| `VIEW_REFERENCE_VERSION` | `view-reference/1.1.0` (unchanged by CORE-Q6) |
| `INDEX_RULE_VERSION` | `2.7.4` (unchanged) |
| `DIMENSION_ANNOTATION_VERSION` | `2.10.0` (unchanged) |
| `VIEW_DETECTION_VERSION` | `1.2.0` (unchanged) |
| New CORE-Q6 contract | `NATIVE_SUBJECT_EVIDENCE_VERSION = 1.0.0`, `VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION = 1.0.0` |

The CORE-Q5 starting figures were re-verified against the persisted reference run
`run-20261101-172443-343a0a4b`: 2,983 annotation rows, 1,602 supported, 55 type-level
subject rows, 13 equal comparisons, 0 different, 0 findings.

No installed data (`%LOCALAPPDATA%\Teikningayfirferd`) was read, written or migrated.
The real reference regression uses the existing disposable analysis copy under
`%TEMP%\kilo\coreq5_reference_final2` (read-only SQLite URI for every query; the
projection issued only `SELECT` statements).

---

## B. Current capability / reuse inventory

| # | Capability | Exact location | Implemented behaviour | Integration | Tests | Classification |
|---|---|---|---|---|---|---|
| 1 | `view_references` projection | `bim_engine/view_references.py` `build_view_reference_projection`, `build_view_reference_graph` | Read-only view-level link evidence: page resolution, source-view assignment, unique target-view resolution, relationship status, note-binding subject context, legacy property gate, reciprocity | `drawing_set_review.load_view_reference_context` (UI/PDF package review), `reconcile` edge persistence, `native_dimension_comparison._view_reference_subject_gate` | `tests/test_view_references.py` (29) | IMPLEMENTED / INTEGRATED |
| 2 | `_subject_signature` | `view_references.py` | Printed-note subject dedupe and note-gate match signature | Note-binding `_property_gate` | `tests/test_view_references.py` | INCOMPLETE before CORE-Q6: included the compared numeric value |
| 3 | `type_level_note_binding` consumption | `view_references.subject_observations_from_annotations`; producer `dimension_annotations.py` (stage `note_bound`) | Only note-bound annotations become note subjects; `comparison_eligible=False` in the producer | Note gate | `tests/test_view_references.py` | IMPLEMENTED |
| 4 | Native annotation subject extraction | `skill_dimension.general_annotation_dimensions`; persisted `dimension_annotations` with `status=supported`, `scale_agreement`, `evidence.mark_association.status=associated` | Value adapter over admitted native geometry; produces `DimensionObservation` with `element_identifier=TYPELEVEL:<mark>`, property, direction, value, `view_key` | `native_dimension_comparison._admitted_observations` | `test_stage4b2_native_dimension_comparison.py`, CORE-Q1..Q5 suites | IMPLEMENTED / INTEGRATED |
| 5 | Persisted `view_key` evidence | `dimension_annotations` column, `general_annotation_dimensions` (`view_key=row["view_key"]`) | The reading's own detected view, never inferred from proximity | CORE-Q5 in-view membership; CORE-Q6 native projection | CORE-Q3/Q4/Q5 | IMPLEMENTED |
| 6 | Source/target view resolution | `view_references.assign_source_view`, `resolve_target_view` | Page-scope/closed-frame/declaration-anchor source assignment; exact printed heading label for target; no proximity/fallback | Projection and CORE-Q5 gate | `tests/test_view_references.py` | IMPLEMENTED |
| 7 | `_view_reference_subject_gate` | `native_dimension_comparison.py` | Callout-only cross-drawing pairs must have both readings in the referenced views; ambiguous/refused/unresolved refuses with persisted reason | Page-pair loop | `test_core_q5_cross_drawing_binding.py` | IMPLEMENTED / TESTED |
| 8 | `_general_annotation_subjects` | `native_dimension_comparison.py` | Same printed mark/property/direction on pages joined by the graph or by shared section/detail context | Page-pair loop | CORE-Q1..Q5 | IMPLEMENTED |
| 9 | Independent mention/shared-section admission | `_shared_section_context_pairs`, `_view_reference_subject_gate` (`independent_pairs`), `graph.resolved_page_pairs()` | Independent relation keeps the established CORE-Q1..Q4 page-level rule; it never adds a view restriction | Page-pair loop | CORE-Q5 + this audit | IMPLEMENTED (see G) |
| 10 | `compare_dimension_pairs` | `skill_dimension.py` | Deterministic comparator; identity `dimension_subject = (norm(element_identifier), norm(property), direction)`; value is compared, never identity | Page-pair loop | CORE 3A/3B, CORE-Q1..Q5 | IMPLEMENTED / TESTED |
| 11 | `visual_comparisons` / `visual_findings` persistence | `visual_store`, `native_dimension_comparison._persist_record`, `_enrich_candidate` | Durable comparison + advisory finding lifecycle; annotation comparisons are `scope=type_level`, `deterministic_native_advisory`, `advisory_type_level_printed_mark_association` | Detection | CORE-Q1..Q5 | IMPLEMENTED |
| 12 | Coverage / PDF-facing projection | `detection.py`, `review_contract.py`, `report_pdf.py`, `drawing_set_review.py` | View-reference refusals become explicit coverage limitations; the package review renders admitted/refused links | UI/PDF | `test_core3bp_pdf_truth.py`, `test_drawing_set_review.py` | IMPLEMENTED; note that the package review does **not** consume the note/native subject fields of a link |

Reuse decisions:
- CORE-Q6 reuses `skill_dimension.general_annotation_dimensions` (the same adapter the
  comparator consumes) rather than re-implementing annotation admission.
- CORE-Q6 reuses `profiles.norm_identifier` so the projection identity is byte-for-byte
  the comparator's `dimension_subject` normalisation.
- CORE-Q6 does **not** import or call the comparator, does not write comparison/finding
  rows, and does not duplicate the CORE-Q5 view-scope gate.

---

## C. Proven projection inconsistency

### C.1 The printed-note signature contained the compared value

Before CORE-Q6 (`view_references.py`, pre-change):

```python
def _subject_signature(subject):
    return (
        subject.element_type,
        normalize_label(subject.note_text),
        tuple(sorted((p.name, p.value, p.unit) for p in subject.properties)),
    )
```

Changing only `printed_value` changed the signature, so the note gate reported
"source and target views do not carry the same explicit engineering subject/property
signature" for two notes that describe the same subject. The projection therefore made a
subject-identity statement that depended on the measured value. The comparator itself
never does this: `skill_dimension.dimension_subject` is
`(norm(element_identifier), norm(property_name), direction)`.

Direct proof: `tests/test_core_q6_view_reference_consistency.py::test_projection_subject_signature_excludes_the_compared_value`
constructs two note-bound subjects that differ **only** in the numeric value and asserts
equal signatures.

### C.2 Admitted native geometry subjects were invisible to the projection

Before CORE-Q6, `build_view_reference_graph` passed only note-binding annotations and
domain notes to the projection. Native general-annotation subjects — the evidence the
comparator actually uses — were not consumed. On the real 44-sheet reference run:

| Measure | Value |
|---|---|
| Admitted native general-annotation observations | 55 (32 `marked_element_extent`, 22 `member_transverse_extent`, 1 `view_overall_extent`) |
| All with a persisted `view_key` | 55 |
| Projection `source_subjects` / `target_subjects` on admitted links | 0 / 0 |
| Projection `distinct_target_engineering_subjects` | 0 |
| Projection `property_comparisons_admissible` | 0 |
| Admitted links whose resolved source view contains native subjects | 3 links (C50.137 → C50.152, 7 observations each; 1 distinct type-level subject `TYPELEVEL:HEB160 / MEMBER_TRANSVERSE_EXTENT / horizontal`) |

The projection was internally consistent with its own note-only pool but not with the
engineering evidence the native comparator already held. This is the root cause of the
CORE-Q6 task.

### C.3 The projection is read-only and cannot create engineering authority

`build_view_reference_graph` issues only `SELECT` statements. `tests/test_core_q6_view_reference_consistency.py::test_projection_is_read_only_and_adds_no_comparison_or_finding`
attaches an SQLite trace callback and asserts no write statement and unchanged row counts
for `visual_comparisons`, `visual_findings`, `relationship_edges` and
`dimension_annotations`. The projection has always emitted
`comparison_admitted: false` and `comparison_record_written: false`; CORE-Q6 keeps both.

### C.4 The four different facts (kept separate)

1. **Drawing/view relationship evidence** — `relationship_status` / `target_view_resolution`.
2. **Candidate subject association** — `native_subject_status` / `native_*_subjects`.
3. **Validated subject-property comparison admission** — owned by the native comparison
   report (`view_reference_subject_pairs_admitted`, `pairs_admitted`), never by the
   projection.
4. **Recorded comparison / finding** — `visual_comparisons` / `visual_findings`, written
   only by the comparator.

A matching `(mark, property, direction)` tuple on two pages is **not** proof of a physical
subject relationship; the projection therefore labels it `subject_candidate_match`, never
`subject_binding_admitted` or `comparison_admitted`.

---

## D. Read-only consistency contract

Implemented in `bim_engine/view_references.py`.

### D.1 Native subject projection

`subject_observations_from_native(views_by_page, observations)` accepts only:

- an observation produced by the existing admitted adapter
  (`basis == "native_text_general_annotation"`);
- an explicit `TYPELEVEL:` element identifier (an instance-scoped identifier is refused);
- a persisted `view_key` that resolves to a real `ViewIdentity` for the same page;
- a property name and a direction;
- a numeric value.

The numeric value is stored as evidence and is never part of the identity. A missing or
unknown view is dropped (fail closed); no view is inferred from proximity.

### D.2 Value-independent identity

`_native_subject_identity` returns
`(norm_identifier(subject_identifier), norm_identifier(property_name), direction)` —
exactly `skill_dimension.dimension_subject`. `_subject_signature` for note-bound subjects
now excludes `p.value` (the printed note text remains part of the note-subject label; it
is not the compared value).

### D.3 New read-time link fields (no schema change)

`ViewReferenceLink.to_dict()` gains:

- `native_subject_evidence_version`, `native_subject_identity_version`
- `native_source_subjects`, `native_target_subjects` (per-side evidence: identity, value,
  unit, unit basis, basis, page, view, view namespaced key, annotation key, evidence bbox)
- `native_subject_matches` (identity, both sides, `values_equal`, `authority`,
  `is_engineering_finding: false`)
- `native_subject_status` ∈ {`reference_resolved`, `subject_candidate`,
  `subject_candidate_match`, `insufficient_evidence`}
- `native_subject_reason`
- `native_subject_authority = "projection_candidate_not_admitted"`

`subject_binding_admitted` and `comparison_admitted` remain reserved vocabulary of the
native comparison report and are never emitted by the projection. `comparison_status`
remains the legacy note gate and is not overloaded.

### D.4 Counts

Additive projection counts (kept separate from the note counts so a projection improvement
cannot be read as a native result change):

`source_views_with_native_subject_candidate`, `target_views_with_native_subject_candidate`,
`native_source_subject_candidates`, `native_target_subject_candidates`,
`distinct_native_source_subject_identities`, `distinct_native_target_subject_identities`,
`native_subject_candidate_matches`, `view_links_with_native_subject_candidate_match`,
`native_subject_bindings_admitted: 0`, `native_comparisons_admitted: 0`.

### D.5 Fail-closed evidence availability

`build_view_reference_graph` records
`evidence_versions["native_subject_evidence_status"]` =
`available` | `native_subject_evidence_unavailable` | `disabled`
(plus the exception type name, never a payload). An adapter failure yields no native
subjects; it never guesses one. `include_native_subjects=False` reproduces the pre-CORE-Q6
projection shape and is used only for before/after measurement.

---

## E. Adversarial ground truth

Synthetic production-pipeline fixtures (`tests/_core_q5_fixture.py` builders, real PDFs,
production extraction → indexing → reference resolution → view detection → comparison).
CORE-Q6-specific assertions live in
`tests/test_core_q6_view_reference_consistency.py`; the persisted evidence table is
`snapshots/core_q6/projection-scenarios.json`.

| # | Case | Fixture | Projection state (after) | Native admission | Findings |
|---|---|---|---|---|---|
| 1 | same subject, equal values | `same_subject_equal` | admitted link; 1 source + 1 target native candidate; 1 match; `values_equal=true` | 1 equal comparison | 0 |
| 2 | same subject, different values | `same_subject_different` | admitted link; same identity; 1 match; `values_equal=false` | 1 different comparison | 1 advisory |
| 3 | same mark/property/direction, different physical subject | `similar_values_different_subjects` (U1 vs U9, equal values) | admitted link; 2 candidates; **0 matches** | 0 | 0 |
| 4 | correct view reference, no admitted subject | `shared_reference_no_shared_subject` | admitted link; source candidate only; `insufficient_evidence` | 0 | 0 |
| 5 | ambiguous target view | `ambiguous_target_view` | ambiguous link; source candidate only; `insufficient_evidence` | 0 | 0 |
| 6 | repeated target-view identifier on different sheets | `repeated_target_identifier` | ambiguous page resolution; no matching native candidate promoted | 0 | 0 |
| 7 | valid subject outside the referenced view | `conflicting_view_subject` | admitted link; source U1 vs target-view U2; `subject_candidate`, **0 matches** | 0 (callout-only) | 0 |
| 8 | incompatible property semantics | `incompatible_properties` | admitted link; identities differ by property; 0 matches | 0 | 0 |
| 9 | missing target drawing | `missing_target_drawing` | unresolved; `insufficient_evidence` | 0 | 0 |
| 10 | source and target in different revisions | `revision_relationship` | no view link (`not_applicable`); no native candidate in a view | 0 (CORE 3B owns revisions) | 0 |
| 11 | shared body-text mention without physical subject continuity | audit scenario `ambiguous_plus_printed_body_mention`, `different_mark_plus_printed_body_mention` | projection keeps the ambiguous/unresolved view state; native layer adds no match for different marks | page-level type-level comparison only when the same mark/property/direction exists | advisory only (see G) |
| 12 | valid independent relation with separately proven subject continuity | audit scenario `same_subject_plus_printed_body_mention` | admitted link; 1 native match; `subject_candidate_match` | 1 equal type-level comparison | 0 |

The projection never converted an unproven candidate into an admitted comparison and
created no finding in any case.

---

## F. One production correction

**Files changed:** `bim_review_engine/bim_engine/view_references.py` and one new test file.

**Correction:** the read-only projection now consumes the already-admitted native
general-annotation subjects from the resolved source/target views, identifies them with
the comparator's value-independent `(element_identifier, property, direction)` identity,
and exposes them as candidate evidence with explicit provenance. The legacy note-subject
signature no longer contains the compared numeric value.

**Deliberately not changed:** relationship admission, the CORE-Q5 view gate, the
comparator, the evidence store, schema v18, `INDEX_RULE_VERSION`, the provider/OCR/VLM
paths, the desktop shell, the installer and installed data. `VIEW_REFERENCE_VERSION`
stays `1.1.0` because it is embedded in `link_key`; the additive native layer has its own
`NATIVE_SUBJECT_EVIDENCE_VERSION = 1.0.0`.

**NO-CHANGE alternative considered and rejected:** merging native subjects into the legacy
`subjects_by_view` pool would have changed target-heading classification (a bare marker
bubble could become a `section_marker_bubble` because of a nearby native dimension text)
and the legacy `_property_gate` (which requires a note binding on at least one side).
That would have changed relationship admission and comparison authority. CORE-Q6 therefore
keeps the native layer separate and read-only.

---

## G. Independent-relation safety audit

Method: production extraction → indexing → reference resolution → view detection →
comparison. The independent relation is created by a **printed body text**
`Sja C50.901` on the source sheet (which the production reference extractor turns into a
`note_reference` and a `drawing_mentions_drawing`/`direct` edge), not by injecting a row.
Evidence: `snapshots/core_q6/independent-relation-audit.json`.

| Question | Result | Evidence |
|---|---|---|
| 1. Can an ambiguous callout coexist with a body-text mention and enable a wrong-view subject comparison? | **PROVEN — but not a view or instance claim.** The ambiguous callout remains ambiguous in the projection. The independent mention makes the comparator's view gate `not_applicable`, so a **page-level type-level** comparison and an advisory `conflicting_dimension`/`possible_inconsistency` finding are produced. The comparison has `scope=type_level`, `relationship={}`, `cross_view=null`, `evidence_authority=native_mark_association_candidate`, `provenance_class=deterministic_native_advisory`; it does not claim the callout's view, a physical instance or a revision chronology. | audit scenarios `ambiguous_plus_printed_body_mention`, `callout_only_ambiguous` |
| 2. Can a shared-section relation admit two different physical subjects with the same printed mark? | **PROVEN LIMITATION, not a false physical claim.** The shared-section gate (`_shared_section_context_pairs`) admits only page-level context (same discipline/project, current source/identity, a shared section/detail target). The resulting comparison is explicitly `type_level`, `deterministic_native_advisory`, `advisory_type_level_printed_mark_association`, with the operator note that it is not a physical instance. The real set has 13 such comparisons; all are `type_level`, none carries a view-reference relationship. | `independent-relation-audit.json` `real_reference`; unit test `test_shared_section_context_is_only_page_level_relatedness` |
| 3. Does a valid independent relation provide subject continuity, or only page-level relatedness? | **Only page-level relatedness.** The mention path has `relationship={}`; the shared-section path records `edge_basis=shared_section_reference_context` with no `element_mark`/`properties`/`direction`. Neither payload asserts view or instance continuity. | audit artifact + unit test |
| 4. Are property and direction semantics still enforced? | **Yes.** The comparator uses `dimension_subject` including property and direction; the smoke case `similar_values_different_subjects` (U1 vs U9, equal values) produces no comparison and no projection match. | `test_equal_values_with_different_marks_do_not_match`, `projection-scenarios.json` |
| 5. Are refusal reasons and evidence preserved? | **Yes.** Callout-only ambiguity remains `view_reference_ambiguous` with `view_reference_subject_pairs_refused=1`; the projection keeps `relationship_status=ambiguous`, `relationship_basis=ambiguous_printed_view_label`, and the native evidence block. | audit scenario `callout_only_ambiguous` |
| 6. Can the same PDF evidence be counted twice as supposedly independent authority? | **PROVEN LIMITATION.** A `shared_element_mark` edge (when present) is derived from the same printed marks that form the subject; it is not independent corroboration of subject continuity. The real reference set has no `shared_element_mark` edges, and every shared-section comparison is explicitly type-level/advisory. No production code change was made. | code inspection of `_edge_subjects` / `independent_pairs`; real edge inventory |

**No false subject binding and no false discrepancy was reproduced.** The mention
exemption can produce a page-level type-level comparison when a callout is ambiguous or
even contradicts the subject's view. That comparison is honestly labelled type-level and
advisory, and it does not claim the referenced view. The read-only projection now shows
the two facts separately (ambiguous/unresolved view link vs. native candidate evidence),
so an operator can see the distinction.

**Documented traceability limitation (candidate for a later bounded slice, not done here):**
the comparison payload uses `source_view_key`/`target_view_key` for the *observation's own*
detected view even when `cross_view` is null. On the mention path those keys do not mean
"the referenced view". A future correction could rename them
(`source_observation_view_key` / `target_observation_view_key`) or omit them for
non-cross-view records. That would change the persisted payload/contract and is outside
CORE-Q6.

**Safety verdict for the exemption:** PROVEN SAFE for the persisted engineering authority
(type-level, advisory, no view/instance claim), with the two documented limitations above.
No second production correction was implemented.

---

## H. Before/after metrics

Source: `snapshots/core_q6/measurements.json`, `reference-projection-after.json`.

| Metric | Before (CORE-Q5) | After (CORE-Q6) |
|---|---|---|
| Correct resolved view relationships | 13 | 13 |
| Candidate native subjects represented | 0 | 55 observations (21 in admitted link views; 7 distinct type-level observations, 1 distinct identity) |
| Value-independent subject signatures | no (note signature included the value) | yes (native `(mark, property, direction)` + value-free note signature) |
| Incorrect projected subject matches | 0 | 0 |
| Correctly unresolved relationships | 731 | 731 |
| Projection/native admission disagreements | 0 subjects represented vs 55 admitted in the adapter | 0 (candidates only; no admission claimed) |
| Native comparisons recorded | 13 | 13 |
| Native discrepancies recorded | 0 | 0 |
| Incorrect native comparisons | 0 | 0 |
| False native discrepancies | 0 | 0 |
| Projection write side effects | 0 | 0 (SQL trace + row-count proof) |
| Evidence completeness | 0/55 admitted native subjects visible | 55/55 projected, with per-side identity/value/view/annotation provenance |
| Projection processing time | 608.7 ms (native layer withheld; pre-CORE-Q6 shape) | 805.4 ms (native adapter alone 126.1 ms) |

All required gates pass: non-writing, native comparator unchanged, CORE-Q5 unsafe
callout-only examples still refused, value differences do not change identity, identical
short marks do not promote different subjects, no new false finding, no unsupported
admission, refusals traceable, persisted review decisions intact.

---

## I. Native comparison invariance

On a disposable copy of the reference database, `run_native_dimension_comparison` was
re-run with the persisted configuration (`native_dimension_comparison_enabled=True`,
`ocr_engineering_comparison_enabled=True`, `include_ocr=True`):

| Measure | Persisted | Re-run on copy |
|---|---|---|
| Status | completed | completed |
| Pairs considered / admitted / refused | 25 / 13 / 0 | 25 / 13 / 0 |
| Equal comparisons | 13 | 13 |
| Different comparisons | 0 | 0 |
| Incompatible comparisons | 0 | 0 |
| Findings inserted / rows | 0 / 0 | 0 / 0 |
| Comparisons by state | `comparable_equal/equal_comparable`: 13 | same |
| `view_reference_status` | not_applicable | not_applicable |

The original database was not modified. The projection change is read-only and did not
alter comparator decisions, comparison identities or finding fingerprints.

---

## J. Real 44-sheet reference-set regression

Configuration: the existing reproducible reference run
`run-20261101-172443-343a0a4b` (`%TEMP%\kilo\coreq5_reference_final2`), 44 pages,
native + local OCR requested, 4 OCR pages.

| Figure | Result |
|---|---|
| Annotation rows | 2,983 |
| Supported rows | 1,602 |
| Type-level subject rows | 55 |
| Admitted view links | 13 |
| Projection statuses | admitted 13, refused 292, unresolved 435, self 4 |
| Persisted comparisons | 13 equal (`comparable_equal/equal_comparable`), 0 different |
| Persisted findings | 0 |
| Projection native source candidates | 21 observations in 3 admitted source views |
| Projection native target candidates | 0 |
| Projection native candidate matches | 0 |
| Projection admitted bindings / comparisons | 0 / 0 |
| Projection stale evidence | false |
| Projection processing | 805.4 ms median of 3 |

The projection-only change is reported separately from the native engineering results.
No subject evidence was inferred from projected candidate matches, and no comparison was
manufactured to improve metrics. The native report remains exactly the CORE-Q5 result:
13 equal, 0 different, 0 findings, `view_reference_status=not_applicable` (all 13 subject
pairs are joined by `shared_section_reference_context`, not by a printed callout).

---

## K. Tests and limitations

### Tests actually run

- `tests/test_core_q6_view_reference_consistency.py` — 17 passed (value independence,
  native identity, view-key fail-closed, production projection, read-only SQL trace,
  before/after withholding, ambiguity/refusal preservation, mention audit, shared-section
  gate, unit-mismatch honesty, evidence-unavailable fail-closed, version contract).
- Focused regression — 255 passed:
  `test_view_references`, `test_core_q1_detection_quality`, `test_core_q2_subject_identity`,
  `test_core_q3_view_label_classification`, `test_core_q4_footprint_recovery`,
  `test_core_q5_cross_drawing_binding`, `test_core_q6_view_reference_consistency`,
  `test_core3a_cross_view`, `test_core3ar_correction`, `test_core3af_failure_propagation`,
  `test_core3b_cross_revision`, `test_core3a_v1_v2_materialization`,
  `test_dimension_annotations`, `test_dimension_interpretation`, `test_drawing_set_review`,
  `test_member_profile_binding`, `test_stage4b2_native_dimension_comparison`.
- Isolated full Python suite (`tools/run_suite_isolated.py`, fresh process per file):
  234 files, **2,697 passed, 9 skipped, 2 failed, 0 crashed, 0 timeouts** (2,165.5 s).
  Artifact: `snapshots/core_q6/suite-isolated.json`.
  - **Pre-existing unrelated failure 1:** `tests/test_detection.py::test_package_has_no_network_or_ai_imports`
    — `run_liveness.py: socket` (documented pre-existing audit failure; untouched).
  - **Pre-existing unrelated failure 2:** `tests/test_stage4b_p1_provenance.py::test_review_contract_version_is_additive_minor_bump`
    — the test asserts `CONTRACT_VERSION == "1.30.0"`, but CORE-Q5 commit `08026c9`
    raised it to `1.31.0` without updating this test. This is a stale test introduced by
    CORE-Q5, not a CORE-Q6 regression; it was deliberately not fixed out of scope.
  - Six environment-gated real/OCR files report pytest exit 5 ("1 skipped", no tests
    collected) and are not failures: `test_installer_phase1_frozen_ocr`,
    `test_installer_phase1s_frozen_authority`, `test_ocr_stage3_real`,
    `test_offline_core1_real`, `test_offline_core2_real`,
    `test_wp1_project_metadata_ocr_real`.

Not run: Rust/desktop suites (no Rust/desktop source changed), installer/packaging,
network/provider inference, OCR inference, the Defender-flagged WP9-R binary. The
single-process full suite was not run (the known Windows CPython access-violation risk);
the isolated per-file result is reported as such and is not a single-process full-suite
pass.

### Limitations

1. The synthetic fixtures prove admission semantics, not real-world drawing accuracy.
2. The real 44-sheet projection has native candidates only in source views; it does not
   exercise a real admitted *target*-view candidate match. Synthetic production-pipeline
   cases do.
3. The shared-section production fixture was not constructed (the CORE-Q5 title-block
   helper does not emit the title/discipline fields the gate needs); the shared-section
   audit relies on the real reference set's 13 production comparisons plus a gate-level
   unit test. It is not a synthetic end-to-end shared-section fixture.
4. `source_view_key`/`target_view_key` naming in the comparison payload remains ambiguous
   for non-cross-view records (see G). Not changed.
5. The projection now expands the `link.to_dict()` payload embedded in relationship-edge
   evidence when `reconcile.store_view_reference_edges` runs. That is the existing edge
   persistence path, not a comparison/finding write; no schema change.
6. The historical Windows CPython native access-violation risk is unchanged.

---

## L. Next recommended bounded engineering task

**Candidate: disambiguate comparison provenance view fields for non-cross-view records.**
Rename or omit `source_view_key`/`target_view_key` when `cross_view` is null (or add
explicit `source_observation_view_key`/`target_observation_view_key`), update the
comparison contract and PDF/UI labels, and add regression coverage for the mention and
shared-section paths. This is a persistence/contract presentation change; it needs its own
authorization and an independent review. It must not change comparator admission.

A second candidate, only if operator policy requires the callout to veto page-level
comparisons: make an admitted callout's view specificity constrain independent
mention/shared-section pairs. That would change established CORE-Q1..Q4 admission and
requires explicit authorization; CORE-Q6 did not implement it.

---

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

The projection correction is bounded, read-only and value-independent; the native
comparator is unchanged; the CORE-Q5 unsafe callout-only examples remain refused; the
independent-relation audit found no false subject binding or false discrepancy, only
documented page-level/type-level limitations. This report is a builder's
self-report, not an independent review or certification.
