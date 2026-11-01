# CORE-Q2 — Engineering subject association and evidence recovery

Status: **implemented in source, committed locally, unreleased, not pushed, not
independently reviewed.** One bounded production correction. No schema, contract,
comparator, provider, OCR-model, VLM, desktop, installer or installed-data change.

| | |
|---|---|
| Starting HEAD | `6072548` |
| Starting tree | `691016a1ca74d88c74d2e0c261867a4257b7d439` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Starting worktree | clean |
| CORE-Q2 checkpoint commit | `60aa05ae5d3ebebdbb3b67ad93aa39c9d59806fa` |
| CORE-Q2 checkpoint tree | `8a3b5e5c3cd16f2831868b8fdb3b51e921d345ae` |
| Reference collection | `…\Desktop\17184-Steypa og stál` (44 sheets, read-only) |
| Reference run database | CORE-Q1 post-run `run-20261101-033942-62440d35` (read-only) |

Versions after this slice: `DIMENSION_ANNOTATION_VERSION` **2.8.0**
(2.7.0 → 2.8.0), `INDEX_RULE_VERSION` **2.7.2** (2.7.1 → 2.7.2).
Unchanged: `SCHEMA_VERSION` 18, `CONTRACT_VERSION` 1.30.0,
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.12.0, `NATIVE_DIMENSION_EXTRACTOR_VERSION`
1.7.0, `DIMENSION_ADAPTER_VERSION` 1.3.0, `TAGGED_DIMENSION_EXTRACTOR_VERSION`
2.2.0.

---

## A. Verified repository baseline

`git rev-parse --show-toplevel` returned the authoritative root
(`…númera sniða`, not an accented sibling). The three CORE-Q1 commits
(`1c1f8f5`, `47b7ba8`, `6072548`) exist; HEAD was `6072548`, the tree
`691016a1…`, the worktree clean and no stash was present. The previous handoff
therefore matched the actual state; nothing was reset, cleaned or discarded.

## B. Focused architecture inventory

The subject pipeline is one deterministic path from native PDF evidence to an
advisory type-level claim. No parallel pipeline was added.

| # | Capability | Implementation | Caller / integration | Tests | Status |
|---|---|---|---|---|---|
| 1 | Supported annotation production | `dimension_annotations.py::detect_dimension_annotations` (L1920), `_candidate_lines`, `_text_span` | `indexing.py::IndexingController.index_run` → `storage.py::store_dimension_annotations` | `test_dimension_annotations.py`, `test_core_q1_detection_quality.py` | IMPLEMENTED, INTEGRATED, TESTED |
| 2 | Closed-footprint construction | `spatial_geometry.py::closed_rectangles` (L328), `rectangles_with_axis_bounds` (L501), `rectangle_at` (L419); `dimension_annotations.py::_local_rectangles` (L1663), `_associate_geometry` (L1719) | same detection call | `test_spatial_dimension_engine.py`, `test_dimension_annotations.py` | IMPLEMENTED, INTEGRATED, TESTED; INCOMPLETE (see E-2, E-3) |
| 3 | Footprint validation / coordinate convention | `extraction.py::page_frame_size`, `try_page_frame`; `COORD_FRAME_CROPBOX_UNROTATED`; display orientation via `PageCoordinateFrame` | detection + WP2A rotation geometry | `test_wp2a_rotation_geometry.py` | IMPLEMENTED, INTEGRATED, TESTED |
| 4 | Printed-mark extraction | `_mark_labels` (L621), `_mark_context` (L587), `_in_titleblock` (L497), `_ELEMENT_MARK_RE` | detection | `test_engineering_subject_association.py` | IMPLEMENTED, INTEGRATED, TESTED; INCOMPLETE (see K-1) |
| 5 | Mark normalization | upper-case, whitespace-stripped token; `TYPELEVEL:<mark>` | `_mark_association` | same | IMPLEMENTED, TESTED |
| 6 | Mark-to-footprint matching | `_mark_association` (L726): containment, within measured span, line/near-edge band, tie guard | detection | same | IMPLEMENTED, INTEGRATED, TESTED |
| 7 | Competing-mark refusal | `_mark_association` tie guard (identical distance < 2 pt) | — | — | was **MISSING** for two different admissible marks; **IMPLEMENTED** in this slice |
| 8 | Subject / property association | detection caller: printed mark → member profile → view heading; sets `identity_scope`, `property_name`, `property_status` | indexing | `test_engineering_subject_association.py`, `test_view_references.py` | IMPLEMENTED, INTEGRATED, TESTED |
| 9 | Evidence admission | `evidence.mark_association`, `mark_refusal`, `member_profile_refusal`, `view_heading_association`; `comparison_eligible=False` | stored `evidence_json` | `test_stage4b_p1_provenance.py` | IMPLEMENTED, INTEGRATED, TESTED |
| 10 | Downstream comparison admission | `skill_dimension.py::general_annotation_dimensions` (L1684) requires an `identity_scope`; `native_dimension_comparison.py` type-level pairing; CORE 3A cross-view; CORE 3B cross-revision | `DetectionController.detect` | `test_general_annotation_comparison.py`, `test_core3a_cross_view.py`, `test_core3b_cross_revision.py` | IMPLEMENTED, INTEGRATED, TESTED |

Reuse map: the correction reuses the existing `_mark_association` candidate set,
the existing containment/band rules, the existing evidence dictionary and the
existing ambiguity pattern already used by `_member_profile_association` (two
different designations along one member → explicit refusal). No new module, no new
pipeline, no new stored table.

## C. Reproduced subject funnel

The funnel was reproduced by replaying `detect_dimension_annotations` from the
persisted page inputs of the CORE-Q1 run (spans, vector geometry, `page_frame_size`,
rotation, drawing title). The replay is **exact**: 2 983 of 2 983 annotation keys
match, with zero status, zero subject-scope and zero missing/extra differences.
That proves the classification below explains the production rows rather than a
second, differently-behaving detector.

| Stage | Count |
|---|---|
| Annotations (all) | 2 983 |
| `supported` | 1 602 |
| `ambiguous` | 997 |
| `observed` | 217 |
| `refused` | 162 |
| `partial` | 5 |
| Supported **with** subject | 53 |
| Supported **without** subject | 1 549 |
| Confirmed comparisons | 13 (`comparable_equal`), 0 different |
| Findings | 0 |

The 53 accepted subjects are 16 `U2` pad extents + 16 `U1` pad extents
(`marked_element_extent`), 20 `HEB160` member transverse extents
(`member_transverse_extent`) and 1 view heading (`view_overall_extent`).

### Mutually exclusive classification of all 1 549 unassociated rows

Every row receives exactly one reason code; the A–G class is a documented mapping.
No row is double-counted and unproven intent is kept in `G_unresolved_unknown`.
The 21 rows whose footprint contains a mark-shaped token (a structural-profile
designation, not an element mark) are moved from their stage category into class D,
so the class totals intentionally differ from the raw reason totals below the table.

| A–G class | Count | Meaning |
|---|---|---|
| A — legitimate subject, recognizable mark, valid containment | 0 additional (53 already associated) | no recoverable row found |
| B — subject mark absent from eligible evidence | 74 | 76 raw rows: no mark-shaped native token on the page (8), only rebar/profile tokens (9), only out-of-band tokens (19), or all tokens removed by context filters (40); 2 of those rows are counted in D because a profile token lies inside the footprint |
| C — mark extracted but incorrectly rejected | **0** | no row has an admissible printed mark inside a correct footprint that the band/tie rules rejected |
| D — valid footprint, different object or property | 31 | 21 rows whose footprint contains a structural-profile designation while the dimension measures the member's **long** axis; 8 rows whose nearest eligible mark is ≤ 30 pt *outside* the footprint (the nested pad/column pattern); 2 view-heading rows that are not the view's overall extent |
| E — no closed subject geometry | 1 345 | 1 349 raw rows: 1 224 no closed rectangle near the measured boundaries; 92 a rectangle exists 1–2 pt from the boundaries (correct refusal at the 1.0 pt rule); 18 a page-level rectangle is within 1 pt but the boundary-anchored reconstruction did not admit it; 15 footprint lost by the candidate window (E-2). 4 raw rows whose footprint holds a profile token are counted in D |
| F — ambiguous / competing subject, refusal required | 18 | two or more co-equal closed footprints; none contains an eligible mark, so no mark-based tie-break is possible |
| G — unresolved / other | 81 | eligible marks exist on the page but none inside or within 30 pt of the footprint; their engineering intent was not proven one way or the other |
| **Total** | **1 549** | |

### The CORE-Q1 “126” and the “remaining 54”

The handoff's 126 = “supported annotations with a footprint but no accepted printed
mark”, measured by CORE-Q1 with *any text span* counted as a mark candidate, which
split 1 549 into 1 369 no-footprint, 126 footprint-without-text, 54
text-inside-footprint.

The exact split in this slice is 1 369 rows with no closed footprint (1 349) or a
co-equal/ambiguous footprint (20), and 180 rows with one bound footprint:
76 with no eligible mark label, 102 with a mark on the page but outside the
footprint, 2 view-heading rows. CORE-Q1's 126 + 54 = 180, so both partitions cover
the same population; CORE-Q1 had grouped the 20 ambiguous rows into its 1 369.

All **54** “candidate present” rows were re-examined. Every one of them had only
non-mark text inside the footprint (dimension values, notes) or a structural-profile
designation that is deliberately not an element mark. **Zero** of the 54 was an
eligible printed element mark, and **zero** was rejected by the containment, band
or tie rules. The 54 are therefore not a hidden recovery population.

The handoff's 1 369 + 126 + 54 = 1 549 is fully accounted for; there is no
“remaining unexplained” group. The 54 were never unclassified — they were
mis-labelled by the coarse earlier probe.

## D. Rendered evidence review

55 crops were rendered from the real PDFs with PyMuPDF at zoom 2.6 in the stored
unrotated CropBox frame; overlays are mapped through `page.rotation_matrix`, so
/Rotate 90/270 sheets are correct (verified visually on `b37dd76d389d`).

Sample design (fixed before rendering, `tools/build_sample.py`): every row
category proportional to its population, one row per page first, then fill;
`mark_labels_not_inside_footprint` ordered by the distance from the nearest
eligible mark so the closest near-misses are rendered first;
`no_eligible_mark_label_on_page` ordered by the number of mark-shaped tokens inside
the footprint. 19 further control crops were rendered: 11 accepted subjects
(positive controls) and 8 no-closed-footprint rows.

**13 crops were inspected visually by the implementing agent**; the remaining 42
are rendered and linked in the manifests for human review. The agent is not an
engineer of record for the drawings; the visual conclusions below are recorded as
observations, and a human-visible match is not treated as authorisation for an
automated association.

| Crop | Page | Value | Observation | Machine evidence |
|---|---|---|---|---|
| `10c2078958ea__757baa602561__positive_subject` | `10c2078958ea` | 1500 | U2 printed in the pad corner; blue footprint is the pad; association is correct | mark inside footprint, span 1500 at 1:50 |
| `640b705c1a70__038351268e8b__positive_subject` | `640b705c1a70` | 190 | HEB160 printed alongside a vertical member; 190 measures its transverse width | member-profile rule, aspect ≥ 3, short axis |
| `10c2078958ea__03d12444e04a__mark_labels_not_inside_footprint` | `10c2078958ea` | 400 | U2 is inside the **pad**, the 400 dimension measures the **nested column**; associating U2 with 400 would also contradict the page's U2 = 1500 | containment correctly refuses |
| `327c6adedf67__73f4846c217c__no_eligible_mark_label_on_page` | `327c6adedf67` | 1410 | UPN200 printed inside the member; 1410 is the member **length** | profile designation; long axis → no defined property |
| `35190b0a9681__8778cb3a8aaf__no_eligible_mark_label_on_page` | `35190b0a9681` | 200 | wall/beam section; only “K12”/“K10” rebar boxes and the A10 axis bubble near the member | rebar designation excluded; axis label outside the footprint |
| `8bb72c394138__c17a3f984682__no_eligible_mark_label_on_page` | `8bb72c394138` | 140 | steel connection; the measured plate is named `PL140x195x8`, not by an element mark | plate/profile designation is not an element mark by design |
| `0fb42f3ce121__03238deb106a__no_eligible_mark_label_on_page` | `0fb42f3ce121` | 400 | 1:20 column section; only K12 rebar callouts; no type mark printed | no eligible mark on the page |
| `c0dd638bec9a__1fceebb712c6__no_eligible_mark_label_on_page` | `c0dd638bec9a` | 80 | slab edge chain 160/80/160; A2…A14 are 18 pt grid labels, K10 rebar | out-of-band/grid tokens only; correct refusal |
| `863b58c1857a__114d94dc7949__view_heading_then_cleared` | `863b58c1857a` | 400 | 400 is a wall thickness in a `SNIÐ` view whose overall extent is 1500 | “not the overall extent” refusal is correct |
| `b37dd76d389d__07a4ca4c27db__mark_labels_not_inside_footprint` | `b37dd76d389d` | 555 | rotated sheet; V1..V6 sit in circles with `ÁSYND 1:50` (elevation labels), all outside the measured wall | overlay alignment proves the rotation mapping; V family is a view label (see K-1) |
| `38dc2215a8aa__ac0f3a494ed1__ambiguous_footprint_geometry` | `38dc2215a8aa` | 170 | anchor bolt length; two co-equal closed rectangles | ambiguity refusal correct; no mark inside either |
| `ea5cfe933397__920c9cd4fccd__no_closed_footprint` | `ea5cfe933397` | 7380 | grid dimension between axis bubbles A8/A9 | no closed engineering subject |
| `c8f85d6dae68__72c83720a4a7__no_closed_footprint` | `c8f85d6dae68` | 150 | 150 mm wall face offset; open profile, no closed rectangle at the boundaries | no closed subject geometry |

Artifacts: `snapshots/core_q2/crops/` (local only, `crops/.gitignore`),
`crop-manifest.json` (36 rows), `crop-manifest-controls.json` (19 rows),
`sample-plan.json`, `sample-plan-controls.json`.

## E. Root-cause findings

Every candidate cause was measured, not assumed.

1. **Mark extracted but wrongly rejected — disproved.** Across all 1 549 rows,
   zero labels were inside the correct footprint and then rejected by the
   near-edge/line band or the tie guard (`mark_inside_rejected_by_band` = 0,
   `mark_tie_ambiguity` = 0). The filters that did reject tokens (size > 14.5 pt,
   title block, rebar composition, profile, view/reference context) never removed a
   label that was inside a measured footprint.
2. **Perpendicular candidate window truncates real footprint sides — proven,
   separate defect (not corrected here).** `SpatialIndex.rectangles_with_axis_bounds`
   keeps only the first 12 strokes per measured boundary in storage order
   (`spatial_geometry.py` L501). On hatched sections the short hatch strokes share
   the footprint side's coordinate and fill the window, so the real side is dropped
   and the footprint is never reconstructed. Removing only that window (same
   algorithm otherwise) recovers a footprint for **15** rows. None of those 15
   contains an eligible mark (2 contain a UPN200 profile on a length dimension), so
   the defect costs footprint evidence but **no subject**; correcting it is a
   separate, comparison-neutral task (see L).
3. **Boundary-coincidence tolerance — conservative, not a defect.** 92 rows have a
   page-level closed rectangle 1–2 pt from the measured boundaries. The 1.0 pt rule
   is the invariant that the footprint's own sides *are* the measured boundaries;
   widening it would admit shapes that merely resemble the measured extent. It is
   left intact.
4. **Mark-based tie-break of co-equal footprints — measured, no gain.** All 20
   co-equal-footprint rows were tested against every candidate footprint: no
   candidate contains an eligible mark, so using the mark to choose a footprint
   recovers nothing and would add a proximity-style inference. Not done.
5. **Nested pad/column (the 22.7 pt group) — correct refusal, and repairing it
   would be unsafe.** On four sheets the pad `U2` is 1500 and the nested column is
   400. Associating `U2` with 400 would (a) break the containment rule and (b)
   collide with the page's existing `U2 = 1500`, so the page consistency rule would
   then clear both. Keeping 400 unassociated is the truthful outcome.
6. **Member length / profile — a missing subject class, not a defect.** 21 rows
   have a profile designation (HEB160/UPN200) inside an elongated member footprint
   while the dimension measures the member's long axis. The member-profile rule
   deliberately binds only the transverse extent (`member_transverse_extent`), so
   the length has no defined property. Adding a “member length” property would be a
   new capability and a new comparison surface, not a correction. Not done.
7. **Two different printed marks inside one footprint — proven defect, corrected.**
   `_mark_association` ranked admissible labels by distance to the dimension line
   and only refused an exact (< 2 pt) tie. Two different marks that both passed the
   containment and near-edge/line bounds were therefore resolved by “nearest label”,
   which fabricates an engineering object from a drafting accident. The
   member-profile rule in the same module already refuses two different
   designations instead of choosing; the printed-mark path did not. This is the
   single corrected defect (G/H).
8. **View-label vocabulary — proven residual risk, not corrected.** `_view_heading_mark`
   documents that the single-letter V family is a view label, but `_mark_labels`
   admits `V1..V6` as plan element marks. On the reference page they are outside
   every footprint, so no false association occurred, but a `V1` inside a footprint
   would be claimed as `TYPELEVEL:V1`. Reported for the next slice (K-1, L).
9. **Rebar page-wide exclusion is broad but load-bearing.** A standalone `K12`
   label is excluded whenever any composite rebar text (`2K12`, `K10c150`) exists on
   the page. The rendered `35190b0a9681` detail shows exactly that: boxed `K12`/`K10`
   are rebar sizes. Narrowing the rule is not safe without a part-designation
   vocabulary.

## F. Ground-truth adversarial fixtures

`tests/_core_q2_fixture.py` writes real PDFs; `tests/test_core_q2_subject_identity.py`
runs them through `ProcessingController` + `IndexingController` and asserts the
persisted rows (no expected identity is injected). 11 scenes, 10 required scenarios
plus a duplicate-mark control, and 2 rule-level tests.

| # | Scene | Expected | Baseline (HEAD) | After |
|---|---|---|---|---|
| 1 | mark inside footprint | `TYPELEVEL:U1`, `marked_element_extent` | pass | pass |
| 2 | mark 100 pt outside | no subject | pass | pass |
| 3 | mark adjacent but outside | no subject | pass | pass |
| 4 | two similar subjects, different marks | U1 and U2 each on its own footprint | pass | pass |
| 5 | **two different marks inside one footprint** | no subject | **FAIL — claimed `TYPELEVEL:U1`** | pass (explicit `mark_refusal`) |
| 5b | same mark duplicated inside one footprint | `TYPELEVEL:U1` | pass | pass |
| 6 | column nested inside marked pad | 1500 → U2; 400 → none | pass | pass |
| 7 | `/Rotate 90` sheet | `TYPELEVEL:U1` | pass | pass |
| 8 | dimension on an adjacent unmarked region | 900 → none | pass | pass |
| 9 | closed symbol enclosure (detail bubble) | no subject | pass | pass |
| 10 | mark only as raster pixels | no subject | pass | pass |
| R1 | rule: two different marks in one footprint | no subject | **FAIL** | pass |
| R2 | rule: one mark in one footprint | `TYPELEVEL:U1` | pass | pass |

The baseline failure was reproduced twice: by the unmodified HEAD run of the test
suite (`2 failed, 12 passed` at that step) and by re-installing the HEAD
`_mark_association` source from git and re-running the exact current fixture bytes
(`competing_marks identity_scope=type_level_printed_mark mark=U1`).

## G. Correction decision

Selected **exactly one** correction: *a measured closed footprint that admits more
than one different printed element mark is an explicit ambiguity; the label nearest
the dimension line is never promoted to a subject.*

Why this one and not the others:

* it is a reproducible false-association defect (F-5), not a hypothesis;
* it preserves the authoritative invariant (mark inside the measured footprint;
  no tolerance or containment change);
* it is deterministic and generalisable (a set of normalised admissible marks), has
  no hard-coded drawing, path or numeric threshold, and mirrors an ambiguity rule
  the same module already applies to member profiles;
* it fails closed: the row keeps its geometric extent evidence and gains an explicit
  `mark_refusal` (marks, boxes, footprint, reason) instead of a guessed subject;
* it cannot increase comparisons (identity stays `None`; comparison admission is a
  separate stage);
* it has **zero** effect on the real collection (no footprint there contains two
  different admissible marks), so no correct association and no correct refusal
  changed.

Rejected alternatives and why: boundary-tolerance relaxation and “mark chooses the
footprint” both weaken containment; member-length binding adds a new property and
comparison surface; widening the mark size band admits 18 pt grid labels; narrowing
the rebar exclusion would admit rebar sizes as type marks; a V-family fix is real
but is a second, independent correction (one per increment), so it is reported as
the next slice.

## H. Implementation record

| File | Change |
|---|---|
| `bim_engine/dimension_annotations.py` | `_mark_association` now returns an explicit `status="ambiguous"` payload when the admissible set contains more than one distinct normalised mark (with mark list, boxes, footprint, count and reason); the docstring records the rule. The detection caller records that payload as `evidence.mark_refusal`, leaves `identity_scope`/`property_name` unset, and does **not** let the member-profile or view-heading rule override a footprint that already contains two different marks. `DIMENSION_ANNOTATION_VERSION` 2.7.0 → 2.8.0. |
| `bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.7.1 → 2.7.2 with the re-queue rationale. |
| `tests/_core_q2_fixture.py` | New: 11 real-PDF scenes and their independent ground truth. |
| `tests/test_core_q2_subject_identity.py` | New: 14 tests (11 scenes + version + 2 rule-level). |
| `tests/test_core_q1_detection_quality.py` | Version pin now asserts ≥ 2.7.0 and == 2.8.0 (CORE-Q1 rule preserved). |
| `snapshots/phase5h/phase5h-baseline-manifest.json`, `snapshots/phase6d/code-registry-history.json` | Logged Phase 5H/5I re-baseline of the mutable `constants.py` hash only (superseded/replacement recorded). |
| `snapshots/phase5i/phase5i-integrity.json` | Frozen baseline-manifest hash updated and the transition logged. |
| `snapshots/core_q2/**` | Evidence pack, probes, rendered crops (crops excluded from version control). |
| `CORE_Q2_SUBJECT_ASSOCIATION_QUALITY_RESULT.md`, `CHANGELOG.md`, `AGENTS.md` | This record and the current-state note. |

No change to: containment, near-edge band, measured-span bound, scale rules,
footprint construction, member-profile rule, view-heading rule, comparator,
coverage contract, PDF, UI, schema, provider, OCR, VLM, installer.

## I. Before/after verification

Identical source bytes, configuration (`build_full_review_config`, OCR enabled) and
entry points (`ProcessingController` → `IndexingController` → `DetectionController`)
into separate disposable data directories. The “before” run re-installs the HEAD
`_mark_association` source from git; only that function differs.

| Metric | Before (HEAD rule) | After |
|---|---|---|
| Pages | 44 | 44 |
| Annotations | 2 983 | 2 983 |
| Supported | 1 602 | 1 602 |
| Accepted subject associations | 53 | 53 |
| Correctly recovered associations | — | **0** |
| Incorrect subject associations in the reference set | 0 | 0 |
| Correct refusals preserved | 1 549 | 1 549 |
| Incorrectly admitted associations | 0 | 0 |
| Confirmed comparisons | 13 equal / 0 different | 13 equal / 0 different |
| True discrepancies (real set) | 0 | 0 |
| False discrepancies | 0 | 0 |
| Findings | 0 | 0 |
| Annotation rows differing (key, status, scope, property, mark) | — | **0 of 2 983** |
| `mark_refusal` rows in the reference set | — | 0 |

Synthetic set (F): baseline 12/14 → after 14/14; the corrected case is the
competing-mark scene and its rule test. The CORE-Q1 ground-truth measurement was
re-run through the production bridge under the new rules (`tools/core_q1_measure.py`,
result in `snapshots/core_q2/core-q1-ground-truth-after.json`): **9/9 cases, 8
comparisons, 3 equal, 5 different, 5 findings** — unchanged, with no provider and
no network.

Timing (same host, sequential runs; OS file-cache state dominates and the
difference is **not** attributable to the rule):

| Run | Extract | Index | Detect | Total |
|---|---|---|---|---|
| After (first) | 0.275 s | 14.731 s | 0.380 s | 15.386 s |
| After (second) | 8.105 s | 33.902 s | 0.464 s | 42.471 s |
| Before (HEAD rule) | 6.936 s | 26.001 s | 0.404 s | 33.341 s |

The rule adds one set comprehension over the admissible labels of a single
footprint (bounded by the near-edge band), i.e. constant work per annotation; no
measurable algorithmic or I/O change is claimed.

Why association counts did not move: the recovered population was zero. The
1549 unassociated rows stop because there is no closed footprint (1 345), no
eligible mark (74), a genuinely different object/property (31), an ambiguity that
must be refused (18), or an unproven intent (81) — not because a comparison stage
rejects an associated row. No downstream stage was weakened to force comparisons.

## J. Regression findings

| Suite | Result |
|---|---|
| `test_core_q2_subject_identity.py` | 14 passed |
| `test_core_q1_detection_quality.py` | 8 passed (after the version-pin update) |
| Dimension / subject / comparison / view / spatial / CORE 3A / 3B / Stage 4B focused set (14 files) | 210 passed |
| Phase 5H quality/vision safeguards | 27 passed |
| Phase 5I frozen-artifact guard | 4 passed (after the logged re-baseline) |
| Full Python suite, one file per fresh process (`tools/run_suite_isolated.py`) | **2 679 passed, 4 skipped, 1 failed file** |
| `tests/test_detection.py` | 14 passed, 1 **pre-existing** failure: `test_package_has_no_network_or_ai_imports` flags `run_liveness.py: socket` — the documented pre-existing audit failure; unrelated to CORE-Q2 and not introduced here |

The single-process full suite was **not** run; the documented CPython native
access-violation risk (WP7-R) is unchanged and not claimed to be fixed. Desktop
and Rust suites were not run: no desktop, Tauri, Rust, contract or schema file
changed. The previously Defender-flagged binary was not executed.

CORE-Q1 preservation: the termination-boundary rule is intact
(`DIMENSION_ANNOTATION_VERSION` ≥ 2.7.0, 0 row differences on the reference set),
the `view_overall_extent` / `marked_element_extent` separation is intact (the 2
view-heading refusals and the 1 accepted view heading are unchanged).

## K. Remaining engineering limitations

1. **V-family view labels are admissible plan marks.** `_mark_labels` accepts
   `V1..V6` although `_view_heading_mark` documents that family as view labels; the
   real sheet prints them in circles with `ÁSYND 1:50`. No reference row is affected
   (they are outside every footprint), but a synthetic footprint around such a label
   would yield a false `TYPELEVEL:V1`. Not corrected in this slice.
2. **Perpendicular candidate window.** 15 reference rows lose a real footprint to
   the `[:12]` window; 0 of them have a mark inside, so subject counts are
   unaffected. Uncorrected.
3. **18 rows** where a page-level closed rectangle is within 1 pt of the measured
   boundaries but the boundary-anchored reconstruction did not admit it. Visually
   these are wall/detail spans without element marks; the exact reconstruction
   difference is not yet proven.
4. **Member length, plate/part designations and view overalls** are not element
   subjects. Recovering them is new capability, not a defect fix; it would add new
   properties and new comparison surfaces.
5. **No real-world discrepancy** exists in the reference collection; all detection
   claims beyond the 13 equal comparisons remain synthetic (CORE-Q1 9/9).
6. **Sampling.** 55 rows were rendered; 13 were visually inspected by the
   implementing agent. The other 42 are rendered and manifest-linked for human
   review. No human engineer reviewed the crops in this slice.
7. **OCR** contributed 0 annotations and 0 comparisons to this reference run
   (4 OCR pages). The change does not touch the OCR path.

## L. Recommended next bounded engineering task

**Subject-vocabulary authority for plan marks.** Close K-1 in one bounded slice:
make `_mark_labels` apply the same V-family view-label exclusion that
`_view_heading_mark` already documents, and add the printed Icelandic view words
(`ÁSYND`, `SNIÐ`, `DEILI`) to the view-word context list, with an adversarial
negative fixture that puts a view label inside a measured footprint. Expected
reference effect: zero associations lost (the V labels are outside every footprint),
one false-association path closed. It is a second correction and must not be
combined with anything else.

Second, independent candidate (not authorised, not started): the candidate-window
ordering in `SpatialIndex.rectangles_with_axis_bounds` (E-2), which would recover
15 footprint associations without changing subject counts; it needs its own
adversarial proof that no existing footprint selection changes.

---

## Final reporting

1. **Starting HEAD** `6072548`; **ending HEAD** `60aa05a` (the CORE-Q2
   checkpoint), followed only by this identifier-recording documentation commit.
2. **Final tree/worktree**: checkpoint tree
   `8a3b5e5c3cd16f2831868b8fdb3b51e921d345ae`; worktree clean after the commit.
3. **126-row investigation**: fully completed. The 126 + 54 split was re-derived
   exactly; 0 of the 54 were eligible marks; no row is unaccounted for.
4. **Source crops independently examined**: 55 rendered, 13 visually inspected.
5. **Potentially valid associations**: 0 recoverable rows; 53 already associated
   and verified correct on the samples inspected.
6. **Correct refusals**: 1 549 preserved; 18 are explicit ambiguity refusals.
7. **Proven implementation defects**: 2 (the corrected competing-mark defect; the
   uncorrected candidate-window defect). One further false-association risk
   (V-family labels) is proven but not corrected.
8. **Production correction justified**: yes — one, fail-closed, zero reference
   effect.
9. **Before/after association counts**: 53 → 53 (reference); synthetic adversarial
   12/14 → 14/14.
10. **Incorrect associations / false discrepancies**: 0 / 0 in the reference set;
    the synthetic baseline's 1 false association is now refused.
11. **Downstream comparison changes**: none (13 equal / 0 different / 0 findings).
12. **Tests**: 2 679 passed, 4 skipped, 1 pre-existing unrelated failure in the
    isolated full suite; focused suites green.
13. **Artifacts**: `CORE_Q2_SUBJECT_ASSOCIATION_QUALITY_RESULT.md`,
    `snapshots/core_q2/` (probes, classification, manifests, local crops, runs,
    suite result), two new test files, the Phase 5H/5I re-baseline records.
14. **Commits**: the CORE-Q2 checkpoint commit (implementation + tests + evidence +
    docs); no push.
15. **Next step**: the V-family/view-word subject-vocabulary slice (L), with the
    candidate-window ordering as a separate later option.

**Status language.** PROVEN: the exact funnel, the 54 reclassification, the
competing-mark defect and its baseline failure, the zero reference effect, the
preserved refusals/comparisons. IMPLEMENTED: the single ambiguity rule, its
evidence payload, the fixtures and the logged re-baseline. VERIFIED: production
pipeline for the reference collection and every adversarial scene, full isolated
Python suite. NOT VERIFIED: desktop/Rust suites (no change), single-process full
suite, human engineering review of the crops, installed application. BLOCKED: none
for this scope.

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW
