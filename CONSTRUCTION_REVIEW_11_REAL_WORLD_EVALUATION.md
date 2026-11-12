# CONSTRUCTION REVIEW-11 — real-world evaluation

**Status:** non-blind evaluation of the authorized architectural collection
`USK23070155`, 2026-11-09. The collection was known from CR10; no untouched
real family was available. This is not independent review.

## Collection and run

* Source: `USK23070155`, 25 PDFs, 75 pages including raster cover sheets.
* Isolated disposable root:
  `%TEMP%\kilo\cr11\real_run_20261109b` (never installed data).
* Production path: `ProcessingController` → `IndexingController` →
  `DetectionController` (15 rules). R-J4 executed in the normal detection pass.
* Extraction: 217.6 s; indexing: 39.1 s; detection: 4.8 s (same process, warm
  filesystem; not a controlled optimization comparison).

## Real property evidence

**Schedule `13-16 HURÐA OG GLUGGATEIKNING`** — the printed basis note is
`ATH ÖLL MÁL ERU SMÍÐAMÁL.` (“all dimensions are fabrication dimensions”).
Admitted fabrication observations:

| Type | Width mm | Height mm |
|---|---:|---:|
| G1 | 1520 | 1400 |
| G2 | 3840 | 2200 |
| G3 | 3840 | 2200 |
| G4 | — | 2200 (width rectangle not admitted) |
| H1 | 3000 | 3000 |
| H2 | 2000 | 2100 |
| H4 | 2800 | 3000 |

G5, G6, G7 and H3 schedule drawings were refused because the overall opening
rectangle/cell was not established (a scaled panel is not the overall opening).
H4 width was not admitted. These are coverage limitations, not fabricated
values.

**Hole sheets `13-11` and `13-10`** — explicitly titled `GATMÁL` (“hole
dimensions”). Admitted hole observations:

* `H1` 3020 × 3020 — north sheet, 1:50 and 1:100 views;
* `H2` 2020 × 2120 — north sheet, 1:50 and 1:100 views;
* `H3` 1020 × 2120 — north sheet 1:50/1:100 and south sheet 1:50.

`G7` produced a 5100 mm candidate from a large view/wall rectangle; it was
rejected as `implausible_opening_dimension`. `H4` and `G5`/`G6` on the hole
sheets did not establish the correct overall opening rectangle and were refused.

## Admitted comparisons

**33 observations; 10 completed comparisons; 10 consistent; 0 different; 0
R-J4 findings.** Three pages were evaluated/applicable (1 schedule + 2
`GATMÁL` sheets).

| Type / property | Comparison | Result |
|---|---|---|
| H1 width | north 1:50 ↔ north 1:100 | 3020 = 3020 |
| H1 height | north 1:50 ↔ north 1:100 | 3020 = 3020 |
| H2 width | north 1:50 ↔ north 1:100 | 2020 = 2020 |
| H2 height | north 1:50 ↔ north 1:100 | 2120 = 2120 |
| H3 width | north 1:50 ↔ north 1:100 | 1020 = 1020 |
| H3 height | north 1:50 ↔ north 1:100 | 2120 = 2120 |
| H3 width | north 1:50 ↔ south 1:50 | 1020 = 1020 |
| H3 height | north 1:50 ↔ south 1:50 | 2120 = 2120 |
| H3 width | north 1:100 ↔ south 1:50 | 1020 = 1020 |
| H3 height | north 1:100 ↔ south 1:50 | 2120 = 2120 |

Each comparison is type-level, same-basis, value-independent and supported by a
native printed mark, a native closed rectangle, a native dimension text and a
declared scale. The scale error of every admitted reading is below 0.2 % (for
example H1 3020/171.3 pt at 1:50).

## Fabrication ↔ hole refusals

The schedule fabrication readings and the `GATMÁL` hole readings were **not**
compared. Sixteen raw cross-basis observation pairs (four distinct
type/property claims; eight after collapsing multiple printed occurrences that
share one view) were recorded as `incompatible_measurement_basis`:

* H1 width: 3000 (fabrication) vs 3020 (hole), difference 20 mm;
* H1 height: 3000 vs 3020, difference 20 mm;
* H2 width: 2000 vs 2020, difference 20 mm;
* H2 height: 2100 vs 2120, difference 20 mm.

This is the CR10 “20 mm” relationship. **It is not explicitly prescribed
anywhere in the source.** The schedule says installation follows the
manufacturer's specification and prints a fabrication basis; the elevation
sheet prints a hole basis. No note, detail or schedule statement defines a
20 mm conversion. Therefore:

* no transformation was applied (`transformation_authority=none_admitted`);
* the 20 mm is visible only as a refused basis relationship, never as a
  tolerance, a comparison result, a finding or a claim of consistency;
* an equal value across bases would also be refused. A synthetic
  production-path test covers that case.

## Reviewed source regions

Rendered crops of the schedule and the north/south elevations were inspected:

* the schedule table columns and the fabrication note;
* `H1` 3020 × 3020 and `H2` 2020 × 2120 at 1:50;
* `H3` 1020 × 2120;
* the 1:100 `GATMÁL` key views and their dimensions;
* the 20 mm differences and the absence of any printed allowance note.

The real drawings were not modified. No client drawing content is committed.

## Coverage limitations

* Schedule overall rectangles for G5/G6/G7 and H3 were not established; their
  fabrication properties are not claimed.
* G4 width and some hole rectangles were not established.
* The source PDF is read only for schedule/`GATMÁL` pages after SHA-256
  verification; this is required because the index does not persist zero-width
  `hair` outlines.
* Only one architectural family supplies a full schedule + hole-dimension
  chain. This is not broad architectural/MEP generalization.
* The 20 mm conversion remains **BLOCKED BY SOURCE EVIDENCE** until an
  explicitly applicable document prescribes it.
* The evaluation is non-blind; no untouched real family was available.

## Professional presentation

On the persisted real run:

* management PDF: 5 pages, includes the property-consistency row and the
  fabrication/hole refusal;
* detailed PDF: 8 pages, includes the same property row and refusal;
* deterministic assistant: the coverage answer states 10 same-basis
  comparisons (10 consistent, 0 different) and 16 refused fabrication/hole
  pairs, and explicitly says no documented conversion was used;
* review contract: `analysis_coverage.opening_property_coverage`, version
  1.0.0, status `completed`.

## Native GUI

The actual Tauri/WebView2 source application was **not** exercised for this
slice. The contract/PDF/assistant path above was exercised from the persisted
run. The native GUI is therefore **NOT VERIFIED** for CR11; this is a recorded
limitation, not a pass.
