# GENERALIZATION-4A — DUPLICATE-SUBMISSION CORRESPONDENCE INTEGRATION

**Date:** 2026-11-07
**Status:** Implemented in source, committed locally, unreleased, **not independently reviewed**
**Baseline:** 0.9.5 MAIN and the technical-drafter pilot are untouched
**Evidence:** `GENERALIZATION_4A_COMPARISON_EVIDENCE.json`,
`snapshots/generalization_4a/`

---

## 1. What was integrated

GENERALIZATION-4 proved one real equal dimension comparison at the unchanged
`skill_dimension.compare_dimension_pairs` comparator but left it in read-only
investigation tooling. GENERALIZATION-4A turns that proven pattern into a
production capability on the existing V1 comparison path.

The new behaviour is one bounded **correspondence adapter**
(`bim_review_engine/bim_engine/duplicate_submission.py`). It reads persisted
native evidence for one indexed run, establishes that two **different source
documents** are duplicate submissions of the same drawing sheet, and projects
the exactly matching native dimension geometry into the existing
`DimensionObservation` contract. The numeric outcome is decided only by the
unchanged comparator.

The integration pass lives in
`bim_review_engine/bim_engine/native_dimension_comparison.py`
(`_run_duplicate_submission_pass`) and uses the existing:

- `skill_dimension.compare_dimension_pairs`;
- `_comparison_record`/`_persist_record` durable comparison container;
- `build_dimension_candidate`/`upsert_visual_finding` finding lifecycle;
- `review_contract.build_review_contract` comparison/finding projection;
- Results comparison modal and PDF viewer evidence anchors;
- `report_pdf.build_review_report_pdf` management/detailed reports;
- deterministic, offline `review_assistant.answer_question`.

No second comparator, review table, evidence store, Results projection,
provider path, OCR model, VLM, scheduler or schema was added.

### Versions

| Contract | Version |
|---|---|
| `DUPLICATE_SUBMISSION_VERSION` | 1.0.0 |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.15.0 (was 1.14.0) |
| `CONTRACT_VERSION` | 1.34.0 (was 1.33.0) |
| `REPORT_VERSION` | 1.5.10 (was 1.5.9) |
| `INDEX_RULE_VERSION` | 2.9.7 (unchanged; no index evidence changed) |
| Schema | v18 (unchanged) |

---

## 2. Duplicate-submission identity versus printed sheet identity

The adapter deliberately separates four things that are easy to conflate:

1. **Authoritative printed sheet identity.** The existing identity layer may
   resolve a native printed drawing number. The adapter never creates, guesses
   or promotes one. Two equal native printed numbers are preserved as
   corroborating identity (`authoritative_drawing_number=true`); one-sided or
   conflicting printed numbers are refused. A missing printed number is recorded
   as `printed_sheet_identifier=null`, never invented.
2. **Duplicate-submission correspondence.** A hash/inventory of native project
   identity, drawing title, scale, distinct submission dates, distinct source
   document hashes, page-structure similarity and exact matched dimension
   geometry. It is explicitly `kind="duplicate_submission_layout"`,
   `not_a_drawing_identity=true`, `printed_identity_is_correspondence=false`.
3. **Submission/document date.** A printed date token is extracted from the
   title-block date field. It is used only to prove that the two documents are
   distinct submissions. No chronology is inferred
   (`submission_order_known=false`).
4. **Source-file identity.** The PDF SHA-256 and run-relative path. Distinct
   documents are required; a re-import of identical bytes is refused/screened,
   never compared as a duplicate submission.

A combination of project number, title, scale and date is **not** treated as a
printed drawing number. The proof records hashed project/title values, the scale,
the distinct submission dates and the source hashes; raw project metadata is not
committed to repository evidence.

---

## 3. Value-blind correspondence evidence

Correspondence is established **before** the comparator sees either printed
value. The admission conditions are:

- same unambiguous native `project_number`, `drawing_title` and `scale`;
- native per-field authority for project/title/scale/date (OCR-only,
  unproven or ambiguous fields fail closed);
- distinct parseable printed submission dates and distinct source documents;
- a usable native printed drawing number on both sides must be equal; one-sided
  or conflicting numbers are refused;
- a page-structure Jaccard at or above a **calibrated floor**;
- at least one unique exact native dimension geometry match: same engineering
  orientation, same dimension-line coordinate and both boundaries within
  0.5 PDF points;
- no competing candidate sheet for either page;
- the page must be drawing-role, scale-agreed, supported and carry an explicit
  mm / inferred-construction-mm unit.

The printed value is never an input to pair selection. The subject identity is
a hash of the correspondence and the geometry:

```
TYPELEVEL:DUPLICATE_SUBMISSION:<correspondence>:<H|V>:<line>:<boundary0>:<boundary1>
```

A changed value at the same geometry still pairs, because the value is absent
from the identity.

### Calibration of the structural floor

`DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD = 0.90` is recorded as a
provisional, sample-derived floor:

- labelled positive: **0.9563**;
- strongest labelled same-project negative: **0.8712**;
- floor: **0.90**;
- `sufficient_alone=false`, `universal_threshold=false`.

The floor is never sufficient by itself. The Jaccard value alone does not admit
a pair; native identity, distinct submissions and unique exact geometry are also
required. A future independently labelled producer must re-calibrate it.

The 0.9563 value from GENERALIZATION-4 is used as a labelled example, not as a
universal threshold.

---

## 4. Production path and persistence

1. `native_dimension_comparison.run_native_dimension_comparison` computes the
   correspondence result before the comparison-container input digest, so a
   changed correspondence creates a new container and prior claims cannot
   silently remain current.
2. `_run_duplicate_submission_pass` calls
   `compare_dimension_pairs(correspondence.observations, connected_pairs={pair})`.
3. Equal pairs are persisted as `comparable_equal` with
   `scope=duplicate_submission_type_level`,
   `pipeline=v1_duplicate_submission`,
   `classification=duplicate_submission_layout`,
   `advisory_authority=advisory_type_level_duplicate_submission`.
4. Different pairs are persisted as `comparable_different` with
   `classification=duplicate_submission_change` and one advisory **inquiry**
   finding. The finding text explicitly states that it is a possible difference
   between archive submissions, not a confirmed design defect and not a
   chronology claim.
5. Incompatible pairs are persisted as `not_comparable` without a finding.
6. Equality creates **no** finding. It remains a comparison, not a review item.
7. A failed or refused pass is an engineering-coverage gap; a screened pair
   (different project, same physical source, below-floor structure) is not.

The comparison payload carries both source/target file identities, page
indexes, submission dates, scale, structural Jaccard, printed-number
classification, exact dimension geometry, evidence bounding boxes, matched
geometry count and `attribution_consistent`.

---

## 5. Real-source result

The real archive pair in `case-USK23070155` was re-indexed and detected through
the actual production `extract → index → detect` path with the current source
(no manual comparison rows):

| Field | Result |
|---|---|
| Pages | `c589cd76…` page 5 and `ca4b65e2…` page 4 |
| Source files | `32578b3d….pdf` and `27db150d….pdf` (distinct SHA-256) |
| Printed project / title / scale | same native values; 1:50 |
| Submission dates | two distinct printed dates (values withheld; SHA-256 in evidence) |
| Printed drawing number | same native printed number on both documents (value withheld; SHA-256 in evidence) |
| Page-structure Jaccard | 0.9563 (floor 0.90) |
| Matched dimension geometry | 1 unique exact match; delta 0.0 pt |
| Printed values | 1445 mm and 1445 mm |
| Outcome | `comparable_equal`, 0 findings |
| Persisted comparison rows | 1 |
| Duplicate-submission pass | 1 admitted pair, 5 refused candidate pairs, 7 screened pairs |

The five refusals are truthful and keep the run's engineering coverage partial:
three candidate pairs share an identical submission date (not distinct
submissions) and two have one-sided printed identity (not a proven duplicate
submission). The seven screened pairs are same-project/title/scale pages below
the calibrated structural floor; they are not candidate duplicate submissions
and create no comparison.

No false admission was observed in the labelled set. The admitted pair was
manually checked: the two files are different archive submissions, the native
dimension line and boundaries are identical, and the printed values are equal.

**This is a duplicate-submission equality, not arbitrary drawing-set
generalization and not a discovered design defect.**

---

## 6. Results, evidence markers, reports and assistant

The real source Tauri/WebView2 app was launched against isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` roots with
WebView2 remote debugging on an explicit test port. The real PDFs were only
read; the isolated root contains copied inputs.

Verified in the actual app:

- Results shows `Tvítekin innsending — sama teikning · lárétt` with both source
  file names, page 5/4 and the two submission dates.
- The comparison modal shows both values (1445 mm), both sides' native evidence
  text, the dimension-line/boundary coordinates, `Nákvæm staðsetning`, the
  structural Jaccard (0.9563, floor 0.90) and the native printed-number
  classification.
- Both PDF panes render the correct pages (5 of 6 and 4 of 5) and show
  `Staðsetning 1 af 1`. The contract exposes an **exact** rectangle derived from
  the native text bbox and dimension-line/termination coordinates, so the viewer
  marks the dimension line and subject boundary rather than a generic point.
- The deterministic assistant answered the factual question
  “Hversu margir samanburðir voru gerðir í þessari greiningu?” with
  “Samanburður #1 … 1445.0 mm á móti 1445.0 mm … gildi samsvara,”
  with the existing comparison navigation target. No model, provider or network
  was used.
- The production report builder generated both kinds from the same persisted
  run:
  - management: 5 pages, subject row `Tvítekin innsending — sama teikning
    (lárétt)`, 1 comparison, 1 equal, 0 different, 0 not comparable;
  - detailed: 9 pages, `Tvítekin innsending` label, value 1445, the native printed-number
    classification and the “ekki staðfest hönnunarvilla” wording.
- After a full app restart against the same isolated root, Results still showed
  the persisted comparison with the same file/page/submission/value evidence.
  The contract remained bound to the isolated project and run; no other project
  or installed data was read.
- The native Save As dialog was **not automated**; the reports were rendered
  through the production builder and inspected. Installed/frozen GUI report
  export remains NOT VERIFIED.

Screenshots of the real UI were captured for local inspection but are **not
committed** because they contain real drawing content. Only their hashes and the
verified textual facts are recorded in `snapshots/generalization_4a/`.

---

## 7. Positive and negative qualification

Test file:
`bim_review_engine/tests/test_generalization_4a_duplicate_submission.py`

**19 tests executed / 19 passed.** The synthetic PDFs run through the real
production `extract → index → detect → persist → contract → report` path; the
persisted native title-block/geometry/annotation evidence is seeded to isolate
the correspondence rule for exact negative labelling.

| Class | Count | Cases |
|---|---:|---|
| Positive admission | 2 | equal duplicate submission; equal native printed identifier as corroboration |
| Negative / refusal | 15 | different project; different title; same date; ambiguous printed date; same physical source; OCR-only authority; one-sided printed identity; below-floor structure (screened); no matching geometry; ambiguous geometry; conflicting annotation scale; competing candidate sheets; missing source identity; both-sides competing candidate; OCR-only annotation geometry (deferred as stale evidence) |
| Controlled changed value | 1 | same geometry, 1445 vs 1500: `comparable_different` + advisory inquiry, value-blind subject identity |
| Human review | 1 | changed-value inquiry accepted through the unchanged review service; decision persists and the contract projects it |

Denominator: **19 labelled synthetic cases**, plus **1 real archive case**. The
required checklist maps to this set:

| Required negative/positive case | Covered by |
|---|---|
| Proven real duplicate-submission equality | real case + positive test |
| Same sheet, controlled changed value | controlled changed-value test |
| Different sheets with similar titles | different title |
| Different projects with similar layouts | different project |
| Shared project number, different sheet geometry | below-floor / no-matching geometry |
| Same value on unrelated elements | no matching geometry (value absent from identity) |
| Similar layout, different view contents | no matching geometry / ambiguous geometry |
| Incorrect/conflicting scale | conflicting annotation scale |
| Ambiguous sheet correspondence | ambiguous geometry / competing candidates |
| Multiple competing candidate sheets | competing candidates |
| Missing source identity | missing identity |
| OCR-only advisory geometry | OCR-only title-block authority; OCR-only annotation geometry defers as stale evidence |
| Same physical source imported twice | same physical source |
| Out-of-order/ambiguous dates | same date / multiple printed date tokens (refused); order is never inferred |
| Identical drawings, different filenames | same physical source (SHA) |
| Different drawings, superficial filenames | different project/title/geometry |

The negative cases assert **no comparison row and no finding**. The
same-source and below-floor cases are explicitly distinguished from candidate
refusals so that they do not inflate coverage limitations.

---

## 8. False admissions and justified refusals

- **False admissions in the labelled set: 0.**
- Real candidate refusals: **5** (3 identical-date pairs, 2 one-sided printed
  identity). These are reported as engineering-coverage limitations, not as
  agreement.
- Real screened pairs: **7** (below the calibrated structural floor; not
  candidate duplicate submissions).
- A pair with competing candidates is refused entirely; the adapter never
  chooses by order or nearest distance.
- An ambiguous dimension geometry match refuses the pair rather than selecting a
  nearest match.
- OCR-only evidence never establishes title-block authority or geometry.
- The printed value is never used to select the pair.

---

## 9. Regression results

| Suite | Result |
|---|---|
| G4A tests | 19 passed |
| CORE-Q5/Q6/Q7 focused | passed |
| CORE-REPORTS-1 consistency | passed |
| Broader detection/report/native/reporting set | 192 passed; 1 pre-existing `run_liveness.py: socket` audit failure (documented before this slice) |
| Desktop `npm run typecheck` | passed |
| Desktop `test:analysis`, `test:analysis-copy`, `test:assistant-context` | passed |
| Full single-process Python suite | not run |
| Rust suite | not run (no Rust change) |
| Installed/frozen 0.9.5 GUI | not tested; MAIN and installed data untouched |

The pre-existing single-process Python access-violation limitation is unchanged;
no claim of a single-process full-suite pass is made.

---

## 10. Performance impact

- The duplicate-submission pass is bounded: structural signatures are computed
  only for pages that share a native project/title/scale group with at least one
  other page. Unique sheets are not decompressed.
- Measured on the real 75-page run: **~306–483 ms** for the correspondence pass
  (three read-only runs; timing includes SQLite reads and signature Jaccard).
- No cloud/model/OCR inference; zero provider cost.
- No change to the existing shared-mark, cross-view or cross-revision passes.

---

## 11. Remaining limitations

1. The structural floor is calibrated on one labelled positive and a small
   labelled negative sample; it is provisional and not universal.
2. Only one real archive case produced a provable duplicate submission. This is
   **not** arbitrary drawing-set generalization.
3. The real run remains partially covered because five candidate pairs were
   refused and seven were screened. That is intentional and truthful.
4. The adapter handles only duplicate submissions, not genuinely unfamiliar
   cross-view or cross-drawing subject binding.
5. The native Save As dialog and the installed/frozen GUI were not automated.
6. The synthetic negative fixtures seed persisted native evidence; they do not
   prove extraction quality. The real case does run extraction.
7. The merged-view limitation in `case-USK24030047` page 5 was investigated but
   not changed: it does not undermine this duplicate-submission adapter, and a
   general view-separation rewrite would exceed the authorized scope. The adapter
   never uses the merged `view_key` as the subject identity; the identity is the
   exact stored-frame dimension-line/boundary geometry, so two different views
   cannot inherit one subject merely because the detector merged them. A
   coordinate collision is treated as ambiguous and refused. The merged-view
   defect remains the next workstream for cross-view comparison.
8. No OCR/model/provider authority was added or used.

---

## 12. Explicit non-actions

- No MAIN / `%LOCALAPPDATA%` installed data was read, written or migrated.
- No DEMO21 run was resumed, reconciled or reinterpreted.
- 0.9.5 and the technical-drafter pilot are preserved.
- No installer, USB change, tag, push or distribution.
- No provider request, cloud transmission, LLM, VLM or OCR inference.
- No real PDF was modified; the real PDFs were only read/copied into the
  disposable isolated root.

---

## 13. Verdict

The completion gate is satisfied in source and on the actual source app:

- one genuinely justified real-source engineering comparison was admitted
  through the existing production analysis path;
- it was persisted as a real comparison row;
- it was displayed in Results with both PDFs and exact native evidence
  rectangles;
- it was reflected in both report kinds;
- the deterministic assistant answered from the persisted result;
- independently labelled unrelated cases were refused.

This is a self-acceptance. It is **not** independent review or certification and
does not authorize a release, installer, push or distribution.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
