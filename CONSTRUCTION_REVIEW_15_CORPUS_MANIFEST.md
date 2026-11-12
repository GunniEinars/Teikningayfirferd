# CONSTRUCTION REVIEW-15 — Corpus Manifest

Date: 2026-11-09
Benchmark root (outside Git): `C:\Users\goe\Build\_teikningayfirferd_benchmarks\`

Rights-restricted drawing bytes and licensed model bytes live only under this
benchmark root. Git holds only sanitized registries, manifests, splits, reports
and documentation.

## 1. Layout

```
_teikningayfirferd_benchmarks\
  sources\                 original acquired bytes (immutable)
  corpus\originals\<set>\  project input folders used by the engine
  corpus\lane_b_gni\       extracted CC BY 4.0 IFC models
  corpus\analysis\         isolated engine data dirs + raw/summary envelopes
  derivatives\             (reserved; no per-sheet derivatives created this slice)
  registry\                source registry + page maps
  manifests\               per-set manifests + hashes
  rights\                  per-source rights records
  splits\                  project-disjoint evaluation splits
  reports\                 sanitized baseline/acceptance results
  tools\                   non-production acquisition helper (outside Git)
```

## 2. Lane A — real professional drawings

### wcu_upper_campus_event_center (Source A)

- `document_type`: real professional construction bid set
- `project`: Western Carolina University Upper Campus Event Center, printed project
  `025638.00`, issue `BID SET 04/13/2026`
- `source_sha256`: `BEC1AD27AC7EE869CAA67425E6BF3E9463484904844E128CCE55632306FE82AF`
- `representation`: **one combined 49-page native PDF**. No per-sheet derivative
  files were created, so combined and individual representations can never be
  double-counted.
- `page_size`: 3024 x 2160 pt (42 x 30 in at 72 dpi)
- `native_text_coverage`: 49/49 pages
- `native_vector_coverage`: 49/49 pages
- `raster_coverage`: 49/49 pages (all pages also carry images)
- `producer` / `creator`: Bluebeam PDF Library 21 / Bluebeam Revu x64

Discipline inventory (49 sheets, from the printed DRAWING LIST, corroborated by
per-page title-block codes on sampled sheets):

| discipline | count | sheets |
|------------|-------|--------|
| General | 6 | G001–G006 |
| Structural | 5 | S000, S100, S101, S200, S300 |
| Architectural Demolition | 2 | AD100, AD101 |
| Architectural | 20 | A010, A100–A102, A300–A306, A310–A312, A350, A400–A402, A600, A800 |
| Plumbing | 4 | P000, P001, P101, P601 |
| Mechanical | 5 | M000, M001, M101, M102, M500 |
| Electrical | 7 | E000, E001, E100–E103, E200 |

The set is genuinely multidiscipline (7 disciplines) and includes schedules
(`A800` door/window schedules, `M500` mechanical schedules, `E200` electrical
schedules). Page-to-sheet mapping: `registry/wcu_page_map.json`; full manifest:
`manifests/wcu_upper_campus_event_center.json`.

## 3. Lane B — open-licensed BIM-grounded models

### tum_gni_bim_2026_projects (Source F)

- `document_type`: student BIM IFC models — **not** original drawings
- `license`: CC BY 4.0 (Zenodo record 19722012)
- `archive_sha256`: `72AA9C584D1CCBC8CCC69DCCBB32D91047CC15CC2631F4A6FCAC3BEF89E34781`
- 8 projects, 16 IFC models (8 architecture + 8 structure; 7 paired projects)
- Status: acquired and integrity-verified, reserved as independent element/geometry
  ground truth. Not yet rendered to PDF drawings in this slice; model-derived PDFs
  would be reported as model-derived.
- Manifest: `manifests/tum_gni_bim_2026_projects.json`; hashes:
  `manifests/gni_hashes.json`.

## 4. Lane C — controlled synthetic

Fully authorized synthetic fixtures in `bim_review_engine/tests/` (for example
`test_scale_convention.py`). These carry independently recorded answers and test
sensitivity/refusal; they never substitute for success on real drawings.

## 5. Evaluation splits

Recorded in `splits/evaluation-splits.json`. Splits are **project-disjoint**:

- development: `wcu_upper_campus_event_center` (producers: McMillan Pazdan Smith,
  Kloesel Engineering, RVE);
- validation reserved: `tum_gni_bim_2026_projects` (independent producer/domain);
- untouched real professional holdout: **none acquired** this slice
  (`BLOCKED BY SOURCE EVIDENCE`; B/C/D blocked by 404/403).

## 6. Source registry fields

Each registry entry records: `source_id, project_id, publisher, url,
license_status, file_hash, document_type, disciplines, pages,
native_text_coverage, native_vector_coverage, raster_coverage,
revision_evidence, eligibility, evaluation_split`. Missing metadata is recorded as
`null`/`not_acquired` and is never invented.

Registry: `registry/sources.json`; rights: `rights/SRC-*.json`.

## 7. What this corpus is and is not

- It **is** a real, coherent, 7-discipline professional drawing set plus an
  independent open-licensed model corpus.
- It **is not** a large multi-office benchmark yet: B/C/D were unreachable and only
  one real office-produced set was obtained. Generalization claims are therefore
  bounded and stated per gate in `CONSTRUCTION_REVIEW_15_ACCEPTANCE.md`.
