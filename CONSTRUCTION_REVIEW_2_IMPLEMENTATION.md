# CONSTRUCTION REVIEW-2 — Implementation

## 1. Scope

This slice adds one additive, value-independent correspondence tier for the
existing cross-page grid-axis-span path and one reusable correspondence-contract
module. It does not replace CORE-Q12, the comparator, the evidence store, the
planner, the provider path or the schema.

## 2. New module — `bim_engine/correspondence_contract.py`

`CORRESPONDENCE_CONTRACT_VERSION = "1.0.0"`.

Public API:

```python
build_correspondence_contract(
    *,
    qualification: str,
    qualification_version: str,
    documentary_navigation: bool,
    view_relationship: bool,
    region_assembly: bool,
    type_level_subject: bool,
    engineering_property: bool,
    comparison_eligible: bool,
    identity_inputs: Sequence[str],
    observed_value_inputs: Sequence[str] = (),
    competing_candidates: Sequence[Any] = (),
    ambiguity_reasons: Sequence[str] = (),
    refusal_reasons: Sequence[str] = (),
    provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]

contract_is_comparison_eligible(contract) -> bool
```

Behaviour:

* separates identity inputs from observed value inputs;
* refuses any value that appears in both sets;
* always records `physical_instance_correspondence = false` and
  `physical_instance_supported = false`;
* refuses comparison eligibility without a type-level/region subject and an
  engineering property;
* fails closed on a corrupted payload (physical instance claimed, or value used
  as identity).

The module contains no comparison, persistence, scheduling or UI logic.

## 3. `bim_engine/grid_correspondence.py`

New constants:

* `CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT =
  "CORRESPONDENCE_CONFIRMED_BY_VALUE_INDEPENDENT_STRUCTURE"`;
* `CORRESPONDENCE_MODE_VALUE_AGREEMENT = "value_agreement"` (default);
* `CORRESPONDENCE_MODE_VALUE_INDEPENDENT = "value_independent"`;
* `VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION = "1.0.0"`;
* `CONFIRMED_CLASSIFICATIONS`;
* `GRID_VALUE_COMPARISON_TOLERANCE_MM = 0.5` (the existing comparator default).

`build_grid_correspondence(..., correspondence_mode=...)` passes the mode to
`_evaluate_system_pair`. The accepted `value_agreement` behaviour is unchanged.

In `value_independent` mode:

* the value-agreement and spacing-agreement gates are not correspondence gates;
* a printed-value difference larger than the comparator's 0.5 mm tolerance is
  recorded in `value_differences` and does not refuse the pair;
* if the printed values agree but the native spacings disagree, the rule fails
  closed as an internal geometry inconsistency;
* the record carries `correspondence_qualification`,
  `value_independent_identity`, `printed_value_used_for_correspondence`,
  `value_agreement_observed`, `q12_value_agreement_corroborated` and the
  reusable `correspondence_contract`;
* the classification is `CORRESPONDENCE_CONFIRMED_BY_VALUE_INDEPENDENT_STRUCTURE`.

The projection summary gains `value_independent_confirmed_systems`,
`value_independent_confirmed_page_pairs`, `value_agreement_confirmed_systems` and
`value_different_confirmed_systems`. It still writes nothing.

## 4. `bim_engine/grid_subject_comparison.py`

`GRID_SUBJECT_COMPARISON_VERSION` **1.0.0 → 1.1.0**.

* The production adapter now requests `correspondence_mode="value_independent"`.
* It consumes both confirmed tiers; a record that is both structurally confirmed
  and Q12 corroborated is kept once (preferring the structural record).
* It validates the contract when present (`contract_is_comparison_eligible`) and
  refuses an ineligible contract instead of admitting it.
* Per-correspondence `value_differences` are filtered to the exact axis pair.
* Report fields added: `value_agreement_systems_confirmed`,
  `value_independent_systems_confirmed`,
  `value_independent_pairs_admitted`, `pairs_with_value_difference`,
  `correspondence_contract_version`.
* `digest_inputs()` includes the contract version, qualification and Q12
  corroboration, so a changed qualification creates a new comparison container.
* The proof records the contract, the qualification, the per-axis value
  differences and `printed_value_used_for_correspondence`.

## 5. `bim_engine/native_dimension_comparison.py`

`NATIVE_DIMENSION_COMPARISON_VERSION` **1.16.0 → 1.17.0**.

* The existing grid pass now receives the value-independent adapter result.
* The different-value comparison reason says the correspondence did not require
  the values to agree and that the difference is an advisory inquiry.
* The comparison payload classifies a different grid span as
  `grid_axis_span_disagreement` (equal stays `grid_axis_span_agreement`).
* New report fields: `grid_correspondence_value_agreement_systems_confirmed`,
  `_value_independent_systems_confirmed`,
  `_value_independent_pairs_admitted`, `_pairs_with_value_difference`,
  `_correspondence_contract_version`.
* The comparator, tolerance, finding lifecycle, persistence and schema are
  unchanged.

## 6. Review contract, coverage, detection

* `CONTRACT_VERSION` **1.40.0 → 1.41.0**.
* The `native_dimension_comparison` projection carries the new grid fields and
  `grid_correspondence_value_independent`.
* `COVERAGE_VERSION` **1.10.1 → 1.10.2**.
* `_grid_correspondence_coverage_limitations` now distinguishes
  value-independent structural correspondences and reports different-value
  comparisons as advisory inquiries, not as an incomplete analysis.

## 7. Reports and Results

* `REPORT_VERSION` **1.5.14 → 1.5.15**.
* Detailed coverage adds `Hnitnetssamsvörun — gildisfrjáls kerfi`,
  `— gildisfrjáls ásapör` and `— frábrugðin gildi`.
* The management narrative names the value-independent systems and explicitly
  calls a different value an inquiry, not a confirmed defect.
* `desktop/src/types.ts` adds the new optional coverage fields.
* `desktop/src/views/nidurstodur.ts` shows the new grid rows in the existing
  “why” disclosure.
* `desktop/src/i18n.ts` adds the Icelandic labels.

## 8. Assistant

* `ASSISTANT_VERSION` **1.3.2 → 1.3.3**.
* The native facts include the value-independent systems, value-independent
  pairs, pairs with a value difference and different comparisons.
* The overview and “why not more comparisons?” answers state that the
  correspondence is independent of the compared values and that a different
  value is an inquiry, not a confirmed defect.
* No model, provider, network or OCR path is added.

## 9. Tests

New `bim_review_engine/tests/test_construction_review_2_value_independent.py`:

* real-PDF equal-value structural correspondence and comparison;
* real-PDF different-value structural correspondence through the production
  comparator and finding lifecycle;
* refusal without an independent relationship;
* refusal with an ambiguous identity;
* refusal with a reversed view;
* refusal with a different scale cohort;
* contract overlap refusal and fail-closed contract checks;
* repeat-pass idempotence (no duplicate comparison/finding);
* opt-in real 44-sheet regression.

Existing tests updated for the additive contract/report versions. The CR1
real-database test now counts grid rows from the current visual run, because the
previous accepted rows are preserved as history.

## 10. Version matrix

| Contract | Before | After |
|---|---|---|
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.16.0 | **1.17.0** |
| `GRID_SUBJECT_COMPARISON_VERSION` | 1.0.0 | **1.1.0** |
| `CORRESPONDENCE_CONTRACT_VERSION` | — | **1.0.0** |
| `VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION` | — | **1.0.0** |
| `GRID_CORRESPONDENCE_VERSION` | 1.2.0 | 1.2.0 |
| `CONTRACT_VERSION` | 1.40.0 | **1.41.0** |
| `COVERAGE_VERSION` | 1.10.1 | **1.10.2** |
| `REPORT_VERSION` | 1.5.14 | **1.5.15** |
| `ASSISTANT_VERSION` | 1.3.2 | **1.3.3** |
| `INDEX_RULE_VERSION` | 2.9.11 | 2.9.11 |
| `RULE_SET_VERSION` | 3.3.0 | 3.3.0 |
| Schema | v18 | v18 |

## 11. Deliberately unchanged

* `skill_dimension.compare_dimension_pairs` and its 0.5 mm default tolerance.
* CORE-Q12's accepted value-agreement rule and its read-only projection.
* A–G admission stages D/E/F/G.
* V2 planner/orchestrator and provider policy.
* OCR policy, models and VLM paths.
* Scheduler, resume and concurrency.
* Schema, migrations and installed data.
* Existing comparisons, findings and human review.
