# CONSTRUCTION REVIEW-3 — Real-world evaluation

**Date:** 2026-11-08
**Status:** non-blind evaluation on known development material; no untouched real
family was reserved. Installed/frozen GUI and native Save As were not exercised.

---

## 1. Evaluation method

Two authorized real collections were re-indexed from their source PDFs into
disposable data roots with the current source:

| Collection | Files | Pages | Native/structure |
|---|---:|---:|---|
| `17184-Steypa og stál` (44-sheet reference) | 44 | 44 | Native structural concrete + one geotechnical sheet |
| `SLN21-Full-116-20261017` (116-sheet acceptance) | 116 | 116 | Native structural concrete plans/elevations/sections/details |

The production path was used:

```
ProcessingController.start_run -> IndexingController.index_run
-> build_adaptive_plan -> DetectionController.detect
```

`DetectionController.detect` invokes the V1 comparison when
`native_dimension_comparison_enabled` is set, so the new pass ran inside the normal
analysis, not through a test-only shortcut. OCR was off (the source pages are
native). No provider, cloud, VLM or external network call was made. The installed
`%LOCALAPPDATA%\Teikningayfirferd` database was not modified.

The 44-sheet run was deliberately a **native-only** full analysis: it did not run
the separate visual/view-reference phase, so its fresh grid-comparison count is 0.
The preserved CR2 full-review database still contains the 13 type-level and 5 grid
comparisons; the new pass does not remove them. The 116-sheet run is the primary
bulk proof for the new property check.

---

## 2. 44-sheet reference — before/after

### Drawing-set coverage

| Measure | Value |
|---|---:|
| Files / pages accounted | 44 / 44 |
| Drawing identities | 44 |
| Drawing views | 293 |
| Native annotations | 2,983 |
| Supported / ambiguous / observed / refused / partial | 1,485 / 1,113 / 217 / 163 / 5 |
| References | 744 |
| Project scopes resolved | 2 (`BURÐARVIRKI`, `JARÐVINNA`, both `17184`) |
| Pages with explicit level/cover evidence | 0 |

### New project identity findings

The C50 series contains 43 pages: 39 × `17184` and 4 × `03076`. The four minority
sheets are:

| Sheet | Printed project | Series majority | Printed revision/scale/category |
|---|---|---:|---|
| `C50.001` | 03076 | 17184 (39/43) | none / none / none |
| `C50.101` | 03076 | 17184 (39/43) | none / none / none |
| `C50.102` | 03076 | 17184 (39/43) | none / none / none |
| `C50.103` | 03076 | 17184 (39/43) | none / none / none |

The pass reports **4 advisory `conflicting_project_identity` inquiries** and
excludes those four sheets from the 17184 property scope. The sheets' absent
revision/scale/category fields support the interpretation that the title block was
reused from another project, but the finding does not assert that; it asks the
reviewer to confirm whether the sheets belong to the set or the number is wrong.
The existing R-H1 inquiry (`C10.031`) is preserved. Total findings: **5**
(4 new documentary inquiries + 1 existing R-H1).

### Engineering comparisons

| Kind | Equal | Different | Refused |
|---|---:|---:|---:|
| Type-level V1 (preserved) | 13 | 0 | 0 |
| Project-property (new) | 0 | 0 | 4 identity exclusions |
| Grid (fresh native-only run) | 0 | 0 | 0 (visual phase not run) |

Coverage is truthfully **partial** because 4 sheets could not be project-scoped;
the new findings are preserved history for the reviewer.

### Runtime (44 pages, disposable root)

| Stage | Seconds |
|---|---:|
| Extract | 4.79 |
| Index | 18.03 |
| Adaptive plan | 0.10 |
| Detect + V1 comparison | 4.68 |
| Contract | 0.46 |
| **Total** | **28.06** |

The project-property pass is included in the 4.68 s detect stage; the comparison
report itself measured 4.09 s. This is consistent with CR2's 3–4.5 s reference.

---

## 3. 116-sheet real acceptance — before/after

### Drawing-set coverage

| Measure | Value |
|---|---:|
| Files / pages accounted | 116 / 116 |
| Drawing identities | 116 |
| Drawing views | 450 |
| Native annotations | 3,279 |
| Supported / ambiguous / observed / refused / partial | 2,561 / 255 / 279 / 181 / 3 |
| References | 1,420 |
| Project scopes | 1 (`21031`, discipline `90200`) |
| Pages with explicit property evidence | 111 / 116 |
| Property readings | **775** |
| Property subjects | **20** |
| Distinct values per subject | 1 (no conflict) |

### Property classes

| Class | Identities | Readings | Result |
|---|---:|---:|---|
| Native tagged levels | 12 (`TC00`…`TC40`, `TS00`…`TS50`, `TCS1`, `TS.10`) | 349 | 12 equal comparisons |
| Concrete cover declarations | 8 (`Súlar`, `Veggir að utanverðu`, `Botnplötur`, …) | 426 | 8 equal comparisons |
| **Total** | **20** | **775** | **20 equal, 0 different, 0 findings** |

Examples of the real identities and values:

- `TC00` = +36.900 m, `TC10` = +41.000 m, `TC20` = +45.800 m, `TC30` = +52.000 m,
  `TC40` = +58.200 m;
- `TS00` = +37.400 m, `TS20` = +45.800 m, `TS30` = +51.200 m, `TS40` = +55.900 m,
  `TS50` = +59.750 m;
- cover: `Súlur` 40 mm, `Veggir að utanverðu` 40 mm, `Veggir að innanverðu` 30 mm,
  `Botnplötur að neðan` 40 mm, `Botnplötur að ofan` 30 mm.

This is a **new completed cross-drawing engineering check** in the normal offline
V1 path. It found no inconsistency on this collection, which is a truthful
agreement result, not a claim that the drawings are defect-free.

### Other comparisons and findings

- Existing type-level V1: **4 equal**, 0 different.
- Grid: 0 (no confirmed grid system in this set).
- Total current comparisons: **24** (20 property + 4 type-level); **22 distinct
  value claims**.
- Existing documentary findings: **38** (`conflicting_marker_target`,
  `missing_or_unresolved_target`), unchanged.
- New project-property findings: **0**; identity conflicts: **0**.
- Engineering coverage: **complete** (the new pass completed all 111 candidate
  pages with no refusal).

### Runtime (116 pages, disposable root)

| Stage | Seconds |
|---|---:|
| Extract | 16.08 |
| Index | 42.31 |
| Adaptive plan | 0.18 |
| Detect + V1 comparison | 3.93 |
| Contract | 0.74 |
| **Total** | **63.24** |

The comparison report itself measured 3.01 s. The dominant cost remains extraction
+ indexing (58.4 s), not the new comparison.

---

## 4. Different-value proof

The real collections contain no different-value project-property pair. The
difference path is therefore proven with real production-pipeline PDFs:

- two sheets in one project with `+45.800 TC20` and `+45.900 TC20`;
- the same printed level identity `TC20` is matched by identity, not value;
- the unchanged comparator returns `different_comparable`;
- one advisory `conflicting_explicit_property` finding is persisted and exposed
  through the review contract;
- the report/assistant present it as an inquiry, not a confirmed defect.

The same fixture proves equal values (`TC10`, `Súlur`), a same-page value conflict,
a minority project number, a 1:1 project-number tie refusal, and that two unrelated
projects in one parent folder are not compared.

---

## 5. Adversarial cases exercised

| Case | Result |
|---|---|
| Two related sheets with different property identities | No cross-subject comparison; each identity compared only with its own peers |
| Two corresponding subjects with different values | Advisory `conflicting_explicit_property` inquiry (synthetic production pipeline) |
| Equal values on unrelated subjects | Not compared; identity keys differ |
| Ambiguous/competing project number on one sheet | Refused; no scope, no comparison |
| 1:1 project-number disagreement | `project_identity_unresolved`; no conflict, no comparison |
| Same page, two values for one identity | `page_value_conflict`; same-page inquiry; page excluded from cross-sheet comparison |
| Different projects in one parent folder | Separate scopes; no cross-project comparison |
| One sheet with several views | Not relevant to the property pass; the existing view layer is unchanged |
| Unclassified or raster-only sheets | Not eligible for explicit property readings; they remain in the run inventory/accountability |
| Missing scale or identity authority | Not eligible; identity unresolved/refused |
| Previously admitted grid and type-level comparisons | Preserved by the unchanged comparator and the focused regression suite; the 44-sheet type-level 13 equal comparisons remain |

---

## 6. Reliability observations

- **Duplicate results:** repeated `find_project_property_correspondences` is
  read-only and deterministic. Comparison rows use the existing
  `record_comparison_once` key; findings use stable fingerprints. Re-running the
  116-sheet pass produced the same 20 subjects/20 equal comparisons and no
  duplicate findings (0 findings).
- **Source freshness:** the pass reads only persisted extraction/index evidence for
  the current run. A changed source is handled by the existing source-freshness
  pipeline; the new pass adds no separate freshness store.
- **Resume/re-run:** the comparison pass is part of detection; the existing
  detection/comparison currentness logic is unchanged. On 116 pages a second
  explicit comparison call recorded 0 new comparisons (idempotent).
- **Project isolation:** the 44 run's four `03076` sheets were excluded from the
  17184 scope; the tie test refused rather than guessed.
- **Regression preservation:** focused suite 215 passed / 2 skipped; the affected
  comparison group passed 120/121 (the one failure is a pre-existing
  adaptive-plan discipline limitation, reproduced with the CR3 pass disabled).
  The 13 type-level equal comparisons on the 44-sheet reference are unchanged; the
  preserved CR2 grid evidence remains present in its database. Full suite:
  **3,143 passed / 22 skipped / 4 failed**, with only the three known baseline
  failures (socket + two OCR identity) and the pre-existing Stage 4B2R
  coverage expectation. See `CONSTRUCTION_REVIEW_3_ACCEPTANCE.md`.

---

## 7. Honest limits of this evaluation

- The 44 and 116 collections are known development material; this is **not blind
  validation**.
- The 44-sheet fresh run did not execute the visual/view-reference phase, so its
  grid comparison count is not a fresh regression measurement. Grid preservation is
  established by the preserved CR2 database and the focused regression tests.
- The 116-sheet set is one structural discipline; no plumbing/HVAC/electrical or
  cross-discipline correspondence was tested.
- The 19-family corpus is largely raster/observed and does not supply explicit
  native level/cover evidence.
- No real different-value project-property pair was available; the difference
  path is synthetic production-pipeline proof.
- No native Tauri/WebView2 Results acceptance or native Save As was performed in
  this slice. Contract, PDF text, assistant answers and desktop typecheck/layout
  contracts were verified.
- A zero-finding result is not proof that a drawing set is free of errors.
