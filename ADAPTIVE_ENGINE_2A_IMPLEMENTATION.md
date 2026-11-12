# ADAPTIVE ENGINE-2A — Implementation Record

Bounded production implementation of a generalized, value-independent
measurement subject, plus one native grid-axis span subject class.

Status: **implemented in source, uncommitted, unreleased, not independently
reviewed.**

## 1. Existing functionality reused

- PyMuPDF native text/vector extraction and the stored CropBox coordinate frame.
- Rotation-aware page frames and displayed-orientation classification.
- `bim_engine/spatial_geometry.py` spatial indexing.
- `bim_engine/dimension_annotations.py` annotation reconstruction and the
  existing A–G evidence builder.
- `bim_engine/dimension_subject_binding.py` stage separation, competing-candidate
  handling, semantic-subject rules and cross-view withholding.
- `bim_engine/grid_axes.py` CORE-Q10 read-only grid-axis classifier.
- `bim_engine/grid_correspondence.py` CORE-Q12 read-only cross-page
  correspondence (not used as comparison authority).
- `bim_engine/analysis_coverage.py` coverage projection.
- `bim_engine/review_contract.py`, Results coverage rendering, PDF reporting and
  the deterministic assistant.
- Existing SQLite persistence; no schema change.

## 2. New and changed source

### New

- `bim_review_engine/bim_engine/measurement_subject.py`
  - `MEASUREMENT_SUBJECT_VERSION = "1.0.0"`
  - `grid_axis_span_subject(...)`
  - `subjects_from_grid_page(...)`
  - class-extension payload with admission/refusal, evidence, competing evidence
    and comparison-authority fields.

- `bim_review_engine/tests/test_adaptive_engine_2a_measurement_subject.py`
  - 12 production-path tests (synthetic PDFs through extraction/indexing).

### Changed

- `bim_engine/constants.py`
  - `INDEX_RULE_VERSION` 2.9.10 → 2.9.11.
  - `MEASUREMENT_SUBJECT_VERSION = "1.0.0"` added.
- `bim_engine/dimension_annotations.py`
  - `DIMENSION_ANNOTATION_VERSION` 2.15.0.
  - `attach_measurement_subjects(...)` re-runs the existing A–G builder with a
    candidate and persists the enriched evidence on the same rows.
  - Stage-E rows whose subject is a grid axis carry the explicit
    `grid_span_length` property and `page_grid_axis_pair` identity scope.
- `bim_engine/dimension_subject_binding.py`
  - `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` 1.4.0.
  - `SUBJECT_CATEGORY_GRID_AXIS_SPAN` and `PROPERTY_GRID_SPAN_LENGTH`.
  - Optional `measurement_subject` input.
  - Stage-E selection preserves an existing explicit subject and records the grid
    candidate as competing.
  - Stage-F withholding has a dedicated grid reason.
- `bim_engine/grid_axes.py`
  - Optional `geometry_items` argument so the indexing path still decodes page
    geometry once per page. Read-only behaviour is unchanged.
- `bim_engine/indexing.py`
  - Runs the grid classifier after annotation persistence, attaches candidates,
    and re-persists only when candidates exist.
  - Reuses the already-decoded geometry.
  - A classifier failure withholds the additive subject and records a count; it
    does not fail extraction/indexing.
- `bim_engine/analysis_coverage.py`
  - `COVERAGE_VERSION` 1.10.0.
  - Additive `measurement_subject_coverage`:
    class counts, qualified observations, distinct identities, withheld
    observations/reasons, comparison-admitted count and authority gap.
  - Explicit coverage limitations for qualified and withheld grid subjects.
  - Additive flat `qualified_semantic_subjects_<class>` counts.
- `bim_engine/review_contract.py`
  - `CONTRACT_VERSION` 1.39.0; the new coverage block is passed through
    additively.
- `bim_engine/report_pdf.py`
  - `REPORT_VERSION` 1.5.13.
  - Management and detailed coverage text name the grid-axis subject count and
    state that no comparison is recorded for them.
- `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`,
  `desktop/src/i18n.ts`
  - Additive Results coverage rows for grid-axis subjects and distinct
    identities.
- `snapshots/phase5h/phase5h-baseline-manifest.json` and
  `snapshots/phase5i/phase5i-integrity.json` re-baselined through the logged
  Phase 5H/5I mechanism (constants.py only), with LF byte pinning in
  `.gitattributes` so the recorded SHA-256 values survive checkout with
  `core.autocrlf=true`.
- `bim_engine/review_assistant.py`
  - `ASSISTANT_VERSION` 1.3.1.
  - Overview and why-not-compared answers mention qualified grid-axis subjects
    and the missing cross-page comparison authority.

## 3. Production execution path

1. **Extract** native text/vector primitives (unchanged).
2. **Index page**:
   - reconstruct annotations (unchanged);
   - persist the annotation rows (unchanged);
   - classify the page's supported dimensions against native grid axes using the
     already-decoded geometry;
   - build candidates for confirmed and grid-adjacent classifications;
   - run the existing A–G evidence builder with the candidate;
   - persist the enriched `evidence_json` on the same annotation rows;
   - continue with drawing views, callouts and the rest of indexing unchanged.
3. **Detect** runs the unchanged rules and native comparison. Grid subjects are
   not consumed by the comparator.
4. **Review contract** exposes `analysis_coverage.measurement_subject_coverage`.
5. **Results** shows qualified grid subjects and distinct identities in the
   coverage card and the coverage limitations.
6. **PDF reports** name the grid subject count in both management and detailed
   coverage text and repeat the explicit no-comparison statement.
7. **Assistant** reports the qualified grid subjects and why they are not
   comparisons.

## 4. Admission and refusal behaviour

Admitted only when the classifier confirms the span and the existing stage D is
already qualified. Preserved as withheld when:

- the classification is affirmative but stage D is not qualified;
- the reading is inset/face;
- the axis identity or geometry is ambiguous;
- scale evidence is insufficient;
- the endpoints resolve to more than one axis family;
- an existing explicit element subject owns the annotation;
- the value is non-native or the unit is not mm.

A non-grid value yields no grid subject.

## 5. Persistence and restart

- No schema change; schema v18 is unchanged.
- The enriched evidence is stored in the existing
  `dimension_annotations.evidence_json`.
- Re-indexing is deterministic and idempotent: annotation rows are replaced and
  the candidate is rebuilt from the same persisted evidence.
- A restart reads the same evidence; a test reopens the database and re-checks
  the identity and coverage.
- Historical runs retain their old evidence; `INDEX_RULE_VERSION` forces only a
  new index when the caller requests one.

## 6. Failure behaviour

- Classifier exception: the additive subject is withheld for that page; other
  annotation evidence, extraction, indexing, detection, comparisons and findings
  are unchanged.
- Missing/ambiguous evidence: explicit refusal or withholding reason; no guessed
  subject.
- Existing subject conflict: the existing subject is preserved; the grid
  candidate is preserved as competing evidence.
- No comparison partner or authority: the subject remains qualified evidence and
  the comparison block is explicitly false.

## 7. Performance

- The classifier receives the already-decoded geometry, so the indexing path
  still decodes geometry once per page (verified by the existing
  `test_geometry_is_decoded_once_per_index_page`).
- A read-only measurement over the 44-sheet reference database measured
  **2.74 s total / ~62 ms per page** for classification plus candidate building.
- The full 44-sheet indexing run did not regress in the measured session
  (17.7 s after vs 24.2 s before; this is not a controlled benchmark).
- No new dependency was added.

## 8. Unchanged boundaries

- Comparator and comparison admission: unchanged.
- Finding generation: unchanged.
- V1/V2 orchestration, skills, scheduler: unchanged.
- Schema v18, `RULE_SET_VERSION` 3.3.0, `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0,
  native comparison version: unchanged.
- OCR/VLM/provider paths: unchanged and inactive for this work.
- Installed data, MAIN/PILOT, USB and release artifacts: untouched.

## 9. Tests added

`bim_review_engine/tests/test_adaptive_engine_2a_measurement_subject.py`
covers:

- correct non-rectangular subject association;
- missing grid evidence;
- inset/face refusal;
- ambiguous axis identity;
- incorrect scale authority;
- equal values on different axis pairs staying distinct;
- conflicting values on one axis pair admitting only the geometric match;
- rotation and stored-frame coordinates;
- existing closed-footprint subject winning over the grid candidate;
- geometric coincidence without semantic identity;
- persistence across restart;
- normal full-analysis integration, review contract, Results coverage fields and
  both PDF reports.

Full Python suite: **3,116 passed, 20 skipped, 4 failed**; the four failures are
the three known baseline cases and one pre-existing adaptive-plan coverage
expectation that reproduces with the new grid enrichment disabled. Desktop
typecheck, 146/146 layout checks and the packaging guards pass; Rust 177 unit + 3
integration passed (1 ignored).
