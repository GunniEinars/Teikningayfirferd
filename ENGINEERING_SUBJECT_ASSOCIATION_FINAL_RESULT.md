# Engineering subject association — final result

Date: 2026-10-29
Source state: unreleased working tree, not pushed, not independently reviewed.
This record supersedes the "0 real cross-drawing comparisons" outcome in
`ENGINEERING_ASSOCIATION_AND_COMPARISON_RESULT.md`.

## Summary

The remaining defect was not the absence of a comparator. It was that the
production dimension line itself was missing from the extracted geometry, and
that the first mark rule associated a mark with almost any long grid dimension
line that passed near it. Both were corrected with narrow, general rules:

1. the real **0.283 pt** dimension chain is retained (the old 0.3 pt cut-off
   discarded it);
2. a printed mark binds only when it lies inside the **same closed footprint**
   the admitted dimension measures;
3. a section/detail title owns only its own **overall** dimension, never a
   component dimension;
4. sibling parts of one plan that call out the same section/detail sheet form a
   bounded comparison context (not an arbitrary graph hop).

The 44-sheet 17184 collection now yields **9 equal type-level comparisons** on
the original drawings (previously 0), with **0 different** and **0 findings**
from this adapter. The plan-to-section U1/U2 comparison remains refused because
the section drawing is not to its declared scale; that is explicit below.

## 1. Real drawing pairs inspected

The full 17184 native collection is 44 pages / 44 identities. The existing
relationship graph produced 108 candidate page pairs. The evidence-selected
subset inspected was:

| Pair(s) | Relationship | Engineering finding |
|---|---|---|
| C50.131 ↔ C50.141 | foundation plan → U1/U2 sections | U1/U2 are the same printed type, but the section overall span is 2.01% off 1:20 (2000 printed, 2040 measured); the 800 component spans are 2.51% off; the U2 1500 text is not recovered as an admitted line. No comparison admitted. |
| C50.132/133/134 ↔ C50.141 | floor/foundation plan parts → sections | Same section-scale limitation. |
| C50.131 ↔ C50.132/133/134 | sibling parts `1/4`..`4/4` of "Undirstöður og botnplata Grunnmynd" | All four call out the same C50.141/C50.142 section/detail sheets and print U1 (2000×2000) and U2 (1500×1500) pads. Nine equal type-level comparisons are admitted. |
| C50.129 ↔ C50.131 etc. | no direct resolved reference (only C50.090) | U1/U2 pads are visible, but there is no direct related pair; no comparison invented. |
| C50.101 ↔ C50.102/103 | D1/D2/D3 detail callouts | The detail sheet shows connection details, not the same dimensioned element/property. No subject. |
| C50.135/C50.137 ↔ C50.151/C50.155 | roof framing plan → sections | `S1`/`S2` labels sit near rebar notes, not near a dimension measuring the marked element. No subject. |
| C50.131/132 ↔ C50.142 | section/detail sheet | C50.142 details are numbered `1 SNIÐ`/`a SNIÐ`; no U1/U2 mark is printed there. No subject. |

Manual expectations were checked against the rendered page crops and the
extracted text/line geometry. The graph alone was never treated as proof.

## 2. New associations implemented

- **Thin dimension chains.** `MIN_SOLID_STROKE_WIDTH = 0.2` replaces the 0.3 pt
  cut-off. Real 17184 dimension chains are 0.283 pt. Zero-width hair strokes
  remain excluded. `TAGGED_DIMENSION_EXTRACTOR_VERSION` 2.0.0 → **2.1.0**.
- **Element mark vs view title vs callout.** A standalone mark is classified by
  its printed neighbourhood:
  - element label: no view word and no drawing number nearby;
  - view title: `U1 SNIÐ`/`SNIÐ U1` (title marks own the overall dimension of
    their own printed column);
  - reference callout: `U1` over `C50.141` (never a plan element label);
  - profile/rebar: `HEB260`, `UPN220`, `K12`, etc. (never a type mark).
  `DIMENSION_ANNOTATION_VERSION` 2.2.0 → **2.3.0**.
- **Footprint-bound association.** The dimension must already be geometrically
  bound to a closed footprint, and the mark must be printed inside that same
  footprint. A long grid dimension has no such footprint and can no longer
  borrow a mark. The old rule produced dozens of false “U1/U2 = 6980” readings;
  the new rule produces the actual pad extents.
- **Consistent multiple readings.** Width and depth of a square pad may both
  bind when they carry the same value; they remain separate same-direction
  observations. Different values against one mark are ambiguous and are not a
  subject.
- **Overall vs component.** A view title is associated only with the widest
  admitted dimension in its column. If the overall dimension is not admitted
  (for example a scale mismatch), a smaller component dimension cannot become
  the title subject.
- **Bounded sibling plan context.** Two plan parts may compare when both have
  current source/identity, the same project and discipline, at least one shared
  resolved section/detail reference target, and the same printed
  mark/property/direction/unit/scale. A different sheet number's issue letter is
  not a revision claim. Same-sheet revision pairs keep the full CORE 3B proof.
  `NATIVE_DIMENSION_COMPARISON_VERSION` 1.9.0 → **1.10.1**.

## 3. Real-drawing comparisons before and after

| Measure | Before (recorded) | After (this run) |
|---|---:|---:|
| 17184 located native values | 442 | 2,982 |
| 17184 admitted/supported annotations | 131 | 908 (624 observed, 1,307 ambiguous, 137 refused, 6 partial) |
| 17184 mark-associated observations | 1 | 24 |
| 17184 related page pairs | 108 candidate | 108 candidate (150 resolved relationship edges) |
| 17184 real cross-drawing comparisons | **0** | **9 equal** |
| 17184 different comparisons | 0 | 0 |
| 17184 adapter findings | 0 | 0 |

The 908 supported annotations are not 908 comparison subjects: most are grid
spacings, component offsets and other admitted dimensions without a closed
footprint mark. Only **24** observations carry a footprint-bound printed mark,
and those produce the 9 type-level comparisons. The 9 comparisons are three
subjects × three sibling plan parts, using the subject-anchor policy (C50.131 as
anchor, one comparison per other part):

- `TYPELEVEL:U1|marked_element_extent|horizontal` — 2000 mm = 2000 mm;
- `TYPELEVEL:U1|marked_element_extent|vertical` — 2000 mm = 2000 mm;
- `TYPELEVEL:U2|marked_element_extent|horizontal` — 1500 mm = 1500 mm.

Each side is a native annotation with:

- the printed value and mm unit basis;
- the dimension line and both boundaries;
- the text bbox and the mark bbox;
- the declared scale and scale error (about 0.0001 on both sides);
- the view key and page UID;
- the shared section/detail target identifiers.

No derivative was needed for these comparisons. They are on the originals.

## 4. Valid findings and equal-value comparisons

- Real 17184: **9 equal** type-level comparisons, **0 different**, **0
  findings** from the general annotation adapter.
- The only finding in the real run is an unrelated phase-3
  `drawing_set_consistency` inquiry on `C10.031`; it is not produced by this
  work.
- A different-value/advisory classification is covered by the existing
  production-path test
  `test_changed_general_annotation_is_an_advisory_candidate_not_a_defect`
  (2000 vs 2100 produces an advisory candidate, not a defect). No real
  different-value discrepancy was found in the 17184 originals, so no finding
  was fabricated.

## 5. Controlled derivative

No derivative was used to prove subject association. The legitimate U1/U2
pads on the original plan parts are the comparisons above.

The only controlled 2000→2100 derivative in the repository is the existing
synthetic test fixture; it is not presented as real-drawing evidence. The
real-drawing proof does not depend on it.

## 6. Both-side evidence verification

Inspected comparison `C50.131 → C50.134` (U1, horizontal, 2000 = 2000):

- Source `C50.131`: annotation `288327…`, dimension line `y=1390.552`,
  boundaries `1855.774..1969.172`, text bbox `(1901.571, 1376.610)`, mark
  `U1` bbox `(1858.46, 1402.316)`, scale 1:50, scale error `0.000108`, view
  key `4626b762…`.
- Target `C50.134`: annotation `14dd6f…`, dimension line `y=193.868`,
  boundaries `904.826..1018.224`, text bbox `(950.623, 179.926)`, mark `U1`
  bbox `(907.512, 205.632)`, scale 1:50, scale error `0.000107`, view key
  `254b1c9e…`.

The comparison record stores both regions independently and the
`deterministic_json.relationship` block records the shared targets
`C50.141`/`C50.142`, source revision G, target revision F, discipline
`BURÐARVIRKI`, project `17184`, and the reason that a different sheet number's
issue letter is not a revision claim.

The review contract for the run reports 9 comparisons and
`engineering_complete=true`. The management PDF (6 pages) and detailed PDF
(44 pages) were generated from the same persisted run; both contain the sheet
identifiers and the 2000 readings, and the detailed report contains the
two-sided evidence appendix.

## 7. OCR and mixed-PDF regression

Run with the corrected source and local pinned OCR, no provider:

| Case | Native pages | OCR pages | OCR regions | Annotations | Mark associations | Comparisons | Findings |
|---|---:|---:|---:|---:|---:|---:|---:|
| image-only 17184 | 0 | 5/5 | 65 | 74 observed | 0 | 0 | 12 (reference/set, not dimension) |
| mixed 17184 | 3 pages (all mixed native+raster) | 3/3 | 27 | 20 supported, 2 ambiguous, 42 observed | 0 | 0 | 8 (reference/set, not dimension) |

- Image-only pages keep their OCR values as **observed/advisory** evidence;
  they do not manufacture a mark subject or a cross-sheet comparison.
  A representative mixed annotation records `evidence_origin="ocr"`,
  `span_source="local_ocr"`, `engineering_level="B"`,
  `engineering_admission="advisory_ocr_text"`,
  `comparison_admission="not_admitted"`, `ocr_comparison_eligible=false`, and
  the pinned RapidOCR/ONNX model and source-file hashes. Native pages keep
  their native spans alongside the OCR rows.
- Mixed pages preserve 306 native text spans on the 3 native pages while
  adding 27 OCR regions on the raster regions.
- No OCR-only cross-sheet identity was created (0 mark associations, 0
  comparison subjects from OCR).
- The coverage contract states the limitations explicitly: “5 page(s) required
  an alternative read”, “native extraction is incomplete”, “74 printed
  dimension annotation(s) were recovered by local OCR; an OCR value is advisory
  unless independent native vector geometry and scale corroborate it”, and the
  mixed case states “42 … advisory”.
- No comparison anchors existed for OCR observations, so no two-sided anchor is
  claimed for them.

## 8. Historical 116-drawing regression

Fresh source run on the original `SLN21-Full-116-20261017` PDFs:

- **116** identities / 116 pages;
- **330** V2 `v2_dimension_consistency` comparisons, all
  `comparable_equal`;
- **4** V1 `v1_native_dimension_consistency` comparisons, all
  `comparable_equal`;
- **38** findings: 20 `conflicting_marker_target`, 18
  `missing_or_unresolved_target` (all `inquiry`/`machine_detected`/`unreviewed`).

This matches the recorded historical expectation exactly. This is a
**recorded regression baseline**, not independently confirmed engineering
ground truth; the run used the offline DEV V2 path with no external provider.

The 17184 identity set is unchanged: the same 44 full identifiers as the
pre-correction database (`C10.031`, `C50.001` … `C50.344`), 44/44 title-block
identities, 40 pages project `17184` and 4 pages project `03076`. No identity
was renumbered, merged or dropped by the geometry/association correction.

## 9. Index invalidation / re-index behaviour

The previous correction changed annotation extraction to 2.2.0 while
`INDEX_RULE_VERSION` stayed 2.6.0. Inspection confirmed that an existing
indexed page could be presented as current with:

- `index_states.rule_version = 2.6.0`;
- `dimension_annotations.extractor_version = 2.2.0`;
- `page_geometry.geometry_version = 2.0.0`.

Corrections:

- `INDEX_RULE_VERSION` 2.6.0 → **2.7.0**;
- `TAGGED_DIMENSION_EXTRACTOR_VERSION` 2.0.0 → **2.1.0**;
- `DIMENSION_ANNOTATION_VERSION` 2.2.0 → **2.3.0**;
- the processing controller now treats a page whose persisted geometry version
  is older than the current extractor as **non-reusable** and re-queues it. This
  is a narrow reuse-gate correction, not a new migration system.

Proof on a copy of the previously indexed 17184 database:

- before: index 2.6.0, annotations 2.2.0, geometry 2.0.0;
- after a new Full-Review `scan` + extract + index + detect: geometry **2.1.0**,
  annotations **2.3.0**, 9 comparisons, no manual data clearing;
- the fresh 44-page project run also produced geometry 2.1.0, annotations 2.3.0,
  and 9 comparisons.

Limitation: a direct `pipeline index` of an already-discovered run does not
re-run discovery, so it does not re-extract. The normal Full Review path does
`scan` first and therefore receives the new extraction. This is stated so an
operator does not expect a bare index command to rebuild geometry.

## 10. Full workflow acceptance

Verified on the source bridge/CLI and persisted evidence:

1. project creation (`scan`);
2. extract → index → detect;
3. review contract (9 comparisons, `engineering_complete=true`);
4. comparison records with both source locations;
5. both PDF reports (management and detailed) from the same run;
6. a review decision on a copy (`accepted`) persisted in `findings` and
   `review_events`, with review revision 1;
7. restart/persistence: every query and report was a fresh process against the
   persisted SQLite database; the comparison and review state survived.

**Not verified:** the actual installed 0.8.2 GUI full-review action, the native
GUI Save-As dialog, and the installed-shell/installer path. No installer was
built, no installed engine or user project was modified. The source Tauri/
WebView2 application was not driven in this task; the bridge, persisted
evidence, contract and PDF builders were.

### Post-review corrections (same slice)

Two focused defects found in the uncommitted review were corrected without
changing the association design:

- **View-heading identity.** `_view_heading_mark` now parses whole whitespace
  tokens, so the drawing number `C50.101` can no longer yield `C50`, and a
  single-letter `V` family (`V1`, `V2`, …) is rejected as a generic view label.
  `_view_heading_contexts` now requires a real view word (`SNIÐ`/`DEILI`/
  section/detail); a bare view label or drawing number is not a title subject
  even when the view detector classified the anchor as a detail/section.
  Positive `U1 SNIÐ` and negative `C50.101`/`V2`/bare `U1` regression tests were
  added.
- **Stale-geometry reuse accounting.** A same-run recovery with stale geometry
  now explicitly re-queues the shared `run_pages` row (the previous
  `INSERT OR IGNORE` path left it `extracted`), counts it as pending rather than
  reused evidence, and does not claim “shared identical-content evidence”. A
  genuine duplicate-content occurrence still counts as a shared occurrence, and
  a current-geometry reuse reports `shared_evidence`. Fresh, current, stale and
  same-run recovery cases are covered by
  `test_stale_geometry_is_not_reported_as_reused`.

Focused association/comparison/indexing/accountability tests: **96 passed**.
After both corrections the real 17184 run still reports **9 equal** comparisons
and the historical 116 run still reports **330 V2 + 4 V1 = 334** comparisons and
**38** findings.

## 11. Remaining functional limitations

- **Plan↔section U1/U2 is refused.** C50.141 prints 2000/1500, but the measured
  overall span is 2.01% over the declared 1:20 scale (the 800 components are
  2.51% over), and the U2 1500 text is not recovered as an admitted line. The
  engine fails closed rather than compare an unverified span. This is a source
  drafting/scale limitation. It is not “fixed” by lowering the deterministic
  scale gate.
- **Only the U1/U2 family produced real associations in this collection.**
  S1/S2 roof marks are near rebar notes, D1/D2/D3 are connection callouts, and
  HEB/K designations are profile/rebar sizes. They are correctly not subjects.
- **Different-sheet sibling comparisons are type-level and advisory.** They
  are not proof of physical-instance identity and do not create a revision
  change. Same-sheet revision pairs still require the full CORE 3B proof.
- **OCR-only evidence remains advisory.** No OCR mark association or OCR
  cross-sheet comparison was admitted. Image-only pages therefore remain
  limited for engineering comparison.
- **V2 policy is unchanged.** The 17184 run produced its 9 V1 general-annotation
  comparisons; V2 materialization behaviour and the existing V2 refusal of
  tagged-chain evidence were not changed.
- **Installed release not exercised.** The source engine/contract/PDF path is
  verified; the installed GUI and installer remain outside this proof.

## 12. Readiness for installed user acceptance

The source workflow is ready for a **bounded representative engineering review**
of the U1/U2 type-level consistency on this 17184 foundation plan, with both
evidence locations, review decisions and PDFs persisted. It is **not** ready to
claim complete engineering association for every related pair: the
plan-to-section comparison is blocked by the source's 2.01% scale deviation, and
the installed GUI/installer was not tested. Those are specific functional gaps,
not a failure of the implemented association rules.

## Final verdict

**B — REAL IMPROVEMENTS VERIFIED; SPECIFIC FUNCTIONAL GAPS REMAIN**

## Addendum 2026-10-29 — GUI re-index correction

The final desktop acceptance found that a deliberate Full Review of an existing, unchanged project did not revalidate persisted geometry: index/annotations advanced but geometry stayed 2.0.0 and the comparison list was empty. The statement in section 9 that old annotation rows are not automatically invalidated is superseded by the current controller: ProcessingController.process() now re-queues pages with older persisted geometry and marks their index evidence pending, so a normal Full Review rebuilds geometry and derived annotations/chains. See ENGINEERING_FINAL_FUNCTIONAL_ACCEPTANCE.md section 2 for the reproduction, correction, tests and rerun.
