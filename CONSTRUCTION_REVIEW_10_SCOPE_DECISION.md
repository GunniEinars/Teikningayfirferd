# CONSTRUCTION REVIEW-10 — Scope decision

**Date:** 2026-11-09
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**HEAD:** `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No reset, stash, discard, commit, push, tag, installer or release was
made. No MAIN/PILOT/USB or installed data was touched.

## 1. Source preservation

The canonical repository, branch and HEAD were confirmed. The CR9 checkpoint
`C:\Users\goe\Build\_checkpoints\cr9-source-20261109` was verified: its
`HEAD.txt` equals the current HEAD, its `status.txt` reproduces the working status
line-for-line (118 lines), and the accumulated AE-2A and CR1–CR9 changes remain
present (`bulk_review.py`, `dimension_chain.py`, `foundation_pads.py`,
`measurement_subject.py`, `correspondence_contract.py`,
`grid_subject_comparison.py`, `project_property_consistency.py`, adaptive engine,
etc.). No unrelated change was reset, discarded or reformatted.

A UTF-8 and BOM note: every new or modified Markdown file in this slice is UTF-8.
No BOM was written.

## 2. The real evidence assessment (Phase 1)

The available authorized collections were inspected before any production code
was written:

| Collection | Content | Architectural opening evidence |
|---|---|---|
| 19-family archive (`C:\Users\goe\Build\drawing-corpus\generalization-1\originals`) | 201 PDFs / 469 pages, disciplines structure, plumbing, electrical, special drawings | **Case `USK23070155` is a coherent building set (25 files / 75 pages) with a dedicated door/window schedule, floor plans, elevations and sections** |
| 116-sheet `SLN21-Full-116-20261017` | 116 structural sheets | no door/window schedule; structural only |
| 17184 `Steypa og stál` | 44 structural sheets + report | structural only |
| M-Húsið `Forteikningar ARK` | architecture preliminary set, plans/sections/elevations + design report | narrative "Gluggar og hurðir" text; **no printed opening type marks and no door/window schedule** |
| Ölgerðin `Teikningar` | Krones warehouse floor plans + 17-page raster partition-wall set | fire-rated wall/door annotations; **no type marks and no schedule** |

A cue scan of all extracted native text found **zero** door/window schedule
titles outside `USK23070155`. The only collection that establishes an explicit
opening type identity *and* an authoritative schedule is `USK23070155`.

### The `USK23070155` evidence

The engine extracts (`extract -> index`, native path):

- drawing `13-16`, title `HURÐA OG GLUGGATEIKNING` ("Door and window drawing"),
  scale `1:50`, a schedule that defines **H1–H4** (doors) and **G1–G7**
  (windows);
- plans `13-01`, `13-02`, `13-03`, `13-04`, `13-13`;
- elevations `13-05`, `13-06`, `13-07`, `13-10`, `13-11`;
- section `13-09` — each printing the same H/G type marks;
- a **plumbing legend** (`VK-04`) that legitimately reuses `G1`–`G8` for plumbing
  equipment. **`G8` is not a window type** and must never be flagged.

The schedule states fabrication dimensions and leaf/operation notes per type.
The plans/elevations print opening dimensions that are **not** the same property
(the elevations show, for example, `3020 × 3020` for an H1 whose schedule states
`3000 × 3000` — a consistent rough-opening allowance). Comparing those numbers
would manufacture defects, so the selected check does **not** compare values.

## 3. Selected capability

**R-J3 — door/window type schedule coverage (type-level, value-independent).**

For each project run:

1. Positively identify a door/window schedule: a printed title that names a
   door/window schedule **and** at least two distinct printed `H`/`G` type
   marks; a printed drawing number; a non-filename identity.
2. Read the schedule's defined type marks (the drawing-number series is
   `13` for `13-16`).
3. Identify architectural plans/elevations in the same drawing-number series
   that print H/G type marks and have a printed drawing identity.
4. Check every referenced mark against the schedule's definitions.
   - defined → completed consistency check;
   - **not defined → one advisory inquiry** (`opening_schedule_consistency`).
5. Exclude plumbing/electrical/ventilation legends and non-view pages, and record
   the exclusion as a coverage limitation (never a finding).

### Why this and not an opening-dimension comparison

- The schedule states **fabricated/clear** sizes; the elevations/plans may state
  **rough/structural** openings. The real data shows a consistent +20 mm
  difference for doors. A naive equality check would produce false positives and
  would violate the "do not invent dimensions from symbols without a validated
  geometry and scale model" rule.
- Binding a nearby printed number to an opening mark without a validated
  dimension-line/termination model is exactly the unsupported inference the
  product forbids.
- The type designation itself is the value-independent correspondence, and the
  task explicitly admits "door/window type designation" as a check surface.

> **CR11 correction (2026-11-09).** The schedule note is `ÖLL MÁL ERU
> SMÍÐAMÁL` (fabrication dimensions) and the elevation sheets are explicitly
> titled `GATMÁL` (hole dimensions). The +20 mm is an **observed numeric
> difference, not a printed allowance or documented transformation**. CR11
> refuses the fabrication↔hole pair and compares only same-basis readings; see
> `CONSTRUCTION_REVIEW_11_REAL_WORLD_EVALUATION.md`.

## 4. Definitions (correspondence scope)

| Level | This slice |
|---|---|
| Documentary reference | the schedule drawing number |
| Related drawing/view | plans/elevations in the schedule's drawing series |
| Element type correspondence | **yes** — same printed H/G type mark |
| Element occurrence correspondence | repeated use of one type, never a unique physical opening |
| Physical-instance correspondence | **never claimed** (`physical_instance_identity=false`) |
| Engineering property comparison | type designation/definition coverage; **no measured-value comparison** |

## 5. Versions

| Version | Value |
|---|---|
| `SCHEMA_VERSION` | 18 (unchanged) |
| `INDEX_RULE_VERSION` | 2.9.12 (unchanged — no new persisted extraction) |
| `RULE_SET_VERSION` | 3.7.0 → **3.8.0** |
| `CONTRACT_VERSION` | 1.47.0 → **1.48.0** |
| `COVERAGE_VERSION` | 1.15.0 → **1.16.0** |
| `REPORT_VERSION` | 1.5.21 → **1.5.22** |
| `ASSISTANT_VERSION` | 1.3.9 → **1.3.10** |
| `OPENING_SCHEDULE_VERSION` | — → **1.0.0** |
| `FINDING_ISSUE_GROUPING_VERSION` | 1.0.0 (unchanged) |

No schema migration, provider call, OCR model, VLM, scheduler, installer or
installed-data change is included.

## 6. Rejection boundaries

- `D`/`V`/`W` type prefixes are **refused** (CR8 established that `D`/`V` were
  detail/view identifiers in the available material). Only the Icelandic
  `H` (hurð) / `G` (gluggi) convention is admitted.
- A page without a printed drawing number, or with a filename-only identity, is
  refused.
- A drawing series without an admitted schedule is not applicable.
- When both the schedule and the occurrence print a title-block project number,
  they must agree; a folder mixing two projects that share a drawing series
  cannot cross-associate (`different_printed_project`). When neither prints a
  project number, the drawing series is the only available scope.
- A family (door or window) with no schedule in the series suppresses the check
  for that family instead of flagging every occurrence.
- A schedule that defines fewer than two distinct marks is not a schedule.
- OCR-only text is never used (the rule reads `text_spans`, not OCR storage).
- A repeated mark is a repeated **type use**, never one physical opening.

## 7. Product boundary

This is a **single bounded architectural element-correspondence capability**. It
does not add a generic opening detector, a dimension comparison, a schedule
parser for other disciplines, or a second evidence store. It does not claim
regulatory compliance or design safety. Broader architectural/MEP engineering
checks beyond type-schedule coverage remain unsupported and are recorded in the
real-world evaluation.
