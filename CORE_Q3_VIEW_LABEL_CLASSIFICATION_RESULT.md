# CORE-Q3 — Context-aware view-label classification

**Status:** implemented in source, local commit, unreleased, not independently
reviewed. No push, package, installer, production-data or release change.

**Verdict:** IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW (subject
to the limitations in §11).

---

## 1. Repository baseline

Verified before any edit:

| Item | Value |
|---|---|
| Repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `052f45add3981e37535d0244cbe34ed9d4209fd1` |
| Tree | `07750c1a5e6778de06501acd912108368c2fef54` |
| Working tree | clean |
| Schema | 18 |
| Review contract | 1.30.0 |
| Dimension annotation | 2.8.0 |
| Index rule | 2.7.2 |
| Native comparator | 1.12.0 |

The CORE-Q2 checkpoint is preserved. No reset, clean, force-push, push, package,
installer, signing or distribution action was performed.

---

## 2. Capability and reuse inventory

The relevant production path is:

```
extract_page
  → detect_drawing_views          (view declarations; heading + local scale)
  → _mark_labels                  (standalone printed element-mark candidates)
      → _mark_context             (view-title / callout / element proximity context)
  → detect_dimension_annotations
      → _mark_association         (footprint containment + near-edge band)
      → _member_profile_association
      → _view_heading_contexts / _view_heading_association
  → DimensionAnnotation evidence → persisted dimension_annotations
  → native_dimension_comparison
```

Existing assets that were reused instead of duplicated:

* `_VIEW_WORD_RE` — the pre-existing subject-heading vocabulary (`SNIÐ`, `DEILI`,
  `HLIÐ`, `SECTION`, `DETAIL`, `ELEVATION`, `SMÁATR`).
* `_view_heading_mark` — already documents and refuses a single-letter V family
  as a view label when a *subject* is being selected from a heading.
* `_mark_context` — existing view-title/callout context classification.
* `_mark_association` — existing containment, near-edge band, competing-mark
  refusal and evidence serialization.
* `_view_heading_contexts` — existing view-overall-extent subject rule.
* `visual_schema._VIEW_TITLE_WORDS` — existing Icelandic/English view-title
  vocabulary, used as the reference for the additional label words.

Missing behaviour: `_mark_context` only recognises the narrow subject-heading
words. The reference collection prints elevation titles as `ÁSYND 1:50`, which is
not in that narrow set, so a V-family label beside such a title fell through to
`context="element"`. `_view_heading_mark` correctly refused V-family **heading
subjects**, but `_mark_labels` did not apply the same role distinction to
**element-mark labels**.

No second pipeline, comparator, schema, provider, OCR model, VLM or vocabulary
classifier was added.

---

## 3. Reproducible defect evidence

Fixture scene `view_heading_inside` (real PDF, production extraction → indexing):

```
pad footprint 1500 mm at 1:50
V1 printed at (212.0, 269.25)-(224.23, 282.99)
"ASYND 1:50" printed on the same line at (242.0, 269.25)-(298.69, 282.99)
```

Before correction (HEAD `052f45a`, dimension rule 2.8.0) through the production
pipeline:

```
status            supported
identity_scope    type_level_printed_mark
property_name     marked_element_extent
mark_association  status=associated, mark=V1, subject_identifier=TYPELEVEL:V1
```

The full captured evidence is `snapshots/core_q3/before-after.json`. It includes
the rule-level state:

```
before: _mark_context(V1) = "element"; V1 in _mark_labels = true
after:  _mark_context(V1) = "element" (unchanged);
        _classify_view_label_roles(V1) = view_heading,
        basis=same_line, heading_text="ASYND 1:50", scale_evidence=inline;
        V1 still in _mark_labels but excluded from element candidates
```

The defect is therefore **semantic eligibility**, not text extraction or geometry:
the text is extracted correctly, the view declaration is not needed for the
role, and the V identifier is admitted because the existing vocabulary does not
recognise the printed elevation word.

---

## 4. Ground truth: positive and adversarial cases

`tests/_core_q3_fixture.py` writes real PDFs; `tests/test_core_q3_view_label_classification.py`
runs them through `ProcessingController` → `IndexingController` and asserts only
persisted rows. No expected identity or role is written to the database. Every
scene is a real PDF, so the production extractor must return the printed `V1` and
heading text for any assertion to pass; extraction is exercised, not mocked. None
of the fixture scenes has a cross-drawing relationship edge, so the expected
downstream comparison outcome is 0 comparisons; the reference run's 13 equal
comparisons are unchanged.

| # | Scene | Expected before | Expected after | Result |
|---|---|---|---|---|
| 1 | `V1` + `ASYND 1:50` inside measured footprint | `TYPELEVEL:V1` (unsafe) | no subject; `printed_view_label` refusal, role `view_heading` | pass |
| 2 | `V2` plain element mark | `TYPELEVEL:V2` | `TYPELEVEL:V2` | pass |
| 3 | `V3` near but not part of an `ASYND 1:50` title | `TYPELEVEL:V3` | `TYPELEVEL:V3` | pass |
| 4 | `V1` heading elsewhere; `V2` element mark in footprint | `TYPELEVEL:V2` | `TYPELEVEL:V2` | pass |
| 5 | Two literal `V1` occurrences, different roles | both subjects (unsafe) | heading occurrence refused; element occurrence `TYPELEVEL:V1` | pass |
| 6 | Vertically printed heading (`V1` + `ASYND` + `1:50`) | `TYPELEVEL:V1` (unsafe) | refusal, role `view_heading` | pass |
| 7 | Heading word and scale split into separate spans | `TYPELEVEL:V1` (unsafe) | refusal, `scale_evidence=adjacent` | pass |
| 8 | `V1` view label + `U1` element mark in one footprint | ambiguity refusal for both | `TYPELEVEL:U1`; V1 recorded as `excluded_view_labels` | pass |
| 9 | `V1` attached to `ASYND` with no local scale | `TYPELEVEL:V1` (unsafe) | `printed_view_label` refusal, role `possible_view_heading` | pass |
| 10 | Existing non-V marks (`U1`, `K2`) | both subjects | both subjects | pass |

Rule-level tests additionally cover: same-line and stacked title membership,
unrelated-nearby non-membership, non-V marks never entering the classifier, the
label vocabulary being a strict superset of the subject-heading vocabulary (so no
new view-overall-extent comparison subject is created), and the association
partition (refuse a view label only; keep a real mark and record the exclusion).

Limitations of the fixture set are stated in §11.

---

## 5. Classification rule and implementation rationale

**Rule.** A printed single-letter V identifier (`V1`, `V-2`, ...) is a view label
when it is *structurally part of a printed title cluster* that contains a
recognised view-kind word:

* same printed line, separated by no more than `max(32 pt, 3 × text size)`; or
* stacked in the same printed column, separated by no more than
  `max(28 pt, 3 × text size)`.

The role is **proven** when the same cluster also carries a local scale
declaration, either inline (`ÁSYND 1:50`) or as a separate span on the same title
line/column. The role is **unresolved** when the view word is attached but no
local scale exists; that case is refused rather than promoted. A view word that
is merely nearby but not structurally attached does not prove a view role: if it
lies within the conservative ambiguity bound (`max(30 pt, 3 × text size)`) the
case is refused, otherwise the identifier keeps its element eligibility. The
spelling alone is never a rejection: `V2` with no heading remains an element mark,
and the existing `U`/`K` path is untouched.

**Why this is not a second vocabulary classifier.** `_VIEW_WORD_RE` remains the
narrow, pre-existing *subject-heading* vocabulary. `_VIEW_LABEL_WORD_RE` is the
same expression plus the common Icelandic elevation/view words (`ÁSÝND`/`ASYND`,
`ÚTSÝN`/`UTSYN`, `GRUNNMYND`). The additional words only classify a **label
role**; they deliberately do not admit a `view_overall_extent` subject, so no new
comparison surface is created. The two expressions are one vocabulary with an
explicit narrow subject subset, not two competing dictionaries.

**Why the change is at semantic eligibility, not extraction/geometry.** The
reference text, view detection and footprint geometry already work. The wrong
decision was treating the V label as an element candidate after containment. The
correction filters that candidate set and preserves every geometric gate.

**Safety properties preserved.**

* Footprint containment and the near-edge/line bands are unchanged.
* The CORE-Q2 competing-mark refusal is unchanged for element marks; a view label
  no longer participates in that competition, so a real mark is not made
  ambiguous by a view label.
* Property semantics (`marked_element_extent`, `view_overall_extent`,
  `member_transverse_extent`) are unchanged.
* Comparison admission, revision identity, review decisions and persisted
  evidence history are untouched.
* A refusal is explicit and persisted; it never becomes a subject and never
  silently falls back to a provider or a model.

---

## 6. Changed functions and files

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/dimension_annotations.py` | Added `_VIEW_LABEL_WORD_RE`, `_V_FAMILY_RE`, `_TITLE_SCALE_RE`, `_title_relative`, `_title_has_scale`, `_classify_view_label_roles`; `_mark_association` accepts `view_label_roles`, partitions view labels out of element candidates, emits a `printed_view_label` refusal or an `excluded_view_labels` evidence list; `detect_dimension_annotations` computes the per-page role map; `DIMENSION_ANNOTATION_VERSION` 2.8.0 → 2.9.0. |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.7.2 → 2.7.3 so existing indexes re-queue. |
| `bim_review_engine/tests/_core_q3_fixture.py` | New real-PDF ground-truth builder set. |
| `bim_review_engine/tests/test_core_q3_view_label_classification.py` | New 19-test adversarial/rule-level regression gate. |
| `bim_review_engine/tests/test_core_q1_detection_quality.py` | Version pin advanced to 2.9.0. |
| `snapshots/phase5h/phase5h-baseline-manifest.json` | Logged Phase 5H code-registry rebaseline for `constants.py`. |
| `snapshots/phase5i/phase5i-integrity.json` | Frozen baseline-manifest hash and transition record updated. |
| `snapshots/core_q3/*` | Evidence pack. |
| `AGENTS.md`, `CHANGELOG.md` | Current-state documentation. |

No schema, comparator, provider, OCR, VLM, desktop, installer or installed-data
change.

---

## 7. Before/after metrics

Focused fixture set (10 production scenes + rule-level tests; identical inputs
and configuration).

| Metric | Before | After |
|---|---|---|
| View-label roles correctly identified | 0 | 5 (4 proven headings + 1 unresolved heading) |
| Incorrect view-to-element admissions | 5 | 0 |
| Correct V-family element associations | 4 | 4 |
| Incorrectly rejected legitimate marks | 0 | 0 |
| Proven view headings correctly excluded | 0 | 4 |
| Unresolved heading attachments correctly refused | 0 | 1 |
| Accepted subject associations (fixture set) | 11 | 7 |
| Confirmed comparisons (fixture set, no cross-drawing edges) | 0 | 0 |
| False engineering discrepancies | 0 | 0 |
| Evidence completeness | no view-label evidence | role, basis, heading text/bbox, origin, scale evidence and footprint persisted for every refusal/exclusion |

The five removed admissions are the five V view-label occurrences in scenes
1, 5 (heading occurrence), 6, 7 and 9. The four preserved V-element associations
are scenes 2, 3, 4 and 5 (element occurrence). The competing case 8 changed from
an ambiguity refusal that lost `U1` to a correct `TYPELEVEL:U1` association with
the view label preserved as excluded evidence.

Reference 44-sheet collection (real client drawings used locally, not committed):

| Metric | Before (rule 2.7.2) | After (rule 2.7.3) |
|---|---|---|
| Annotations | 2 983 | 2 983 |
| Supported | 1 602 | 1 602 |
| Ambiguous | 997 | 997 |
| Observed | 217 | 217 |
| Partial | 5 | 5 |
| Refused | 162 | 162 |
| Subjects | 53 | 53 |
| Subject scopes | 20 profile, 32 printed mark, 1 view heading | identical |
| Equal comparisons | 13 | 13 |
| Different comparisons | 0 | 0 |
| Findings | 0 | 0 |
| Per-row differences (all fields except `run_id`, `extractor_version`, `created_at`) | — | **0 / 2 983** |

The reference collection prints `V1..V6` in circles with `ÁSYND 1:50`, but they
are outside every measured footprint, so the old rule produced no false subject
on those sheets. The new rule therefore changes no real reference row; the
unsafe admission is reproduced and eliminated on the engineering-realistic
fixture. This is a safety correction, not a real-project discrepancy detection
improvement.

---

## 8. 44-drawing regression

* Source: a local copy of the same 44 PDFs used by the CORE-Q2 reference run.
  All 44 file names and SHA-256 values match the recorded baseline `run_files`
  (0 mismatches), so the comparison is byte-identical.
* Baseline run: `run-20261101-080020-9561ad47` (rule 2.7.2, 2 983 rows).
* After run: `run-20261101-091855-e8ae5320` (rule 2.7.3, 2 983 rows).
* Equivalent configuration (`build_full_review_config(..., ocr_enabled=True)`,
  44 pages, 4 OCR pages with runs).
* Result: annotation key sets identical; 0 row differences; identical status
  counts, subjects, scopes, 13 equal comparisons, 0 different comparisons, 0
  findings.
* Evidence: `snapshots/core_q3/reference-after.json`,
  `snapshots/core_q3/reference-comparison.json`.

Every changed association or comparison was investigated: there were none.

---

## 9. Test status and known unrelated failures

| Suite | Result |
|---|---|
| Baseline focused suite before any edit | 75 passed (CORE-Q1/Q2, dimension annotations, general comparison, member profile, drawing views) |
| New CORE-Q3 focused gate | 19 passed |
| CORE-Q1/Q2 + dimension/views focused suite after the change | 94 passed (after the version pin update) |
| Targeted downstream batch (native generalisation, spatial/tagged chains, view references, Offline Core 1R-D/E/F/G, WP2A rotation, WP4A/4B, CORE 3A/3A-R/3B) | 220 passed, 1 skipped |
| Phase 5H/5I frozen-artifact guard | 4 passed |
| Isolated full Python suite (one file per fresh process) | 231 files: **2 661 passed, 9 skipped, 1 failed**, 6 environment-gated no-test files. The single failure is the pre-existing `run_liveness.py: socket` audit (`tests/test_detection.py`). Evidence: `snapshots/core_q3/suite-isolated.json`. |
| OCR-gated real tests in `.venv-ocr` | Not completed in the bounded window (the combined run exceeded 15 minutes after 20 passing tests). The standard isolated suite skips these modules because the system Python lacks `rapidocr`/`onnxruntime`. The 44-sheet reference run used `.venv-ocr` with 4 real OCR pages. |
| Single-process full suite | **not run** (the documented CPython access-violation risk; not claimed as green) |
| Desktop/Rust/installer | not run (no desktop, Rust, installer or packaging change) |

Known pre-existing unrelated issue: `tests/test_detection.py::test_package_has_no_network_or_ai_imports`
fails because `run_liveness.py` imports `socket`; this is unchanged by CORE-Q3 and
is tracked separately. The isolated runner's six `no_tests` files are
environment-gated, not failures: `test_installer_phase1_frozen_ocr.py` and
`test_installer_phase1s_frozen_authority.py` require `BIM_FROZEN_ENGINE`; the
real OCR modules (`test_ocr_stage3_real.py`, `test_offline_core1_real.py`,
`test_offline_core2_real.py`, `test_wp1_project_metadata_ocr_real.py`) require
`rapidocr`/`onnxruntime` in the running interpreter. The standard isolated suite
uses the system Python, where those modules are skipped at import. The runner
reports the exact per-file status for every file; no newly introduced failure is
hidden.

---

## 10. Evidence completeness

Every new decision is persisted in the existing `dimension_annotations` evidence
JSON (no schema change):

* refusal: `mark_refusal.kind="printed_view_label"`, `status="refused"`,
  `marks`, `mark_bboxes`, `footprint`, `view_labels[*]`;
* each `view_labels` entry: `role` (`view_heading` / `possible_view_heading`),
  `basis` (`same_line` / `stacked` / `near`), `heading_text`, `heading_bbox`,
  `heading_origin`, `scale_evidence` (`inline` / `adjacent` / `null`), `reason`;
* association with a real mark: `excluded_view_labels` carries the same
  per-label evidence while `mark_association` remains the authoritative element
  subject.

No evidence is inferred from a model, a provider, proximity alone or a filename.

---

## 11. Remaining limitations

1. **The reference collection does not exercise the rule inside a footprint.**
   Its V labels are outside every footprint, so the 44-sheet result proves zero
   regression but cannot prove a real-world removal count. The defect and the
   correction are proven on engineering-realistic synthetic PDFs.
2. **The title-cluster bounds are bounded geometry, not semantic parsing.**
   Same-line `32 pt` / `3 × size` and stacked `28 pt` / `3 × size` are deliberately
   conservative. A heading printed farther from its identifier than those bounds
   is not proven; if the view word is merely `≤ 30 pt` away it becomes an
   unresolved refusal, otherwise the V identifier keeps its element eligibility.
   A legitimate V mark attached to a view word without a local scale is refused
   (fail-closed) rather than admitted. Conversely, a legitimate V element mark
   printed directly above/below a scaled view title within those bounds could be
   classified as part of that title; the fixture set does not contain such a
   layout, and the conservative refusal is preferred to a false element identity.
   A circle/leader-specific element cue would be the next bounded refinement, not
   part of this slice.
3. **Only the V family is classified by this rule.** The existing
   `U`/`K`/other element path and the pre-existing `_mark_context` proximity rule
   are unchanged. A V identifier near a `SNIÐ` word within the old 30 pt context
   tolerance is still excluded before the new classifier runs, exactly as before;
   that is more conservative than the new structural rule.
4. **No OCR-only V label role.** OCR spans can be view labels in principle, but
   this slice classifies native printed text only; an OCR-only V label remains
   subject to the existing native-only mark path and cannot become an element
   subject.
5. **No human engineer review of the synthetic scenes.** The scenes are
   engineering-realistic drafts, not observed production sheets.
6. **No real-world discrepancy claim.** Zero false discrepancies were introduced;
   no real discrepancy was detected.

---

## 12. Recommended next bounded engineering task

**CORE-Q4 — deterministic footprint-side recovery for the per-boundary candidate
window.** CORE-Q2 proved that `SpatialIndex.rectangles_with_axis_bounds` keeps
only the first 12 strokes per measured boundary, losing a real closed footprint
on 15 reference rows (none currently carries an eligible mark). Correct that
window with the same fail-closed containment and mark rules, re-run the 44-sheet
row comparison, and verify that no new subject or comparison appears unless the
recovered footprint carries independent mark evidence. Do not start it
automatically.

## 13. Local checkpoint

| Item | Value |
|---|---|
| Starting HEAD | `052f45add3981e37535d0244cbe34ed9d4209fd1` |
| Starting tree | `07750c1a5e6778de06501acd912108368c2fef54` |
| CORE-Q3 implementation commit | `3be575c33dbc8f5bd109ddea870f1797a6cb6db6` |
| Implementation tree | `0c2d7af98b135a83d0c247c808dfe09d2661d904` |
| Working tree after the implementation commit | clean |
| Push / tag / package / installer / release | none |

This document is committed as the local CORE-Q3 checkpoint commit. The final
HEAD and tree of that checkpoint are reported in the handoff. The implementation
commit is traceable to the starting CORE-Q2 checkpoint; no history was rewritten.
