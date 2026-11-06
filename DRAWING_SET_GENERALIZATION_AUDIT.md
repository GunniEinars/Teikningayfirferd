# Drawing-Set Generalization Audit (GENERALIZATION-1)

**Status:** source-development audit and one bounded evidence correction.
**Source baseline:** `f91ba142018f6436904cd6d5c838184dff3d3804` (0.9.5 source line; the commits after the 0.9.5 release `541caf1` are workspace-cleanup tooling/docs only, with no analysis-logic change).
**Correction:** uncommitted working-tree change in
`bim_review_engine/bim_engine/profiles.py` plus regression tests; no installer,
release, MAIN data, USB, provider, OCR-model, schema or comparison logic changed.
**Corpus:** 19 acquired real drawing sets / 201 PDFs / 469 pages / 1,026.6 MiB,
stored outside Git. Manifest:
[`REAL_WORLD_CORPUS_MANIFEST.json`](REAL_WORLD_CORPUS_MANIFEST.json).

This is not a certification and it is not independent review. It records what was
measured on previously unseen drawing sets, what failed, and the one correction
that could be justified from the measured evidence.

---

## 1. Acquisition and corpus

### 1.1 Source and terms

The four owner-provided links are public FotoWeb archive searches in
`Skjalasafn Reykjavíkur`, archive `5004-Séruppdrættir`:

- structural / `Burður`
- plumbing / `Lagnir`
- electrical / `Raflagnir`
- specialist / `Sérteikningar`

The discovery links are not direct PDF URLs. The archive exposes a public
FotoWeb JSON view and a public background-task download endpoint. The acquisition
tool uses only those documented public endpoints, a bounded request rate and no
authentication bypass:

`bim_review_engine/tools/acquire_fotoweb_corpus.py`

The archive's public terms state that access is granted subject to the condition
that the works are **not published, copied, distributed or otherwise used
without the author's consent**. Therefore:

- originals are stored once, outside Git, at
  `C:\Users\goe\Build\drawing-corpus\generalization-1\originals`;
- the repository stores only metadata, SHA-256 hashes, classifications and
  derived results;
- no drawing content is committed or redistributed.

### 1.2 Composition

Selection was deliberate: complete case families, not unrelated single sheets;
a spread of eras, discplines, sheet sizes and PDF representations; a storage
budget of 3 GiB (actual 1,026.6 MiB).

| Partition | Sets | Pages | Families |
|---|---:|---:|---|
| Development | 11 | 247 | 11 |
| Validation | 4 | 78 | 4 |
| Held-out blind | 4 | 144 | 4 |
| **Total** | **19** | **469** | **19** |

Partitioning is at the building/project-family level. No sheet from one family
is in more than one partition. `case-157-85` (Akurgerði 26) and `case-89-87`
(Funafold 93) are different families; `case-0-51` and `case-205-65` are separate
buildings.

Representation split:

- 11 sets / 146 pages are **raster scans** with no native text layer
  (`raster_scan`);
- 8 sets / 323 pages are **mixed native/raster** or native vector
  (`mixed_native_and_raster` / `native_vector_or_text`);
- page sizes range from A3-style sheets to large A1/rotated sheets; most stored
  pages carry `/Rotate 90`;
- apparent ages span the early/mid 20th century through 2025. Ages were taken
  from visible title-block dates, not from archive filenames. The archive
  filename segment that looks like a year is often a drawing register number
  (for example `732-91-1923-0001` is a 1991 drawing, not a 1923 drawing).

The full per-set classification is in
`REAL_WORLD_CORPUS_MANIFEST.json` and
`snapshots/generalization_1/manual-classification.json`.

### 1.3 Acquisition limitation

The archive's metadata field `209` is not always unique for very early case
numbers (`0-68`, `0-96`, `0-97` return hundreds or thousands of unrelated
assets). Those families were rejected rather than downloading an unbounded mixed
set. The selected 19 cases have bounded, verifiable asset counts.

Corpus integrity was verified: **201/201 files exist, 201/201 SHA-256 hashes
match, and 201/201 page counts match** (`snapshots/generalization_1/corpus-integrity.json`).

---

## 2. Baseline method

The baseline was run **before any production analysis change**.

- Each set was imported into its own isolated data directory under
  `C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final`.
- `scan → extract → index → detect` was driven through the existing desktop
  bridge (`desktop/bridge/bim_bridge.py`), not through a re-implementation.
- The native baseline used the accepted deterministic profile:
  `--native-dimension-comparison` with OCR disabled.
- A separate OCR pilot used the canonical `--offline-full-review` profile on one
  set (`case-USK24030047`) to measure OCR contribution.
- No tuning, threshold change, title-block pattern or project-specific rule was
  applied before the baseline.
- All 19 sets imported; no set was silently excluded. Hard/unreadable cases are
  reported as `not_analyzed` or `partially_analyzed`, not as clean.

Tooling (development-only, not imported by production):

- `bim_review_engine/tools/acquire_fotoweb_corpus.py`
- `bim_review_engine/tools/classify_corpus.py`
- `bim_review_engine/tools/run_generalization_baseline.py`
- `bim_review_engine/tools/build_corpus_manifest.py`

---

## 3. Baseline result

Detailed evidence: [`BASELINE_GENERALIZATION_RESULTS.md`](BASELINE_GENERALIZATION_RESULTS.md)
and `snapshots/generalization_1/baseline-summary.json`.

Aggregate after the UUID correction (the correction only removes false
filename-derived identity findings; it does not add comparisons):

| Metric | Result |
|---|---:|
| Imported sets / PDFs / pages | 19 / 201 / 469 |
| Pages with a printed title-block identity string | **3 / 469 (0.6%)**, all `LU-23022` (repeated; not proven unique) |
| Pages with no identity | 466 / 469 |
| Dimension annotations located | **2,453** |
| Comparison-eligible annotations | **0** |
| Persisted dimension chains | **0** |
| Cross-sheet / cross-view / cross-revision comparisons | **0** |
| Findings | **2** (both on `case-USK23070155`; R-E1 / R-H1) |
| Coverage `not_analyzed` | 11 sets |
| Coverage `partially_analyzed` | 8 sets |
| Coverage fully `analyzed` | 0 sets |

The 2,453 annotations are not engineering comparisons. They are located printed
dimension-like values; almost all are advisory (`observed`/`ambiguous`) and none
has a value-independent subject plus admitted chain.

### 3.1 The central negative result

On this corpus the current engine performs **no engineering comparison**. The
reason is not a single bug: the admitted comparison path requires a native tagged
dimension chain with an explicit element mark, a closed subject footprint, a
printed millimetre declaration and an admitted scale. On these drawings those
elements do not co-occur in the required form.

The engine's own coverage is truthful about this: no set is fully analyzed, and
the old raster sets are `not_analyzed`, not "0 findings = clean".

### 3.2 What did work immediately

- Import and occurrence accounting: all 19 sets, 201 files, 469 pages, including
  multi-page PDFs, duplicate content and rotated pages.
- Native vector/text extraction on modern sheets: 2,453 dimension-like
  annotations located; page geometry and view records created.
- Conservative scale/termination validation: the engine refused ambiguous
  annotations instead of forcing a comparison.
- Coverage/limitation reporting: `not_analyzed` / `partially_analyzed` and
  explicit limitations survived into the review contract.
- OCR recovery of printed values: the pilot recovered 173 dimension-like values
  from raster pages.
- Deterministic rule execution: the detection rules ran to completion with no
  rule failures.

### 3.3 What failed on unfamiliar conventions

The detailed stage audit is below. The measured failures are:

1. **Printed identity recovery.** Modern title blocks were found and fields were
   extracted (75 fields on `case-USK23020107`), but the drawing-number field was
   not recovered. The engine fell back to the UUID filename, then treated pages
   of one multi-page PDF as duplicate drawings.
2. **Dimension subject binding.** 2,453 annotations, 0 with
   `comparison_eligible=1`. Modern drawings use general printed dimensions and
   detail callouts, not the explicit S-mark chains the comparator requires.
3. **Scale/view qualification.** Many annotations were refused because the
   detected local view scale did not agree with the drawn span, or because no
   view-local scale was grounded. The refusal is conservative and correct; it
   also means no comparison.
4. **OCR-to-geometry corroboration.** OCR recovered printed numbers but no
   independent native vector geometry/scale confirmed them; 0 OCR annotations
   became geometry-corroborated and 0 OCR-assisted comparisons were admitted.
5. **Cross-sheet/cross-revision relationships.** No admitted printed view
   reference resolved to a unique target view with a shared subject; no proven
   cross-revision pair with printed identity and revision metadata existed.
6. **Coverage wording risk.** The top-level status is truthful
   (`not_analyzed`/`partially_analyzed`), but the same contract can report
   `engineering_rules=complete` and
   `native_dimension_comparison.engineering_complete=true` with
   `pairs_considered=0`. That wording must not be surfaced as full coverage; see
   F7 in the baseline results.

---

## 4. Stage audit (file/function evidence)

Legend: **Implemented** = code exists; **Integrated** = reachable from the normal
run; **Tested** = existing tests or this corpus exercise; **Layout-specific** =
depends on a producer/layout convention; **Unsupported** = not reached on this
corpus.

| # | Stage | Evidence | Implemented | Integrated | Tested | Layout-specific / unsupported |
|---|---|---|---|---|---|---|
| 1 | PDF ingestion / document classification | `extraction.py`, `indexing.py`, `input_accountability.py`, `controller.py` | yes | yes | yes (19/19 import) | Page-level native/raster classification exists; set-level "drawing-set type" selection is not a first-class policy |
| 2 | Title-block recognition | `titleblock.py:discover_titleblock_hypotheses`, `drawing_identity.py:extract_titleblock` | yes | yes | partially | Field labels and spatial patterns are producer/layout-specific; modern "Teikning" cells were not mapped to a drawing number |
| 3 | Printed identity authority | `drawing_identity.py:build_identity`, `filename_identifier`; `profiles.py:filename_candidates` | yes | yes | yes | Filename fallback is not a printed identity; UUID filenames were previously admitted as structured identifiers |
| 4 | Revision matching | `drawing_identity.py` revision fields; `native_dimension_comparison.py:_revision_pair_proof` | yes | yes | synthetic only | Requires printed title-block identity and explicit non-placeholder revisions; not reached on these sets |
| 5 | Native geometry/text | `extraction.py`, `spatial_geometry.py`, `textgroups.py` | yes | yes | yes (2,453 annotations) | Vector path extraction works; dimension semantics do not follow |
| 6 | OCR triggering/qualification | `ocr_policy.py`, `ocr_integration.py`, `ocr_engine.py`, `ocr_engineering_evidence.py` | yes | yes (pilot) | pilot | OCR is slow on raster pages; OCR values remain advisory without independent geometry/scale |
| 7 | Scale / dimension validation | `dimension_annotations.py`, `tagged_dimensions.py` | yes | yes | yes | Requires an admitted local view/page scale and real termination geometry; many modern details fail this gate |
| 8 | Drawing-view classification | `drawing_views.py`, `cross_drawing.py:classify_view_kinds` | yes | yes | yes (views recorded) | View headings/scales are producer-specific; view membership often unresolved |
| 9 | Grid / section association | `grid_axes.py`, `grid_correspondence.py`, `cross_drawing.py` | yes | read-only | synthetic only | Grid evidence is not converted into comparisons; cross-page grid identity is `not_established` |
| 10 | Engineering subject binding | `dimension_annotations.py`, `tagged_dimensions.py`, `native_dimension_comparison.py:_general_annotation_subjects` | yes | yes | yes (0 subjects) | Requires explicit element mark + closed footprint + property/direction; general printed dimensions have no admitted subject |
| 11 | Cross-sheet property matching | `native_dimension_comparison.py`, `view_references.py`, `cross_view_comparison.py` | yes | yes | synthetic only | Requires shared value-independent subject and a proven relationship; none admitted |
| 12 | Cross-revision comparison | `native_dimension_comparison.py:_revision_pair_proof`, `cross_drawing.py` | yes | yes | synthetic only | Requires printed identity, explicit revisions, project/discipline agreement, shared subject; not reached |
| 13 | Discrepancy detection | `detection.py`, `rules.py`, `skills.py`, `skill_dimension.py` | yes | yes | yes (2 findings) | Rules R-A1/R-E1/R-H1 are identity-derived; R-E1/R-H1 produced false findings on filename-only identities |
| 14 | Coverage / uncertainty | `analysis_coverage.py`, `review_contract.py`, `report_pdf.py` | yes | yes | yes | Coverage is truthful; identity/annotation completeness is the limiting factor |

### 4.0 Direct code evidence for the failures

| Claim | Code evidence |
|---|---|
| A UUID can be admitted as a "structured" identifier | `profiles.py::_STRUCTURED_RE` (3+ dash groups); `profiles.py::_candidate_from_match`; `profiles.py::filename_candidates` (>=0.6 coverage); `drawing_identity.py::filename_identifier` |
| Duplicate-identity detection ignores the identity source | `rules.py::DuplicateDrawingIdentity.evaluate` groups by `normalized_identifier` only |
| Set-convention detection ignores the identity source | `rules.py::DrawingSetIdentityConvention.evaluate` consumes `full_identifier` without checking `identifier_source` |
| Filename/title-block disagreement treats a UUID as a competing identity | `rules.py::IdentitySourceDisagreement.evaluate` |
| The comparator requires an admitted chain/subject | `native_dimension_comparison.py::run_native_dimension_comparison`, `_admitted_observations`, `_general_annotation_subjects`; `tagged_dimensions.py::detect_tagged_dimension_chains` |
| Annotation reasons are persisted at the scale/termination gate | `dimension_annotations.py` (stage A `observed`, `supported`, `ambiguous`, `refused` reasons) |
| Coverage distinguishes printed/filename/none identity | `analysis_coverage.py::_titleblock_candidate_evidence`; `review_contract.py` coverage projection |

### 4.1 Identity failure mechanism (measured)

On `case-USK23020107`:

- 39 pages, 39 identities, all `identifier_source=filename`,
  `agreement=filename_only`;
- `titleblock_fields` contained 75 observations (`date`, `drawing_title`,
  `issue`, `project`, `scale`) but **no `drawing_number`**;
- the filename was a UUID and was admitted as a "structured" identifier by
  `profiles._STRUCTURED_RE`;
- detection consequently produced 28 findings (4 `R-E1`, 24 `R-H1`).

The same mechanism on all UUID-named modern sets produced 243 findings
(`R-E1` 35, `R-H1` 205, `R-A1` 3) across the 18-set native comparison. After the
bounded correction described in
[`GENERALIZATION_VALIDATION_RESULTS.md`](GENERALIZATION_VALIDATION_RESULTS.md),
the same 18 sets produce 2 findings (1 `R-E1`, 1 `R-H1`).

### 4.2 Dimension/subject failure mechanism (measured)

Examples:

- `case-USK23020107`: 112 annotations; reasons: 79 `observed`
  ("no plausible dimension line with termination geometry"), 28 `supported`,
  5 `refused`; `property_name` is null for all 112; 0 chains.
- `case-USK23070155`: 1,713 annotations; 0 chains; 11 `supported`, 205 `refused`,
  1,458 `observed`, 34 `ambiguous`, 5 `partial`; 0 comparison-eligible.
- `case-USK23080234`: 188 annotations; 176 `ambiguous` because the detected
  local view scale (1:10) did not agree with the drawn span; 0 eligible.
- `case-USK24030047`: 421 annotations including 173 OCR annotations; 180
  `ambiguous` because no view-local scale could be grounded; 0
  geometry-corroborated OCR annotations; 0 comparisons.

The engine's refusal is evidence-correct. The missing capability is a
deterministic, general subject-binding and scale-qualification path for printed
dimensions that do not carry S-mark chains.

### 4.3 OCR pilot (measured)

`case-USK24030047` (`--offline-full-review`, local pinned OCR):

- 20 pages, 4 PDFs, 10 native pages, 10 raster/alternative pages;
- 20 OCR runs completed; 84 regions; 1,672 OCR lines;
- 421 dimension annotations: 248 native + 173 OCR;
- 173 OCR annotations current; 0 geometry-corroborated; 172 advisory observed,
  1 ambiguous; 0 comparison admitted;
- 14 findings before the UUID correction (3 `R-E1`, 11 `R-H1`), 0 after;
- runtime ~20 minutes on this host (~2 minutes per raster page); observed peak
  working set ~833 MB (external process observation).

OCR recognized printed values but did not establish engineering meaning. This
matches the existing evidence and is not a new OCR defect.

---

## 5. Ground truth and metrics

No independent qualified reviewer was available in this session. Therefore:

- **No precision or recall is claimed.**
- The 19-set corpus has metadata and structure labels, but not independently
  labelled true discrepancies / true equalities.
- A pilot review protocol and a small pilot label sheet are recorded in
  `snapshots/generalization_1/ground-truth-pilot.json` (planned/partial), to be
  completed by an independent technical reviewer before any precision/recall
  claim.
- The UUID false-positive class is an exception: it is demonstrably false by
  identifier semantics (a UUID is not a printed drawing number; pages of one PDF
  are not separate drawings merely because they share the file's name), so the
  241-finding reduction is measured without an independent engineer.

The engine's own output is never used as its own answer key.

---

## 6. What is genuinely supported

The engine's deterministic comparison path is genuinely supported only when all
of the following are present and independently corroborated:

- a native text/vector dimension with a printed millimetre value;
- real termination geometry and an admitted local scale;
- a closed element footprint and an explicit printed element mark;
- a value-independent subject (mark, property, direction);
- a proven page/view/relationship between the two sides;
- for cross-revision: printed title-block identity, explicit revisions, project
  and discipline agreement.

None of the 19 acquired sets satisfied this chain end-to-end. The existing
44-sheet reference and synthetic fixtures remain the evidence for the mechanism
itself; they are not evidence that the mechanism generalizes to these new sets.

Discipline-specific engineering checks (structural member sizing, plumbing
slope/size, electrical circuit counts, fire/accessibility, etc.) are **not**
implemented as general rules. Recognizing a structural, plumbing or electrical
drawing does not mean the relevant engineering checks exist.

---

## 7. Reusable adaptation direction

The full prioritised plan is in
[`DRAWING_SET_ADAPTATION_PLAN.md`](DRAWING_SET_ADAPTATION_PLAN.md). The audit
supports this ordering:

1. **Document adaptation:** recover printed sheet identity from the title block
   across layouts, with ambiguity refusal; classify the set's representation and
   choose native/OCR/both per region.
2. **Engineering interpretation:** general printed-dimension subject binding and
   scale qualification without requiring S-mark chains; explicit abstention.
3. **Engineering verification:** only then admit cross-sheet/cross-revision
   comparisons; discipline-specific rules require their own evidence and ground
   truth.

No external LLM/VLM/cloud dependency is proposed. Local OCR remains a document
adaptation tool, not an engineering authority.

---

## 8. Answer summary (final report questions)

1. **Which sets were actually obtained?** 19 complete case families, 201 PDFs,
   469 pages, 1,026.6 MiB, from the public Skjalasafn Reykjavíkur archive; see
   the manifest.
2. **How diverse?** 11 raster sets (early/mid-20th-century hand-drawn) and 8
   modern native/mixed sets (2022–2025); structural, plumbing, electrical,
   specialist and multi-discipline; A3 to A1/rotated; with and without native
   text.
3. **What worked immediately?** Import/occurrence accounting, native geometry
   and annotation location, conservative scale/termination refusal, coverage
   truthfulness, local OCR value recovery.
4. **What failed?** Printed identity recovery, general subject binding, consistent
   scale qualification, OCR-to-geometry corroboration, cross-sheet/revision
   relationships.
5. **Which engineering interpretations are genuinely supported?** Only the
   narrow S-mark/closed-footprint/scale chain described in section 6; none on
   this corpus.
6. **How much work without manual intervention?** The engine can import and
   locate evidence (2,453 annotations) and report limitations, but it cannot
   complete an engineering comparison on any of the 19 sets without new
   document-adaptation and subject-binding work.
7. **What is not established?** Independent ground truth, precision/recall, true
   discrepancy counts, missed-discrepancy rates, discipline-specific checks.
8. **Which changes would increase generalization most?** Printed identity
   recovery; general dimension subject binding/scale qualification; then
   cross-sheet relationship inference; then discipline-specific rules.
9. **Were safe improvements implemented?** Yes: one bounded UUID-identifier
   correction that removes 241 false findings on the measured corpus; see the
   validation record.
10. **Which additional drawing types are needed?** Independent examples with
    explicit S-mark/tagged dimension chains; modern title blocks with printed
    sheet numbers in different layouts; raster drawings with deterministic
    geometry/scale; cross-revision sets with explicit revisions; and
    discipline-specific ground truth for structural, plumbing and electrical
    checks.
