# CONSTRUCTION REVIEW-5 — REAL-WORLD EVALUATION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed. The evaluation is **non-blind**: the collections were previously
inspected in CR3/CR4 and the 19-family archive. No untouched real family exists
in the authorized material.

All runs are fresh current-source full pipelines (discovery → extraction →
indexing → reconcile → detection) in isolated temporary data roots. No installed
data, MAIN, PILOT, USB or production database was opened for writing.

---

## 1. Real material

| Set | Pages / files | Representation | Role |
|---|---:|---|---|
| `case-USK24030047` (project 23224) | 20 / 4 | 10 native-geometry (`mixed`) + 10 raster-only | primary structural-steel + plumbing evaluation |
| `case-USK23020107` (project 22150) | 39 / 4 | 15 mixed + 24 raster-only | raster OCR probe and page profile |
| `case-USK23080234` (declared held-out) | 35 / 6 | 25 mixed + 10 raster-only | held-out regression; not re-indexed for CR5 |
| 44-sheet structural reference | 44 / 44 | 40 native geometry + 4 native text | regression |
| 30-sheet structural source | 30 / 30 | native | regression |

The 20-page set is one real project with two printed disciplines. It is not
combined with another family.

## 2. Page-representation inventory (Phase A)

A read-only inventory (`snapshots/construction_review_5/tools/page_inventory.py`)
derives each page's strategy from the persisted adaptive plan and its evidence
from the existing tables. Page identities are replaced by `SHEET-###`.

`case-USK24030047`, native-only run:

| Metric | Value |
|---|---:|
| Pages | 20 |
| `native_geometry` / `raster_ocr` | 10 / 10 |
| `extracted` / `alternative_required` | 10 / 10 |
| Pages with a printed identity | 10 |
| Pages with OCR body text | 0 (OCR disabled) |
| Pages with references | 7 |
| Pages with views | 20 |
| Pages with dimension annotations | 8 |
| Pages with comparisons | 0 |
| Rotated pages | 20 |

The same set with local OCR:

| Metric | Value |
|---|---:|
| Pages | 20 |
| `native_geometry` / `raster_ocr` | 10 / 10 |
| Pages with a printed identity | 19 |
| Pages with OCR body text | 12 |
| Pages with references | 7 |
| Pages with views | 20 |
| Pages with dimension annotations | 15 |
| Pages with comparisons | 0 |

The 10 raster pages are genuine full-page image drawings (not empty pages). The
engine's `raster_ocr` strategy and the `alternative_required` extraction status
distinguish them from blank pages; the OCR region inspection states distinguish
`inspected_no_text` (confidently blank) from `content_no_text` (content, no text).

## 3. Before / after (sanitized counts)

Same 20-page set, same code version, native-only vs local OCR:

| Metric | Native-only | Local OCR |
|---|---:|---:|
| Pages / indexed | 20 / 20 | 20 / 20 |
| Drawing identities | 20 | 20 |
| Printed identities | 10 | 19 |
| OCR-supported printed identities | 0 | 9 |
| References (all) | 15 | 15 |
| Body-cue references | 10 | 10 |
| Callout references | 5 | 5 |
| R-D1 inquiries | 1 | 1 |
| Comparisons | 0 | 0 |
| Visual findings | 0 | 0 |
| Views | 36 | 40 |
| Dimension annotations | 248 (43 supported / 186 ambiguous / 17 observed / 2 refused) | 460 (43 supported / 187 ambiguous / 228 observed / 2 refused) |
| OCR lines | 0 | 2,215 (1,297 body / 918 title block) |
| Index time | 2.24 s | 732.75 s |
| Detect time | 0.14 s | 0.32 s |
| Total pipeline | 12.02 s | 741.56 s |

The native-only figures reproduce the CR4 recorded result for this set (15
references, 1 R-D1 inquiry, 0 comparisons), so CR4 behaviour is preserved.
The OCR run adds **9 OCR-supported printed identities** and **211 additional
observed OCR dimension annotations**, but **no comparison, no visual finding and
no documentary reference/finding** is created by the advisory projection.

## 4. Newly recovered useful evidence

The advisory OCR documentary projection reported:

| Metric | Value |
|---|---:|
| OCR body observations inspected (current generation) | 1,297 |
| Pages with body OCR text | 12 |
| Pages with documentary candidates | 2 |
| Candidates | 2 |
| Classification | `corroborated_imported_identity_ocr` ×2 |
| Cue kind | `explicit` ×2 |
| Region role | `body` ×2 |
| Confidence min / median | 0.9924 / 0.9955 |
| Engine | RapidOCR 3.10.0 |
| Candidate creation | `creates_reference=false`, `creates_finding=false`, `creates_relationship=false`, `comparison_admitted=false` |

Both candidates are a printed reference on two raster body pages to the same
A2-series sheet. The target's printed identity is independently present in the
imported set (its identity is OCR-supported). This is a genuine cross-page
documentary observation recovered from raster sheets that previously contributed
no documentary evidence.

The printed code itself is masked in the committed JSON; only the `A2` family
prefix is recorded. Raw OCR text, filenames and full identifiers are not
committed.

A separate bounded probe on `case-USK23020107` raster page 0 recovered 274 OCR
lines, including a printed section reference (`… R201`) and a quantity of
Icelandic notes, equipment labels and misread diacritics. That is why the
projection is advisory and confidence-gated, not admitted.

## 5. Correctness and false-positive evidence

- **No new documentary authority.** The native `references` table still contains
  exactly the same 15 rows and one R-D1 inquiry. The advisory candidates are not
  written to `references`, `relationship_edges`, `findings` or
  `visual_comparisons`.
- **No OCR-based comparison.** Comparisons remain 0 and visual findings 0.
- **No missing-drawing claim.** An OCR candidate that does not match a printed
  identity is classified `not_present_in_imported_set` and carries the explicit
  limitation that it is not a confirmed missing drawing. (In this run both
  candidates happened to be corroborated, so the not-present branch was exercised
  by the synthetic/unit tests, not by this real pair.)
- **OCR-tolerant cue.** A one-character misread of the Icelandic `teikn` stem is
  recovered only by a bounded one-edit rule and is marked `cue_kind=ocr_tolerant`;
  it is never treated as a native cue.
- **Generation scope.** The projection reads only the current coverage pass
  generation. A superseded generation cannot contribute a candidate (unit test).
- **Confidence floor.** A body line below 0.80 is not a candidate (unit test).
- **Title block excluded.** A reference-shaped line in a title-block region is
  not a body candidate (unit test).
- **Identity tier.** An OCR-supported title-block identity is never labelled
  native. The real run corrected this in development: the first implementation
  used `identifier_source="titleblock"` and mislabelled the corroboration as
  native; the final implementation prioritises `identifier_authority`, and the
  real result is `corroborated_imported_identity_ocr` (regression test added).
- **CR4 guards.** `C50.003` does not partially match `C50.0031`; an ambiguous
  exact reference is not reported as missing; a foreign-series reference is
  external and creates no finding.

## 6. What remained unchanged

- The 10 native body references, 5 callout references, 1 R-D1 inquiry and all
  existing type-level behaviour on this set.
- The comparator, grid, cross-view, cross-revision, duplicate-submission,
  project-property, measurement-subject and finding pipelines.
- The schema (v18), `INDEX_RULE_VERSION` (2.9.12) and `RULE_SET_VERSION` (3.4.0).
- No provider call, no VLM, no network, no installed-data change.

## 7. Bulk behaviour

- The native-only 20-page pipeline: extraction 9.64 s, index 2.24 s, detect
  0.14 s, total 12.02 s.
- The local-OCR 20-page pipeline: extraction 8.49 s, index 732.75 s, detect
  0.32 s, total 741.56 s. The OCR cost dominates (~12.2 min for 20 pages; 10
  raster pages required whole-page/tiled OCR plus title-block OCR).
- The advisory projection itself is a read-only pass over 2,215 persisted lines
  and completes as part of contract/coverage construction; it performs no OCR
  inference and makes no provider request.
- **No 200-sheet runtime was measured.** The largest fresh CR5 run is 20 pages
  (plus the 44-sheet and 30-sheet native regressions reported elsewhere). A
  200-sheet claim would be a projection, not a measurement.
- Repeat/resume of a full 20-page OCR run was not exercised in this slice.

## 8. Professional integration

- **Contract:** `ocr_documentary_evidence` is present with version 1.0.0,
  authority and admission flags, summary and bounded candidate list.
  `CONTRACT_VERSION` 1.43.0.
- **Coverage:** `analysis_coverage.ocr_documentary_coverage` carries the counts
  and its own advisory limitations; `COVERAGE_VERSION` 1.12.0. The advisory note
  is nested and does **not** enter the engineering-gap limitation list or change
  the coverage status; the run remains `partially_analyzed` for its real gaps.
- **Results:** the coverage card shows the OCR documentary candidate count and
  the corroborated count; the advisory boundary is stated in the contract,
  coverage record, both PDFs and the assistant.
- **PDFs:** both management and detailed reports state the candidate count, the
  corroborated/not-present split and the advisory boundary. `REPORT_VERSION`
  1.5.17.
- **Assistant:** coverage facts expose the documentary counts; the coverage
  answer states that the candidates are advisory and create no result or
  confirmed omission. `ASSISTANT_VERSION` 1.3.5.
- The actual Tauri/WebView2 Results screen, native Save As and the installed
  GUI were **not** exercised in this slice; only the engine contract, coverage,
  both production PDF builders and the deterministic assistant were run.

## 8a. Reproducible evidence files

- `snapshots/construction_review_5/evaluation.json` — sanitized before/after
  counts for both runs, candidate summary, authority flags, timings and coverage
  status. No drawing text, filenames, full identifiers or images.
- `snapshots/construction_review_5/page-inventory-native.json` — per-page
  representation/evidence inventory for the native-only run (`SHEET-###` labels).
- `snapshots/construction_review_5/page-inventory-ocr.json` — the same inventory
  for the local-OCR run.
- `snapshots/construction_review_5/raster-feasibility.json` — the Phase D probe
  output.
- `snapshots/construction_review_5/tools/build_evaluation.py`, `page_inventory.py`
  and `raster_geometry_probe.py` — the read-only evaluation tools.
- `snapshots/construction_review_5/suite-isolated.json` — the isolated per-file
  Python suite result (when present; see Gate H).

## 9. What this evaluation does not prove

- It does not prove generalisation to an untouched real drawing family.
- It does not prove engineering review of plumbing, HVAC, electrical, fire or
  architectural intent; no discipline-specific check is implemented.
- It does not prove raster engineering geometry (the Phase D decision is DEFER).
- It does not prove a 200-sheet workload or a full OCR resume/restart.
- It does not prove the installed/frozen GUI, native Save As or a reviewer
  workflow.
- The corroboration is OCR-tier (the target identity itself came from OCR), not
  native. A native-printed cross-page corroboration would be stronger and was
  not available on this set.
- The absence of a candidate on a page is not proof that the page prints no
  reference; OCR may have missed it or the confidence floor may have excluded it.
