# CORE-Q10 — Canonical Grid-Axis Geometry and Grid-Span Classification

**Status:** implemented in source, locally committed, unreleased and **not
independently reviewed**. This is a read-only classification capability, not a
new native comparison, finding or admitted subject identity.

**Report date:** 2026-11-02

---

## A. Verified repository state and artifact preservation

| Fact | Value |
|---|---|
| Starting HEAD | `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` |
| Starting tree | `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Implementation commit | `cc0ecb891a6a5f0fba3d2c792089d44ffe1e7352` |
| Implementation tree | `0ea4ee8322ece695712e6af802fc94eba266c9cb` |
| Evidence/report commit | the commit that adds this file; exact HEAD is reported in the operator response |

The CORE-Q8 and CORE-Q9 reports, tools, tests and snapshots were left untouched
and untracked. Their pre-evidence SHA-256 values are recorded in
`snapshots/core_q10/preservation.json` (25 files). The implementation commit
contains only the six intended source/test/documentation files; no CORE-Q8/Q9
artifact was staged.

**Verdict:** PROVEN. Starting HEAD/tree matched the brief; the preservation
hashes were recorded before the evidence commit.

---

## B. Focused capability inventory

Full table: `snapshots/core_q10/capability-inventory.json`.

| Capability | Owner | Status | Reuse |
|---|---|---|---|
| Native dimension extraction | `dimension_annotations.detect_dimension_annotations` | IMPLEMENTED / INTEGRATED / TESTED | Consumes persisted supported annotations; no extractor change |
| Canonical axis identity | `v2_element_binding.canonical_axis_label` (new) | IMPLEMENTED / TESTED | Same vocabulary module; V2 declaration parser untouched |
| Native grid-line geometry | `extraction._extract_vector_geometry`, `page_geometry` | IMPLEMENTED / INTEGRATED / TESTED | Merges existing persisted strokes; no new store |
| Spatial index / line grouping | `spatial_geometry.SpatialIndex`, `Segment` | IMPLEMENTED / TESTED | Iterates normalized segments; no parallel geometry engine |
| Rotation/coordinate frame | `extraction.PageCoordinateFrame`, `try_page_frame`, `page_frame_size` | IMPLEMENTED / TESTED | Display edge/orientation, stored coordinates |
| View/drawing identity | annotation `view_key`, `drawing_views` | IMPLEMENTED / INTEGRATED | Records view provenance only |
| Evidence/refusal structures | persisted annotation evidence, comparison refusal codes | IMPLEMENTED / TESTED | Additive, non-admitting projection |
| Grid-span declaration | `parse_grid_span`, `grid_span_declaration_state` | TESTED, deliberately unchanged | No V2 admission widening |

No new parser was written before confirming the existing native geometry and
annotation path could be extended.

---

## C. Reproducible CORE-Q9 baseline

The CORE-Q9 disposable run database under
`%TEMP%\core-q9-run-dab384a0` was replayed read-only. A **fresh** 44-sheet native
run was also produced at the implementation HEAD from the real reference
collection (`snapshots/core_q9` source root) using
`snapshots/core_q8/tools/reference_run.py` with a new disposable data directory:

| Metric | Fresh run |
|---|---:|
| Pages | 44 |
| Dimension annotations | 2,983 |
| Supported | 1,602 |
| Ambiguous / observed / partial / refused | 997 / 217 / 5 / 162 |
| Native subject observations | 55 |
| Equal type-level comparisons | 13 |
| Different comparisons | 0 |
| Dimension findings | 0 |
| Extract / index / detect | 18.43 s / 35.44 s / 0.98 s (54.85 s total, machine-load dependent) |

The fresh counts match the CORE-Q9 baseline exactly. The classifier was run on
both the Q9 disposable database and the fresh run and produced **identical**
status counts.

**Verdict:** PROVEN / VERIFIED.

---

## D. Canonical grid-axis identity design

Implemented in `v2_element_binding.canonical_axis_label`:

* Accepted forms: single axis letters `A`–`H`, single axis digits `1`–`9`, and
  multi-character families `A8`, `A10`, `AB12` (one/two letters + one-to-three
  digits; ordinal starts at 1).
* Normalization: uppercase, inner whitespace removed; original printed text is
  retained verbatim. `A 8` becomes label `A8`, printed `"A 8"`.
* Refused: `HEB160`, `A-8`, `A8-A9`, prose, `A0`, lone `0`.
* `AxisLabel` carries `(label, family, ordinal, printed, shape)`. It never
  contains a dimension value.
* Family grouping for consistency/duplicate detection: all single letters form
  one family, all single digits another, and `A8`/`A9` group by printed `A`.
* Identity is value-independent: a page-scoped `grid_system_id` plus the
  unordered axis-label pair. Changing `5820` to `5670` does not change the pair
  identity (tested).
* Cross-system identity is deliberately **not** established:
  `grid_system_scope="page"`, `cross_page_identity="not_established"`. Repeated
  identical labels on one border are refused as `ambiguous_axis_identity`.
* Direction is **not** derived from the label family. The same `A8` can label a
  vertical or horizontal grid line; direction comes from the displayed border
  and the native line orientation.

**V2 boundary.** `parse_grid_span("GRID A8-A9")` remains `None`,
`grid_span_declaration_state` remains `not_a_grid_span`, and `axis_token("A8")`
remains `None`; the existing single-character `GRID A-B` path is unchanged. This
is a deliberate no-change boundary, regression-tested.

**Verdict:** IMPLEMENTED / TESTED.

---

## E. Native grid-line and dimension geometry authority

Implemented in `bim_engine/grid_axes.py`:

1. **Label location.** A native text span in the printed axis-label size band
   (10–26 pt) inside the CORE-Q9 border band (4–12 % / 88–96 %) is parsed as an
   axis label. A corner label in two bands is resolved by which border yields
   exactly one long line; a corner with a unique line on both borders is
   ambiguous and refused.
2. **Label-to-line association.** A candidate is a native axis-aligned `s`/`d`
   stroke within 6 pt of the label's normal coordinate whose extent reaches near
   the label bbox (max 22 pt or 1.5× text size). The 6 pt bound is the CORE-Q9
   analysis tolerance (observed maximum label offset 3.2 pt; minimum verified
   axis spacing > 40 pt).
3. **Grid-line authority.** Collinear strokes are grouped at 0.75 pt (the
   producer's existing line-group tolerance). The **longest stroke in a cluster**
   supplies the coordinate, so an extension tick beside a grid line cannot shift
   the axis. The line must span at least 35 % of the stored page dimension; real
   dash-dot grid lines span ~80 %.
4. **Dimension correspondence.** The persisted annotation boundaries are matched
   to axis **line coordinates** (not label centres) within 6 pt. The dimension
   line must cross both native grid lines. This is why the real 8520 inset does
   not inherit the grid span merely because its stroke endpoint is near a bubble.
5. **Scale.** The grid-line separation is converted at the annotation's declared
   denominator (`25.4/72 × denominator`). The annotation must have agreeing
   `mm` scale evidence and an exact native text span at the recorded bbox.

**Verdict:** IMPLEMENTED / TESTED.

---

## F. Grid-span versus inset classification contract

Statuses (`bim_engine/grid_axes.py`):

| Status | Meaning |
|---|---|
| `grid_axis_span_confirmed` | Two distinct axes, two native lines, a crossing dimension line, a declared mm scale, and grid-line separation within 0.1 % of the printed value. |
| `inset_or_face_dimension` | Same axis pair, scale-supported, printed value **shorter** than the native grid-line separation. |
| `insufficient_scale_evidence` | Same pair but printed value is **longer** than the grid separation, or scale/unit evidence is missing/disagreeing. |
| `non_grid_dimension` | At least one endpoint is not adjacent to a printed grid axis. |
| `ambiguous_axis_identity` | Competing/duplicate labels, same label at both ends, or different families/borders. |
| `ambiguous_geometry` | No unique line, multiple candidate lines, no crossing, or a nearest-level tie. |
| `insufficient_grid_system_scope` | An axis label exists without a trusted native grid line. |
| `non_native_value` | The printed value is not an exact native text span at its bbox (OCR/fused value). |

The 0.1 % grid tolerance is derived from evidence, not arbitrary: the four
verified repeats agree to 0.011 %; the smallest different-value inset differs by
0.35 %; the larger ones differ by 2.7 %–5.4 %. The general 2 % scale rule is
deliberately **not** used for grid confirmation.

The **nearest dimension level** outside the axis band is used only as a
disambiguator among same-pair readings that already pass the independent
grid-line test. It is never proof. If the nearest same-pair reading fails the
grid test, a farther matching reading is **not** promoted; the pair stays
`ambiguous_geometry`. This is what prevents the SHEET-036 `8520` reading from
being promoted when its stroke happens to be near the grid lines.

Every result carries:

* `authority="read_only_classification_not_admitted"`
* `grid_system_scope="page"`, `cross_page_identity="not_established"`
* annotation key, view key, printed text/value, scale denominator
* both axis labels with original/normalized text, border, bbox, and native line
  coordinate/extent/segment provenance
* boundaries, endpoint offsets, grid-line span (pt/mm), relative error, basis
  text.

The projection is read-only (SELECT only) and writes no
`visual_comparisons`/`visual_findings` row.

**Verdict:** IMPLEMENTED / TESTED.

---

## G. Ground truth

### Real evidence (44-sheet reference run)

The four independently source-inspected repeats are confirmed on both
SHEET-010 and SHEET-012:

| Sheet | Axis pair | Printed | Grid-line span | Relative error | Status |
|---|---|---:|---:|---:|---|
| SHEET-010 | A8–A9 | 7380 | 7380.792 | 0.0107 % | confirmed |
| SHEET-010 | A9–A10 | 5820 | 5820.622 | 0.0107 % | confirmed |
| SHEET-010 | A10–A11 | 7400 | 7400.793 | 0.0107 % | confirmed |
| SHEET-010 | A11–A12 | 7580 | 7580.812 | 0.0107 % | confirmed |
| SHEET-012 | A8–A9 | 7380 | 7380.791 | 0.0107 % | confirmed |
| SHEET-012 | A9–A10 | 5820 | 5820.624 | 0.0107 % | confirmed |
| SHEET-012 | A10–A11 | 7400 | 7400.793 | 0.0107 % | confirmed |
| SHEET-012 | A11–A12 | 7580 | 7580.812 | 0.0107 % | confirmed |

(The 5820 reading also appears as a duplicate chain-level observation; it is not
a second identity.)

All seven different-value secondary/inset readings are refused:

| Sheet | Axis pair | Printed | Grid-line span | Relative error | Status |
|---|---|---:|---:|---:|---|
| SHEET-008 | A9–A10 | 5670 | 5820.624 | 2.66 % | inset |
| SHEET-008 | A9–A10 | 5670 | 5820.624 | 2.66 % | inset |
| SHEET-008 | A9–A10 | 5520 | 5820.624 | 5.45 % | inset |
| SHEET-010 | A9–A10 | 5670 | 5820.622 | 2.66 % | inset |
| SHEET-012 | A9–A10 | 5670 | 5820.624 | 2.66 % | inset |
| SHEET-030 | A14–A15 | 8520 | 8549.892 | 0.35 % | inset |
| SHEET-036 | A14–A15 | 8520 | 8549.892 | 0.35 % | inset |

Audit against the CORE-Q9 inventory:

* 108 confirmed observations are all in the CORE-Q9 selected set.
* 0 confirmed observations are outside the Q9 inventory.
* 0 different-value negatives are confirmed.
* 10 Q9-selected readings are left unconfirmed (conservative refusals on
  pending-review sheets).

### Synthetic evidence

`bim_review_engine/tests/test_core_q10_grid_axes.py` (24 tests) writes real PDFs
and runs the production extraction/indexing path. It covers: the four positive
spans; A9–A10 and A14–A15 insets; two grid systems with identical labels;
reversed axis order; multiple candidate lines; missing label; label without a
line; line without a label; fragmented lines; nested inset chains; a 90° rotated
page; invalid scale; OCR/raster-only axes; single-letter and numeric grids
(horizontal and vertical); a member dimension adjacent to grid axes; equal values
on different pairs; the same pair with a different value (identity unchanged);
read-only counts; and repeated/shuffled-storage determinism.

**Verdict:** VERIFIED for the listed fixtures and the real cases above. The
remaining real six/seven/eight-repeat groups are **not** engineer-certified.

---

## H. One bounded implementation

Implemented:

* `bim_review_engine/bim_engine/grid_axes.py` — read-only canonical grid-axis
  geometry and classification.
* Additive `canonical_axis_label` / `AxisLabel` in
  `bim_review_engine/bim_engine/v2_element_binding.py`.
* `bim_review_engine/tests/_core_q10_fixture.py` and
  `bim_review_engine/tests/test_core_q10_grid_axes.py`.
* `ARCHITECTURE.md` and `CHANGELOG.md` updates.

No change to: the extractor, the index rule version, the schema, the comparator,
`compare_dimension_pairs`, comparison admission thresholds, cross-view /
cross-revision gates, subject/property rules, SQLite comparison/finding records,
review decisions, provider/OCR/VLM paths, the desktop shell, Rust, the
installer, or installed data.

No second execution pipeline was created. The classifier consumes the existing
persisted annotation and `page_geometry` evidence through `SpatialIndex` and
`PageCoordinateFrame`.

**Verdict:** IMPLEMENTED. **No documented NO-CHANGE was needed.**

---

## I. Before/after metrics

| Metric | Before | After |
|---|---:|---:|
| Canonical multi-character axis labels recognized | 0 | 232 observations (28 distinct labels) |
| Confirmed label-to-line associations | 0 | 158 |
| Multi-character labels without a native line | 0 | 35 explicit refusals |
| Ambiguous multi-character axis observations | 0 | 39 explicit refusals |
| Confirmed grid-span observations | 0 | 108 |
| Unique primary confirmed axis pairs | 0 | 98 |
| Duplicate chain-level observations (not new identities) | 0 | 10 |
| Correct inset/face exclusions | 0 | 9 (all 7 named negatives among them) |
| Incorrect grid-span classifications (against the Q9 evidence set) | 0 | 0 |
| Ambiguous/insufficient annotations refused | 0 | 10 geometry + 8 identity + 1 scale |
| Value-independent axis identities | n/a | 98 primary pair identities, no value component |
| Supported native annotations | 1,602 | 1,602 |
| Admitted native subject observations | 55 | 55 |
| Equal type-level comparisons | 13 | 13 |
| Different comparisons / findings | 0 / 0 | 0 / 0 |
| Classification runtime | n/a | 10.16 s for 44 pages |
| Comparisons/findings created by the classifier | 0 | 0 |

“Incorrect = 0” is measured against the CORE-Q9 evidence universe: no
confirmation outside its selected set and no confirmed different-value negative.
It is **not** an independent engineering certification of all 108
confirmations.

---

## J. Reference-set invariance

The fresh 44-sheet run is unchanged in every native metric: 44 pages, 2,983
annotations, 1,602 supported, 55 subject observations, 13 equal comparisons,
0 different, 0 findings. The before/after write check shows
`visual_comparisons` 13 → 13, `visual_findings` 0 → 0, and
`dimension_annotations` 2,983 → 2,983. The classifier does not alter existing
review decisions.

The 13 existing comparisons retain their engineering meaning: their keys,
values, subjects and relationship semantics are untouched. The new grid
classifications are a separate read-only count and are not included in the 13.

**Verdict:** VERIFIED.

---

## K. Tests, performance and security limitations

Executed:

* `tests/test_core_q10_grid_axes.py`: **24 passed**.
* Isolated broader suite, 34 related files, one fresh process per file:
  **522 passed, 0 failed, 0 errors, 0 crashes, 0 timeouts** (427.1 s). Includes
  CORE-Q1–Q8, CORE 3A/3B, cross-view/revision, dimension annotations, tagged
  chains, view references, Phase 5H/5I safeguards, V2 binding, Offline Core 1,
  and Stage 4B-2.
* Fresh real reference run: 54.85 s total (extract/index/detect); classification
  10.16 s.

Not executed:

* The **single-process** Python full suite. The known Windows CPython
  `0xc0000005` access-violation limitation remains; isolated per-file coverage
  is not reported as a single-process pass.
* The `run_liveness.py: socket` import-audit failure remains an unresolved
  offline-security concern; its test was not weakened.
* Rust/desktop suites were not run because no Rust, desktop, bridge or installer
  file changed.
* No provider, network, OCR inference, VLM, installer, packaging, release or
  installed-data operation.

Performance: the classifier builds one `SpatialIndex` per page and sorts
geometry/text deterministically; 44 pages / 1,602 supported annotations took
10.16 s. This is a diagnostic projection, not a hot analysis path. The existing
live request-ceiling scan and other documented performance limitations are
unaffected.

Security: the classifier reads SQLite only, uses `mode=ro` in the evidence tool,
refuses the installed production directory, treats OCR/fused values as
non-native, and never falls back to a provider. No Defender-flagged binary was
executed. No customer PDF, crop or identifier is committed.

---

## L. Engineer-review requirements

**PENDING_ENGINEER_REVIEW** applies to:

* the 9 repeat groups not independently inspected in CORE-Q9;
* the 98 unique primary grid-axis classifications beyond the four verified
  relationships;
* the 10 Q9-selected readings left unconfirmed (conservative refusals);
* the vertical A1–A7 classifications that the real run now supports.

The four CORE-Q9 positive cases were source-inspected by the prior slice but are
not professional certification. No human/engineering sign-off exists for this
slice. Automated tests are not engineering acceptance.

---

## M. Single recommended next bounded engineering task

**CORE-Q11 — read-only engineer-review and sign-off package for the grid-axis
classifications.** Produce a review worksheet for the 98 primary and 10
conservatively refused classifications (with the four verified repeats and the
nine pending groups called out separately), obtain qualified engineering
sign-off, and only then consider a separate authorization for any cross-page or
comparison-admission step. Do not convert `grid_axis_span_confirmed` into a
native comparison, finding or subject identity in CORE-Q11.

---

## Final response summary

1. **Starting HEAD/tree:** `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` /
   `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62`.
2. **Branch:** `review/stage3-source-freeze-2026-10-23`.
3. **Worktree:** implementation committed at
   `cc0ecb891a6a5f0fba3d2c792089d44ffe1e7352` (tree
   `0ea4ee8322ece695712e6af802fc94eba266c9cb`); evidence/report commit adds this
   file and `snapshots/core_q10/`; the CORE-Q8/Q9 artifacts were untracked at the
   time of this record and were later preserved in local checkpoints (see
   `CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md` and
   `CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md`). The historical hash roster
   in `preservation.json` is unchanged.
4. **Reused functionality:** native dimension annotations, `page_geometry`,
   `SpatialIndex`, `PageCoordinateFrame`, view/scale evidence, persisted
   annotation evidence and refusal structures. No extractor, comparator,
   provider, OCR/VLM, desktop, Rust, installer or installed-data change.
5. **Canonical multi-character support:** `A8`, `A10`, `AB12` identity parsing in
   the existing vocabulary module; single letters/digits preserved; V2
   declaration/admission deliberately unchanged.
6. **Grid-line authority:** longest native axis-aligned stroke in a collinear
   cluster; line coordinate, not the text-bbox centre; near-bubble reach and
   ≥35 % extent; 6 pt label/line tolerance.
7. **Grid-vs-inset method:** two distinct axes + two native lines + crossing
   dimension line + declared mm scale + grid-line separation within 0.1 %;
   shorter = inset, longer = unresolved, ties/ambiguity refused; nearest chain
   level only disambiguates.
8. **Four verified positive spans:** confirmed on SHEET-010 and SHEET-012 with
   ≤0.011 % grid-line error.
9. **Seven negative inset readings:** all refused as `inset_or_face_dimension`;
   none confirmed.
10. **Adversarial fixtures:** 24 production-pipeline cases passed, including
    rotation, OCR-only axes, invalid scale, duplicate labels, multiple lines,
    missing labels/lines, fragments, numeric/single-letter grids and member
    coexistence.
11. **Incorrect classification count:** 0 against the CORE-Q9 evidence set (no
    out-of-inventory confirmations, no confirmed different-value negatives).
12. **Native subjects/comparisons/findings:** unchanged (55 / 13 / 0); the
    classifier creates none.
13. **Performance:** 10.16 s for 44 pages; baseline extract/index/detect 54.85 s
    (load-dependent).
14. **Tests executed:** 24 focused + 522 isolated across 34 files; no
    single-process full suite; Rust/desktop not run (no change).
15. **Missing certification:** no independent or human engineering certification
    of the 98 primary classifications or the nine pending repeat groups.
16. **Security/environment:** offline read-only SQLite; installed data refused;
    no provider/OCR/VLM/installer; socket audit unresolved; CPython access
    violation limitation remains.
17. **Report/evidence:** `CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md`,
    `snapshots/core_q10/`.
18. **Local commit:** `cc0ecb891a6a5f0fba3d2c792089d44ffe1e7352` (implementation)
    plus the evidence commit.
19. **Next bounded task:** CORE-Q11 read-only engineer-review/sign-off package.

**Final verdict:** IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW.
