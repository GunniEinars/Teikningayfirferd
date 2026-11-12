# CONSTRUCTION REVIEW-8 — Real-world evaluation

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. Findings below are from actual persisted evidence and actual rendered
sources; they are not projected from synthetic fixtures.

## 1. Baselines

| Collection | Content | Role |
|---|---|---|
| `SLN21-Full-116-20261017\pdfs` | 116 native structural sheets, one project (SLN21 / printed project number 21031) | primary real qualification |
| `02_17184_NATIVE` archive run | 91 pages (44 individual sheets + a 47-page combined report) | regression / applicability check |
| `drawing-corpus\generalization-1\originals` | 19 families, mixed native/raster | breadth scan |

The 116 collection was already extracted/indexed by CR7. CR8 performed a full
detection pass on a disposable copy and a fresh read-only R-J2 pass; no source
or installed data was changed.

## 2. Qualified real construction elements

Six foundation type definitions were admitted from dedicated native type views:

| Type | Plan extents | Type view | Type sheet |
|---|---|---|---|
| U2 | 7100 × 6400 mm | 1:20 | `…-S1-002.pdf` |
| U3 | 6000 × 8200 mm | 1:50 | `…-S1-003.pdf` |
| U6 | 2600 × 2600 mm | 1:20 | `…-S1-006.pdf` |
| U7 | 2000 × 2000 mm | 1:20 | `…-S1-006.pdf` |
| U8 | 1000 × 2000 mm | 1:20 | `…-S1-006.pdf` |
| U9 | 700 × 700 mm | 1:20 | `…-S1-006.pdf` |

The class is established by the native printed class note
`Undirstöður U1 til U9 eru sýndar á teikningum…` and the dedicated
`Undirstaða Ux` plan headings. U1, U4, U5 and U10 were refused as
`type_footprint_not_pad_shaped` (long strip/area footings outside the first
class). Two further candidate marks were refused for no unique footprint and
one for a mark inside the footprint.

## 3. Completed real checks

34 plan occurrences were qualified and compared with their type drawing:

| Type | Occurrences | Sheets |
|---|---:|---|
| U7 | 17 | A41, A43, A44, B41, B42, B43, B44, B53 |
| U6 | 13 | A43, A44, B41, B42, B43, B44 |
| U2 | 1 | A41 |
| U8 | 1 | A41 |
| U9 | 2 | B44 (`1-10`) |

**34 completed comparisons, 34 consistent, 0 different, 0 foundation
findings.** All 34 extents agree with the type definition to sub-millimetre
precision (the production tolerance is 1 % / 15 mm). This is a real completed
engineering coordination check across 12 applicable pages, not an extraction
counter.

Five source crops were rendered and visually inspected:

- `U7-1-00-B41.png`: `U7` label above a 2000 × 2000 pad drawn with
  750/500/750 and 750/500/750 dimension runs; the type view U7 also shows
  2000 × 2000 and 1000/1000. Association is visually correct.
- `U8-1-00-A41.png`: `U8` label at the lower-left of a 2000 × 1000 pad; the type
  view U8 is 1000 × 2000. Rotation-invariant comparison is visually correct.
- `U2-A41.png`: `U2` label with a leader to the 7100 × 6400 area; the 7100 and
  6400 printed dimensions are visible. Correct.
- `U9-B44.png`: `U9` label pointing to a 700 × 700 pad. Correct.
- `U6-B43.png`: `U6` label pointing to a 2600 × 2600 pad; the adjacent `U10`
  strip labels are not associated. Correct.

Crops are in `%TEMP%\kilo\cr8\crops\`; they are not committed because they
contain drawing content.

## 4. Discrepancy sensitivity (production path)

The production rule was exercised with real synthetic PDFs through
`extract → index → detect`:

| Case | Result |
|---|---|
| type U7 2000 × 2000, occurrence 2000 × 2000 | 1 completed check, 0 findings |
| type U7 2000 × 2000, occurrence **1800 × 1800** | 1 completed check, **1 advisory inquiry** (`foundation_type_consistency`), −200 mm width/height |
| two type definitions U7 2000 and U7 1800 | refused `ambiguous_type_definition`, no finding |
| type footprint with printed 1000 on a 2000 footprint | type not admitted, no finding |
| occurrence with two competing pads | refused `competing_pad_footprints` |
| mark inside the footprint | refused `mark_inside_footprint` |
| occurrence project 99999 vs type 21031 | refused `project_scope_mismatch` |
| one good and one bad occurrence | 2 checks, 1 consistent, 1 inquiry, exactly one finding |
| repeat detection | same finding id, no duplicate |

The different-value case proves that a genuine inconsistency reaches the check
without requiring the printed values to be equal first. No value equality is
used to select the pair.

## 5. Regression and preservation

Full detection on a disposable 116-sheet copy:

- before: `R-B1` 20, `R-D1` 18 findings;
- after: the same 38 findings plus R-J2 `evaluated_clean` with 34 completed
  checks and 0 findings;
- full detection duration 4.7 s on 116 pages.

Full R-J2 on the 44-sheet archive copy:

- not applicable: 0 type definitions, 0 occurrences, 0 findings;
- existing `R-D1` 1, `R-E1` 12, `R-E2` 1,020, `R-H1` 1 findings preserved;
- coverage `not_applicable`, no silent clean claim.

## 6. Breadth and supported drawing types

The capability is genuinely supported on the **foundation type/detail sheets and
foundation plans of this structural producer**:

- dedicated `Undirstaða Ux` type plans at 1:20/1:50;
- pad-like closed solid footprints with printed plan dimensions;
- standalone `Ux` labels adjacent to layout pads;
- one native project number tying type and layout sheets.

It is **not** applicable to the 44-sheet structural-steel/concrete archive, the
39-page plumbing/electrical case, or the 20-page structural-steel/plumbing case:
those sources have no foundation type heading and no admitted type footprint.
The corpus scan found only behavioural notes (`Undirstöður standa á þjappaðri…`)
or `U1`/`U2` marks that are not foundation type headings; those were not
reinterpreted.

**Supported category:** structural foundation drawings. **Not claimed:**
architectural openings, walls, levels as geometric datums, MEP, fire or
cross-discipline coordination.

## 7. Performance

| Measurement | Result |
|---|---|
| R-J2 direct, 116 pages (persisted geometry, no re-index) | **1.34 s warm median** (1.76 s cold) |
| Full detection, 116 pages, all rules | **4.7–5.3 s** |
| Existing full detection baseline (CR7) | ~2.9 s |
| R-J2 incremental | ~1.8 s on 116 pages |
| Management PDF, 116 pages | 8.8 s |
| Detailed PDF, 116 pages | 81.5 s |

No 200-sheet measurement was made; a 200-sheet projection is not claimed. The
CR6 cold-OCR cost limitation is unchanged and out of scope.

## 8. Finding-volume assessment

`phase1_duplicate_findings.json`:

- 1,020 R-E2 findings collapse to **11 distinct `(identifier, exact target set)`
  groups**;
- every group pairs an individual sheet with the 47-page combined report PDF;
- `C50.341` produces 291 repeated rows because it appears in the combined PDF
  twice plus its own sheet.

This is a duplicate-submission presentation issue, not 1,020 independent
defects and not an R-J2 issue. Nothing was suppressed. The recommended
follow-up is presentation grouping by `(rule, identifier, exact target set)`
while preserving every occurrence row/anchor.

## 9. CR7 false-negative boundary

The R-J1 probe showed that a printed overall error above the 2 % dimension
admission tolerance makes the dimension `ambiguous` and the chain is refused
before R-J1. This is documented in the scope decision with the exact evidence
contract for a separate lower-authority "printed value vs drawn geometry"
investigation. No admission gate was weakened. The 25-chain stratified sample
was structurally coherent; no incorrect association was observed in the sample,
but the population-wide false-association rate was not established.

## 10. Verification limitations

- No real foundation-size discrepancy was found; the inquiry path is proven with
  production-path synthetic sources only.
- Rotated foundation sheets are currently refused because the existing view
  heading layer does not admit them as named plan views. This is fail-closed and
  documented, not a successful rotation claim.
- The native Tauri/WebView2 Results screen was **not** exercised for this slice;
  see the manual procedure in the acceptance record.
- The capability is non-blind: the 116 collection is known development material,
  and no untouched real family with foundation type drawings was available.
- The 44-sheet archive R-J2 `not_applicable` result is correct but does not
  exercise the positive path.
