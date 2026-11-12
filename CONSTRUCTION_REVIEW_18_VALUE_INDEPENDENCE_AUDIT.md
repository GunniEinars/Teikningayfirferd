# CONSTRUCTION REVIEW-18 — Value-Independence Audit

**Status:** correction implemented in source, verified at runtime and on real
data; not independently reviewed.
**Scope:** `bim_engine/dimension_annotations.py`,
`bim_engine/measurement_subject.py`, `bim_engine/report_pdf.py` and the current
version constants only.

---

## 1. Question

CR17 persisted a `feature_span` identity that does not contain the printed
measurement value. The implementer disclosed that the **upstream candidate line
remains value-influenced**. CR18 must decide whether the same drawn geometry and
the same printed dimension can produce a different subject when only the printed
number changes, and if so, correct the earliest proven dependency.

`printed_value_used_for_chain_identity=false` is not, by itself, evidence of
end-to-end value independence.

---

## 2. Actual end-to-end dataflow (proven from source)

1. **Printed quantity** — `parse_linear_quantity` (`engineering_quantity.py`).
2. **Unit authority** — normalised mm, original text/unit/precision retained.
3. **View and scale** — `drawing_views` + `scale_convention`; local declarations
   become `_ScaleAssignment` / declared scales.
4. **Dimension candidate generation** — `_candidate_lines` builds vertical and
   horizontal line groups from native segments and per-group reconstructions
   (`line_segment`, `broken_line`).
5. **Candidate ranking** — the score is
   `(0.0 if error <= SCALE_AGREEMENT_TOLERANCE else 1000.0) + alignment + abs(coord - line_coord)`,
   where `error = _scale_error(drawn_span, printed_value, scales)`. **The printed
   value is part of the ranking.**
6. **Candidate selection** — `candidates.sort(...)`; `best = candidates[0]`.
   A same-chain text-placement tie-break only operates inside
   `item.scale_agrees` candidates.
7. **Termination/endpoint selection** — `_termination` finds extension lines and
   ticks; `_termination_corroborated_boundaries` replaces the stroke span **only
   when the stroke span disagrees with the printed value** and the
   termination-bounded span then agrees with it.
8. **Stage-D measurement admission** — `_status_for` requires two terminations
   and scale agreement; otherwise `ambiguous`/`partial`/`refused`.
9. **Stage-E subject binding** — `subjects_from_feature_page` calls
   `feature_span_subject` for supported, linear, unassociated dimensions.
10. **Feature runs** — `_feature_runs` / `_boundary_feature` select native lines
    perpendicular to the dimension line at each boundary; 1.0 pt coordinate
    tolerance, 6 pt merge gap, ≥20 pt length, ≤60 pt reach.
11. **Identity** — `(page, view, orientation, boundaries, feature extents, scale)`;
    the printed value and text position are absent.
12. **Downstream** — no comparison or finding is written from a feature span;
    coverage/report/assistant project it as a generic geometric spacing.

**Exact value dependencies proven:** steps 5, 6 and 7. Step 11 is genuinely
value-blind, but it consumes boundaries that may have been chosen at steps 5–7.

---

## 3. Counterfactual fixtures (production pipeline)

Fixtures are materialised with PyMuPDF and driven through the real
`extract → index` path (`tests/_pdf_fixture.run_pdf_run`). The drawing, view,
scale, line geometry and text placement are identical; only the printed number
changes.

| Fixture | Result before CR18 | Result after CR18 |
|---|---|---|
| Two parallel dimension lines (1000 and 1300 mm at 1:50), label on the 1000 line; value `1000` | line 1000 selected, supported, feature subject admitted | line 1000 selected, supported, geometry stable, subject admitted |
| Same fixture; value `1300` | **line 1300 selected**, supported, feature subject admitted | **same selection evidence, no value-independent subject is claimed** (see below) |
| Two overlapping collinear extents on one line; value `1000` vs `1300` | value selects the extent, subject admitted | value still selects the annotation extent, `geometry_stable=false`, subject **withheld** |
| One plausible line | subject admitted | unchanged |

The decisive observation is the second row: changing only the number moved the
measured geometry to another nearby line. The final identity was value-blind,
but the subject was not.

---

## 4. Real data: WCU 49-sheet collection

A byte-identical source, configuration and environment A/B was run twice:
once with the CR17 qualification behaviour and once with the CR18 behaviour
(`snapshots/construction_review_18/value-independence-ab.json`).

| Observation | CR17 | CR18 |
|---|---|---|
| Dimension annotations | 1,073 | 1,073 |
| Supported annotations | 244 | 244 |
| Annotation line/boundary changes | — | **0** |
| Admitted feature-span subjects | 132 | **111** |
| Withheld feature-span subjects | 72 | **94** |
| Withheld as value-dependent | 0 | **26** |
| Annotations with an engineering subject | 171 (39 + 132) | **150 (39 + 111)** |
| Comparisons / findings (index-only A/B) | 0 / 0 | 0 / 0 |
| Findings after detection | 3 documentary | **3 documentary (R-D1 1, R-E1 1, R-E2 1)** |

The reduction is not a false refusal of a dimension: every annotation keeps the
same line, boundaries, status and value. The reduction is the removal of
**subjects whose measured extent was chosen among plausible alternatives by the
printed value**.

A sample of the changed rows was rendered from the real PDFs and inspected:
the competing lines are real dimension lines with two terminations, measuring
different extents. Withholding the value-independent claim is correct.

---

## 5. Why a placement-first selection fix was rejected

A first implementation made text placement outrank the scale-agreement score
when one line was closer to the text by more than 2 pt. That fixed the
synthetic counterfactual but produced **five false refusals and one shifted
support** on the real WCU set. Real producers often place text 3–16 pt from its
own line while an unrelated line lies 1–13 pt away on the other side (or the
label sits in the gap of a broken line). Text proximity alone is not a reliable
independent subject cue, and geometry-only selection loses legitimately
value-validated dimensions.

The implementation was revised. The annotation association remains the
established value-validated association. CR18 corrects the **subject claim**:
an extent that two plausible lines could produce is not described as
value-independent.

---

## 6. Implemented correction

### 6.1 Annotation evidence

`dimension_annotations.py` now persists, for every annotation:

```json
"candidate_selection": {
  "basis": "single_plausible_line | identical_plausible_extent | value_validated_competing_extent",
  "geometry_stable": true/false,
  "plausible_geometry_count": N,
  "plausible_extents": [{"dimension_line": ..., "boundaries": [...],
                          "reconstruction": ..., "reconstruction_stable": ...}],
  "value_preferred_line": ..., "value_preferred_boundaries": [...],
  "selected_line": ..., "selected_boundaries": [...],
  "candidate_count": N
}
```

A candidate is **plausible** when it has real termination geometry at both
boundaries (it could become the supported line under some printed value and a
declared scale). `geometry_stable` is true only when all plausible candidates
measure the same extent and each candidate's own reconstruction was unambiguous.
Within one line group, two viable extents (for example overlapping collinear
strokes) mark `geometry_selection_stable=false`.

### 6.2 Subject admission

`measurement_subject.py` refuses a feature-span subject when
`candidate_selection.geometry_stable` is false:

```text
admission = "withheld"
admission_reason = "annotation_geometry_selection_value_dependent"
identifier = null
```

The refused payload retains the measured boundaries and the annotation
selection evidence so a reviewer can see exactly why.

### 6.3 Report and coverage truth

- Results coverage already reports the withheld reasons; the new reason appears
  automatically.
- `REPORT_VERSION` 1.5.26 adds an explicit feature-span/withheld paragraph to
  both PDF kinds: feature spans are geometric spacings, not building elements,
  and value-dependent subjects are withheld.
- No comparator, finding, schema, planner or provider path changed.

### 6.4 Versions

- `DIMENSION_ANNOTATION_VERSION` 2.18.0 → **2.19.0**
- `INDEX_RULE_VERSION` 2.9.15 → **2.9.16** (existing indexes re-queue)
- `FEATURE_SPAN_SUBJECT_VERSION` 1.0.0 → **1.1.0**
- `MEASUREMENT_SUBJECT_VERSION` 1.1.0 → **1.2.0**
- `REPORT_VERSION` 1.5.25 → **1.5.26**
- schema 18, `CONTRACT_VERSION` 1.51.0, `COVERAGE_VERSION` 1.19.0,
  `RULE_SET_VERSION` 3.11.0 and the assistant version are unchanged.

---

## 7. Remaining risks and limitations (not hidden)

- The **annotation's** measured line and boundaries may still be chosen by the
  value. That is the established value-validated association behaviour of the
  dimension producer, not a claim of value-independent subject identity.
- Downstream consumers that use annotation boundaries (R-J1 chains, R-I1
  duplicate extents, R-J2–R-J4 geometry) are not changed. Their own identity
  rules are independent of the value; CR18 does not claim they are
  value-independent subjects.
- A feature-span subject can still be wrong if the source has a single
  plausible line but the value-validated line is not the intended one. CR18
  cannot resolve that without new source evidence; it is recorded as a
  limitation.
- No lower-authority "value contradiction" finding was added. The refusal is
  recorded in annotation evidence and coverage, not as a design defect.
