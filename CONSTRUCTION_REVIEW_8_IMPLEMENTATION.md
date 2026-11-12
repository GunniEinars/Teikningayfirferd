# CONSTRUCTION REVIEW-8 — Implementation

**Date:** 2026-11-09
**Module:** `bim_review_engine/bim_engine/foundation_pads.py`
**Rule:** `R-J2` — `FoundationPadTypeConsistency`
**Category:** `foundation_type_consistency`
**Version:** `FOUNDATION_PAD_VERSION` 1.0.0
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No commit, push, tag, installer or release was made.

## 1. What was added

The first non-grid, non-documentary construction-element capability in the
product. It identifies a real engineering element class from native drawing
evidence and uses it in a cross-drawing, type-level consistency check:

> every qualified plan occurrence of foundation type `U7` in one project must
> have the plan footprint defined by the `Undirstaða U7` type drawing.

The subject is a **type identity**, not a physical-instance identity. The claim
is geometric coordination between a type drawing and its layout occurrences.
A difference is one advisory inquiry with both source footprints; it is never a
confirmed design defect and never decides which size is right.

## 2. Evidence model

### 2.1 Type definition (per printed mark)

Accepted only when all of the following hold:

1. A `drawing_views` heading matches
   `(?:undirst\w*|foundation(?:s)?|footing(?:s)?)\s+([A-Z]{1,3}\d{1,3})`.
2. The view has `scope_kind = plan` and `scale_status = explicit` with exactly
   one integer denominator (5–500).
3. The page has one native printed project number
   (`titleblock_fields.field_key = project_number`, method not OCR/fused).
4. At least one supported native millimetre linear dimension in the view has an
   associated closed **solid** footprint, with `scale_agreement`, an explicit
   view scale and no unknown/ambiguous view assignment.
5. The footprint is pad-like at the view scale: 300–15,000 mm on both sides and
   aspect ratio 0.4–2.5.
6. At least one axis is corroborated by the printed dimension value (1 % / 15 mm
   tolerance). If several pad-like candidates exist, exactly one must be
   corroborated on both axes; otherwise the type is `ambiguous_type_definition`.
7. If a printed class note such as `Undirstöður U1 til U9 …` covers the mark, its
   text is preserved as `class_note` evidence.

The type extents are measured from the closed native footprint at the view's
explicit scale. The printed dimension is a corroboration gate, not the subject
identity.

### 2.2 Plan occurrence (per printed mark)

Accepted only when all of the following hold:

1. The page has exactly one page-scope `plan` view with one explicit scale
   (a foundation plan).
2. The page has one native project number equal to the type definition's project
   number.
3. Current persisted `page_geometry` exists.
4. A standalone printed mark exactly equals an admitted type mark.
5. The mark is **outside** exactly one closed **solid** footprint within 45 pt,
   the footprint is pad-like at the page scale, and the nearest candidate is at
   least 1.6× closer than the next candidate.
6. No other printed mark competes for that footprint (within nearest gap + 6 pt).
7. A page that carries an admitted type definition is never re-used as an
   occurrence page for that same type.

The occurrence extents are measured from the closed footprint, never from the
printed values.

### 2.3 Comparison

Rotation-invariant comparison of `(width, height)` against the type definition.
Tolerance is `max(15 mm, 1 % × largest extent)`. Outcomes:

- `consistent_with_type_drawing` — completed check, no finding;
- `different_from_type_drawing` — one advisory inquiry.

No value equality is required before comparison. A genuinely different
occurrence reaches the check and produces the inquiry.

## 3. Refusal reasons (fail closed)

| Reason | Meaning |
|---|---|
| `type_view_not_plan` / `type_scale_not_explicit` / `type_scale_ambiguous` | the type view is not a single explicit plan |
| `type_footprint_not_pad_shaped` | long strip/area footing or block outline, outside this first class |
| `ambiguous_type_definition` | several type definitions or several corroborated footprints with no unique one |
| `project_scope_unavailable` / `project_scope_mismatch` | no native project authority, or the type and occurrence disagree |
| `no_unique_pad_footprint` | no pad-like solid footprint within 45 pt |
| `competing_pad_footprints` | nearest footprint is not clearly nearest |
| `competing_printed_mark` | more than one mark could own the footprint |
| `mark_inside_footprint` | the mark is inside the footprint, not an adjacent label |
| `no_single_explicit_plan_scale` | occurrence page is not a single-scale foundation plan |
| `page_geometry_not_current` | no current persisted native geometry |

## 4. Finding payload

Category `foundation_type_consistency`, severity `inquiry`, confidence strong.
The comparison payload records:

- printed type mark and native project number;
- type page/view/scale and closed footprint coordinates;
- occurrence page/view/scale, mark bbox and closed footprint coordinates;
- type and occurrence extents in mm, the signed difference, and the tolerance;
- `authority = advisory_type_level_foundation_drawing_coordination`;
- `physical_instance_identity = false`;
- `printed_value_used_for_identity = false`;
- `foundation_pad_version = 1.0.0`.

Three evidence anchors are stored: the type-view heading, the occurrence mark,
and the occurrence footprint rectangle. The last one makes the source PDF
evidence box the actual pad outline.

The fingerprint is built from the rule, project, mark, occurrence page and the
rounded occurrence footprint, so a repeat detection is idempotent and a
redrawn/different occurrence is a new claim. The group key is
`(rule, project, mark)`, so repeated occurrences of one type group together in
reports without losing individual rows.

## 5. Integration

### 5.1 Rule registry and adaptive plan

- `rules.py` registers `FoundationPadTypeConsistency()` as `R-J2`.
- `adaptive_analysis.py` adds the check registry entry, selects it on pages with
  a foundation type heading/class note or a foundation-plan mark, and exposes
  `pages_selected_for_foundation_check`.
- The rule is collection-scoped: it re-reads the whole run and does not trust the
  plan as evidence.

### 5.2 Coverage and contract

- `analysis_coverage.py` adds `foundation_pad_coverage` with type/occurrence/
  completed/consistent/inconsistent counts, refused reasons, authority and an
  Icelandic explanation, and appends explicit limitations.
- `review_contract.py` remains the single contract path; the new section is
  carried through `analysis_coverage`.
- `CONTRACT_VERSION` **1.46.0**, `COVERAGE_VERSION` **1.15.0**.

### 5.3 Results, PDF and assistant

- `report_pdf.py` renders the foundation coverage sentence in both the
  management and detailed reports, adds the Icelandic category label, and uses
  `REPORT_VERSION` **1.5.20**.
- `review_assistant.py` adds a bounded `foundation_pad` coverage fact and an
  overview sentence; it also corrects the equality caveat so 34 completed
  foundation comparisons are not followed by “no comparisons were made”.
  `ASSISTANT_VERSION` **1.3.8**.
- `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts` and
  `desktop/src/i18n.ts` add the typed coverage field, Result rows and labels.
  No second dashboard or findings system was created.

### 5.4 Versions

| Version | Change |
|---|---|
| `RULE_SET_VERSION` | 3.6.0 → **3.7.0** |
| `CONTRACT_VERSION` | 1.45.0 → **1.46.0** |
| `COVERAGE_VERSION` | 1.14.0 → **1.15.0** |
| `REPORT_VERSION` | 1.5.19 → **1.5.20** |
| `ASSISTANT_VERSION` | 1.3.7 → **1.3.8** |
| `FOUNDATION_PAD_VERSION` | new **1.0.0** |
| `INDEX_RULE_VERSION` | unchanged **2.9.12** |
| `SCHEMA_VERSION` | unchanged **18** |

No schema migration, no new table, no second comparator/scheduler/evidence store.

## 6. Files changed

New:

- `bim_review_engine/bim_engine/foundation_pads.py`
- `bim_review_engine/tests/_construction_review_8_fixture.py`
- `bim_review_engine/tests/test_construction_review_8_foundation.py`
- `snapshots/construction_review_8/` evidence and tools
- this implementation record and the CR8 scope/evaluation/acceptance records

Modified:

- `bim_review_engine/bim_engine/constants.py` (category, `RULE_SET_VERSION`)
- `bim_review_engine/bim_engine/rules.py` (registration)
- `bim_review_engine/bim_engine/adaptive_analysis.py` (plan/registry)
- `bim_review_engine/bim_engine/analysis_coverage.py` (coverage)
- `bim_review_engine/bim_engine/review_contract.py` (version)
- `bim_review_engine/bim_engine/report_pdf.py` (labels/coverage/version)
- `bim_review_engine/bim_engine/review_assistant.py` (coverage/overview/version)
- `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`
- four test files with version assertions
- `snapshots/phase5h/phase5h-baseline-manifest.json` and
  `snapshots/phase5i/phase5i-integrity.json` (logged hash re-baseline for the
  changed `constants.py` and its dependent baseline hash)

No production database, installed data, MAIN/PILOT/USB artifact, provider,
OCR/VLM model or protected drawing was modified.

## 7. Preservation

- Existing rules, comparisons, findings and review rows are untouched.
- The rule only reads persisted evidence and appends its own findings.
- A full 116-sheet detection preserved the existing `R-B1` 20 and `R-D1` 18
  findings and added 34 completed foundation checks, 0 findings.
- A full 44-sheet archive detection preserved `R-D1` 1, `R-E1` 12, `R-E2` 1,020
  and `R-H1` 1 and added no foundation finding (not applicable).
