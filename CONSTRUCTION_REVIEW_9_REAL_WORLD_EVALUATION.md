# CONSTRUCTION REVIEW-9 — Real-world evaluation

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. The figures below are from the real preserved 17184 archive run and
the actual Tauri/WebView2 source application, not projected from synthetic
fixtures.

## 1. The archive before CR9

Source: preserved 17184 archive run (`run-20261109-082214-e624dc32`).

| Measure | Value |
|---|---:|
| Source files | 45 |
| Pages | 91 |
| Findings | 1,034 |
| R-E1 duplicate-identifier | 12 |
| R-E2 ambiguous-reference | 1,020 |
| R-D1 unresolved reference | 1 |
| R-H1 drawing-set inquiry | 1 |
| Distinct R-E2 `(identifier, exact target set)` groups | **11** |
| Distinct R-E1 `(identifier, page set)` groups | **12** |

The 1,020 R-E2 rows are not 1,020 independent defects. The largest group,
C50.341, has 291 occurrences because the identifier appears in the 47-page
compiled report twice plus its individual sheet, and many source pages reference
it. The 12 R-E1 rows are 12 separate duplicate-identifier issues.

## 2. Source role evidence

| File class | Count | Evidence |
|---|---:|---|
| Individual drawings | 44 | one page, one printed identity |
| Compiled/repeated candidate | 1 | 47 pages, 12 distinct identities, all 12 also present in individual PDFs |
| Excluded files | **0** | role is presentation context, never an automatic filter |

The compiled report is therefore explained honestly: it is likely a repeated
representation of drawings that also exist as individual files. It is not
deleted, and every occurrence remains reviewable.

## 3. After CR9 — distinct issues vs occurrences

| Measure | Before CR9 | After CR9 |
|---|---:|---:|
| Raw finding records (occurrences) | 1,034 | **1,034** (unchanged) |
| Distinct review issues | not exposed | **25** |
| Duplicate-identifier issues | 23 rows / 2 rules | **23** (12 R-E1 + 11 R-E2) |
| R-E2 issue occurrences | 1,020 flat rows | **11 groups / 1,020 occurrences** |
| Other issues | 2 flat rows | **2** (R-D1, R-H1) |
| Eager member rows in Results | 1,034 | **0** until a card is opened |

The flat count is never replaced: the interface, both PDFs and the assistant
state both the 25 grouped issues and the 1,034 underlying occurrences.

## 4. Reviewer workflow verification (native Tauri/WebView2)

Method: source Tauri/WebView2 development application, isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER`, WebView2 CDP
on a disposable copy of the archive. No installed data was touched and no
screenshot or drawing content was committed.

| Check | Observed |
|---|---|
| Results grouped view is default | **yes**; header `25 mál · 1.034 tilvik · 1.033 bíða yfirferðar` after one human acceptance |
| Distinct cards rendered | **25** |
| First card | R-E2 `„C50.341“ → 3 nákvæm markblöð`, 291 occurrences, 1 affected drawing, compiled-source note, 1 related issue |
| Eager member rows | **0** |
| Expand first card | 25 member rows rendered lazily; `Sýna fleiri (266)` for the remainder |
| Member click | opens the existing Review detail for `phase3_finding:16` |
| Review save | accepted decision persisted: `review_status=accepted`, `review_revision=1`, one `review_events` row |
| Group state after acceptance | changes from `Óyfirfarið` to **`Blandað`**; header pending count 1,033 |
| Toggle flat list | `Sýna öll tilvik (1.034)` shows 1,034 rows in **112 ms**; toggling back restores 25 cards |
| Inventory roles | `44 einstakar teikningar · 1 líklega samantekt/endurtekin framsetning`; compiled badge visible; file remains listed |
| Error overlay | **none** |
| Assistant | question “Hversu mörg aðgreind mál fundust?” answered “25 aðgreind yfirferðarmál … 1.034 skráðum tilvikum”; local deterministic, no provider |

The group card's state is derived from the live member findings, so a human
review write is reflected without a group-level mutation or a reload.

## 5. Management and detailed PDFs

| Report | Before CR9 | After CR9 |
|---|---|---|
| Management, 1,034 findings | 5 pages, category totals only | **5 pages**, “Mál og tilvik”: 25 groups + 1,034 occurrences + role note; 8.7 s |
| Detailed, 1,034 findings | 471 pages, 286 s, every occurrence as a full block | **97 pages, 124 s**, 25 group rows, one narrative per issue, 1,034-row occurrence index |

The detailed report still contains every occurrence (finding id, source, target,
review state, staleness) and the full evidence remains in the app. The change
removes 1,020 near-identical narrative blocks while retaining access; it is not
evidence suppression.

Counts are stated in both PDFs as `25 aðgreind` / `1.034 tilvik`, with the raw
finding count preserved and explained.

## 6. Performance

| Measurement | Result |
|---|---|
| `build_document_roles` on 45 files | 0.005 s |
| `build_issue_groups` on 1,034 findings | 0.085 s |
| Contract build on the archive (includes all findings/evidence) | 6.8 s |
| Grouping overhead in the contract | ~0.09 s (< 2 %) |
| Management PDF | 8.7 s / 5 pages |
| Detailed PDF | 124 s / 97 pages |
| Results flat toggle, 1,034 rows | 112 ms |
| Results grouped default | 25 cards, 0 member rows |

No 200-sheet or 1,000-finding rendering benchmark beyond this archive is claimed.
The archive is the realistic worst case available in this environment.

## 7. Negative control and incorrect-merge controls

| Case | Result |
|---|---|
| 116-sheet structural run (unrelated project) | 38 findings / **30 distinct groups**; no R-E2/R-E1 groups; all 116 source files individual; no cross-project grouping |
| Same identifier, different exact target set | split; target-set keys are unique |
| Same identifier, different project | split; mixed-scope finding becomes its own singleton with a warning |
| Same identifier in R-E1 and R-E2 | separate groups, linked as related issues, never merged |
| Similar message text, different subject | different keys; message text is not an identity |
| Singleton engineering finding (R-J1/R-J2) | remains separate; no over-grouping |
| Stale vs current occurrence of one issue | one group; current/stale counts separate |
| Reviewed vs unreviewed members | one group; review state `mixed`; no member rewritten |
| Repeat projection | identical issue keys, counts and member keys |

## 8. Preserved capabilities

- Existing 116-sheet findings (`R-B1` 20, `R-D1` 18) and CR1–CR8 regressions are
  unchanged.
- The new projection is read-only; the archive findings and review events remain
  intact.
- No rule, comparator, OCR, grid, R-J1 or R-J2 algorithm was modified.
- No V1/V2 orchestration change.

## 9. Remaining engineering and data coverage gaps

This slice improves presentation and package integrity. It does **not** add new
discipline engineering checks. The compact gap table below is sourced from the
existing inventory and acceptance records.

| Capability | Real evidence available | Gap / required next evidence |
|---|---|---|
| Foundation type vs plan | 6 types, 34 occurrences, one structural producer | No second real producer/family with foundation type drawings; no real size discrepancy found; rotated sheets refused |
| Architectural openings | D/V-family marks in the structural archive, no opening-width or schedule evidence | Need architectural floor plans/sections/details with printed opening marks, schedules and dimensions |
| Walls / faces | no value-independent wall class | Need native architectural wall plans with wall labels, faces and dimensions |
| Levels / datums | 74 bare level spans, none on a drawn level line | Need sections/elevations with level lines and explicit datum geometry |
| Plumbing / heating | body references in 39-page and 20-page cases | Need native MEP plans with pipe/device labels, dimensions and schedules |
| Electrical / fire | no tested engineering element evidence | Need coherent electrical/fire plans, schedules and device symbols |
| Cross-discipline coordination | no common coordinate/object identity | Need shared project coordinates and independently admitted element identity |

No speculative cross-discipline clash detection was implemented.

## 10. Verification limitations

- The native UI test used real client drawings in an isolated app root; no
  screenshots or drawing content were written to the repository.
- The detailed PDF remains a long document (97 pages) because it retains every
  occurrence; it is a reporting artifact, not the primary interactive workflow.
- The archive's combined report is classified as a **candidate**, not proven to
  be a generated report beyond the persisted page/identity evidence.
- Non-blind evaluation: the archive is known development material. No untouched
  real family with the same package structure was available.
- During native evidence capture an accidental non-canonical sibling folder was
  created by a mistyped path and removed immediately; no source or data changed.
