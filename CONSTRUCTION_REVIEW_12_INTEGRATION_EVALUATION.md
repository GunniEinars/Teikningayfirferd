# CONSTRUCTION REVIEW-12 — INTEGRATION EVALUATION

**Date:** 2026-11-09  
**Scope:** CR10/CR11 adversarial review, integrated multi-collection behaviour,
source-PDF authority and evidence preservation. This record is a
self-assessment; it is not independent review or release certification.

---

## 1. CR10/CR11 adversarial review

### 1.1 R-J3 architectural schedule authority

Verified from source and the preserved real architectural run:

- A schedule page now requires a genuine schedule cue in the printed title or
  filename in addition to door/window vocabulary. A plain door/window title is
  not a schedule.
- The occurrence project scope is used when both sides print one. A different
  printed project number refuses the correspondence with
  `occurrence_project_differs`; an unprojected schedule can only be used as the
  series fallback, never as positive project authority for a conflicting
  project.
- Page-level identity and project evidence are read from the persisted
  `drawing_identities`/`titleblock_fields` layer. OCR/fused project numbers are
  no longer accepted as native scope (see 3.2).
- Multiple same-series schedules are not silently distinguished when no project
  is printed; definitions are unioned, so a mark defined on a complementary
  schedule sheet is treated as defined. This is a documented conservative
  limitation, not a claimed schedule-consistency check.
- Type-level and occurrence-level identity remain distinct; the rule records
  occurrences and defined marks separately and makes no physical-instance claim.
- Real 75-page run after CR12: **1 schedule page, 11 defined types, 128
  occurrences, 128 defined, 0 undefined**; 2 non-architectural H/G pages are
  excluded. The CR10 count is preserved.

### 1.2 R-J4 opening-property semantics

Verified from source and the preserved real run:

- Fabrication and hole readings are separate bases. A cross-basis pair is a
  persisted `incompatible_measurement_basis` refusal, never a comparison,
  tolerance or transformation. No +20 mm conversion exists and none was
  invented.
- Same-basis readings use the printed type mark, a closed opening rectangle, an
  explicit page/view scale and native text geometry. Values are not used to
  select the subject.
- A same-basis difference reaches the existing comparator and becomes one
  advisory type-level inquiry; equal readings create no finding. The claim is
  not a physical-instance identity.
- A source PDF is read only after the registered SHA-256 check; a missing hash
  now refuses the read (`source_hash_unavailable`) instead of opening unverified
  bytes.
- Raw observation-pair counts and distinct engineering claims are reported
  separately (`incompatible_basis_pairs` versus
  `incompatible_basis_claims`; `completed_checks` versus `distinct_claims`).

---

## 2. Demonstrated R-J4 correctness defect and correction

### 2.1 Failure

R-J4 considered two printed scale cohorts on **one page** to be two independent
views. Its synthetic `view_key` was derived from `(page, basis, scale)`, not from
an admitted drawing view.

On the preserved real CR11 run this produced:

| Measure | Before CR12 |
|---|---|
| Raw same-basis comparison pairs | 10 |
| Same-page 1:50/1:100 self-comparisons | 6 |
| Cross-page pairs for 2 claims | 4 |
| Distinct cross-page claims | 2 |
| Raw fabrication/hole refusal pairs | 16 |
| Distinct incompatible-basis claims | 4 |

A production-path synthetic page that prints the same opening at 1:50 and 1:100
produced **4 false findings** from a consistent sheet.

### 2.2 Correction

`OPENING_PROPERTY_VERSION` **1.0.1**:

- readings of one type/property on one page collapse to one representative;
- a value disagreement between those readings refuses the claim
  (`same_page_disagreement`) rather than choosing a side;
- the same-page comparison exception is removed (R-J4 has no admitted distinct
  view identity on these sheets);
- cross-page pair duplication is removed by the same collapse;
- coverage reports `distinct_claims`, `collapsed_duplicates`,
  `incompatible_basis_claims` and the raw pair count separately.

Real 75-page run after the correction:

| Measure | After CR12 |
|---|---|
| Completed same-basis checks | **2** |
| Distinct type/property claims | **2** |
| Consistent / different | 2 / 0 |
| Collapsed duplicate readings | 12 |
| Raw fabrication/hole refusal pairs | 8 |
| Distinct incompatible-basis claims | 4 |
| R-J4 findings | 0 |

Synthetic regression:
- equal two-scale page: 4 false findings → 0; 2 cross-page checks / 2 claims;
- disagreeing two-scale page: width claim refused, height claim still checked;
- changed cross-page value: exactly one finding, not a same-page duplicate.

The CR11 record's “10 completed comparisons / 16 raw refusals” is preserved as
the historical measurement, but it must be read as **10 raw observation pairs
(2 distinct cross-page claims)**, not 10 independent engineering claims.

---

## 3. Source-PDF geometry fallback

CR11 reads selected native PDF geometry directly during R-J4 detection because
the index does not persist zero-width hairline outlines.

### 3.1 Verified properties

- The source root comes from the persisted run, not from a caller.
- The expected file digest comes from `run_files` and is checked before
  `fitz.open`; a missing digest now fails closed (`source_hash_unavailable`).
- A missing file, unreadable file, or content mismatch is an explicit refusal
  and never falls back to another file or a provider.
- Page index is checked against the actual document page count.
- Stored-frame coordinates are converted through the page rotation for display
  orientation; the persisted evidence stays in the stored frame.
- The declared scale is read from the page native text; the PDF-point to
  millimetre conversion uses 25.4/72 and the declared denominator.
- Only schedule/`GATMÁL` pages are opened, grouped by source file so each PDF is
  hash-verified once.
- The read is read-only: `fitz.open`, `get_text`/`get_drawings`, no writes.
- Repeated execution on the same bytes is deterministic in the examined runs.

### 3.2 Authority assessment

The fallback feeds the **existing** R-J4 observation/candidate path and the
existing `skill_dimension.compare_dimension_pairs` comparator. It does not
create a second comparison engine, evidence store or finding lifecycle, and it
does not write geometry or index rows. It does not bypass A–G qualification:
R-J4 subject evidence still requires the printed mark, closed footprint,
scale and native text, and the result remains advisory/type-level.

Residual limitation: the fallback is specific to R-J4's source-read need. It is
not a general persisted-geometry replacement; a future capability that needs
hairline geometry must justify its own bounded source read. The current scale
association uses a 12 % cohort tolerance and a 4 pt text-edge gap; these are
bounded heuristics and not a survey-grade measurement.

---

## 4. Multi-collection integration

Read-only projections over disposable copies of the known non-blind collections.
No client paths, drawing content or supplier data are stored in the evidence
file. The re-detected collections use the current rule set; the 44-sheet archive
and 116-sheet structural collection reuse their existing index and were
re-detected, not re-extracted.

| Collection | Pages / source docs | Findings / distinct issues | Engineering checks | Coverage |
|---|---:|---:|---|---|
| 75-page architectural (USK23070155) | 75 / 26 | 8 / 8 | R-J3 128 occurrences, R-J4 2 checks / 2 claims | partial (identity/OCR limitations) |
| 116-sheet structural (SLN21) | 116 / 116 | 38 / 30 | R-J1 114 checks (113 exact, 1 rounding), R-J2 6 types / 34 occurrences / 34 checks | analyzed with findings |
| 39-page plumbing/electrical (USK23020107) | 39 / 4 | 4 / 4 | R-D1 documentary inquiries; engineering checks not applicable | partial |
| 20-page structural/plumbing (USK24030047) | 20 / 4 | 1 / 1 | R-J1 2 checks | partial |
| 91-page / 45-file archive (17184) | 91 / 45 | **1 034 / 25** | R-J1 20 checks | partial |

Key observations:

- **Distinct issues are not raw occurrences.** The archive's 1 034 R-E2
  occurrences are 25 deterministic issues; the 116-sheet collection's 38
  findings are 30 issues. The flat finding list remains complete and is never
  suppressed by grouping.
- **Discipline isolation holds.** The plumbing/electrical collection produces
  documentary reference inquiries (R-D1) and no false architectural opening or
  foundation checks; its unsupported engineering checks are not claimed
  complete.
- **R-J1/R-J2/R-J3/R-J4 are selected only where their evidence exists.** The 75-
  page architectural run has no R-J1/R-J2; the 116-sheet structural run has no
  R-J3/R-J4; the 39-page plumbing/electrical run has neither.
- **Source documents remain accounted for.** The archive's compiled/repeated
  material is grouped by the CR9 document-role projection; no source is silently
  dropped.
- **Review history is stable.** Re-detection preserved the accepted reviews in
  the isolated fixtures; the native restart check below confirms persistence.
- **Unsupported analysis is disclosed.** Every partially analysed collection
  reports its identity/OCR/geometry limitations; zero findings is explicitly not
  a clean-drawing claim.

### 4.1 Persisted V1 comparisons

The runs used for the integrated table have **0 current `visual_comparisons`**:
their engineering evidence is the R-J1/R-J2/R-J3/R-J4 coverage and the
documentary findings. A preserved G4G 44-sheet database still contains 13
historical comparison rows, but its contract reports 0 current comparisons
because the latest visual/evidence generation does not confirm them. CR12 did
not re-run the V1 visual comparison pass, so it does not claim those 13 rows are
current or re-verified. This is a verification boundary, not a finding of
incorrectness.

---

## 5. Evidence preservation

- No historical finding, comparison, source anchor or review decision was
  deleted or rewritten. Re-detection appends a new detection and marks
  incompatible old rows stale; it does not erase them.
- The accepted human review in the R-J3 and R-J4 fixtures survived an
  application restart (status `Samþykkt`, review version 1).
- The real collections were copied to disposable roots; the originals were only
  read, and the source hashes were verified as current.
- The CR12 correction is a rule-version change (`RULE_SET_VERSION` 3.10.0), so
  old results are honestly stale rather than silently reinterpreted.

---

## 6. Performance

Measured on disposable copies on an otherwise idle local host, no
provider/network. Full details are in
`CONSTRUCTION_REVIEW_12_TEST_AND_GUI_ACCEPTANCE.md` and
`snapshots/construction_review_12/performance.json` / `native-performance.json`.

- 75-page architectural: R-J3 only 0.294 s; R-J4 only (source PDF reread)
  1.359 s (≈1.07 s more); full detection 1.226 s; contract/issue grouping
  0.312 s (231 KB); management report 0.84 s (5 pages); detailed report 1.38 s
  (8 pages).
- 116-sheet structural: contract/issue grouping 2.254 s (1.14 MB); detailed
  report with evidence 32.96 s (167 pages, 9.5 MB).
- Native app: architectural Results load 3.69 s; 116-sheet Results load 5.30 s;
  assistant answer 2.97 s; finding detail 81 ms; 0 console/page/request errors.

The R-J4 source reread is bounded to schedule/`GATMÁL` pages and is a small
fraction of the review cost. The 116-sheet detailed report is the largest
measured reporting cost. A 200-sheet workload and cold local OCR were not
measured and are not extrapolated.

## 7. Remaining limitations

- Local OCR cold-index cost is still the known CR6 limitation; CR12 did not
  optimise it.
- Identity/geometry coverage remains incomplete on raster, merged or ambiguous
  sheets; the application discloses this rather than manufacturing analysis.
- Grid and explicit project-property comparisons were not re-run in CR12 and
  are not claimed as current evidence for the integrated runs above.
- The R-J3 multi-schedule union and the R-J4 geometry heuristics are bounded and
  documented; they are not a survey or a complete schedule-consistency check.
- Evaluation is non-blind: the collections and the CR11 run are known
  development data. No untouched real family is available.
- CR12 did not install, distribute, push or release anything.
