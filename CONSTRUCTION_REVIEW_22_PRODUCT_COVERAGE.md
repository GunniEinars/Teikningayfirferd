# CONSTRUCTION REVIEW-22 — PRODUCT COVERAGE

Date: 2026-11-10

## 1. Scope of this assessment

This is a factual capability status, not authorization to implement every
missing discipline. The figures below are the latest verified figures from
CR8–CR21 and the CR22 V2 run. Where a collection was not re-run in CR22, the
existing document is the source and is named.

## 2. Cross-cutting layers that are working

| Layer | Status | Evidence |
|---|---|---|
| Folder/project registration and source hashing | Working | Tauri registry + engine run manifest |
| Native PDF text/vector extraction | Working | 44/44 and 116/116 pages native in the reference runs |
| Title block / drawing identity / revision | Working with explicit refusals | Native identity, printed-vs-filename rules, CORE 3B revision authority |
| View segmentation and declared scale | Working | 44-sheet 293 views; farmhouse 50 views / 45 explicit |
| Metric + imperial quantity parsing | Working | CR16: WCU 1,073 annotations / 244 supported |
| General printed-dimension association | Working with value-independent geometric subjects | CR17/CR18/CR19: 129 admitted feature subjects on WCU; reference 44-sheet 55 subjects |
| Grid-axis classification and correspondence | Read-only classification; 2 confirmed systems on 44-sheet | CORE-Q10/Q12 |
| Page references and view links | Working navigation evidence | G4G/G4H: 289 admitted view links, 0 target engineering subjects |
| Deterministic R-A…R-J4 | Working | See discipline table |
| V1 native comparison | Working | 18 current comparisons / 10 claims on 44-sheet |
| V2 planning/execution | Now integrated for general-annotation subjects | 4 relationship requirements, 13 V2 equal records, 0 findings |
| Finding lifecycle, human review, PDF, assistant | Working | Review persistence; both PDFs; deterministic assistant |
| OCR / raster | Available but limited and not activated by CR22 | OCR-only annotations are advisory; raster geometry DEFER |
| Provider / VLM | Not used by CR22 | V2 provider boundary and live consent unchanged |

## 3. Discipline capability matrix

| Discipline / package area | Existing implementation | Evidence extracted | Subjects qualified | Checks applicable | Checks completed | Genuine comparisons | Inquiries / findings | False associations / missed opportunities | Unsupported |
|---|---|---|---|---|---|---|---|---|---|
| **Architecture — plans, sections, elevations, details** | View detection, title-block identity, printed references, view references, callout/source-pointer projection | 44-sheet and 19-family views; farmhouse 50 views | View-level and type-level only; no room/space identity | R-J3 opening schedule, R-J4 opening property basis, R-D1 references | R-J3: 1 schedule / 11 types / 128 references; R-J4: 2 completed checks / 2 distinct claims | 2 same-basis opening-property type claims; no room/area comparison | R-J3 0 undefined; R-J4 0 same-basis differences; CR10/11 inquiries where applicable | CR12 found two scale cohorts on one page and corrected; cross-schedule conversion remains refused | No room/area/fire/egress/accessibility check |
| **Structures** | Native dimension chains, grids, column marks, tagged levels, general annotations, V1/V2 comparison | 116-sheet: 114 R-J1 chains; 44-sheet: 55 measurement subjects; WCU 244 supported | Type-level element extents, feature spans, grid spans; 5 admitted general-annotation subject identities on the 44-sheet set | R-J1 chain sum, R-I1 duplicate extent, V1 type-level, V2 dimension consistency | 116-sheet R-J1 113 exact + 1 rounding, 0 disagreements; 44-sheet 18 current comparisons | 18 equal V1 claims on 44-sheet; 13 V2 equal rows | 1 R-H1 inquiry, 4 project-identity inquiries on 44-sheet | No physical-instance element identity; no beam/column design-code check | No member sizing, load path or connection check |
| **Foundations** | Foundation type/occurrence detection (R-J2), Ux marks, closed pad footprints | 116-sheet: 6 type definitions / 34 occurrences / 12 pages | Type-level foundation pad occurrences | R-J2 footprint consistency | 34 completed comparisons, 34 consistent | 34 type-level consistency checks | 0 different; U1/U4/U5/U10 refused where evidence insufficient | No pile/footing reinforcement or bearing check | No geotechnical/civil design check |
| **Civil / site** | None beyond view/scale evidence | Farmhouse site scale unresolved; no civil drawing set | None | None | 0 | 0 | 0 | 4 farmhouse `page_scope_no_declaration` pages remain unresolved | No grading, drainage, road, utility or site geometry analysis |
| **Plumbing / heating / drainage** | Native body references (R-D1), OCR documentary projection, view/title-block identity | 39-page plumbing/electrical: 44 body references / 9 resolved document references / 4 R-D1 inquiries; 20-page mixed: 15 references | Documentary drawing references only; no pipe/equipment subject | R-D1 broken/unresolved reference inquiry; R-D2 OCR documentary qualification | R-D1 4 inquiries; R-D2 1 qualified `A2 007` reference | 0 dimensional comparisons | 4 R-D1 + 1 R-D2 | OCR documentary candidates are advisory; a code matching nothing is not “missing drawing” | No pipe sizing, slope, fixture-unit, pressure or coordination check |
| **HVAC / mechanical** | Reference extraction and view identity only | No HVAC-specific real collection in the available evidence | None | R-D1 reference resolution | 0 discipline-specific checks | 0 | 0 | Not exercised | No duct sizing, airflow, equipment schedule or coordination check |
| **Electrical** | Reference extraction and view identity only | The plumbing/electrical 39-page collection has native references | None | R-D1 reference resolution | 0 discipline-specific checks | 0 | 0 | Not exercised | No circuit, load, cable, panel or coordination check |
| **Fire protection** | None | No fire drawing set in the available evidence | None | None | 0 | 0 | 0 | Not exercised | No egress, sprinkler, fire-rating or compartmentation check |
| **Schedules / construction details** | R-J3 opening schedule, R-J4 opening property, view references, printed detail callouts, source pointers | 25-file/75-page architectural schedule run; 44-sheet 289 view links | Opening type marks; detail/view relationships | R-J3, R-J4, view-reference navigation | R-J3 128/128 defined; R-J4 2 completed same-basis checks | R-J4 2 type-level checks; view links are navigation only, not comparisons | R-J3 0 undefined; R-J4 0 same-basis differences | CR11 found the schedule uses `SMÍÐAMÁL` while elevations use `GATMÁL`; the 20 mm difference is a refusal, not a defect | No equipment schedule consistency, no material take-off, no fabrication/hole conversion |
| **Cross-drawing / cross-discipline coordination** | Shared marks, printed references, shared-section sibling relation, grid correspondence, view references, V1/V2 engines | 44-sheet: 131 resolved pairs, 2 grid systems, 289 view links; V2 4 sibling pairs | Type-level/grid-level only | V1 type-level/grid; V2 dimension consistency | 13 V1 type-level + 5 grid + 13 V2 equal records (deduped) | 18 current claims / 10 distinct values | 1 R-H1 + 4 project-identity inquiries | No real cross-discipline pair with a value-independent shared subject is available | No physical-instance coordination, clash detection or cross-discipline code check |

## 4. Finding accounting

- 44-sheet structural reference: **7 distinct issue groups** = 3 deterministic
  rule findings + 4 project-identity inquiries; **6 unreviewed + 1 accepted**.
  The `unreviewed` count is not the total group count.
- 116-sheet structural: 20 explicit-property identities / 775 readings / 20
  equal comparisons / 0 different; 24 current comparisons total in that
  evaluation.
- 17184 archive/combined report: **25 distinct issues / 1,034 occurrences** (11
  R-E2 duplicate-submission groups, 12 R-E1 groups, 2 others); the 1,020 R-E2
  rows are not 1,020 independent defects.
- Farmhouse: 0 findings, 0 comparisons, 9 supported dimensions; complete reading
  coverage is **not** complete engineering coverage.

## 5. Highest-value next capability

The evidence supports one cross-cutting prerequisite over another narrow
text-recognition rule:

> **A value-independent raster (scanned) dimension-line/termination detector with
> independent scale evidence and a verified subject binding.**

It is the same missing prerequisite identified by CR5, CR6 and the WP6A
investigation, and it would unlock the large image-only/mixed corpora. It is not
authorized or started by CR22. A second candidate — more real cross-discipline
correspondence — is **BLOCKED BY SOURCE EVIDENCE**: the available real sets have
no coherent native architectural + structural (+ MEP) pair with an independently
qualified shared subject and correspondence.

Do not implement a speculative discipline check merely to add a row to this
matrix.
