# CONSTRUCTION REVIEW-16 — Measurement Admission Audit

Date: 2026-11-09.

This audit was performed **before** production changes, from the preserved CR15
database and real text spans, and then re-measured after the change through the
production full-review harness.

## 1. WCU before (CR15 native run)

Source: `C:\Users\goe\Build\_teikningayfirferd_benchmarks\corpus\analysis\native-cr15\data\wcu_upper_campus\bim_review.sqlite3`.

| stage | candidate | admitted | refused/other | reason |
|-------|-----------|----------|---------------|--------|
| text spans | 21,657 | — | — | native extraction |
| spans with imperial notation | 2,074 | 0 | 2,074 | never matched `^\d{2,5}$` before geometry |
| bare-integer spans parsed | 288 | 288 stage-A/`linear` rows | — | historical gate |
| dimension line found | 96 (linear rows) | 0 supported | 81 ambiguous, 15 refused | printed value not an imperial length, so scale never agreed |
| geometric span | 0 | 0 | — | — |
| subject | 0 | 0 | — | no S-mark chain / closed-footprint mark |
| comparison | 0 | 0 | — | no subject |

The 288 rows were not "recognized dimension intent"; they were the subset of
bare integers that matched the narrow gate. The 2,074 real imperial dimension
tokens were invisible.

## 2. WCU after (CR16 native run)

Same corpus, same harness (`scan -> extract -> index -> detect` with
`--native-dimension-comparison`), fresh isolated data dir.

| metric | before | after |
|--------|-------:|------:|
| annotations total | 288 | **1,073** |
| `linear_dimension` kind | 96 | **881** |
| `unclassified_numeric_annotation` kind | 192 | 192 |
| `supported` | 0 | **244** |
| `ambiguous` | 81 | 331 |
| `refused` | 15 | 151 |
| `observed` | 192 | 346 |
| `partial` | 0 | 1 |
| `unit_status=explicit_imperial_value_notation` | 0 | **785** |
| `unit_status=inferred_construction_mm_convention` | 59 | 59 |
| `unit_status=unresolved` | 229 | 229 |
| geometric associations (`stage=geometric_association`) | 0 | **39** |
| comparisons | 0 | 0 |
| findings | 3 documentary | 3 documentary |
| views / explicit / ambiguous / unresolved | 138 / 124 / 2 / 12 | 138 / 124 / 2 / 12 |

The 244 supported rows are **all** imperial (`ft` 206, `in` 38). Their scale
errors are mostly far below the 2 % tolerance — many are `1e-16` (exact), and the
rest are typically `< 0.1 %`. Representative rows:

| printed text | exact mm | span pt | scale | scale error |
|--------------|---------:|--------:|------:|------------:|
| `1' - 6 1/4"` | 463.55 | 41.04 | 1:32 | 0.00055 |
| `11' - 0"` | 3352.8 | 297.0 | 1:32 | 1.4e-16 |
| `6' - 4"` | 1930.4 | 171.0 | 1:32 | 1.2e-16 |
| `19' - 7 1/2"` | 5981.7 | 529.92 | 1:32 | 8.5e-05 |
| `3"` | 76.2 | 6.72 | 1:32 | 0.00445 |
| `1' - 0"` | 304.8 | 36.0 | 1:24 | 1.9e-16 |

This is the decisive correctness signal: the independent drawn geometry, the
declared imperial scale and the parsed feet-and-inches value agree. A wrong parse
(treating `3'-6"` as `3.6` mm) would produce a large error and be refused.

## 3. Metric preservation

Real Icelandic metric `case-USK24030047` after the change:

| metric | value |
|--------|------:|
| annotations total | 252 |
| supported | 43 |
| ambiguous | 186 |
| observed | 21 (17 unclassified bare + **4 explicit metric**) |
| refused | 2 |
| `unit_status=explicit_metric_value_unit` | **4** |
| comparisons | 0 |
| findings | 1 (R-D1 inquiry) |

The four explicit metric rows are `20 mm` ×3 and `40 mm` ×1, all `observed`
(stage A, no dimension line). The 43 supported, 186 ambiguous, 17 observed and 2
refused bare-integer rows are the unchanged historical data. Because bare-integer
parsing is byte-identical and the only new metric rows are the four explicit-unit
note values, the supported/ambiguous/refused metric result is preserved.

## 4. Why no comparison was produced

The 39 geometric associations are real dimension-to-footprint/axis bindings, but
the native type-level comparator requires a value-independent subject (an
explicit printed element mark bound to a closed footprint, or an admitted
cross-view/cross-drawing relationship) shared across two views/pages. WCU does
not present that subject in the same shape. `engineering_gap_reason` therefore
remains `no_comparable_subjects`, and **0 comparisons / 0 engineering findings**
is the truthful outcome. The prerequisite improves measurement authority; it
does not manufacture a comparison.
