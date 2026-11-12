# CONSTRUCTION REVIEW-25 — Scope and Baseline

Status: source only, uncommitted, unreleased, not pushed and not independently
reviewed. No installer, installation, MAIN/PILOT/USB mutation, provider request,
commit, tag or release was made.

## Repository and checkpoint status (PROVEN)

- Root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (the
  authoritative NFC `sniða` leaf).
- Branch: `review/stage3-source-freeze-2026-10-23`.
- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`.
- Working tree: 267 dirty entries. The accumulated AE-2A and CR1–CR24 work is
  intentionally uncommitted and was preserved.
- CR24 final checkpoint
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr24-source-postchange-final2-20261110T125152Z`
  was verified against its `_checkpoint-manifest.json`: **2,466 entries,
  0 missing, 0 SHA-256 mismatch**.
- Earlier CR17/CR19/CR23 checkpoints remain present under `_archive`; they were
  not rewritten.
- CR25 post-change checkpoint:
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr25-source-postchange-final-20261110T142153Z`
  — **2,494 entries, 0 missing, 0 SHA-256 mismatch**, including the CR25 source,
  tests, docs and sanitized evidence.

## Existing-first capability map

| Capability | Classification | Evidence |
|---|---|---|
| Native text/vector extraction, view detection, general-annotation dimension association | existing/working | `dimension_annotations`, `drawing_views`, `spatial_index` |
| Printed drawing references, callouts, body mentions and the reconciled graph | existing/working | `references.py`, `reconcile.py`, `relationship_edges` |
| Subject-local view reference (CORE-Q5): callout → one target view, both readings inside the referenced views | existing/working but only advisory for view links | `view_references.py`, `_view_reference_subject_gate` |
| Type-level printed-mark comparison (`TYPELEVEL:<mark>`) | existing/working | `skill_dimension.compare_dimension_pairs`, V1 native pass |
| Cross-drawing revision-compatibility admission (CR24) | existing but **incorrectly authorised** | `_cross_drawing_revision_evidence` before CR25 |
| Same-base cross-revision comparison (CORE 3B) | existing/working and preserved | `_revision_pair_proof` |
| Shared section/detail context, grid correspondence, duplicate submission, CR1–CR13 rules | existing/working and preserved | referenced tests and the 44-sheet baseline |
| Physical-instance identity | genuinely absent | no instance-level identity is claimed |
| Page-level reference as subject identity | **invalid assumption** | CR25 adversarial reproduction |

No new graph, element database, comparator, provider, OCR path or scheduler was
added. The only production change is the admission authority in the existing
cross-drawing path.

## Chosen bounded correction

The reproduced defect was: a **page-level** printed note/mention between two
distinct drawings was treated as sufficient to bind two same-printed-mark
type-level subjects, even when the note's referenced view contained a different
subject. The correction requires the existing **subject-local CORE-Q5 binding**
for the different-drawing path. A page-level reference remains truthful
`page_relationship` provenance but cannot promote itself to subject identity.

This is priority 1 of the CR25 implementation choices (repair false
correspondence admission). It does not add the other three candidate
capabilities.

## Versions

- `NATIVE_DIMENSION_COMPARISON_VERSION` **1.21.0**
- `CONTRACT_VERSION` **1.56.0**
- `REPORT_VERSION` **1.5.30**
- `INDEX_RULE_VERSION` 2.9.18 unchanged (no re-index required)
- `RULE_SET_VERSION` 3.11.0 unchanged
- schema v18 unchanged
- `COVERAGE_VERSION` 1.20.0 unchanged

## Scope protection

- No MAIN/PILOT/USB installation, database or drawing was changed.
- All GUI evaluation used `%TEMP%\kilo\cr25\gui` with isolated
  `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER`.
- No external provider was called. The native app was exercised without
  `BIM_V2_DEV` or any live-provider consent.
- Real source bytes remained outside Git under
  `C:\Users\goe\Build\_teikningayfirferd_benchmarks\`.
