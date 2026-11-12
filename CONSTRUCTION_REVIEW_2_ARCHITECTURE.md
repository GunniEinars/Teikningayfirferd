# CONSTRUCTION REVIEW-2 — Value-Independent Cross-Drawing Correspondence Architecture

## 1. The problem in the accepted architecture

CONSTRUCTION REVIEW-1 connected ADAPTIVE ENGINE-2A grid-axis-span measurement
subjects to CORE-Q12's confirmed cross-page grid-system correspondence. It
produced five additional valid comparisons, but every one was an equality. The
reason is structural, not accidental:

* CORE-Q12 establishes a confirmed grid-system correspondence only when the
  shared printed span values **and** the scale-normalised native spacings agree
  within 0.1 %.
* A comparison method that requires the values under investigation to agree
  before it can identify the subjects cannot discover a disagreement.

The accepted CORE-Q12 rule is not wrong for its own purpose (proving that two
pages describe one grid system). It is simply unsuitable as the *only*
correspondence gate for an engineering discrepancy detector.

## 2. What this slice changes

The slice adds a second, value-independent correspondence tier and leaves the
accepted tier untouched:

```
                 page-scoped native grid classification (CORE-Q10)
                                    │
        ┌───────────────────────────┴───────────────────────────┐
        │                                                       │
CORE-Q12 value-agreement rule                    CONSTRUCTION REVIEW-2
(shared structure + agreeing values)             structural rule
        │                                        (shared structure only;
        │                                         printed values observed,
        │                                         not used as identity)
        ▼                                                       ▼
CORRESPONDENCE_CONFIRMED_BY_                  CORRESPONDENCE_CONFIRMED_BY_
SUPPORTED_EVIDENCE                             VALUE_INDEPENDENT_STRUCTURE
        └───────────────────────────┬───────────────────────────┘
                                    ▼
                  existing grid_subject_comparison adapter
                                    ▼
                  unchanged skill_dimension.compare_dimension_pairs
                                    ▼
              existing visual_comparisons / visual_findings store
```

The structural tier is a *mode* of the existing correspondence builder
(`build_grid_correspondence(..., correspondence_mode="value_independent")`), not
a new engine. The default mode is still the accepted `value_agreement` rule, so
every existing caller and every accepted result keeps its meaning.

## 3. The reusable correspondence contract

`bim_engine/correspondence_contract.py` defines one versioned vocabulary shared by
correspondence providers:

| Level | Meaning |
|---|---|
| `documentary_navigation` | A printed reference/callout says where to look. |
| `view_relationship` | A printed detail/section callout resolves to a named view. |
| `region_assembly_relationship` | A source pointer reaches a region/assembly, not one component. |
| `type_level_subject_correspondence` | Two readings describe the same type-level subject. |
| `engineering_property_correspondence` | The readings measure the same property/unit/direction. |
| `physical_instance_correspondence` | The readings are the same physical object. **Never claimed.** |
| `comparison_eligible` | The evidence is strong enough for the existing comparator. |

Every contract separates:

* `identity_inputs` — the independent, value-blind evidence used to establish the
  correspondence;
* `observed_value_inputs` — the values that will be compared.

The builder refuses any overlap. A provider therefore cannot use the compared
property as identity evidence, even accidentally. `physical_instance_supported`
is always `false`; `contract_is_comparison_eligible` fails closed if a payload
claims a physical instance or marks a value as identity evidence.

## 4. The structural grid rule

The structural rule reuses the accepted CORE-Q12 identity, authority, scale,
progression, ambiguity and relationship gates. It removes only the requirement
that the printed span values agree.

A pair is value-independently confirmed only when all of the following hold:

1. both pages have one eligible native grid system with the same display
   orientation, border and axis family;
2. the shared canonical axis labels form one contiguous interval of at least
   three labels (two independent spans) on both pages;
3. every shared consecutive span is a primary confirmed native grid span on both
   pages, with its own printed value matching its own drawn geometry (the existing
   page-scoped CORE-Q10 rule);
4. both pages use the same declared scale cohort;
5. the stored coordinate progression has the same direction on both pages;
6. neither page has an ambiguous/duplicate/unresolved axis reading on the shared
   interval, a page-wide unresolved grid identity, or competing confirmed axis
   families on the same border;
7. both drawing identities, project numbers and disciplines are native, current,
   unambiguous and agree with the relation;
8. an existing shared-section page relationship independently joins the pair and
   carries a genuine shared target page/identifier set.

The printed span values are deliberately **not** in that list. They are recorded
as observed values and handed to the comparator. If two pages agree, the result
is an equality. If they differ, the result is a different-value comparison and
the existing finding lifecycle creates an advisory inquiry, never a confirmed
defect.

A different value with agreeing native spacing is not a structural conflict; it
is exactly the inconsistency the method is meant to expose. If the printed values
agree but the native spacings disagree, the rule fails closed as an internal
geometry inconsistency.

## 5. Authority and failure behaviour

* The subject identity remains the value-independent canonical axis pair +
  orientation. The printed value is never used to select, rank or refuse it.
* The correspondence is type-level (`scope=cross_page_grid_system`). It is not a
  physical grid-line instance and not engineering sign-off.
* A refused candidate is persisted and counted; it is never converted into a
  finding and it keeps engineering coverage partial.
* A different-value comparison is a legitimate engineering result. It does **not**
  make engineering coverage partial, because the analysis completed; it creates an
  advisory inquiry for human review.
* The existing CORE-Q12 confirmed records, accepted comparisons, findings and
  human review are preserved as history.

## 6. What this does and does not generalise

**Supported now:** cross-page grid-system type-level span correspondence through
independent structure, including genuine different-value pairs.

**Not supported by this slice:** plan-to-section or plan-to-detail subject
correspondence, cross-discipline property correspondence, and same-physical-
instance identity. The earlier GENERALIZATION-4E–4G work established that the
real corpora do not yet contain a value-independent same-subject callout with an
admitted source and target subject; inventing one here would weaken the gates.
The contract is reusable by a future provider that does have that evidence.

## 7. Integration points

* `bim_engine/correspondence_contract.py` — new reusable contract.
* `bim_engine/grid_correspondence.py` — additive structural mode.
* `bim_engine/grid_subject_comparison.py` — consumes both confirmed tiers.
* `bim_engine/native_dimension_comparison.py` — version 1.17.0, report fields,
  unchanged comparator and finding lifecycle.
* `bim_engine/review_contract.py` — contract 1.41.0, additive projections.
* `bim_engine/detection.py`, `analysis_coverage.py` — truthful limitations.
* `bim_engine/report_pdf.py`, `review_assistant.py` — truthful presentation.
* `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`
  — additive Results rows and Icelandic labels.

No schema migration, no `INDEX_RULE_VERSION` change, no comparator change, no
provider/OCR/VLM change, no scheduler change, no installer or installed-data
change.
