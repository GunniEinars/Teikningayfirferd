# CONSTRUCTION REVIEW-3 — Implementation

**Date:** 2026-11-08
**Status:** implemented in source, unreleased, not pushed, not independently reviewed.
**Scope:** one bounded non-grid capability: project-scoped explicit-property
consistency (documentary project identity + native level/cover comparison).

---

## 1. Architecture

```
normal full review
  extract -> index -> adaptive plan -> detect
                                      └─ run_native_dimension_comparison
                                           ├─ existing chain/type-level pass
                                           ├─ existing cross-view / cross-revision /
                                           │  duplicate-submission / grid passes
                                           └─ project_property_consistency pass
                                                ├─ build_project_pages()
                                                ├─ resolve_project_scopes()
                                                ├─ find_project_property_correspondences()
                                                ├─ unchanged compare_dimension_pairs()
                                                └─ existing visual_comparisons /
                                                   visual_findings lifecycle
```

`DetectionController.detect` already invokes the V1 comparison when
`native_dimension_comparison_enabled` is set. The new pass is therefore inside the
normal project-folder analysis; the desktop shell does not need a new command.

### New module

`bim_review_engine/bim_engine/project_property_consistency.py`
(`PROJECT_PROPERTY_CONSISTENCY_VERSION` 1.0.0).

It provides:

- `build_project_pages(db, run_id)` — page inventory plus the native printed
  project number, drawing-number series, discipline and identity authority.
- `resolve_project_scopes(pages)` — coherent project scopes and documentary
  identity conflicts.
- `find_project_property_correspondences(db, run_id)` — reads native explicit
  properties and groups them by value-independent identity; returns a
  `ProjectPropertyResult` with counts, refusals, conflicts and limitations.
- candidate builders for a cross-sheet property conflict, a same-page conflict and
  a minority printed project number.
- `project_property_engineering_gap(record)` — truthful coverage-gap mapping.

### Reused components

- `skill_dimension.classify_level_text` and `extract_native_dimensions` — the
  existing native level/specification extractor.
- `DimensionObservation` and `compare_dimension_pairs` — the unchanged comparator.
- `profiles.norm_identifier` / `normalize_for_matching`.
- `drawing_identities`, `titleblock_fields`, `text_spans`, `run_pages`,
  `run_files`.
- `visual_comparisons` / `visual_findings` and the existing persistence helpers
  (`_comparison_record`, `_persist_record`, `VisualStore.upsert_visual_finding`).
- review contract, coverage projection, PDF builders and the deterministic
  assistant.

No second PDF parser, relationship store, planner, orchestrator, comparator,
schema or review table was added.

---

## 2. Project identity scope

A page contributes a project number only when:

- `drawing_identities.identifier_source` is `titleblock`, `titleblock_only` or
  `fused`; and
- the `titleblock_fields.project_number` method is not OCR/fused; and
- exactly one distinct printed project number is present on the page.

A drawing series is derived from the normalised drawing identifier (for
`C50.101`, series `C50`; for `21031-TC-902-20000-1-00-A41`, series
`21031-TC-902-20000`).

Within one series:

- one printed project number → coherent; all pages eligible;
- more than one number and a **strict majority** → the majority pages form the
  project scope; each minority page is a documentary inquiry and is excluded;
- a tie, a two-page disagreement or an unrecognised series → refused as
  `project_identity_unresolved` (no inquiry, no property comparison).

The 44-sheet `C50` series is 43 pages: 39 × `17184` and 4 × `03076`, so the four
minority sheets are reported and excluded. The 116-sheet set has one project number
and one scope.

---

## 3. Explicit property readings

Only pages with a cheap pre-scan match (`classify_level_text` or a
`Steypuhulur` heading) are passed to the native extractor. A reading is admitted
only when:

- **level**: `family == "level"`, basis `native_text_level_annotation`,
  validation `validated`, unit `mm`, a printed element identifier, and a datum
  equal to the page's resolved project number (`project:<number>` prefix stripped);
- **concrete cover**: `property_name == "concrete_cover"`, basis
  `native_text_specification`, validation `validated`, unit `mm`, and a printed
  element-class label.

The printed value is not used for grouping. The subject is:

```
(normalised element identifier, property name, direction)
```

### Comparison rule

- One page with two different values for one subject → a same-page advisory
  inquiry; that page is excluded from cross-sheet comparison.
- Pages with one value are grouped by value. One representative page is compared
  with one representative of each other value group through the unchanged
  comparator. A unanimous subject with at least two pages is cross-checked once
  against a second page, so a real equality is recorded.
- Equal → a completed `visual_comparison`, no finding.
- Different → a completed `visual_comparison` plus one advisory
  `conflicting_explicit_property` inquiry.
- Incompatible unit/datum/subject → a refusal; coverage is partial.
- No comparison is written for a single-page subject.

The payload records the property, identifier, both values, unit, datum, project
scope, page/drawing identity, source coordinates and `evidence_text`, and explicitly
stores:

```
physical_instance_identity = false
printed_value_used_for_identity = false
```

---

## 4. Persistence and coverage

- Comparisons are persisted in the existing `visual_comparisons` table with
  `comparison_pipeline = "v1_project_property"`, scope
  `project_scoped_explicit_property`, correspondence basis
  `explicit_printed_property_identity+same_project_datum`, and authority
  `advisory_type_level_project_property`.
- Findings are persisted in the existing `visual_findings` table with fingerprint
  ids. A repeat pass refreshes instead of duplicating.
- `NativeComparisonReport` gains a nested `project_property` mapping, spread into
  `to_dict` as `project_property_*` fields.
- `engineering_complete` and `engineering_gap_reason` consider the new pass. A
  minority project number, same-page conflict or incompatible pair keeps coverage
  partial; a completed difference is a completed outcome and does not by itself
  make coverage partial.
- `analysis_coverage.limitations` gains truthful Icelandic limitation text for
  identity conflicts, same-page conflicts, incompatible pairs and admitted
  project-property comparisons.
- `DetectionController` already records the comparison outcome in its
  `native_dimension_comparison` event; no new event kind or schema migration is
  required.

---

## 5. Adaptive planning

`adaptive_analysis.py` gains:

- `CHECK_REGISTRY` entries:
  - `v1_project_identity_coherence` — collection-scoped documentary check;
  - `v1_project_property_consistency` — explicit-property comparison.
- a cheap `_explicit_property_pages` probe (tagged level or `Steypuhulur` heading);
- `PageEvidenceProfile.explicit_property_evidence`;
- selection:
  - identity coherence: ≥2 pages, native identity authority, title-block field;
  - property consistency: the same plus explicit property evidence on the page.

This is how the method is selected for appropriate content rather than applied to
every sheet. On the 116-sheet set: identity 116 eligible, property 111 eligible /
5 not applicable. On the 44-sheet set: identity 44 eligible, property 0 eligible
(no explicit level/cover evidence), so only the documentary outcome runs.

---

## 6. Versions

| Contract | Before | After |
|---|---|---|
| `PROJECT_PROPERTY_CONSISTENCY_VERSION` | — | **1.0.0** |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.17.0 | **1.18.0** |
| `CONTRACT_VERSION` | 1.41.0 | **1.42.0** |
| `COVERAGE_VERSION` | 1.10.2 | **1.11.0** |
| `REPORT_VERSION` | 1.5.15 | **1.5.16** |
| `ASSISTANT_VERSION` | 1.3.3 | **1.3.4** |

`INDEX_RULE_VERSION` 2.9.11, `RULE_SET_VERSION` 3.3.0 and schema v18 are unchanged.
There is no migration: the new data is stored inside the existing comparison /
finding payloads.

---

## 7. Results, reports and assistant

- **Results:** `desktop/src/types.ts` gains the `project_property_*` coverage
  fields. `nidurstodur.ts` adds truthful rows for scopes, readings, subjects,
  admitted pairs, equal/different values, minority project numbers and the pass
  reason, with Icelandic labels in `i18n.ts` and reason localisation in
  `presentation_is.json`.
- **PDF:** both report kinds use the existing comparison/finding data. The detailed
  report gains five coverage rows (`Verkefnaskýrðir eiginleikar — …`); the
  management narrative states the project-property/identity outcome; category
  labels are Icelandic.
- **Assistant:** comparison counts now state how many comparisons are
  project-scoped explicit properties and that they are type-level, not physical
  instances; the limitation answer names `project_property_limited` in Icelandic;
  the evidence links point at the persisted comparisons.

No second dashboard, report engine or assistant was added.

---

## 8. Safety and non-changes

- No schema change, migration or new table.
- No comparator change; the existing `compare_dimension_pairs` is called
  unchanged.
- No V1/V2 provider, OCR, VLM, scheduler or installed-data change.
- No work-package/installer/release/push.
- The project number is used only to scope and to raise a documentary inquiry; it
  never establishes that two engineering subjects are physically the same.
- A page whose project identity is unresolved or conflicting is excluded, never
  guessed.
