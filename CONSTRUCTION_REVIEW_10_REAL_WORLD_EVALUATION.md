# CONSTRUCTION REVIEW-10 — Real-world evaluation

**Date:** 2026-11-09
**Status:** Implementer's evaluation. Non-blind (the available collections were
already known); no untouched real family was available. It is not independent
validation and not a claim of multi-office generalization.

## 1. Source families inspected

| Family | Pages | Representation | Finding |
|---|---|---|---|
| 19-family archive `generalization-1` | 469 pages / 201 PDFs | mostly native, some raster | only `case-USK23070155` has a door/window schedule |
| `case-USK23070155` | 25 files / 75 pages | 40 native-text pages / 35 raster pages | **the CR10 real case** |
| `SLN21-Full-116-20261017` | 116 structural sheets | native | structural only; no opening schedule |
| 17184 `Steypa og stál` | 91 pages / 45 files | native | structural only; no opening schedule |
| M-Húsið `Forteikningar ARK` | 28 pages / 4 PDFs | native | architecture plans/sections/elevations, but no printed opening type marks and no schedule |
| Ölgerðin `Teikningar` | 19 pages / 3 PDFs | 2 native floor plans + 17 raster partition-wall pages | fire-rated wall/door annotations, no type marks, no schedule |

A native-text cue scan across all of these found **no** other door/window
schedule title. Only `USK23070155` establishes an explicit opening type identity
**and** an authoritative schedule.

## 2. The real case `USK23070155`

Metadata (from the archive manifest and title blocks): Koparslétta 16, Reykjavík;
K.J. Hönnun ehf.; drawing series `13-xx`. The set contains architecture,
structure, plumbing, ventilation and electrical documents.

The production `extract -> index` path produced (native, no OCR):

| Drawing | Printed title | Role |
|---|---|---|
| `13-16` | `HURÐA OG GLUGGATEIKNING` | **door/window schedule**, 1:50 |
| `13-01`, `13-02`, `13-03`, `13-04`, `13-13` | `GRUNNMYND …` | floor plans |
| `13-05`, `13-06`, `13-07` | `ÚTLIT …` | elevations |
| `13-10`, `13-11` | `GATMÁL …` | elevation dimension sheets |
| `13-09` | `SNEIÐINGAR A-A, B-B OG D-D` | sections |
| `VK-01..VK-04`, `P01-0..`, `LO01-00` | plumbing/ventilation | **excluded** |

The schedule defines **H1–H4** (doors) and **G1–G7** (windows). The plans,
elevations and section print the same marks.

### Native dimension observation (why values are not compared)

The schedule states a fabricated/clear size per type. The elevations print a
rough opening that is consistently **+20 mm** in each direction for doors, for
example:

| Type | Schedule (fabrication) | Elevation (rough opening) |
|---|---|---|
| H1 | 3000 × 3000 | 3020 × 3020 |
| H2 | 2100 × 2000 | 2120 × 2020 |
| H3 | 2100 × 1000 | 2120 × 1020 |

The plan occurrences print the schedule's **width** value (H4 2800, H3 1000,
G5 3000, G6 2000, G7 2000, G1 1520). This is strong evidence that the two are
**different properties** (clear vs rough opening), so the implemented check
records dimensions as documentary evidence and does **not** compare them. A
naive equality check would have produced false positives on every door.

> CR11 later verified the precise bases: the schedule explicitly says
> `ÖLL MÁL ERU SMÍÐAMÁL` (fabrication dimensions), while the elevation sheets are
> explicitly titled `GATMÁL` (hole dimensions). The +20 mm is an **observed numeric
> difference, not a printed allowance or transformation**. CR11 therefore refuses
> the fabrication↔hole pair and compares only same-basis readings. See
> `CONSTRUCTION_REVIEW_11_REAL_WORLD_EVALUATION.md`.

## 3. Real R-J3 result

The real-corpus test (`BIM_REAL_CR10_ROOT`) indexed the 25 files / 75 pages and
ran detection on the current tree:

```
schedule pages          : 1  (13-16)
defined types           : 11 (G1..G7, H1..H4)
occurrence pages         : 10  (11 pages applicable incl. the schedule)
referenced marks         : 128
defined / consistent     : 128
undefined / inconsistent : 0
excluded pages           : 2  (VK-04, plumbing legend)
coverage status          : completed
findings                 : 0
```

The two plumbing pages print `G1..G8` in a legend. They are excluded by the
view/discipline/series gates and recorded as a coverage limitation; **`G8` is
never flagged as a window type**. This is the exact adversarial class the task
required.

### Manual verification

- The schedule title, drawing number and type list were read directly from the
  indexed spans.
- The architectural pages' H/G marks were read from their native spans; every
  mark belongs to the schedule's defined set.
- The plumbing legend was read directly and confirmed to be a legend
  (`SKÝRINGAR`) on a plumbing sheet.
- No drawing content, crop or screenshot is stored in the repository.

## 4. Adversarial coverage

| Case | Mechanism | Result |
|---|---|---|
| Identical type code in a different project | drawing series must match the schedule series | refused (`no_schedule_for_drawing_series`) |
| Same code on a different revision | not modelled in this slice; a different series/identity is refused | documented limitation |
| Type code reused for a different element class | plumbing legend excluded by view/discipline/series | **real negative proven** |
| Door/window designation mistaken for a detail marker | `D`/`V`/`W` prefixes are refused | refused |
| Equal dimensions on unrelated elements | values are never used for identity | not a correspondence |
| Different dimensions on correctly related elements | values are not compared; type coverage is | no false finding |
| Multiple valid occurrences of one type | counted as repeated type uses | 128 uses, 0 findings |
| Conflicting schedule rows | multi-sheet schedule conflict not implemented | documented limitation |
| Missing schedule/detail target | no schedule → not applicable; undefined mark → inquiry | both covered |
| Competing target drawings | schedule series scopes the target | refused if no series schedule |
| Different units and scale contexts | units are not part of the type identity | not applicable to coverage |
| Rotated/mixed-view sheets | native spans are read in the stored frame | works (the real elevations are rotated) |
| OCR/native designation conflict | OCR text is never admitted | refused |
| Compiled PDFs + individual drawings | no dedupe in this slice; each page is its own occurrence | documented limitation |
| Repeat analysis / duplicate findings | stable fingerprint upsert | 1 finding stays 1 |
| CR1–CR9 regression | focused suites | see acceptance |

Synthetic production-path tests prove the different-property sensitivity
(`H3` used but not scheduled → one inquiry; two plans → one grouped issue) and
the negative cases above. Synthetic success is **not** presented as real defect
detection.

## 5. Performance

On the already-indexed real 75-page run:

| Step | Cost |
|---|---|
| `detect_opening_schedule` (direct) | **111 ms** |
| `candidate_pages` (adaptive selection) | **53 ms** |
| `DetectionController.detect(rule_ids=["R-J3"])` incl. adaptive plan | ~1.5 s |
| full real-corpus test (fresh extract + index + detect) | 206 s first run; 92 s final re-run |

The rule is one page pass plus one span query; it is not an all-pairs scan. The
extra adaptive-plan candidate scan is bounded and was reduced from a per-page
round trip to one run-level span query.

## 6. What was not verified

- No second real architectural project with a door/window schedule.
- No real **undefined** opening type was found; sensitivity is synthetic only.
- No installed/frozen GUI acceptance.
- No native Save As.
- No multi-sheet schedule conflict.
- No raster/OCR architectural opening recognition.
- The 44/116 structural material was used only as a regression/negative domain,
  not as architectural generalization.
