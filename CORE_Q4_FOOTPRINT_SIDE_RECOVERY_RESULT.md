# CORE-Q4 — Deterministic Footprint-Side Recovery

**Status:** implemented in source, locally checkpointed, unreleased, not pushed
and not independently reviewed.

**Scope:** one bounded geometry-candidate correction in
`SpatialIndex.rectangles_with_axis_bounds`. No schema, comparator, reporting,
provider, OCR-model, VLM, desktop, installer or installed-data change.

---

## A. Source baseline

| Item | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Start HEAD | `476497c577cad385d9536bddca88dee4bfddf202` |
| Start tree | `47b6f9df952c6a4980c9eb5d92cb9a7a2b73413b` |
| Working tree at start | clean |
| `DIMENSION_ANNOTATION_VERSION` before | `2.9.0` |
| `INDEX_RULE_VERSION` before | `2.7.3` |
| `SPATIAL_GEOMETRY_VERSION` before | `2.0.0` |

The CORE-Q3 reference run (`run-20261101-091855-e8ae5320`, rule 2.7.3) is the
controlled before image: 44 pages, 2 983 annotations, 1 602 supported, 53
subjects (20 member-profile, 32 printed-mark, 1 view-heading), 13 equal
comparisons, 0 different, 0 findings, 4 OCR pages. Its 44 source file names and
SHA-256 values were re-verified against a local copy of the same 44 PDFs
(44/44 match).

---

## B. Root-cause evidence

### B.1 Exact implementation

`bim_review_engine/bim_engine/spatial_geometry.py`, pre-change
`SpatialIndex.rectangles_with_axis_bounds` (lines 501–648):

* `_by_x(lo)` / `_by_x(hi)` return the vertical strokes at the two measured
  boundaries, ordered by `(x0, storage index)` (`_v_by_x` is built by
  `sorted((segment.x0, index))`).
* `lefts = vertical_at(lo)[:12]` and `rights = vertical_at(hi)[:12]` keep only
  the first 12 candidates per boundary **in that order**.
* Only the retained pairs generate top/bottom endpoint candidates; every
  candidate four-side combination is then checked by `rectangle_at`.
* `dimension_annotations._local_rectangles` calls this method once per supported
  annotation and applies the page-size, measured-boundary and distance filters.
* `_associate_geometry` selects the nearest returned footprint and flags
  `ambiguous_geometry` when the second is within 2 pt; only a non-ambiguous
  footprint is offered to `_mark_association` / `_member_profile_association`.

### B.2 Reproduced mechanism

On a hatched section, many short strokes share the genuine footprint side's
coordinate and are stored first. Example
(`b37dd76d389d`, annotation `f3b40ca70b8c`, printed 300):

* `vertical_at(hi)` returns 20 candidates before truncation: 16 short ~7.08 pt
  hatch strokes (indices 1–11 and 14), the 31.56/12.12 pt rebar strokes
  (12–13), a 108.0 pt hatch-boundary stroke (15), small end strokes (16–17), the
  genuine 105.72 pt footprint side at **index 18**, and a duplicate short
  stroke (19).
* The genuine side at `x = 609.0` spans `y = 1576.28 … 1682.0`; the expected
  closed footprint is `[591.96, 1576.28, 609.0, 1682.0]`.
* `[:12]` excludes index 18, so no retained pair supplies the genuine side and
  the footprint is never reconstructed.
* Removing only the window (same algorithm otherwise) returns exactly that
  footprint; `rectangle_at(591.96, 1576.28, 609.0, 1682.0)` re-verifies it.

Full per-row positions are in `snapshots/core_q4/window-reproduction.json`.
**14 of the 15** CORE-Q2 rows reproduce this way: the genuine side lies at
position ≥ 12 on at least one boundary (positions include 12, 13, 15, 18, 42,
46, 47, 56, 125).

### B.3 The 15th row

`d3caf8410be4`, annotation `013831518b87` (printed 2025, coordinate orientation
V): no perpendicular stroke has the diagnostic footprint's exact extent
(`[297.077, 954.325, 309.209, 1069.131]`). The earlier untruncated run obtained
that rectangle from raw endpoint values `297.077` / `309.209`; the drawn closing
strokes are at `297.827` / `309.731`. `rectangle_at` accepted the endpoint values
only because they are within its one-point edge tolerance of those strokes. This
is a tolerance-blended artefact, not a four-stroke footprint. The corrected rule
uses the drawn closing-stroke coordinates and therefore does not manufacture it.
Its only remaining candidate there uses the dimension line itself as an edge and
is rejected by the existing `distance <= 0.5` caller rule.

### B.4 Causal experiment

Two synthetic sheets with identical geometry differ only in PDF object order:

* hatch strokes drawn before the footprint: pre-change returns **no** rectangle;
* footprint drawn before the hatch: pre-change returns the rectangle;
* post-change both orders return `[(200.0, 255.0, 285.0, 292.0)]`.

The focused tests `test_candidate_window_no_longer_drops_a_real_side` and
`test_candidate_selection_is_independent_of_storage_order` encode this at the
production-function boundary.

---

## C. Candidate-selection design

### C.1 Selected rule

A rectangle can only close on a real stroke that spans the measured width.
Therefore a perpendicular stroke that does not reach any such **closing**
coordinate cannot be an edge of any rectangle `rectangle_at` would accept. The
correction:

1. collects the perpendicular strokes at both measured boundaries;
2. collects the real closing strokes that span `[lo, hi]` (same kind/style/span
   rules `rectangle_at` applies), within the perpendicular envelope;
3. prunes perpendicular strokes that do not reach any closing coordinate;
4. for each retained side pair, uses the **drawn closing-stroke coordinate** that
   a side endpoint corroborates (within the existing 1 pt tolerance), never the
   raw endpoint itself;
5. verifies every distinct candidate pair with the unchanged
   `rectangle_at` (four real sides, one style);
6. sorts deterministically by the existing distance/area/key rule; and
7. collapses sub-stroke variants of one physical footprint with the existing
   `_dedupe_rectangles` rule (1.5 pt, same style), after ordering.

The rule is order-independent because every retained candidate is processed (no
truncation) and candidates are sorted canonically before pairing. It is bounded
by the number of closing strokes that actually span the measured width, not by a
magic candidate count.

### C.2 Why the alternatives were rejected

| Alternative | Measurement | Decision |
|---|---|---|
| Increase `12` to a larger constant | still storage-order dependent; 450/2 766 annotations exceed 12 at the low boundary and 403 at the high boundary, max 174 | rejected |
| Sort candidates by distance only | still arbitrary for equally distant candidates; does not distinguish hatch from a side | rejected |
| Fully unbounded raw-endpoint pairing | 824 577 side-pair evaluations vs 51 208 current (16.1×); also admits tolerance-blended rectangles (B.3 and the dense fixture) | rejected |
| All pairs of real closing strokes without endpoint corroboration | broader than the defect: finds rectangles the previous algorithm could never generate | rejected |
| Spanning-pair enumeration only | correct closure set but changes behaviour beyond the window | not used |
| **Geometric pruning + drawn closing coordinates + existing variant dedupe** | 26 308 side-pair evaluations (0.51× current); closing coordinate count mean 4.29, p99 33, max 70 | **selected** |

Preserved unchanged: `rectangle_at` four-side validation, kind/style filtering,
1 pt edge tolerance, `half_span`, page-size/distance caller filters, containment,
competing-mark refusal (CORE-Q2), view-label exclusion (CORE-Q3), property
semantics and comparison admission.

---

## D. Ground-truth fixtures

`tests/_core_q4_fixture.py` writes 12 real PDFs consumed by
`ProcessingController` → `IndexingController`; `tests/test_core_q4_footprint_recovery.py`
asserts the persisted annotation, geometry association and subject.

| # | Scene | Expected |
|---|---|---|
| 1 | closed footprint, <12 perpendicular candidates | `TYPELEVEL:U1`, `marked_element_extent` |
| 2 | solid footprint behind 16 hatch strokes drawn first | recovered + `TYPELEVEL:U1` |
| 3 | same geometry, footprint drawn first | identical result (order control) |
| 4 | two equally plausible opposing side pairs | `ambiguous_geometry`, no subject |
| 5 | open geometry + hatch | no footprint, no subject |
| 6 | column footprint nested in a hatched marked pad | pad `TYPELEVEL:U2`; 400 unassociated |
| 7 | dashed footprint behind hatch | recovered + `TYPELEVEL:U1` |
| 8 | recovered footprint with a material note only | footprint, no subject |
| 9 | recovered footprint, mark 100 pt outside | footprint, no subject |
| 10 | adjacent unmarked opening | 1500 `U1`; 900 unassociated |
| 11 | `/Rotate 90` hidden footprint | recovered + `TYPELEVEL:U1` |
| 12 | 30 long strokes crossing both edge rows + hatch | recovered, bounded, no artefact subject |

Additional direct tests: window failure, storage-order independence, open
geometry with hatch.

**Before the change:** 11 failed, 5 passed (the expected positive failures plus
the version pin). **After:** 16/16 passed. The four pre-change passes are the
control, footprint-first order, ambiguous pair and open geometry, so the
fixtures fail exactly where the defect exists.

The dense scene also exposed a second, pre-existing tolerance weakness: raw
endpoint pairing could combine a footprint edge and the dimension line into a
nearer “footprint”. The selected design (C.1 step 4) removes that path; the
remaining dimension-line rectangle is rejected by the existing distance rule.

---

## E. Implementation

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/spatial_geometry.py` | `rectangles_with_axis_bounds` rewritten as C.1. `SPATIAL_GEOMETRY_VERSION` 2.0.0 → 2.1.0. No other method changed. |
| `bim_review_engine/bim_engine/dimension_annotations.py` | `DIMENSION_ANNOTATION_VERSION` 2.9.0 → 2.10.0 with the rule comment. No logic change. |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.7.3 → 2.7.4 with the re-queue rationale. |
| `bim_review_engine/tests/_core_q4_fixture.py` | New 12-scene real-PDF ground truth. |
| `bim_review_engine/tests/test_core_q4_footprint_recovery.py` | New 16-test adversarial gate. |
| `bim_review_engine/tests/test_core_q1_detection_quality.py`, `test_core_q2_subject_identity.py`, `test_core_q3_view_label_classification.py` | Version pins advanced to 2.10.0 / 2.7.4 (the Q1 `>= "2.7.0"` string comparison breaks on 2.10.0 and was replaced by the same exact pin style CORE-Q3 used). |
| `snapshots/phase5h/phase5h-baseline-manifest.json`, `snapshots/phase5i/phase5i-integrity.json` | Logged Phase 5H/5I registry rebaseline for `constants.py` (superseded `5175ff…`, replacement `19d3e5…`, new manifest hash `1784aa…`). |
| `snapshots/core_q4/` | Evidence pack and tools. |

No schema migration, comparator change, new finding vocabulary, provider call,
OCR inference, VLM, desktop/Rust/installer change or installed-data access.

---

## F. Before/after engineering results

Identical inputs (44 PDFs), identical configuration
(`build_full_review_config(..., ocr_enabled=True)`), identical entry points.

| Metric | Before (rule 2.7.3) | After (rule 2.7.4) |
|---|---|---|
| Annotations | 2 983 | 2 983 |
| Supported / ambiguous / observed / partial / refused | 1 602 / 997 / 217 / 5 / 162 | identical |
| Reconstructed footprints (`geometric_extent_only`) | 232 | 264 |
| Ambiguous geometry | 20 | 3 |
| No footprint | 2 731 | 2 716 |
| Subjects | 53 (20 profile, 32 mark, 1 view) | **55 (22 profile, 32 mark, 1 view)** |
| Equal comparisons | 13 | 13 |
| Different comparisons | 0 | 0 |
| Incompatible comparisons | 0 | 0 |
| Findings | 0 | 0 |
| False discrepancies | 0 | 0 |
| Annotations with a persisted association | 252 | 267 |

Changed rows: **49** (of 2 983), all classified in
`snapshots/core_q4/reference-analysis.json`:

| Category | Rows | Engineering meaning |
|---|---|---|
| `footprint_recovered` | 13 | `none` → one closed footprint; no subject (12 from the 15-row list plus `640b705c1a70` 700) |
| `footprint_recovered_ambiguous` | 2 | `none` → two plausible footprints; refused, no subject |
| `variant_ambiguity_resolved` | 17 | sub-stroke variants of one footprint collapsed; no subject |
| `footprint_bounds_refined` | 15 | same association, bounds refined by <1 pt |
| `subject_gained` | 2 | previously false-ambiguous member profile now associates |

The 2 gained subjects are `type_level_member_profile` / `TYPELEVEL:HEB160` /
`member_transverse_extent` on `640b705c1a70` and `961d021bfa98`, both printed
190. Each footprint is elongated (aspect 11.79 / 11.79), the native `HEB160`
label runs parallel to the long side at ~6.87 pt offset inside the long extent,
and the same pages already carry adjacent identical `HEB160` members. They were
blocked before only by two sub-stroke variants of the same member being reported
as an ambiguous second footprint. No printed-mark subject, view-heading subject
or comparison was added. No subject was lost.

Misassociations investigated: 0. The first candidate of every changed row was
re-checked against the persisted association and the CORE-Q2/Q3 refusal rules;
the two new subjects pass the unchanged member-profile evidence, and no row
borrows a mark from a different footprint.

---

## G. Reference regression: the 15 previously identified rows

Source: `snapshots/core_q2/truncation-diagnostic.json`, replayed against the
persisted page geometry. Detailed per-row positions and both algorithms are in
`snapshots/core_q4/window-reproduction.json`; the persisted before/after state is
in `reference-analysis.json`.

* **14 / 15** now reconstruct their footprint and are re-verified by
  `rectangle_at` against the page strokes.
* **0 / 15** gain a subject or an eligible mark; every recovery remains
  unassociated. Recovered footprints include `b37dd76d389d` (720, 255, 2220,
  two 300 rows), `10c2078958ea` (2510), `a9aa6cf43b14` (5820 ×2),
  `327c6adedf67` (1410), and `b91833e1e261` (5820, 1410).
* Two recovered rows (`b37dd76d389d` 1910 ×2) are honestly
  `ambiguous_geometry`: more than one closed footprint shares the boundaries
  within 2 pt. They remain unassociated.
* The 15th (`d3caf8410be4` 2025) is not recovered because, as established in
  B.3, it was a tolerance-blended endpoint artefact, not a four-stroke footprint.
  The corrected rule does not promote it.
* No downstream comparison or finding changes anywhere in the 44-sheet run.

---

## H. Performance and boundedness

Controlled function-level benchmark over the same 2 766 boundary-bearing
annotations and persisted page geometry, three repeats
(`candidate-benchmark.json`):

| Metric | Before | After |
|---|---|---|
| Mean per call | 0.0914 ms | 0.4152 ms |
| p90 / p99 / max | 0.207 / 1.237 / 5.199 ms | 1.216 / 3.840 / 8.051 ms |
| One complete pass over 2 766 annotations | 0.253 s | 1.148 s |
| Candidate rectangles returned (total) | 478 | 499 |
| Annotations with no candidate rectangle before and at least one after | — | 35 |
| Annotations losing a candidate rectangle | — | 0 |

Candidate populations (`candidate-design-measurement.json`):

| Metric | Value |
|---|---|
| Perpendicular candidates at the measured boundaries | mean 9.97 / 8.96; p99 119 / 109; max 174 |
| Annotations with >12 candidates at low / high boundary | 450 / 403 of 2 766 |
| Side-pair evaluations, current window | 51 208 |
| Side-pair evaluations, fully unbounded raw endpoints | 824 577 |
| Side-pair evaluations, geometric rule | 26 308 |
| Closing-coordinate pairs (upper bound on validations) | 95 659 |
| Real closing strokes per annotation | mean 4.29; p99 33; max 70 |

The search is bounded by real closing strokes and by the existing page/distance
filters; there is no unbounded combinatorial expansion. The 35 annotations that
gain a candidate rectangle are not all engineering footprints: the caller filters
page-size, boundary mismatch and distance (including the dimension-line sharing
rule), so only 15 rows change state and only 14 recover a real footprint.

Full detect stage (same 44 sheets): **0.445 s → 0.486 s (+0.041 s, +9.2%)**.
The total pipeline time is dominated by OCR/indexing and is not attributed to
this change (recorded totals: 36.3 s before, 42.4 s after, different session and
OCR disk state; not a controlled comparison).

---

## I. Tests executed

| Suite | Result |
|---|---|
| New CORE-Q4 gate (12 pipeline scenes + 4 direct tests) | **16 passed** |
| Focused engineering regression (spatial, dimension annotations, subject association, member profile, CORE-Q1/Q2/Q3/Q4, CORE-3A/3A-R/3A-F/3B/3B-P, view references, tagged chains, native generalisation, Stage 4B-2) | **274 passed** |
| Phase 5H/5I frozen-artifact guards after logged rebaseline | **39 passed** |
| Isolated full Python suite, one file per fresh process | 232 files: **2 677 passed, 9 skipped, 1 failed**, 0 crashes, 0 timeouts |
| Single-process full suite | **not run** (documented CPython access-violation risk; not claimed green) |
| Desktop / Rust / installer / packaging | not run (no change in those trees) |

The single isolated failure is the pre-existing
`tests/test_detection.py::test_package_has_no_network_or_ai_imports`
(`run_liveness.py` imports `socket`), unrelated to this change.
`tests/test_wp1_project_metadata_ocr_real.py` exits 5 with no tests because the
running interpreter lacks the real OCR packages; it is environment-gated, not a
failure. Real OCR pages in the reference run used the existing local OCR path;
no provider request, network call, VLM or new OCR inference was made. The
Defender-flagged WP9-R binary was not executed.

---

## J. Next engineering priority

The single highest-value remaining bottleneck for detecting genuine
**cross-drawing** discrepancies is a value-independent **cross-drawing subject
anchor**. On the reference collection the same-sheet cross-view pass admits no
view pair and the cross-revision pass is `not_applicable` (no proven explicit
revision pair); the comparator is otherwise sound, but without a proven link
between the same element/property on two different sheets there is nothing to
compare. The existing `view_references` gate was deliberately left closed because
it lacks a value-independent source-view subject binding; completing that binding
from the already-collected native callout/title evidence — fail-closed on
ambiguity — is the bounded next candidate.

Within a single sheet, subject association remains the coverage constraint
(1 345 supported annotations still have no closed subject geometry), but
recovering more of those yields same-sheet comparisons, not cross-drawing
discrepancy detection. This CORE-Q4 slice does not implement either next step.

---

## Local checkpoint

| Item | Value |
|---|---|
| Starting HEAD | `476497c577cad385d9536bddca88dee4bfddf202` |
| Starting tree | `47b6f9df952c6a4980c9eb5d92cb9a7a2b73413b` |
| CORE-Q4 implementation commit | `287d297` |
| Implementation tree | `500792f01c6aee496f5a08d3b87455c36c307401` |
| Working tree after the implementation commit | clean |

This document is committed as the local CORE-Q4 checkpoint commit. The final
HEAD and tree of that checkpoint are reported in the handoff. The implementation
commit is traceable to the starting CORE-Q3 checkpoint; no history was rewritten,
no tag was created and nothing was pushed.

---

## Limitations

* 1 of the 15 diagnostic rows is not recovered (B.3); it was an endpoint/tolerance
  artefact, and 14 real footprints are recovered.
* Function-level candidate selection is ~4.5× slower per call; the full detect
  stage is +41 ms and remains sub-second on the reference collection. Dense-page
  worst cases were not stress-tested beyond the 44-sheet collection and the
  synthetic dense scene.
* Sub-stroke variant dedupe (1.5 pt, same style) is the existing geometry rule;
  it resolves two previously false-ambiguous member profiles. A human engineer
  did not review those two associations.
* No installed GUI, desktop, installer, schema, provider or release validation.
* Unreleased, not pushed and not independently reviewed; this is not a
  production accuracy claim and not human certification.

---

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
