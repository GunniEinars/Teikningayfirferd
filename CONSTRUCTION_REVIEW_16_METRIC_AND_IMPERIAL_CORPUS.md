# CONSTRUCTION REVIEW-16 — Metric and Imperial Corpus

Date: 2026-11-09.

This slice did **not** download new drawing bytes. It reuses the corpora that
are already preserved and rights-recorded. That is a deliberate, disclosed
limitation: no newly acquired Icelandic municipal set and no untouched
professional holdout was obtained in this session.

## Lane A — International imperial (real professional)

| property | value |
|----------|-------|
| publisher | Western Carolina University |
| project | Upper Campus Event Center (bid set) |
| source | `https://www.wcu.edu/_files/UPPER-CAMPUS-EVENT-CENTER-DWG.pdf` |
| local bytes | `C:\Users\goe\Build\_teikningayfirferd_benchmarks\sources\wcu_upper_campus_event_center.pdf` |
| SHA-256 | per `manifests/wcu_upper_campus_event_center.json` |
| pages | 49 (42 × 30 in) |
| producer | Bluebeam PDF Library 21 / Bluebeam Revu x64 |
| disciplines | 7 in the printed drawing index |
| text/vector | native text + native vectors on 49/49 |
| rights | copyright retained; local evaluation only; never redistributed or packaged |
| role | development + evaluation (CR15 and CR16) |

## Lane A — Icelandic metric (development corpus)

| property | value |
|----------|-------|
| root | `C:\Users\goe\Build\drawing-corpus\generalization-1` |
| families | 19 (`case-*`, including `USK23020107`, `USK24030047`, `USK23070155`) |
| role | authorized development/regression corpus |
| status | **not** an untouched holdout; previously used for tuning |

The metric case used for this slice's before/after observation is
`case-USK24030047` (20 pages; structural steel + plumbing; the CR5/CR8 real
case). Its manifest and hashes were generated on 2026-11-06; source bytes were
not modified here.

## Lane B — open-licensed model ground truth

TUM GNI BIM dataset (CC BY 4.0; 8 projects / 16 IFC models) is preserved under
`corpus/lane_b_gni/` and `sources/gni_2026_BIMprojects.zip`. It is model ground
truth, not professional construction PDFs, and was not used to derive the CR16
parser (the parser is exercised on real printed text). It remains available for a
future model-derived Lane B drawing evaluation.

## Lane C — controlled synthetic fixtures

The production-path fixtures in `bim_review_engine/tests/` (CR7/CR8/CR12 and the
stage4b2 fixtures) exercise equal values, different values, competing marks,
multiple scales and identical drawings. They prove sensitivity and refusal; they
are not evidence of professional-project detection.

## Holdout statement

`C:\Users\goe\Build\_teikningayfirferd_benchmarks\splits\evaluation-splits.json`
records `holdout_untouched.real_professional = []` with status **BLOCKED BY
SOURCE EVIDENCE**. Public procurement sources B (Poughkeepsie), C (Fairfax) and D
(Mendocino) returned HTTP 404/403 from this host on 2026-11-09. No second real
professional coherent set exists, so **randomized/generalization scoring on an
untouched professional holdout was not performed**. Any generalization claim in
this slice is therefore **PARTIAL**.
