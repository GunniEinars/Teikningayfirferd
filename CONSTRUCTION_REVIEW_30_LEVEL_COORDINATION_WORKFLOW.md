# CONSTRUCTION REVIEW-30 — cross-drawing storey-level coordination (R-J6)

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Rule:** `R-J6`. **Version:** `LEVEL_CONSISTENCY_VERSION` 1.0.0.
**Category:** `level_elevation_consistency`.

## 1. Engineering question

Two independently identified drawings of one drawing set print a `GK`
(finished-floor level) elevation for the same storey. Do they agree?

This is a coordination question, not a comparison of two arbitrary numbers. The
engine must first establish that the two level occurrences describe the **same
storey**, without using the elevation value as the identity.

## 2. Admission and identity

The rule reads only persisted native text spans and persisted drawing identity.
It never parses a PDF, calls a model, writes an index row or creates a second
comparison pipeline.

1. **Explicit level marker.** A span must contain an explicit
   `GK ±dd,ddd`/`GK ±dd.ddd` value (two or three decimals, metres). Bare
   numbers, `+41.000` concrete tags and other elevation roles are not admitted.
2. **Page level set.** Distinct values on one page are deduplicated. A page
   needs at least **three** distinct `GK` levels; two levels can describe
   unrelated parts of a building.
3. **Set/series scope.** The page must carry a persisted native
   `set_identity_reconciliation.series_key`. Two pages are compared only within
   the same series (`scope_basis = native_set_series`). A project number is not
   required and is never invented; if the series scope is absent, the page is
   refused (`set_scope_unavailable`).
4. **Distinct drawings.** The two pages must carry different printed drawing
   identifiers (`same_drawing_identifier` is refused).
5. **Same level count.** The two level sets must have the same number of distinct
   levels. A different count is refused (`level_set_count_mismatch`) and is
   recorded as a coverage limitation; it is not silently skipped.
6. **Rank alignment with corroboration.** The sets are paired by **ascending
   rank**, not by value. Every level except at most one must agree within
   **5 mm** (`LEVEL_AGREEMENT_TOLERANCE_MM`), and the lowest (datum) level must
   agree. One differing rank is the candidate; zero differing ranks are a
   completed consistent check; two or more differing ranks are refused
   (`ambiguous_level_set_alignment`) because the sets may describe different
   storey subsets.
7. **Reference selection.** A deterministic consensus reference is selected per
   `(series, level count)` group (most common level-value signature, ties broken
   by drawing identifier/page uid). Every other page in the group is compared to
   that reference exactly once. This is not an all-pairs subject match.

## 3. Authority

Every result is:

- `authority = advisory_type_level_cross_drawing_level_coordination`;
- `physical_instance_identity = false`;
- `printed_value_used_for_identity = false`;
- `correspondence_basis = ascending_gk_level_rank_with_corroborating_ranks`.

A difference is a **mechanical cross-drawing advisory inquiry**. It is not a
confirmed design defect, not a revision chronology, not proof of which elevation
is correct, and not a claim about one physical storey. No revision letter is
read, and no chronology is invented.

## 4. Refusal reasons

| Reason | Meaning |
|---|---|
| `fewer_than_three_levels` | fewer than three distinct `GK` levels on the page |
| `set_scope_unavailable` | no persisted native set/series scope |
| `set_scope_mismatch` | pages belong to different series scopes |
| `same_drawing_identifier` | the pair is the same printed drawing |
| `level_set_count_mismatch` | different number of distinct levels |
| `ambiguous_level_set_alignment` | two or more ranks differ, or the datum does not agree |

Refusals are recorded in `level_consistency_coverage.refused_counts` and in the
review contract limitations. They are never presented as a clean result.

## 5. Production implementation

New module: `bim_review_engine/bim_engine/level_consistency.py`.

- `LevelMarker`, `PageLevelSet`, `LevelComparison`, `LevelConsistencyResult`.
- `extract_level_sets(db, run_id, identity_by_page=None)` — read-only.
- `detect_level_consistency(db, run_id, identity_by_page=None)` — rank-aligned
  comparisons.
- `candidate_pages(db, run_id)` — adaptive-plan selection.
- `summarise_for_coverage(db, run_id)` — coverage projection.
- `LevelElevationConsistency(Rule)` — rule `R-J6`, category
  `level_elevation_consistency`.

Reused existing modules and data:

- native `text_spans` and `run_pages`;
- `drawing_identities` (printed identifier and
  `evidence_json.set_identity_reconciliation.series_key`);
- the existing `Rule`, `RuleContext`, `RuleResult`, `make_candidate`,
  evidence-reference and findings persistence lifecycle;
- the existing `analysis_coverage` projection;
- the existing review contract, Results findings list, PDF builders and
  deterministic assistant;
- the existing adaptive analysis plan.

## 6. Integration points

| Surface | Change |
|---|---|
| `constants.py` | new `CAT_LEVEL_CONSISTENCY = "level_elevation_consistency"`; `RULE_SET_VERSION` 3.13.0 |
| `rules.py` | `LevelElevationConsistency()` registered |
| `adaptive_analysis.py` | `R-J6` check definition and per-page selection; `level_consistency_candidate_pages` |
| `analysis_coverage.py` | `level_consistency_coverage` field, summarise block, truthful limitations; `COVERAGE_VERSION` 1.24.0 |
| `report_pdf.py` | category label and coverage paragraph in both reports; `REPORT_VERSION` 1.5.34 |
| `review_contract.py` | no new bespoke projection; the existing contract carries the finding and the new coverage key; `CONTRACT_VERSION` 1.59.0 |
| `review_assistant.py` | level coverage narration in the overview answer; `ASSISTANT_VERSION` 1.3.15 |
| `desktop/src/i18n.ts` | `category.level_elevation_consistency` label |

No schema migration, no new table, no new Rust command, no new bridge command,
no provider/OCR/VLM change, no installer change and no installed data change.
`INDEX_RULE_VERSION` is unchanged (2.9.19); earlier indexes are not silently
reinterpreted, but the rule reads existing persisted spans, so a new detection
pass on an existing index is valid.

## 7. Known boundaries

- The rule intentionally only recognises the explicit `GK` role. It does not
  infer storeys from `+41.000` concrete tags, named storeys, roof levels or
  arbitrary `+` values.
- A page with two different `GK` sets in different views is treated as one
  deduplicated page-level set; a mixed or partial view could make the rank
  alignment ambiguous and is refused rather than guessed.
- The 5 mm tolerance is a documented drafting/rounding allowance. A real 1–4 mm
  typo is reported as agreement, not as a discrepancy.
- The rule reports a difference; it does not determine which drawing is correct.
- The real evidence is a single professional architectural set. Cross-discipline
  potential is demonstrated with a controlled production-path fixture only.
