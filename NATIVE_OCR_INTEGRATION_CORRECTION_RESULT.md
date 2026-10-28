# Native/OCR Integration Correction Result

**Date:** 2026-10-28
**Scope:** the three confirmed defects in
`REAL_WORLD_DRAWING_INTEGRATION_TEST_REPORT.md` — scanned Verkis project
metadata, OCR competing identity candidates, and native/OCR metadata precedence.
**Corrected source checkpoint:** `d04e67fca467507dfd7d91f32e16e20ffa137eeb`
(tree `ac073ce0d2a5a22b71be3b2a8fa8cc384a7bc197`).
**Status:** implemented in source, tested against the existing real-world suite,
unreleased, not pushed, not independently reviewed. The installed 0.8.0 and the
packaged 0.8.1 applications and frozen engine are unchanged.

Detailed raw evidence (drawing content, ground truth and per-page field values)
stays in the local suite `C:\Users\goe\TEIKNINGAYFIRFERD_REAL_WORLD_TEST_SUITE`;
it is not copied into this repository. This report records only the measured
outcomes and the generic reasons.

---

## 1. What changed

Three narrow changes in the existing architecture; no new pipeline, OCR engine,
provider, comparator, scheduler, schema or migration.

1. **Merged Verkis label/value OCR rows.** `VERKFANG 17184` and
   `VERKFANG17184TEIKNING` are not label runs under the exact-label rule. The
   structured Verkis block reader now recognises the project-label prefix for
   geometry, reads the attached project number, and still refuses prose that
   merely starts with a label word. (`drawing_identity.py`,
   `profiles.py`, `_verkis_merged_label_run`,
   `_verkis_inline_project_number`.)
2. **Rotated OCR row frame and page edges.** A rotated page can be read with the
   opposite row direction from the native drawing. The structured block reader
   now tries the mirrored row frame for OCR anchors, and the sheet-zone
   letter/number filter checks all page edges rather than only the right edge.
   (`_verkis_layout_fields`.)
3. **Native precedence and duplicate collapse.** When an intact native project
   block exists, its rows are used for the positional project/discipline/title
   block; OCR duplicate rows are evidence but do not get concatenated into the
   field. Within a row, truncated OCR tile fragments of a longer run are
   collapsed. (`_verkis_layout_fields`, `_collapse_row_runs`.)
4. **Identity fragment suppression.** A value that is a prefix/suffix of a
   complete title-block identifier (for example the first character lost by an
   overlapping tile) is recorded as a rejected hypothesis, not a competing
   admitted identity. The same rule is applied to label and spatial candidates.
   A complete but different identifier (A-101 vs A-201) remains an explicit
   conflict. (`build_identity`, `_spatial_identity_field`.)
5. **Same-region OCR duplicate handling.** Truncated observations attributed to
   the same planned region are collapsed only when their boxes overlap enough to
   describe the same visual token. (`ocr_fusion.py`.)

No deterministic validation was weakened. No OCR-only dimension became
comparison-eligible. No native comparison rule changed.

---

## 2. Defect A — scanned 17184 project metadata

### Before

All five scanned pages resolved the drawing identity, but project metadata was
0/5: project number and project/discipline were either absent or taken from an
unrelated row (revision text, a title line, or a sheet note). The exact cause was
the merged `VERKFANG … TEIKNING` OCR row: the `VERKFANG` label was not recognised,
so the block's left edge was anchored to the `TEIKNING` column and the real
project rows were excluded; on rotated pages an extra border letter also entered
the row cluster.

### After (final source run)

| Field | Before | After (exact) | After (diacritic-insensitive) | Note |
|---|---|---|---|---|
| Project number | 0/5 | **5/5** | 5/5 | 17184 rows recovered, including the low-resolution 150 DPI page |
| Project (location — building) | 0/5 | 0/5 | **5/5** | Three OCR reads drop `Ð`/`Æ` (for example `D`/`AE`); no field is assigned from a filename |
| Discipline | 0/5 | 2/5 | **5/5** | Three OCR reads drop `Ð` in the discipline word; rotated pages are exact |
| Drawing number | 5/5 | 5/5 | 5/5 | unchanged |
| Competing project numbers | 0/5 | 0/5 | 0/5 | no false competition introduced |

The exact-string shortfall is an OCR character limitation (`Ð`/`Æ` loss), not a
field-assignment error. The required fields are now visibly supported by the
title-block rows. The 150 DPI page (previously `default` profile because every
space in the label row was lost) now selects the Verkis profile and produces the
same metadata.

### Representative root-cause evidence

- The merged row `VERKFANG 17184` is one OCR run; exact `label_key` correctly
  rejects it as a label, so a separate merged-label path is used.
- The 150 DPI row `VERKFANG17184TEIKNING` has no separators; profile detection
  accepts known label words as substrings only in short uppercase/digit-bearing
  lines, so prose cannot select the producer profile.
- The rotated 90° OCR frame places the project rows on the opposite row side from
  the label; the mirrored frame recovers the same rows as the native 270° read.
- A border letter `H` at the page bottom edge was entering the block on rotated
  pages because the old filter only checked the right edge.

---

## 3. Defect B — OCR competing identity candidates

### Before

- 116 image-only collection: 3/5 scanned pages were marked ambiguous because a
  tile read `1031-…` beside the complete `21031-…` (leading digit lost in an
  overlapping crop). The selected identity was already the complete value, but
  the ambiguity was false.
- Mixed legacy `MIX-L03`: OCR body/title-block evidence competed with the valid
  native B41 title-block identity, so the page was persisted `ambiguous` even
  though the native value was complete.

### After (final source run)

| Case | Before | After |
|---|---|---|
| 116 image-only scans | 5/5 identities selected, **3/5 ambiguous** | **5/5 identities, 0/5 ambiguous** |
| `MIX-L03` | identity selected but **ambiguous** | **`21031-…-B41`, ambiguity `None`** |
| Genuine conflict control (`A-101` vs `A-201`) | ambiguous | **still ambiguous** (conflict preserved) |
| Complete vs truncated (`1031-…` vs `21031-…`) | ambiguous | truncated fragment rejected, complete admitted |

The truncated fragment remains in the persisted hypotheses with an explicit
rejection reason. A complete, genuinely different OCR identifier is never
suppressed; the existing conflict tests for `A-101`/`A-201` still pass.

---

## 4. Defect C — native/OCR metadata precedence

### Before

`MIX-R02` and `MIX-R03` contained an intact native title block and a raster
drawing area. OCR re-read the same title block with diacritics lost. The fusion
preserved both as conflict evidence, and the positional block reader concatenated
both rows, so project/discipline became duplicated/mixed and were labelled OCR:

- project contained the OCR and native spelling together;
- discipline was duplicated;
- field origin was OCR despite a complete native block.

`MIX-R01` (raster title block) also had no project number in the field table.

### After (final source run)

| Case | Project | Discipline | Origin | Project number |
|---|---|---|---|---|
| `MIX-R01` (raster title block) | correct project | correct discipline | OCR (native title block absent) | **recovered** |
| `MIX-R02` | exact native project | exact native discipline | **native** | native |
| `MIX-R03` (rotated) | exact native project | exact native discipline | **native** | native |

OCR still fills missing fields and corroborates native values; it no longer
overrides an intact native block. The native rows are used only when a coherent
project block is present; otherwise the reader falls back to the fused/OCR rows.

---

## 5. Native regressions preserved

| Case | Identities | Annotations | Comparisons | Findings |
|---|---|---|---|---|
| Historical 116-drawing suite | **116/116** | **3,269** | **330 V2 + 4 V1 native** | **38 total: 20 R-B1 + 18 R-D1** |
| 17184 native suite | **44/44** | 442 | 0 | 1 advisory `R-H1` |
| Rotated native suite | **4/4** | 442 | 0 | 0 |

The 116-suite comparison identity check reports 0 missing and 0 extra
comparisons against the recorded historical set. All 116 title-block fields
remain exact in the source run. The 17184 suite keeps 44 confirmed title blocks
and 4/4 rotated-page OCR regions.

`INDEX_RULE_VERSION` remains 2.6.0; schema v18 is unchanged. No native
comparison was added, removed or reinterpreted.

---

## 6. OCR processing, engineering comparisons and advisories

| Case | Identities | OCR pages/regions | Annotations (advisory) | Comparisons | Findings |
|---|---|---|---|---|---|
| 116 image-only scans | 5/5 | 5/5 | 44 | **0** | 5 R-A1 + 37 R-D1 = 42 |
| 17184 image-only scans | 5/5 | 5/5 | 74 | **0** | 5 R-A1 + 7 R-D1 = 12 |
| Mixed legacy | 4/4 | 3/3 | 98 | **0** | 4 R-A1 + 15 R-D1 = 19 |
| Mixed 17184 | 3/3 | 3/3 | 42 | **0** | 3 R-A1 + 4 R-D1 + 1 R-E1 = 8 |

### The 12 advisories on the five scanned 17184 pages

- **5 × R-A1** — filename-versus-title-block identity mismatch. The synthetic
  test filenames are opaque (`SCAN-R0x-*.pdf`); the title-block identity is
  correct. This is a truthful warning about the test filename, not an OCR
  identity defect.
- **7 × R-D1** — referenced drawings not present in the five-page subset
  (references to sheets in the wider collection). This is a truthful
  collection-scope inquiry, not an engineering comparison.
- **0 visual comparisons** and **0 dimension-comparison findings**. No advisory
  claims an unsupported numeric comparison. The OCR annotations remain
  advisory-only.

These are legitimate supported advisories, not duplicates or noisy identity
warnings. No rule was added, removed, suppressed or tuned in this correction.

---

## 7. Remaining limitations

- **Diacritic loss in OCR-only fields.** The 17184 scans read `Ð` as `D` and `Æ`
  as `AE`, so exact-string project/discipline matching is 0/5 and 2/5
  respectively; the diacritic-insensitive reading is 5/5 for both. The visible
  field is correctly located and assigned; the character loss is an OCR-engine
  limitation and is not guessed or repaired from a filename.
- **116 image-only 150 DPI page.** Drawing number, project number and discipline
  are correct, but project metadata remains 4/5 (the 150 DPI page loses the
  project block and its project value falls back to a generic label line). This
  pre-existing limitation was not part of the three confirmed defects and was not
  broadened into a new OCR-engine correction.
- **Generic legacy title-block label contamination.** On `MIX-L03` the generic
  legacy label slots still append unrelated label text to the project-number
  field value (the expected value is present as a substring, and identity is
  correct). This is unchanged legacy generic-label behaviour, not a native/OCR
  precedence regression.
- **OCR-only dimensions stay advisory.** Scanned pages produce no admitted
  dimension comparisons in this suite; that is correct, not a missing metric.
  OCR-only numeric observations remain advisory unless the existing native
  geometry/scale/chain conditions corroborate them.
- **Frozen and installed builds unchanged.** `image_17184` field accuracy in the
  frozen 0.8.1 engine remains 0/5 project metadata; the correction exists only in
  source. The installed GUI was not exercised.
- **Not independently reviewed.** This is an implementer's result. The suite is
  real-world, but the result is not human or organizational certification.

---

## 8. Version and deployment

- The 0.8.1 installer is **unchanged**:
  `Teikningayfirferd-Setup-0.8.1-x64.exe`,
  SHA-256 `86A50651F04930D527FA2E50D4934FDAC64689D87C7881E940763667A31C2B97`.
- The 0.8.0 installer is **unchanged**:
  SHA-256 `EADFA9C0C1C38302232F5BF44F949529E13E35AB7744CA3F0E0427077E73B5D3`.
- Corrected source checkpoint: `d04e67fca467507dfd7d91f32e16e20ffa137eeb`
  (tree `ac073ce0d2a5a22b71be3b2a8fa8cc384a7bc197`), documentation successor
  recorded after this report in `CHANGELOG.md`.
- **Recommendation:** build a new immutable **0.8.2** from the corrected
  checkpoint after independent review, and verify the installed Windows GUI
  before distribution. Do not rebuild or replace 0.8.1; do not build, install,
  push, merge or release without subsequent authorization.

---

## 9. Verdict

**A — INTEGRATION DEFECTS CORRECTED; NATIVE REGRESSIONS PRESERVED**
