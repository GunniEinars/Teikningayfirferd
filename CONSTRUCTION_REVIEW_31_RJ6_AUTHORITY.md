# CONSTRUCTION REVIEW-31 — R-J6 identity authority correction

**State:** implemented in source, uncommitted, unreleased, not independently
reviewed. `LEVEL_CONSISTENCY_VERSION` 1.1.0.

## Problem established by CR30-R1

R-J6 paired `GK` finished-floor levels by their ascending rank inside a drawing
series. That is a numerical rank correlation, not an independently identified
storey. The provenance `printed_value_used_for_identity=false` was misleading
because the ordering of the printed values is what assigns the rank. R-J6 also
did not require the same project number, so two unrelated projects sharing a
series number could produce a level finding.

## Correction

- `extract_level_sets` attaches a resolved project identity to every page.
  **Native** (or a single-native-project inheritance) `project_number` is the
  only authority. Filename/OCR/fused/unrecorded origins, ambiguous values and
  implausible two-letter values fail closed.
- A run with exactly one plausible native project number may let a page with no
  project field inherit that project. A run with two plausible project numbers
  never merges them; pages are refused with `project_identity_mismatch` or
  `project_identity_unresolved`.
- Every comparison records:
  `independent_storey_identity=false`, `geometrically_identified_level=false`,
  `rank_correlated=true`, `corroborated_correspondence=true`,
  `correspondence_proven=false`,
  `identity_tier=numerically_rank_correlated_level`,
  `printed_value_order_used_for_rank=true`.
- Icelandic wording no longer says “same storey”. It says “GK level in the same
  rank within the level set”, explicitly a rank correlation, not an independent
  storey identity or revision order.
- A bounded signature-level compatible-subgroup pass recovers two pages that are
  mutually compatible but neither matches the modal reference. It is capped
  (16 signatures / 8 comparisons) and still requires the full corroboration gate;
  it is never an all-pairs match.

## Real SET-C result (`case-USK23070155`)

| Metric | Result |
|---|---|
| Pages with level sets | 8 |
| Completed checks | 4 (3 consistent, 1 different) |
| Preserved advisory | `13-09 GK +40,27` vs `13-07 GK +40,25`, −20 mm |
| Recovered subgroup | `13-05` vs `13-10`, identical 3-level set, consistent |
| Project authority | `single_native_project_in_run` (23022) |
| Identity tier | `numerically_rank_correlated_level` |
| Independent storey identity | false |
| Correspondence proven | false |

The 20 mm inquiry remains advisory; no chronology or physical-instance identity
is claimed and no engineer sign-off is implied.

## Adversarial coverage

`tests/test_construction_review_30_level_consistency.py` covers different
projects with the same series and identical levels, missing project authority,
changed level order, duplicate levels, changed datum, competing contexts, the
compatible subgroup and the identity-honesty fields. No cross-project finding is
possible.

## Limits

- The rank is still value-order dependent; it is now labelled as such.
- A project omitted from a page is inherited only when the whole run has one
  plausible native project number.
- Set-B was not re-run (source absent); its preserved 18-comparison baseline is
  untouched.
