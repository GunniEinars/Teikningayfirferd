# CONSTRUCTION REVIEW-22 — CORRESPONDENCE AUTHORITY

Date: 2026-11-10

## 1. The authority CR22 reuses

The V2 integration does not introduce a new correspondence rule. It reuses two
existing, independently established authorities:

1. **Stored page relationships** (`cross_drawing.build_cross_drawing_graph`):
   resolved drawing references and shared element marks. The router's existing
   subject gate still requires a shared admitted element/property/direction slot
   on both pages.
2. **Shared section/detail sibling relation**
   (`native_dimension_comparison.shared_section_context_pairs`): two pages of one
   plan that call out the same section/detail sheet, under the existing page
   context checks (distinct printed identity, known discipline/project, source
   verified, non-ambiguous project, one common shared target).

The second relation is now exposed as a public read-only wrapper. The V1
comparison and the V2 planner consume the same function; there is no second
implementation and no second evidence store.

## 2. What admits a V2 type-level comparison

For the shared-section sibling path, all of the following must hold:

- both pages are in the same run and have verified page context;
- both pages carry the **same** admitted general printed-dimension annotation
  subject: normalized element identifier, property (`marked_element_extent` or
  `member_transverse_extent`), and direction;
- the subject came from the existing general-annotation adapter, which already
  requires a supported annotation, a real dimension line, two terminations, an
  agreeing declared scale, and a conservative printed-mark association;
- the pair is the shared-section sibling relation, not page proximity;
- when a printed value changes, the change does not remove the subject: the pair
  is admitted from the subject/pair evidence, then the comparator observes the
  different values.

For the stored-relationship path, the existing rules are unchanged: the graph
edge establishes eligibility, and the router's shared-subject gate requires an
admitted subject/property/direction on both endpoints. A mark-only relationship
keeps its existing subject allow-list.

The printed value is never used to:

- select a page pair;
- select a subject;
- establish correspondence;
- decide that two pages describe the same component or view.

## 3. Scope and instance honesty

Every V2 comparison produced by this path records:

- `scope=type_level`;
- `pipeline=v2_deterministic` (the existing V2 comparison kind);
- native evidence basis and the existing evidence-dependency snapshot;
- no physical-instance identity, no cross-view relationship, no
  `revision_change`, and no claim that the two drawings depict one object.

The equal cases are **type-level agreements**, not proof that two physical
elements were constructed identically. The V1 canonical record remains the
operator-facing claim; the V2 row is provenance for the same value-specific
claim.

## 4. Project, revision and source authority

- The run is one project/source collection. The planner does not admit a page
  from another run.
- The V2 source evidence is the persisted canonical evidence; the drawing model
  does not re-open a PDF.
- The existing source-freshness and evidence-dependency rules remain
  authoritative: a stale/annotation-incompatible page makes the claim stale in
  the review contract, and re-indexing alone does not reactivate it.
- No revision chronology is invented. Cross-revision admission remains owned by
  CORE 3B; CR22 does not extend it.

## 5. Refusals are explicit and preserve coverage

The shared-section path refuses rather than guesses when:

- only one page carries the subject;
- the subjects differ in element, property or direction;
- the pair is not in the independently derived shared-section relation;
- the relation cannot be derived (the helper returns `{}` on failure);
- the router's subject gate finds no shared subject.

A refusal is not converted into a comparison and is not described as “checked,
no issue”. The general page-scope questions and the existing evidence-gap
questions remain in the V2 coverage record. On the 44-sheet run the V2 pass still
reports `engineering_complete=false` with 89 unresolved mandatory questions;
that is the truthful state, even though 13 type-level checks completed.

## 6. Controlled adversarial controls

`tests/test_construction_review_22_v2_integration.py` proves:

| Control | Outcome |
|---|---|
| Equal values, same subject, related pages | 1 equal type-level comparison |
| Changed value, same subject, related pages | 1 `different_comparable` comparison + 1 advisory candidate; subject survives the value change |
| Equal values, different marks | 0 shared subject; no pair requirement |
| Equal values, no relationship, no shared-section relation | no pair requirement (equal values alone never create correspondence) |
| Shared-section relation with same subject | admitted with exactly the shared subject slots |
| Shared-section relation with different marks | `{}`; no comparison |
| V2 equal row plus V1 equal row | one canonical claim; V2 row retained as duplicate provenance |

No test asserts an eligible V2 subject that the source does not support.

## 7. Limits

- The shared-section relation is a **page-level** relationship. It does not
  establish that the two sibling plan quadrants depict the same view instance.
  The V2 claim is deliberately type-level.
- A shared general note with the same value but a different subject is not a
  correspondence and is refused.
- The `native_tagged_dimension_chain` policy remains high-authority; a tagged
  chain alone is not promoted to an independently corroborated V2 finding.
- No real different-value cross-section pair exists in the available evidence.
  The different-value proof is controlled/synthetic.
