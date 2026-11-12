# CONSTRUCTION REVIEW-19 — Geometry independence and counterfactual proof

**Status:** source implementation, **uncommitted and unreleased**, **not
independently reviewed**.

This record explains the CR19 geometry-first correction, its exact code path, the
adversarial wrong-value proof and the measured real-collection result.

---

## 1. Root cause, proven from source

`dimension_annotations._candidate_lines()` scores each candidate line with a
value term:

```python
score = (0 if scale_error <= SCALE_AGREEMENT_TOLERANCE else 1000)
      + alignment + abs(item.line - line_coord) + tie_break
```

The selected line, its two termination-anchored boundaries and the extent that
the subject builder consumes therefore depend on the printed number. CR18's
`_selection_geometry_stable()` records that dependency and refuses to promote the
extent to a value-independent subject. That is safe, but it does not fix the
selection.

The relevant path is:

```
printed quantity
  -> local view/scale assignment
  -> candidate line groups within the text window
  -> score (contains value agreement)
  -> selected line
  -> termination-anchored boundaries
  -> feature-span subject
  -> stage D/E evidence
  -> comparison admission
```

CR19 inserts a **separate, value-free correspondence** between the text layout
and the candidate extent. The original value-validated selection remains
recorded; the independent correspondence is used only when it is decisive.

---

## 2. Operation A — geometric correspondence (value-free)

Implemented in `bim_engine/dimension_annotations.py`:

* `_reading_side_vector(span)`
* `_reading_side_gap(span, candidate)`
* `_candidate_alignment(span, candidate)`
* `_geometry_first_correspondence(span, candidates, max_gap)`
* `_value_independent_boundaries(candidate)`
* `_geometry_first_candidate(candidate, printed_value, scales)`

The cue uses **only**:

1. the text bbox and reading direction;
2. the candidate line group and its drawn extent;
3. the candidate's two real terminations;
4. the termination anchors (extension-line/tick coordinates);
5. the dimension-line stroke geometry.

It does not use the printed value, the value-derived scale error, the
value-preferred line, the view scale score or the subject value.

### Qualification rule

A candidate is eligible only when:

* it has exactly two terminations;
* its own reconstruction is stable (one extent for its line group);
* the text centre lies inside the measured extent;
* the extent midpoint lies under the printed text box;
* the candidate line is on the text's reading/baseline side at a close placement
  gap;
* it is the unique nearest candidate by text-centre-to-extent-midpoint
  alignment, and beats every competing **different** extent by a clear margin.

Thresholds (also persisted in evidence):

| Threshold | Value |
|---|---|
| maximum alignment | `max(2.5 pt, 0.5 × text extent + 1 pt)` |
| minimum alignment margin over a different extent | `max(3.5 pt, 0.35 × text size)` |
| reading-side gap range | `-1.0 … max(5.0, 2.4 × text size)` pt |
| containment tolerance | `max(1.0, 0.5 × text size)` pt |

If the test fails, `geometry_first.status = "not_qualified"` with an explicit
reason and the annotation keeps the CR18 behaviour.

### Independent extent

When qualified, the measured extent is rebuilt from the two termination anchors:

* both anchors must be real and distinct;
* the anchored span may not exceed the drawn stroke span;
* the anchor span is used even when the printed value disagrees;
* the printed value is then used **only** to compute the corroboration verdict.

This is the Operation A / Operation B separation. A value change cannot move the
anchor-derived extent.

### Persisted evidence

`candidate_selection` now contains:

```json
{
  "basis": "geometry_first_correspondence | value_validated_competing_extent | ...",
  "value_validated_basis": "...",
  "geometry_stable": false,
  "geometry_first_applied": true,
  "subject_geometry_qualified": true,
  "geometry_first": {
    "correspondence_version": "1.0.0",
    "status": "qualified",
    "value_used": false,
    "printed_value_used_for_selection": false,
    "reading_side_vector": [0, 1],
    "winner": {"dimension_line": 500.0, "boundaries": [200.0, 256.7]},
    "runner_up": {...},
    "alignment_error_pt": 0.02,
    "alignment_margin_pt": 21.2,
    "reading_side_gap_pt": 2.5,
    "thresholds": {...}
  },
  "value_preferred_line": ...,
  "selected_line": ...
}
```

`measurement_corroboration` records the Operation B result:

```json
{
  "status": "corroborated | contradicted | no_declared_scale | not_independently_established",
  "measured_span_mm": 1000.0,
  "printed_value_mm": 1300.0,
  "relative_error_ratio": 0.230769,
  "tolerance_ratio": 0.02,
  "printed_value_used_for_measurement": false,
  "independent_extent_source": "termination_anchor_geometry"
}
```

---

## 3. Operation B — numeric corroboration and contradiction

`measurement_subject.feature_span_subject()` now admits a subject when either:

* the CR18 `geometry_stable` flag is true; or
* `geometry_first_applied` is true and `subject_geometry_qualified` is true.

A contradictory printed value does **not** delete the subject. The subject
identity remains the value-free geometric identifier; the annotation status
becomes `ambiguous` (the value is not corroborated) and the corroboration record
says `contradicted`.

`dimension_subject_binding.build_subject_evidence()` receives
`geometry_first_qualified`. Stage D is qualified when the geometry is native,
both termination anchors exist and bound the recorded span, a declared
denominator exists, and either the value agrees **or** the geometry-first cue is
qualified. This removes the previous conflation of "measurement established"
with "printed value agrees".

The disagreement is an **advisory evidence state**, not a confirmed defect. No
visual comparison or finding is created from it.

---

## 4. Adversarial wrong-value proof (production pipeline)

`tests/test_construction_review_19_geometry_first.py` builds real PDFs and runs
the production `extract -> index -> detect` path. The central cases:

| Case | Geometry | Printed value | Result |
|---|---|---|---|
| parallel lines 1000 / 1300 mm, label centred on 1000 | unchanged | `1000` | selected 1000, subject admitted, corroborated |
| same geometry | unchanged | `1010` | selected 1000, same subject, corroborated (within 2 %) |
| same geometry | unchanged | `700` | selected 1000, same subject, status ambiguous, `contradicted` |
| same geometry | unchanged | `1300` | selected 1000, same subject, `contradicted`; value-validated alternative preserved |
| stacked parallel string (1000/1300/900) | unchanged | `1000` vs `900` | same middle line and same subject for both |
| two equal-length unrelated features | unchanged | `1000` | cue keeps the line under the text, not the equal-length line elsewhere |
| missing termination | unchanged | `1000` | no admitted subject |
| imperial `3' - 3 3/8"` | same metric geometry | ≈1000 mm | same selected line and subject |
| `/Rotate 90` page | same stored geometry | `1000` | same selected line and subject; cue runs in the stored frame |

The overlapping-stroke fixture from CR18 (one line coordinate with two viable
extents) remains refused, because no candidate is reconstruction-stable.

The core invariant is asserted directly:

```python
assert selection_a["selected_line"] == selection_b["selected_line"]
assert selection_a["selected_boundaries"] == selection_b["selected_boundaries"]
assert subject_a["identifier"] == subject_b["identifier"]
assert corroboration_a["status"] == "corroborated"
assert corroboration_b["status"] == "contradicted"
```

A printed-value change therefore cannot silently switch a qualified geometric
subject.

---

## 5. Real-collection A/B (WCU, 49 pages)

Both runs used the same source bytes and the same production pipeline
(`extract -> index -> detect --native-dimension-comparison`). The CR18 baseline
was the preserved CR18 run; the CR19 run used the corrected source.

### Annotation preservation

| Measure | CR18 | CR19 |
|---|---|---|
| annotations | 1,073 | 1,073 |
| supported | 244 | 244 |
| ambiguous | 331 | 331 |
| observed | 346 | 346 |
| refused | 151 | 151 |
| partial | 1 | 1 |
| annotation identities common | — | 1,073 / 1,073 |
| rows with changed line/boundaries/status | — | **9** (3 line switches, 6 termination-anchor refinements) |

The 9 changed rows are the intended geometry-first cases, not a general
re-selection. All other 1,064 annotations are row-identical.

### Subject recovery

| Measure | CR18 | CR19 |
|---|---|---|
| admitted measurement subjects | 111 | **129** |
| withheld candidates | 94 | 84 |
| withheld as `annotation_geometry_selection_value_dependent` | 26 | **8** |
| admitted subjects lost | — | **0** |
| new admitted subjects | — | **18** |
| new subjects with corroborated value | — | 16 |
| new subjects with a recorded contradiction | — | 2 |

The 18 recovered subjects are not a count of “more admissions”: every one has
`geometry_first_applied = true`, a stable candidate, two termination anchors and
a decisive layout margin. The 8 remaining value-dependent candidates are kept
withheld because the cue is not decisive (small margin, unstable reconstruction,
competing scale-consistent spans or missing feature lines).

### CR17 / CR18 / CR19 comparison

| Measure | CR17 | CR18 | CR19 |
|---|---|---|---|
| admitted feature-span subjects | 132 | 111 | **129** |
| withheld candidates | 72 | 94 | 84 |
| withheld as value-dependent | not separately classified | 26 | **8** |
| change from the previous accepted set | — | **−21** (132 → 111) | **+18, 0 lost** |
| newly recovered | — | 0 | **18** |
| recovered with corroborated value | — | 0 | 16 |
| recovered with a recorded contradiction | — | 0 | 2 |
| adjudication | value-dependent cases not yet separated | 0 false among admitted; value-dependent cases withheld | 0 lost; 18 cue-qualified; 2 carry recorded contradictions |
| 244 supported annotations | unchanged | unchanged | unchanged |
| real R-J1 chains | 8 completed (reported) | 8 qualified, “5 clean” wording | 8 qualified / 8 exact |

CR17's broader admission is not treated as a target. Its value-dependent subset is
the risk CR18 removed. CR19 recovers only the subset where the layout cue is
decisive. The remaining 8 value-dependent candidates are an explicit refusal, not
a coverage success.

### Switched cases

Only 3 applied cases changed the selected line relative to the value-preferred
line:

* `3' - 5 1/2"` (vertical, page 30)
* `70` (horizontal, page 17)
* `5' - 0"` (vertical, page 28)

All three remain **withheld** at the feature-line or stage-D gate; no subject was
created from a switched line. The cue is conservative.

### Contradictions observed

Nine applied annotations have a value/geometry disagreement at the declared
scale. Two of the 18 recovered subjects carry such a disagreement:

* `2'-0"` page 28: measured 648.2 mm vs printed 609.6 mm at 1:24 (6.3 %);
* `1"` page 24: measured 50.8 mm vs printed 25.4 mm at 1:8.

Both were visually inspected on rendered crops. The label sits directly above
its own line; the cue did not jump to an unrelated line. The disagreement may be
a wrong local scale or a wrong printed value; the system records both and does
not claim a confirmed construction defect.

---

## 6. What this does and does not establish

**Established**

* a qualified subject is invariant under a printed-value change;
* a contradiction is detected and recorded without switching the subject;
* 18 previously withheld real subjects are recovered with 0 lost;
* the existing annotation status counts are unchanged.

**Not established**

* a general solution to every parallel-line ambiguity; 8 real candidates remain
  withheld;
* building-element or physical-instance identity from a generic feature span;
* cross-page or cross-discipline correspondence for the recovered spans;
* that a value/geometry disagreement is a design defect.

---

## 7. Version changes

| Constant | Before | After |
|---|---|---|
| `GEOMETRY_CORRESPONDENCE_VERSION` | — | **1.0.0** |
| `DIMENSION_ANNOTATION_VERSION` | 2.19.0 | **2.20.0** |
| `INDEX_RULE_VERSION` | 2.9.16 | **2.9.17** |
| `FEATURE_SPAN_SUBJECT_VERSION` | 1.1.0 | **1.2.0** |
| `MEASUREMENT_SUBJECT_VERSION` | 1.2.0 | **1.3.0** |
| `COVERAGE_VERSION` | 1.19.0 | **1.20.0** |
| `CONTRACT_VERSION` | 1.51.0 | **1.52.0** |
| `REPORT_VERSION` | 1.5.26 | **1.5.27** |
| `RULE_SET_VERSION` | 3.11.0 | 3.11.0 (unchanged) |
| schema | v18 | v18 (unchanged) |
