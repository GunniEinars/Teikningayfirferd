# CONSTRUCTION REVIEW-26 — Scope and Baseline

Status: source only, uncommitted, unreleased, not pushed and not independently
reviewed. No installer, installation, MAIN/PILOT/USB mutation, provider request,
commit, tag or release was made.

## Repository and checkpoint integrity (PROVEN)

- Root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (the
  authoritative NFC `sniða` leaf).
- Branch: `review/stage3-source-freeze-2026-10-23`.
- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`.
- Working tree: 275 dirty entries at entry. The accumulated AE-2A and CR1–CR25
  work is intentionally uncommitted and was preserved.
- CR25 final checkpoint
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr25-source-postchange-final-20261110T142153Z`
  was verified against its `_checkpoint-manifest.json`: **2,494 entries,
  0 missing, 0 SHA-256 mismatch**.
- No earlier checkpoint was rewritten.

## CR25 protection (PROVEN)

CR25 corrected a false cross-drawing subject correspondence: a page-level printed
note could promote two same-mark subjects to a type-level comparison even when
the referenced view did not establish the same subject. The production admission
now requires the existing CORE-Q5 subject-local view authority. CR26 did not
change that requirement, did not reinterpret a page relationship as physical
instance identity, and did not change a comparison or finding threshold.

## Existing-first capability map

| Capability | Classification | Evidence |
|---|---|---|
| Native text/vector extraction, view detection, dimension annotations | existing/working | `extraction.py`, `drawing_views.py`, `dimension_annotations.py` |
| Native dimension apparatus, scale/termination corroboration and A–G subject stages | existing/working | `dimension_annotations.py`, `dimension_subject_binding.py`, `measurement_subject.py` |
| OCR text recovery, fusion and documentary evidence | existing/working but not a measurement | `ocr_integration.py`, `ocr_engineering_evidence.py` |
| Engineering checks R-D1…R-J4 | existing/working for native evidence | `rules.py`, `dimension_chain.py`, `duplicate_dimension.py`, `foundation_pads.py`, `opening_*` |
| V1/V2 comparison and review lifecycle | existing/working | `native_dimension_comparison.py`, `visual_store.py`, `review_contract.py` |
| Raster dimension apparatus | **genuinely absent in production** | no raster geometry provider; native geometry is empty on image-only pages |
| Raster engineering subject / comparison | genuinely absent | no admission path; R-J1 requires `evidence_origin=native`, R-I1 requires a closed footprint |
| Professional multidisciplinary raster/native source set | not acquired | CR15–CR25 acquisition limits remain |

CR26 did not add a parser, comparator, evidence store, schema, provider, OCR
model, scheduler, installer or desktop command.

## Chosen bounded outcome

The primary raster question was investigated with a controlled native-versus-
raster benchmark and a genuine archival scan. The benchmark established that
raster line/termination geometry is recoverable, but a defensible raster
engineering subject is not yet established. Production raster admission was
therefore **not** forced.

One production truth correction was implemented because the genuine scan exposed
a real reporting defect: an image-only page that completed OCR and the rule set
was reported as engineering-complete even though no scale-corroborated
dimension or engineering subject existed. The review contract now reports those
pages as engineering-partial with an explicit limitation. It changes no finding,
comparison, admission or review decision.

## Versions

- `COVERAGE_VERSION` **1.21.0**
- `CONTRACT_VERSION` **1.56.1**
- `REPORT_VERSION` **1.5.31**
- `INDEX_RULE_VERSION` 2.9.18 unchanged (no re-index required)
- `RULE_SET_VERSION` 3.11.0 unchanged
- schema v18 unchanged
- any comparison/admission version unchanged

## Scope protection

- No MAIN/PILOT/USB installation, database or drawing was changed.
- All OCR/benchmark work used disposable `%TEMP%\kilo\cr26` roots or the
  external benchmark root.
- HABS source and derivative bytes remain outside Git under
  `C:\Users\goe\Build\_teikningayfirferd_benchmarks\`.
- No external provider was called. OCR used only the pinned local models.
