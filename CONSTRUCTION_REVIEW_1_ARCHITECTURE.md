# CONSTRUCTION REVIEW-1 — Adaptive Drawing-Set Intelligence & Cross-Drawing Engineering Review

## 1. Source-grounded findings

### 1.1 What already existed (PROVEN FROM SOURCE)

The repository already contains a substantial drawing-set stack. This slice does not
replace or duplicate it:

| Capability | Owner |
|---|---|
| Native PDF text/vector extraction | `extract.py`, `indexing.py` |
| Spatial geometry / closure | `spatial.py`, `SpatialIndex` |
| Local OCR | `ocr_policy.py`, `ocr_engine.py` |
| Printed drawing identity, title block, revision | `drawing_identity.py`, `titleblock.py`, `profiles.py` |
| Drawing views and open-view segmentation | `drawing_views.py`, `view_segmentation.py` |
| Printed references, callouts, view references | `references.py`, `printed_callouts.py`, `view_references.py`, `source_pointer.py` |
| Cross-drawing graph and reconciliation | `cross_drawing.py`, `reconcile.py` |
| Grid-axis classification | `grid_axes.py` (CORE-Q10) |
| Cross-page grid correspondence (read-only) | `grid_correspondence.py` (CORE-Q12) |
| A–G engineering evidence stages | `dimension_subject_binding.py` |
| Page-scoped measurement subjects | `measurement_subject.py` (ADAPTIVE ENGINE-2A) |
| V1 native/OCR/general-annotation comparison | `native_dimension_comparison.py` |
| Duplicate-submission correspondence | `duplicate_submission.py` (GENERALIZATION-4A) |
| Adaptive analysis plan and check registry | `adaptive_analysis.py` (ADAPTIVE ENGINE-1) |
| Deterministic checks and inquiry severity | `rules.py` |
| Persistence, review contract, Results, PDFs, assistant | `storage.py`, `review_contract.py`, `desktop/`, `report_pdf.py`, `review_assistant.py` |
| Drawing-set review and reference gaps | `drawing_set_review.py` |

The source audit also established the central limitation this slice addresses:

* **289 admitted cross-drawing navigation occurrences on the 44-sheet reference do
  not produce a subject-level engineering comparison directly from those links.**
* **108 related page pairs have no admitted subject pair.**
* ADAPTIVE ENGINE-2A admitted **75 page-scoped grid-axis-span subjects** but
  deliberately withheld cross-page identity and comparison authority.
* CORE-Q12 confirmed **2 cross-page grid systems** from independent evidence but
  remained read-only.

### 1.2 What was missing

The production comparison path could consume:

* tagged dimension chains / explicit element marks (`skill_dimension`);
* general printed-dimension annotations with an explicit mark;
* same-sheet cross-view readings;
* cross-revision type-level readings;
* duplicate-submission geometry.

It could **not** consume the already-admitted grid-axis-span measurement subjects,
even when an independent, confirmed cross-page grid-system correspondence existed.
The missing link was a value-independent subject-correspondence adapter, not a new
comparator, planner, schema or evidence store.

### 1.3 Relationship authority ladder

The slice preserves the distinction between eight levels of relationship authority.
Only one new transition is implemented.

| Level | Meaning | Status in this slice |
|---|---|---|
| 0 | Same project / drawing set | existing |
| 1 | Documentary reference (printed mention/callout) | existing |
| 2 | Resolved drawing reference | existing |
| 3 | Resolved view/detail relationship | existing (`view_references`) |
| 4 | Corresponding engineering region/system | existing (G4F region/assembly) |
| 5 | Corresponding engineering subject/property | **new for confirmed grid systems** |
| 6 | Same physical-instance identity | **not claimed** |
| 7 | Admissible engineering comparison | **new for confirmed grid systems** |

No lower level is automatically promoted. A shared axis label, an equal printed
value or a matching measurement is never correspondence. Only a CORE-Q12
`CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` record can promote a page-scoped
grid subject to a cross-page type-level claim.

## 2. Why this bounded slice

Candidate relationships were assessed against actual source evidence:

| Candidate | Real evidence | Decision |
|---|---|---|
| Plan-to-section/detail subject correspondence | G4E–G4G found no real value-independent same-subject callout; target views lack an admitted subject | **not implemented** (would weaken gates) |
| View-reference → subject comparison | 289 navigation links, 0 target subjects | **not implemented** (no subject authority) |
| Cross-revision change | already implemented (CORE 3B) | preserved |
| Duplicate submission | already implemented (G4A) | preserved |
| Drawing-set identity/revision consistency | already implemented (R-E1/R-H1/drawing_set_review) | preserved |
| **Confirmed grid-system correspondence → grid-axis-span comparison** | 2 confirmed systems, 5 matched axis pairs on the 44-sheet | **implemented** |

The grid case is the only one where the independent relationship evidence already
exists in production and the subject evidence already exists in persistence. The
slice therefore adds engineering execution without inventing evidence or weakening
admission.

## 3. Execution model

```
persisted AE-2A admitted grid_axis_span subjects
        +
CORE-Q12 confirmed cross-page grid-system correspondence
        ↓  (value-independent axis-pair match)
GridSubjectCorrespondence (one per matched canonical axis pair)
        ↓  unchanged
skill_dimension.compare_dimension_pairs
        ↓  unchanged
visual_comparisons / visual_findings store
        ↓
review contract → Results → management/detailed PDF → deterministic assistant
```

The adapter is read-only. The caller (`run_native_dimension_comparison`) owns
persistence. There is no second comparator, no second review table, no new
scheduler and no new planner.

## 4. Authority and fail-closed behaviour

* Only `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` is consumed.
* The subject identity is the canonical axis pair + orientation. The printed value
  is never used to select or rank a pair.
* The subject is type-level (`cross_page_grid_system`); it is not a physical
  grid-line instance and not engineering sign-off.
* Refused, never guessed: a page carrying two different printed values for one
  axis pair; a non-millimetre unit; a non-native value; a missing scale agreement;
  an axis pair outside the confirmed shared interval.
* A refusal is persisted and counted, never converted into a finding.
* Equality creates no finding. A different value (not expected under the
  correspondence gate) would be an advisory inquiry, never a confirmed defect.
* The pass is neutral when there are no admitted grid subjects, so a dimension-only
  or non-grid set is not downgraded.

## 5. Performance model

* The pass runs only when admitted grid subjects exist; otherwise it returns
  `not_applicable` without running the cross-page grid classification.
* Candidate page pairs are restricted to the reconciled relationship graph; the
  confirmed rule already requires an independent relationship.
* The only new cost is the CORE-Q12 classification over pages that already carry
  grid evidence. Measured on the 44-sheet reference: comparison pass
  374 ms → 2,881 ms (+2,507 ms). On a 20-page non-grid case: 32 ms → 70 ms
  (+38 ms, not applicable).
* No new indexing, OCR or provider work is performed.

## 6. Integration points

* `bim_engine/grid_subject_comparison.py` — new adapter.
* `bim_engine/native_dimension_comparison.py` — pass, provenance, report fields,
  version 1.16.0.
* `bim_engine/review_contract.py` — contract 1.40.0, coverage/projection fields.
* `bim_engine/detection.py` — truthful coverage limitations.
* `bim_engine/analysis_coverage.py` — coverage 1.10.1, corrected grid-subject text.
* `bim_engine/report_pdf.py` — report 1.5.14, detailed rows and management sentence.
* `bim_engine/review_assistant.py` — assistant 1.3.2, grid facts and truthful
  why-not-compared wording.
* `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`
  — additive Results rows and Icelandic labels.

No schema migration, no `INDEX_RULE_VERSION` change, no comparator change, no
provider/OCR/VLM change, no scheduler change, no installer or installed-data change.

## 7. What this slice does **not** prove

* It does not establish a general plan/section/detail subject correspondence.
* It does not establish cross-discipline engineering correspondence.
* It does not establish a physical-instance identity for any grid span.
* It does not convert a grid equality into a construction defect.
* It does not prove behaviour on an untouched 200-sheet collection.
* The existing 108 related page pairs without a subject remain a coverage gap.
