# ADAPTIVE ENGINE-2A — Generalized Engineering Subject Identity

Design record for one bounded, production-integrated improvement to
value-independent engineering subject identity in Teikningayfirferð.

## 1. Problem statement

The repo already reconstructs printed dimensions, measured geometric spans,
view-local scale, element marks, structural profiles, leader-connected component
designations, view references and grid axes. The broadly admitted *semantic*
subject route is still object-centric: the strongest general route requires a
closed native footprint whose opposite edges are the measured boundaries.

Many real engineering dimensions measure a relationship that has no closed
object: a distance between two identified grid lines is the canonical example.
The dimension is real, the scale is declared, the two axes are printed and
natively drawn, and the grid-line separation reproduces the printed value — yet
the existing stage-E subject path sees no closed footprint and withholds a
semantic identity.

ADAPTIVE ENGINE-2A adds the smallest reusable representation that fixes that
gap without changing the comparator, finding admission or the A–G stage model.

## 2. Scope and non-goals

In scope:

- one reusable, explicit **measurement-subject** representation;
- one fully justified non-rectangular subject class: a native **grid-axis span**
  between two identified printed axes;
- value-independent identity and explicit engineering property meaning;
- production execution through extraction, indexing, subject qualification,
  persistence, review contract, Results coverage, both PDF reports and the
  deterministic assistant;
- explicit refusal/withholding evidence and coverage reporting;
- extension points for later classes (face-to-face, opening extent, member-axis
  separation, level datum, view overall extent).

Out of scope:

- any new comparison family, comparator, finding route or review table;
- any change to grid-axis classification or grid-correspondence authority;
- any change to V1/V2 orchestration, the scheduler, schema, provider, OCR or
  VLM paths;
- any physical-instance identity or cross-drawing subject identity;
- any change to installed data, MAIN/PILOT distributions, the USB or release
  artifacts.

## 3. Evidence concepts kept separate

The implementation deliberately keeps six different things separate:

1. **Qualified measured geometric span** — stage D. A real measured span exists
   under a declared scale. It is not yet a semantic property.
2. **Qualified semantic engineering property** — stage E. A value-independent
   subject identity and property meaning are bound to that span.
3. **Uniquely identified physical component** — not established here. A
   type-level subject is not a physical instance.
4. **Type-level engineering subject** — the level of this slice. A grid-axis pair
   is a type-level relationship; two axes with the same label on another sheet are
   not proven to be the same physical grid line.
5. **Cross-view or cross-drawing relationship** — not established here. The
   existing view-reference and grid-correspondence projections remain read-only
   evidence, not comparison authority.
6. **Admitted engineering comparison** — stage G. No grid-axis subject produces a
   comparison in this slice.

A shared value never creates a relationship. Geometric coincidence is not
semantic equivalence. A page-scoped axis-pair identity is not promoted to a
physical grid line or to another drawing.

## 4. Why grid-axis spans are the first class

The repo already has a read-only native grid-axis classifier
(`bim_engine/grid_axes.py`, CORE-Q10) that independently requires:

- two printed axis labels on one border;
- one unique long native grid line per label;
- a dimension line crossing both native lines;
- explicit view-local mm scale agreement;
- the grid-line separation reproducing the printed value within 0.1 %.

It explicitly classifies shorter readings as `inset_or_face_dimension`, longer
readings as insufficient scale, competing labels as ambiguous identity and
competing geometry as ambiguous. It creates no comparison and no finding.

That is sufficient independent evidence for a *subject* because the axis pair,
not the printed value, is the identity. It is **not** sufficient for a
comparison: cross-page grid identity is `not_established`, and CORE-Q12
correspondence is explicitly read-only.

## 5. Reusable measurement-subject representation

`bim_engine/measurement_subject.py` builds a JSON payload with this shape:

```text
measurement_subject_version
subject_class              "grid_axis_span"
identifier                 "GRID:<H|V>:<axis-a>-<axis-b>"
type_label
property                   "grid_span_length"
property_meaning
direction                  horizontal | vertical
orientation                displayed H/V
stored_orientation
identity_scope             "page_grid_axis_pair"
identity_key               deterministic, value-free
value_independent          true
value_used_for_identity    false
source                     "native_grid_axis_classification"
authority                  "subject_evidence_not_comparison"
classification_authority
classification_version
admission                  admitted | withheld
status                     classifier status
role                       primary | duplicate
scope                      page
grid_system_id             page-scoped
grid_system_scope
cross_page_identity        "not_established"
refusal_reason
evidence                   axes, native lines, boundaries, scale, coordinates,
                           page rotation, coordinate frame, view key, documentary
                           printed value, classifier reasons
competing_candidates
comparison                 admitted=false, authority not_established, reason
```

The representation is intentionally class-extensible: a later class adds a new
`subject_class` and its own identity rule while reusing the same admission,
evidence, refusal and coverage payload. No parallel evidence store is introduced.

## 6. Identity rule

For `grid_axis_span` the deterministic identity key is a stable hash of:

- representation version;
- subject class;
- page uid;
- page-scoped grid-system id;
- displayed orientation;
- border edge;
- axis families;
- the two canonical axis labels, sorted.

The printed value, text position and annotation key are **absent**. Therefore:

- two equal values on different axis pairs are two subjects;
- the same axis pair with a different printed value is the same subject identity,
  and the geometry-confirmed reading is admitted while the conflicting reading is
  withheld;
- a duplicate chain-level reading of the same pair shares the same identity.

## 7. Admission and refusal gates

A grid classification becomes an admitted subject only when:

- the classifier status is `grid_axis_span_confirmed`;
- both axes are confirmed with unique native grid lines;
- the role is `primary` or `duplicate`;
- the scale denominator is explicit and scale agreement is true;
- the value is native (`non_native_value` is refused);
- the unit is `mm`;
- a native grid-line span is recorded.

Then the existing A–G model applies unchanged:

- stage D must be qualified by the existing measured-span rule;
- stage E is admitted only when a value-independent subject exists;
- stage F remains withheld;
- stage G remains false.

A confirmed grid classification whose annotation does not reach stage D is
preserved as **withheld** with the exact reason. An inset/face, ambiguous-axis,
ambiguous-geometry, insufficient-scale or unresolved-family classification is
also preserved as withheld evidence. A non-grid or non-native value produces no
grid subject at all.

If an existing element subject already owns the annotation, the existing subject
is preserved and the grid classification is recorded as
`withheld_competing_explicit_subject`. The two classes describe different
engineering properties; neither is silently promoted over the other.

## 8. A–G semantics preserved

- A–D: unchanged code paths and thresholds.
- E: additively admits the new subject class only when D is already qualified.
- F: explicitly withheld with
  `withheld_grid_axis_cross_page_identity_not_established`.
- G: false. The payload records the missing comparison authority instead of
  inventing a comparison.

No historical row is rewritten. Existing indexes are re-queued by the version
bump so the new evidence is rebuilt under the current rule; old runs retain their
old evidence and are not reinterpreted retroactively.

## 9. Production integration

```text
extract
  -> index page
     -> annotation reconstruction (unchanged)
     -> persist annotations
     -> read-only grid classification over persisted rows (geometry reused)
     -> build measurement-subject candidates
     -> re-run the existing A–G builder with the candidate
     -> persist enriched annotation evidence (same rows)
  -> detect (unchanged rules and comparator)
  -> review contract (additive measurement_subject_coverage)
  -> Results coverage rows and limitations
  -> management/detailed PDF coverage text
  -> deterministic assistant overview / why-not-compared wording
```

The grid classifier is read-only and receives the already-decoded page geometry,
so geometry is still decoded once per indexed page. An unexpected classifier
error withholds the additive subject and is counted; it does not fail extraction,
indexing or any existing rule.

## 10. Safety invariants

- The comparator, V1/V2 orchestration, skills, schema v18, provider, OCR and VLM
  paths are unchanged.
- No comparison or finding is written by the new subject class.
- No installed database, MAIN/PILOT distribution, USB or release artifact is
  touched.
- The printed value never selects or ranks a subject.
- Equal values never create a relationship.
- A grid subject is page-scoped and type-level.
- A competing explicit subject is preserved; the grid candidate is withheld.
- A failed or unavailable classification never fabricates a subject.

## 11. Extension points

A later authorized slice could add a new class by:

1. defining a value-independent identity rule from existing native evidence;
2. adding its admission/refusal evidence to the same payload;
3. deciding explicitly whether the existing comparison contracts can consume it;
4. if not, preserving it as qualified subject evidence and naming the missing
   comparison authority.

Candidate classes remain face-to-face distance, opening extent, member-axis
separation, level datum and view overall extent. None is implemented here.

## 12. Versions

- `MEASUREMENT_SUBJECT_VERSION` 1.0.0 (new)
- `DIMENSION_ANNOTATION_VERSION` 2.14.0 → 2.15.0
- `INDEX_RULE_VERSION` 2.9.10 → 2.9.11
- `SUBJECT_BINDING_VERSION` 1.3.0 → 1.4.0
- `EVIDENCE_STAGE_VERSION` 1.3.0 → 1.4.0
- `COVERAGE_VERSION` 1.9.0 → 1.10.0
- `CONTRACT_VERSION` 1.38.0 → 1.39.0
- `REPORT_VERSION` 1.5.12 → 1.5.13
- `ASSISTANT_VERSION` 1.3.0 → 1.3.1
- `GRID_AXIS_CLASSIFICATION_VERSION`, `RULE_SET_VERSION`, schema v18 and the
  native comparison version are unchanged.
