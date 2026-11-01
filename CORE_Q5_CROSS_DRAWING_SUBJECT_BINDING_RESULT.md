# CORE-Q5 — Evidence-Based Cross-Drawing Subject Binding

**Status:** implemented in source, unreleased, not pushed and **not
independently reviewed.** One bounded admission correction; no schema,
comparator, provider, OCR-model, VLM, scheduler, desktop, installer or
installed-data change.

**Record:** this file and `snapshots/core_q5/`.

**Final engineering principle exercised:** a drawing reference establishes
*where to look*; independent printed element evidence establishes *what object
is described*; only then may comparable properties be evaluated.

---

## A. Verified repository baseline

| Item | Value |
|---|---|
| Starting HEAD | `1223d2fb8d9eaee37c04510081ce11a0b5b1ad4b` |
| Starting tree | `2924311a18f41fdb2adbe727e9c40b129296d5aa` |
| Ending HEAD (implementation) | `08026c93820a8d16919390f83e4329aa429fd54e` |
| Ending tree (implementation) | `f35bfae6002de0f0ccbe13a2aa7b8a091a38cf28` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Worktree before work | clean |
| CORE-Q4 implementation commit | `287d297` (parent state `1223d2f`) |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.12.0 → **1.13.0** |
| `VIEW_REFERENCE_BINDING_VERSION` | — → **1.0.0** |
| `CONTRACT_VERSION` | 1.30.0 → **1.31.0** |
| `INDEX_RULE_VERSION` | 2.7.4 (unchanged) |
| `DIMENSION_ANNOTATION_VERSION` | 2.10.0 (unchanged) |
| Schema | v18 (unchanged) |

No push, tag, packaging, installer or distribution action was taken. No
Defender-flagged binary was executed. No installed data was read or written;
all runs used disposable `%TEMP%` databases.

**Impacted components**

| Component | Change |
|---|---|
| `bim_engine/native_dimension_comparison.py` | Printed view-reference scope gate, report fields, persisted refusal/binding provenance |
| `bim_engine/skill_dimension.py` | `general_annotation_dimensions` carries the persisted `view_key` on the value object (it was already in `evidence_geometry`) |
| `bim_engine/detection.py` | Coverage limitation and engineering-gap propagation for a view-reference refusal |
| `bim_engine/review_contract.py` | Additive exposure of the gate status/counts; `CONTRACT_VERSION` 1.31.0 |
| `tests/_core_q5_fixture.py`, `tests/test_core_q5_cross_drawing_binding.py` | New synthetic production-pipeline ground truth |

---

## B. Capability inventory

Classifications: **IMPLEMENTED** (code exists), **INTEGRATED** (wired into the
production pipeline), **TESTED** (covered by executed tests), **INCOMPLETE**,
**MISSING**.

| Capability | State | Exact evidence |
|---|---|---|
| Drawing identity (printed title block, revision, project, per-field origin) | IMPLEMENTED, INTEGRATED, TESTED | `drawing_identity.py`; persisted `drawing_identities`; `_same_printed_base_identifier`, `_printed_identity_refusal`; `tests/test_core3b_cross_revision.py` |
| Page identity / run pages | IMPLEMENTED, INTEGRATED, TESTED | `run_pages`, `pages`; `_contexts` in `native_dimension_comparison.py` |
| Native drawing references | IMPLEMENTED, INTEGRATED, TESTED | `references.py` → `reference_candidates`/`references`; real run 744 references (479 `callout_target` `resolved_unique`) |
| Section/detail callouts | IMPLEMENTED, INTEGRATED, TESTED | `references.py` marker-above-number extraction; real markers are `callout_marker_above` (all persisted as kind `unknown`) |
| Referenced drawing numbers | IMPLEMENTED, INTEGRATED, TESTED | `_resolve_references` / `IndexStore`; `drawing_references_drawing` edges |
| Referenced view/detail identifiers | IMPLEMENTED, INTEGRATED, TESTED | `view_references.py` printed callout label → printed heading |
| View headings and target-view resolution | IMPLEMENTED, INTEGRATED, TESTED | `drawing_views.py` `detect_drawing_views`, `resolve_target_view`; `tests/test_drawing_views.py` |
| `view_references` gate | **INCOMPLETE (by design)** | `view_references._property_gate`; 13 admitted links in the real run, **0** with target/source subjects |
| Source/target reference provenance | IMPLEMENTED, INTEGRATED, TESTED | `ViewReferenceLink.to_dict`; `evidence_json` (source view, marker bbox, target candidates, refusal reason) |
| Engineering subject identity | IMPLEMENTED, INTEGRATED, TESTED | `dimension_annotations` mark association → `TYPELEVEL:<mark>`; `skill_dimension.dimension_subject` = `(identifier, property, direction)` — **value is not an input** |
| Subject-property admission | IMPLEMENTED, INTEGRATED, TESTED | `_admitted_observations`, `general_annotation_dimensions`, `native_tagged_dimension_observations` |
| Cross-view comparisons (same sheet) | IMPLEMENTED, INTEGRATED, TESTED | `cross_view_comparison.py`; CORE 3A/3A-R/3A-F suites |
| Cross-revision comparisons | IMPLEMENTED, INTEGRATED, TESTED | `_proven_revision_page_pairs`; CORE 3B/3B-R/3B-F/3B-P suites |
| Cross-drawing page-pair comparisons | IMPLEMENTED, INTEGRATED, TESTED | `_general_annotation_subjects` + `_shared_section_context_pairs`; real run 13 equal comparisons |
| Cross-drawing **view-scoped** subject binding | **IMPLEMENTED, INTEGRATED, TESTED by this slice** | `_view_reference_subject_gate`; 12 new tests |
| `view_references` property comparison writer | **MISSING (intentional)** | `to_dict` hard-codes `comparison_admitted=False`, `comparison_record_written=False` |

### Exact condition keeping the `view_references` gate closed

It is **not** a reference-extraction failure. In the real 44-sheet run the
projection admits 13 printed callout → unique-target-view links. The gate is
closed at three later points:

1. **Missing subject layer.** `view_references.subject_observations_from_annotations`
   accepts only annotations whose `property_status == "type_level_note_binding"`.
   All current admitted geometry subjects use `geometric_extent_only` /
   `type_level_printed_mark` / `type_level_member_profile`; every target view in
   the real run has **0** subjects.
2. **Value coupling.** `_property_gate` matches `_subject_signature`, which
   includes the property **values**. A same subject with a different value could
   never match — the exact opposite of the CORE-Q5 requirement.
3. **Projection-only design.** The link is navigation/context evidence and
   explicitly writes no comparison.

So the closure is a **combination of missing subject identity and an
admission-policy restriction**, not missing target drawings. CORE-Q5 does not
open this projection gate; it uses the *same stored evidence* as a scope
constraint in the comparison engine and records the two decisions separately.

---

## C. Real reference inventory (44-sheet reference set)

Read-only aggregate from the disposable analysis database; sheet identifiers are
not committed to the snapshot.

| Metric | Value |
|---|---|
| Pages | 44 |
| Native references | 744 |
| `callout_target` references | 494 (479 `resolved_unique`, 15 `resolved_self`) |
| `body_standalone` references | 154 (48 `resolved_unique`) |
| `note_reference` references | 52 (`resolved_unique`) |
| `title_block_identity` references | 44 (`resolved_self`) |
| View-reference links evaluated | 744 |
| Source callout assigned to a grounded source view | 619 |
| **Admitted view links** | **13** |
| View links refused | 292 (non-view references / source-view not grounded) |
| View links unresolved | 435 |
| View links self | 4 |
| Distinct source views / target views / target drawings | 3 / 10 / 2 |
| Admitted links with an independently admitted target subject | **0** |
| Dimension annotations | 2 983 (1 602 supported) |
| Subject associations | 55 (`type_level_printed_mark` 32, `type_level_member_profile` 22, `type_level_view_heading` 1) |
| Persisted comparisons | 13 `comparable_equal` |
| Persisted findings | 0 |

**Interpretation:** the real set has genuine drawing and view references, and
13 of them resolve to exactly one target view. It has **no independently
admitted target-view subject** for those links. Therefore a view-reference-based
property comparison is *correctly* not attempted: there is nothing to bind, not
a broken extractor. The 13 existing equal comparisons come from the established
cross-drawing type-level path (shared printed mark + shared section/detail
context), not from view references.

---

## D. Evidence contract

The contract separates three independent questions. A positive answer to one
never implies the next.

### A. Does the source reference identify the target drawing/view?

Required:

1. a native printed callout label and a native target drawing number;
2. the drawing number resolves to exactly one registered page;
3. the callout is assigned to a grounded source view (containing closed frame or
   a unique printed declaration anchor — never distance-only);
4. the callout label equals exactly one printed target-view heading after only a
   generic view-kind word (e.g. `SNIÐ`) is removed;
5. the target is not the source page/view.

`admitted | ambiguous | refused | unresolved | self_reference` is recorded. A
view reference may be admitted as **navigation** while Question B or C is
refused.

### B. Does the relationship identify the same physical engineering subject?

Required for this slice:

1. the same **value-independent** type-level subject tuple
   `(explicit printed element mark, property name, direction)` is independently
   admitted on both pages by the existing annotation evidence (native line +
   terminations + agreeing scale + footprint/mark association);
2. the source reading's persisted `view_key` equals the referenced source view;
3. the target reading's persisted `view_key` equals the uniquely resolved target
   view;
4. the pair is genuinely cross-drawing (different complete printed title-block
   identifiers); a same-printed-base pair remains a revision relationship owned
   by CORE 3B;
5. the pair has no independent relation (explicit drawing mention or shared
   section/detail context) that already authorizes it. Such a pair keeps its
   established admission;
6. the comparison input is current, native and project/discipline compatible.

**The compared value is never an input to the subject key.** Equal values are
not evidence of identity; different values remain a visible discrepancy.

### C. Are the properties genuinely comparable?

The unchanged comparator still requires the same property semantics
(`marked_element_extent`, `member_transverse_extent`, etc.), compatible units and
scale basis, and valid source evidence. A view reference never substitutes for
this check.

### Admitted vs refused

| Relationship | Subject binding | Comparison |
|---|---|---|
| Drawing/view callout admitted | readings in the referenced views | comparator runs; equal = comparison, different = advisory finding |
| Drawing/view callout admitted | a reading is outside the referenced view | **refused** (`view_reference_subject_outside_view`), no finding |
| Callout ambiguous | — | **refused** (`view_reference_ambiguous`), no finding |
| Callout refused/unresolved | — | **refused**, no finding |
| No callout between the subject pages | existing relation rules | unchanged |

---

## E. Adversarial fixtures

All fixtures are **synthetic PDFs** consumed by the production pipeline
(extract → index → reference resolution → view detection → native comparison).
Nothing writes an expected row into the database. Files:
`tests/_core_q5_fixture.py`; assertions:
`tests/test_core_q5_cross_drawing_binding.py`.

| # | Scene | Source → target | Subject / property | Values | Expected |
|---|---|---|---|---|---|
| 1 | `same_subject_equal` | C50.900 view `1 SNIÐ` callout `1` → C50.901 view `1 SNIÐ` | `TYPELEVEL:U1`, `MARKED_ELEMENT_EXTENT`, horizontal | 2 000 / 2 000 | equality |
| 2 | `same_subject_different` | identical evidence relationship to #1 | identical | 2 000 / 2 100 | supported discrepancy |
| 3 | `two_subjects_in_target_view` | target view contains U1 2 100 and U2 3 000 | U1 only has a source counterpart | 2 000 / 2 100 | U1 discrepancy, never U2 |
| 4 | `shared_reference_no_shared_subject` | callout resolves; marks U1 vs U3 | none shared | 2 000 / 2 000 | refusal |
| 5 | `ambiguous_target_view` | callout label `1`, two target views headed `1 SNIÐ` | U1 | 2 000 / 2 100 | refusal (`view_reference_ambiguous`) |
| 6 | `missing_target_drawing` | callout to C50.998 absent | U1 | — | unresolved reference, no comparison |
| 7 | `incompatible_properties` | callout resolves; U1 marked extent vs `HEB160` profile | different subject/property semantics | 2 000 / 2 100 | refusal |
| 8 | `revision_relationship` | C50.900 issue A vs C50.900 issue B | U1 | 2 000 / 2 100 | no cross-drawing binding; revision semantics untouched (CORE 3B suite owns the revision proof) |
| 9 | `similar_values_different_subjects` | callout resolves; U1 vs U9 | different marks | 2 000 / 2 000 | no binding |
| 10 | `ocr_only_reference` | raster-only callout pixels | U1 | 2 000 / 2 100 | no native reference, no comparison |
| 11 | `repeated_target_identifier` | two sheets both print C50.901 | U1 | 2 000 / 2 400 | ambiguous target page, no comparison |
| 12 | `conflicting_view_subject` | callout → view `1 SNIÐ` containing U2; U1 exists only in a different view | U1 | 2 000 / 2 200 | refusal (`view_reference_subject_outside_view`), no finding |

Every admitted-pair record carries both sides: source/target page UID, drawing
identifier, view key/heading, callout label, source/target text bbox, mark bbox,
property, direction and values. The fixtures specify the same evidence on both
PDF sides by construction (printed frames, headings, local scales, footprints,
marks, extension lines and callout glyphs).

---

## F. Baseline failure analysis

Executed before the change (`snapshots/core_q5/scenario-before.json`).

| Stage | Finding |
|---|---|
| 1. Source PDF extraction | Passed for every scene |
| 2. Source callout recognition | Passed; 10 native callout references |
| 3. Target drawing identification | Passed; unique for all but #6/#11 (correctly unresolved/ambiguous) |
| 4. Target view resolution | Passed; #5 correctly ambiguous, so **no wrong target view existed** |
| 5. Subject identity | Passed for #1–#3; the pipeline correctly found `TYPELEVEL:U1` |
| 6. Property compatibility | Passed; incompatible properties (#7/#9) never paired |
| 7. Evidence admission | **Earliest defect**: `_general_annotation_subjects` admitted a subject pair from *any* same-mark reading on the two pages, ignoring the callout's resolved view and the reading's own view assignment |
| 8. Comparison execution | Therefore produced a comparison for #5 and #12 |
| 9. Finding materialisation | Therefore produced **2 false discrepancy findings** |

The defect is **not a missing capability**. The engine already supported
cross-drawing type-level comparisons (real run: 13 equal comparisons). The defect
is an **over-broad admission**: a drawing reference was used at page level while
the reference actually identifies a specific view.

The separate `view_references` gate closure (Section B) remains a missing
subject-evidence layer and a value-dependent signature; it is not the cause of
the false admissions because the engine never consumed that projection.

Correct safety refusals that were already intact: #4, #6, #7, #8, #9, #10, #11
(7 scenes).

---

## G. Implementation decision

One bounded correction, no new comparator or graph:

1. **`_view_reference_subject_gate`** (native_dimension_comparison.py) reads the
   existing read-only `view_references` projection and scopes only cross-drawing
   pairs that have a general-annotation subject candidate and **only** callout
   relations. It requires the source/target observation `view_key` to equal the
   referenced source/target view keys. It produces an admitted or refused gate
   with a persisted reason and two-sided evidence.
2. The main page-pair loop consults the gate **after** identity/source checks and
   **before** the revision check. A refused gate is persisted like every other
   performed-but-not-comparable pair and never becomes a finding.
3. A pair joined by an explicit drawing mention or the shared section/detail
   context is exempt (independent evidence). A same-printed-base revision pair is
   exempt (CORE 3B owns it).
4. A cheap callout-reference prefilter avoids building the projection when no
   scoped pair has a printed callout.
5. `general_annotation_dimensions` now exposes the persisted `view_key` on the
   value object, which was already present in `evidence_geometry`. This is the
   minimum needed for the gate; it does not change the page-level subject.
6. The report/contract exposes status, considered/admitted/refused counts,
   refusal counts and a coverage limitation. A refused view binding makes
   engineering coverage **partial** (`view_reference_refused`).

Not done: no schema, no new edge type, no change to
`view_references.comparison_admitted`/`comparison_record_written`, no comparator
change, no provider/OCR/VLM change, no UI/PDF layout change, no installer.

---

## H. Before / after verification

Synthetic production-pipeline scenes (`scenario-before.json`,
`scenario-after.json`). “Admitted” counts both equal and different comparable
rows.

| Metric | Before | After |
|---|---|---|
| Source references extracted | 10 | 10 |
| Admitted source-target view links | 6 | 6 |
| Incorrect target-view resolutions | 0 | 0 |
| Valid subject bindings (the 3 intended cases) | 3 | 3 |
| **Invalid subject bindings** | **2** | **0** |
| Correct refusals (of 9 refusal cases) | 7 | **9** |
| **Invalid comparisons admitted** | **2** | **0** |
| Equal comparisons | 1 | 1 |
| True discrepancies detected | 2 | 2 |
| Missed discrepancies | 0 | 0 |
| **False discrepancies** | **2** | **0** |
| Findings with complete two-sided evidence | 4 (2 false) | 2 (both true) |
| Detection time, 12 scenes (sum) | 0.207 s | 0.080 s* |

\*Wall-clock sums vary by process/OS load; this is not a controlled benchmark.
On the real 44-sheet set detection was 0.486 s before and 0.692 s after; the
gate was `not_applicable` there, so it built no projection. The reference
projection itself costs ~0.31–0.40 s for 744 references when it is needed; see
Section K.

Acceptance gates:

1. **Known-value cross-drawing discrepancy end-to-end** — yes: scene #2,
   production finding with both sides and values 2 000 / 2 100.
2. **Subject identity independent of value** — yes: scenes #1/#2 share the same
   `subject_key`, element mark, property, direction and binding basis; only the
   values differ. Asserted by the test.
3. **No known wrong target-view resolution** — yes; the ambiguous view is refused
   before a target is selected.
4. **No known wrong subject binding** — yes after the correction; #5 and #12
   refused.
5. **No known false discrepancy** — yes after the correction.
6. **Correct refusals remain intact** — yes; #4, #6–#11.
7. **Both sides retain source-page and location evidence** — yes for the
   admitted comparisons (page UID, drawing id, view key/heading, callout bbox,
   text bbox, coordinates); the refused rows retain the same attempted evidence.
8. **CORE-Q1–Q4 unchanged** — 222 related tests pass; the 44-sheet reference run
   is row-identical.
9. **Real and synthetic reported separately** — yes, Sections C/I vs E/H.

---

## I. Real 44-sheet regression

Full re-run with the final source (native 1.13.0, `INDEX_RULE_VERSION` 2.7.4,
`DIMENSION_ANNOTATION_VERSION` 2.10.0), local OCR only, no provider.

| Metric | CORE-Q4 baseline (1.12.0) | CORE-Q5 (1.13.0) |
|---|---|---|
| Pages | 44 | 44 |
| Annotations | 2 983 | 2 983 |
| Supported | 1 602 | 1 602 |
| Ambiguous / observed / partial / refused | 997 / 217 / 5 / 162 | 997 / 217 / 5 / 162 |
| Subject associations | 55 | 55 |
| Scopes | 32 printed mark / 22 member profile / 1 view heading | identical |
| Comparisons | 13 equal, 0 different | 13 equal, 0 different |
| Findings | 0 | 0 |
| `pairs_considered` / admitted / refused | 25 / 13 / 0 | 25 / 13 / 0 |
| `related_page_pairs` | 108 | 108 |
| View-reference gate | — | `not_applicable` (`no_cross_drawing_subject_pair`) |
| Engineering coverage | complete | complete |
| Detection time | 0.486 s | 0.692 s |
| Index / extract / total | 34.746 / 7.211 / 42.443 s | 26.023 / 10.800 / 37.515 s |

**No subject, comparison, finding or coverage change.** The 13 admitted printed
view links still have no independent target subject, so the correct result is
`not_applicable`; no gate is relaxed to manufacture a real-data comparison. The
timing difference is environment variance, not a claimed optimization.

---

## J. Test outcomes (executed)

| Suite | Result |
|---|---|
| New CORE-Q5 suite | **12 passed** |
| CORE-Q1/Q2/Q3/Q4 + CORE 3A/3A-R/3A-F + 3B/3B-R/3B-F/3B-P + general annotation + view references + references + drawing views + Stage 4B-2 | **222 passed** |
| Contract/PDF/coverage/assistant-focused (`phase4e4_contracts`, `phase5c_review`, `core3bp_pdf_truth`, `wp6_review_assistant`, `offline_core1re`, `offline_core1rf`) | **124 passed, 1 skipped** |
| Isolated full Python suite (`tools/run_suite_isolated.py`, one process per file; split 0–213 + 214–232 because the 30-minute tool wall clock ended the first process) | **2 689 passed, 9 skipped, 1 failed, 0 errors, 233 files** |
| Known failure | `tests/test_detection.py::test_package_has_no_network_or_ai_imports` — pre-existing `run_liveness.py: socket` import audit (WP7-R/CORE-Q4), unrelated to CORE-Q5 but still an unresolved offline-security compliance issue |
| No-tests-collected (exit 5) | 6 OCR/real-model files requiring the isolated OCR environment (`test_installer_phase1_frozen_ocr`, `test_installer_phase1s_frozen_authority`, `test_ocr_stage3_real`, `test_offline_core1_real`, `test_offline_core2_real`, `test_wp1_project_metadata_ocr_real`) — pre-existing environment constraint |
| Desktop | `tsc --noEmit` OK; layout 128/128; analysis status OK; analysis copy 11 strings OK |
| Rust | 170 unit + 3 integration passed, 1 ignored |
| Packaging | qualification, release-publish and toolchain suites pass; `workspace_paths.tests.ps1` has the same 2 pre-existing mojibake-sibling failures |

The isolated suite was executed on the implementation before the final two
bounded edits (the review-contract exposure and the callout prefilter). The
affected suites were re-run afterwards: 124 passed / 1 skipped (contract/PDF/
coverage) and 60 passed (CORE-Q5 + CORE-Q1 + CORE 3B). The single-process full
suite was **not** run. The Defender-flagged WP9-R binary was **not** executed. No
provider request or network inference was made.

---

## K. Engineering limitations

**PROVEN (observed directly)**

- The real set has 744 references, 13 admitted printed view links, and 0
  independently admitted target-view subjects for those links.
- Before the correction, an ambiguous target view and a target view with a
  conflicting subject each produced a discrepancy finding (2 false positives).
- After the correction, both are refused and persisted with reasons.
- Subject identity is the value-independent tuple
  `(element mark, property, direction)`; scenes #1/#2 share the same
  `subject_key`.
- The 44-sheet reference run is row-identical.

**IMPLEMENTED**

- `_view_reference_subject_gate` and its report/contract/coverage integration.
- `view_key` on general-annotation observations.
- `VIEW_REFERENCE_BINDING_VERSION` 1.0.0, native comparison 1.13.0, contract
  1.31.0.

**VERIFIED (executed)**

- All tests listed in Section J; synthetic scenes; real 44-sheet re-run.

**NOT VERIFIED**

- The installed/frozen GUI, native Save As, installer and distribution — out of
  scope and not touched.
- PDF/UI rendering of the new `cross_drawing_view_reference` relationship block:
  the engine persists and the review contract exposes it, but the PDF renderer
  does not yet draw a dedicated block. Coverage limitation text does flow through
  the existing coverage channel.
- Any real-project view-reference subject binding: none exists in the reference
  collection (0 target subjects), so the positive path is proven only on
  synthetic PDFs.
- A callout-only pair that also has a body-text mention of the same drawing is
  exempt by the independent-relation rule; the gate does not override the mention.
  This is a deliberate residual limitation, not tested against a real sheet.
- The `view_references` projection still matches subjects by a value-including
  signature and only consumes note-bound subjects; it remains projection-only.
- When the gate actually applies, the comparison pass re-derives the complete
  read-only view-reference projection (~0.31–0.40 s for 744 references on this
  machine). A cheap callout prefilter avoids that cost when no scoped subject
  pair has a printed callout, and the real 44-sheet run never enters it. On a
  much larger set the projection cost scales with references; a targeted
  page-pair resolution is the obvious next optimization, not implemented here.

**BLOCKED**

- None for this slice. Distribution and the Defender-flagged binary remain
  prohibited by the standing repository rules.

---

## L. Recommended next bounded task

**Align the read-only `view_references` projection with the new engine binding:**
consume the already-admitted native type-level geometry subjects inside the
resolved views, replace the value-including `_subject_signature` with the
value-independent `(element mark, property, direction)` identity for *matching*
(while still reporting values), and expose the admitted/refused distinction in
the view-reference report. This is the exact prerequisite that keeps the
Phase 20 property gate closed and would let the UI/PDF show why a view link is
navigation only.

Do **not** implement it automatically, and do **not** turn the projection into a
second comparison writer. A separate authorization and adversarial review are
required.

---

## Final response checklist

1. **Starting HEAD/tree:** `1223d2fb8d9eaee37c04510081ce11a0b5b1ad4b` /
   `2924311a18f41fdb2adbe727e9c40b129296d5aa`.
2. **Ending HEAD/tree:** `08026c93820a8d16919390f83e4329aa429fd54e` /
   `f35bfae6002de0f0ccbe13a2aa7b8a091a38cf28` (implementation commit).
3. **Worktree/branch:** branch `review/stage3-source-freeze-2026-10-23`;
   implementation and evidence are committed locally; the worktree is clean; no
   push/tag.
4. **Exact root cause:** page-level cross-drawing subject admission ignored the
   printed callout's resolved view (and the reading's persisted view assignment);
   ambiguous/contradictory view references could therefore bind and produce false
   discrepancy findings.
5. **Capabilities reused:** native extraction, title-block/revision/project
   identity, reference resolution, `drawing_views`, the read-only
   `view_references` projection, annotation subject/property evidence, the
   existing comparator, SQLite persistence and the finding lifecycle.
6. **One production correction:** yes (view-reference scope gate and its
   truthful reporting).
7. **New source-target relationships verified:** synthetic callout → unique
   target view with both sides in the referenced views (scenes #1–#3).
8. **New subject-property bindings verified:** `TYPELEVEL:U1` /
   `MARKED_ELEMENT_EXTENT` / horizontal on C50.900 → C50.901 view `1 SNIÐ`.
9. **Synthetic discrepancies detected:** 2 (scene #2 value 2 100 vs 2 000;
   scene #3 U1 only).
10. **Real discrepancies:** 0 (none claimed).
11. **Incorrect bindings / false discrepancies:** before 2 / 2; after 0 / 0.
12. **44-sheet regression:** identical (Section I).
13. **Suites executed:** Section J.
14. **Remaining limitations/security:** Section K; unresolved
    `run_liveness.py` socket audit; no frozen binary executed; no network.
15. **Report/evidence:** this file and `snapshots/core_q5/`.
16. **Local commits:** `08026c9` (implementation + tests + evidence) and the
    follow-up documentation-evidence commit recorded in `git log`.
17. **Recommended next task:** Section L.
