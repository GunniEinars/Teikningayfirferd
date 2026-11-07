# GENERALIZATION-4 — Engineering Subject Binding, View Qualification and Evidence-Grounded Comparison

**Date:** 2026-11-06
**Source baseline:** `3141097df918d278950f2cf5b1f89bef6e6a0501`
**Status:** comparator-level engineering comparison **PROVEN**; production integration **BLOCKED**
**Verdict:** **IMPLEMENTATION BLOCKED**

This is a self-assessment. It has not been independently reviewed or certified.

---

## 1. Executive result

The unchanged GENERALIZATION-1 baseline contains **2,453 dimension annotations and
0 admitted engineering comparisons** across 19 real drawing sets. GENERALIZATION-4
adds a read-only, source-backed audit of every located native dimension and
proves that the existing comparator **can** admit one genuinely correct
cross-submission equality:

> **case-USK23070155 — printed 1445 mm — two archive submissions of the same
> drawing, same printed project number and drawing title, same 1:50 scale,
> different printed dates and source files, identical dimension-line and boundary
> coordinates. The unchanged `skill_dimension.compare_dimension_pairs` returns
> exactly one `equal` pair and no conflict.**

That result is **not integrated into the running application**. The production
identity layer persists both pages as `identity_source=none`, and no production
correspondence adapter supplies the layout identity to the comparison run. The
application therefore still reports 0 comparisons on this corpus.

The primary completion criterion — a **production** improvement over the
0-comparison baseline — is **not met**. The blocker is precise and is recorded in
§9.

---

## 2. Phase 1 — Source-backed capability inventory

No production module was modified. The following existing owners were inspected
and used by the read-only evidence tools.

| Stage | Canonical owner | Functions inspected |
|---|---|---|
| Native text and geometry | `bim_engine/spatial_geometry.py` | `Segment`, `Rectangle`, `SpatialIndex`, `rectangle_at`, `near_point` |
| View detection and scale | `bim_engine/drawing_views.py` | `detect_drawing_views` (817), `_closed_view_frames` (706), `_group_declarations` (727), `_assign` (1118), `store_drawing_views` (1386) |
| Unit/scale authority | `bim_engine/drawing_views.py` | `detect_unit_authority` (320), `unit_status_for` (360) |
| Annotation binding | `bim_engine/dimension_annotations.py` | `_candidate_lines` (1632), `_termination` (1422), `_termination_corroborated_boundaries` (1506), `_status_for` (1838), `detect_dimension_annotations` (2150) |
| Geometric subject association | `bim_engine/dimension_annotations.py` | `_local_rectangles` (1893), `_associate_geometry` (1949), `_mark_association` (909), `_member_profile_association` (1112), `_view_heading_association` (1357) |
| Tagged chains | `bim_engine/tagged_dimensions.py` | `detect_tagged_dimension_evidence` (886), `detect_tagged_dimension_chains` (1535), `chain_evidence_compatibility` (165) |
| Comparison adapter | `bim_engine/skill_dimension.py` | `general_annotation_dimensions` (1684), `dimension_subject` (2281), `compare_dimension_pairs` (2327), `_same_page_view_pair_allowed` (2449) |
| Same-sheet cross-view | `bim_engine/cross_view_comparison.py` | `chain_view_membership` (247), `build_cross_view_inputs` (592), `compare_cross_view` (1018) |
| Cross-revision / graph | `bim_engine/native_dimension_comparison.py` | `_admitted_observations` (1689), `_general_annotation_subjects` (1852), `_cross_view_subject_observations` (3248), `_run_cross_view_pass` (3282), `run_native_dimension_comparison` (3602) |
| View references | `bim_engine/view_references.py` | read-only projection (CORE-Q5/Q6) |
| Report/finding provenance | `bim_engine/review_contract.py`, `bim_engine/report.py` | read-only inspection only |

**Architectural conclusion.** There is one authoritative comparison path:
`DimensionObservation` → `dimension_subject` → `compare_dimension_pairs` →
`visual_comparisons`/`visual_findings`. The evidence tools in this increment call
that same comparator; they do not create a second engine or evidence store.

---

## 3. Baseline (unchanged)

From `snapshots/generalization_1/baseline-summary.json`:

| Metric | Value |
|---|---|
| Sets / files / pages | 19 / 201 / 469 |
| Dimension annotations | 2,453 |
| Comparison-eligible annotations | **0** |
| Admitted chains | 0 |
| Admitted comparisons | **0** |
| Findings | 2 (R-E1/R-H1 identity, not engineering comparisons) |
| Coverage | 11 not_analyzed, 8 partially_analyzed, 0 analyzed |

No baseline row was reinterpreted or deleted.

---

## 4. Phase 2 — Ground truth method

`GENERALIZATION_4_GROUND_TRUTH.json` records a bounded 14-row sample plus one
positive pair. It is explicitly **not a complete answer key**.

Method:

1. The source PDFs were rendered and inspected; the printed values and
   stored-frame coordinates were cross-checked against the source PDF text layer.
2. Each row records the original PDF SHA-256, page UID, page index, printed
   value, engineering orientation, scale, dimension line, boundaries, span and
   annotation key.
3. Engineering-subject labels are recorded as `comparison_justified=false` with
   an explicit refusal stage unless the value-independent identity conditions are
   met. The one positive row is the duplicate-submission 1445 mm pair.
4. Rows that require a drafter/engineer judgement are marked; no relationship was
   invented from a numeric coincidence.
5. Original PDFs remain outside Git. Raw printed project metadata is withheld from
   the committed evidence and replaced by hashes/booleans.

---

## 5. Phase 3/4/5 — The three binding stages, measured

`snapshots/generalization_4/measurements.json` replays every supported dimension
against the persisted geometry. The stages are kept separate:

| Stage | Meaning | Result on 82 supported dimensions |
|---|---|---|
| **A. Annotation binding** | printed value ↔ real dimension line + termination geometry | 82/82 have two reconstructed terminations; 82/82 have explicit scale agreement |
| **B. Subject binding** | dimension line ↔ the structural boundary it measures | 20 have a unique structural return stroke at both ends; **62 have no structural boundary at one end** |
| **C. Engineering identity** | the same subject represented in a second qualified view/sheet/revision | **0** carry a persisted value-independent identity |

For the 82 supported dimensions the first blocking stage is:

- `subject_binding`: **62**
- `engineering_identity`: **20**
- `annotation_binding`: 0
- `scale_authority`: 0 among `supported`; scale is the blocker for the 536
  `ambiguous` rows and is reported separately below.

### 5.1 Scale authority

The engine correctly refuses a page-global scale where no local declaration is
grounded. Examples:

- `case-USK23080234`: 176 `ambiguous` + 5 `observed` + 7 `refused`, 0 supported;
  no native title-block fields and no scale declaration were found.
- `case-USK24020089`: 126 `ambiguous` + 35 `observed`, 0 supported.
- `case-USK23070155`: 1,458 `observed` (raster/no native vector text), 11
  supported.

These are truthful abstentions. The mission's warning against unnecessary blanket
refusals is respected by keeping the printed annotations as evidence; no
scale-inferred geometric comparison is admitted.

### 5.2 Competing and absent subject evidence

The audit records, for every supported dimension, whether the extension line ends
on a real collinear structural stroke. It never promotes a nearest candidate to a
subject. Where two distinct coordinates compete, the result is `ambiguous`; where
no structural stroke exists, the result is `no_structural_boundary`.

---

## 6. Phase 6 — Candidate comparison audit

Across all 19 sets, the audit found:

| Candidate class | Count | Result |
|---|---|---|
| Same-value cross-page pairs | **11** | 0 have a shared value-independent identity |
| Same-value same-page groups | **5** (1624×4, 371×4, 1180×2, 2155×2, 45×2) | all assigned to one merged view |
| Admitted at comparator level | **1** (duplicate submission, 1445 mm) | equal |
| Admitted in production | **0** | blocked |

The 11 cross-page candidates are refuted for one of two reasons:

1. **No distinct authoritative view** — `case-USK24030047` page 5 (`e6e6f011`)
   contains two gable sections, but the view detector assigns all 26 supported
   dimensions to a single view key (`ad7359a6…`). The two section clusters have a
   translation-invariant structural-segment Jaccard of **0.6984**, below the
   conservative 0.95 correspondence threshold; they are not congruent duplicate
   views. See `snapshots/generalization_4/candidate_refusals.json`.
2. **No machine-readable printed identity** — `case-USK23020107` dimensions are
   anchored to printed manhole/pipe labels in a **Type0 Identity-H** subset with
   **no ToUnicode map** (font `font000000002c199c71`). The extracted label data is
   control-glyph codepoints, not a value-independent identifier. The same raw
   glyph runs recur in unrelated positions, so they are not proven unique
   identifiers. No label-pair comparison is admitted.

The 5 same-page groups are refused because the comparator never treats two
readings of one view as independent corroboration, and the two sections were not
separated into distinct views.

### 6.1 The one proven comparison

**File:** `snapshots/generalization_4/duplicate_layout_proof.json`
**Comparator:** unchanged `skill_dimension.compare_dimension_pairs`

| Evidence | Source | Target |
|---|---|---|
| Source PDF SHA-256 | `e17575ce…34f8` | `16a54567…01c8` |
| Page index | 4 | 3 |
| Page UID | `c589cd76…e9b4` | `ca4b65e2…f121` |
| Annotation key | `8219471a…0d77` | `ef370d09…232a` |
| Printed value | 1445 | 1445 |
| Orientation | H | H |
| Dimension line (pt) | 1245.659912 | 1245.659912 |
| Boundaries (pt) | 2387.919922 / 2469.819824 | 2387.919922 / 2469.819824 |
| Scale | 1:50 | 1:50 |

Identity conditions (all verified):

- same printed project number,
- same printed drawing title,
- same scale,
- different printed date / archive submission,
- different source file,
- page-structure Jaccard **0.9563** (≥ 0.95).

The identity is value-independent: it uses the printed project/title/scale,
distinct submission, and the exact dimension coordinates. The printed 1445 is
never used to decide that the two sides correspond.

Comparator result: **1 equal pair, 0 conflicts, 0 incompatible, 0 refused
unrelated.** Outcome: `equal`.

The scan over all 19 sets (`duplicate_layout_scan.json`) finds this as the only
provable duplicate-submission pair. Transfer to an unrelated family is therefore
**not demonstrated**.

---

## 7. False-comparison and missed-comparison analysis

- **Incorrect comparisons admitted:** 0.
- **False associations created:** 0.
- **Nearest-wins associations:** 0; competing candidates are recorded as
  ambiguous.
- **Missed proven pairs:** 1 at the production level (the 1445 duplicate
  submission is proven at comparator level but not written by the app). It is not
  a missed *admissible* pair.
- **Missed unproven pairs:** the 11 cross-page and 5 same-page candidates remain
  unadmitted because identity/view authority is missing. They are not counted as
  false negatives because no independent label establishes the subject
  correspondence.
- **Precision/recall:** **not computed.** The sample is bounded, the negative
  labels are author judgements, and there is only one positive. Reporting a
  percentage would be misleading.

---

## 8. Phase 7 — Generalization and adversarial cases

Development/validation/held-out partitions are preserved from GENERALIZATION-1.
No tuning was performed against the held-out partition in this increment.

Negative/adversarial cases exercised by the audit:

| Case | Expected | Observed |
|---|---|---|
| Two values in one merged view (`e6e6f011` 1624/371/1180/2155/45) | refuse | refused |
| Two sections with similar but non-congruent structure | refuse | refused (Jaccard 0.6984) |
| Opaque Identity-H labels (USK23020107) | refuse | refused |
| Nearest structural stroke only | refuse | no nearest-wins path |
| No scale declaration (USK23080234) | refuse geometric comparison | refused, value retained as `ambiguous` |
| Two different locations with the same value (787 pair) | refuse | refused (geometry offset) |
| Near-duplicate 1350 pair with a 1.32 pt line offset | refuse | refused |
| Duplicate submission with identical geometry | allow equality | **admitted, equal** |
| Different-value pair | would be a finding | none present in the proven pair |

The one admitted pair is an equality, not a defect. That is the correct result for
two archive submissions of the same drawing.

---

## 9. Production blocker and next highest-value task

### Why the app still reports zero

1. **Identity resolution.** Both duplicate-submission pages are persisted as
   `identity_source=none`, even though their native title blocks carry the same
   printed project number and drawing title. The identity layer does not promote
   that pair to a drawing identity.
2. **No correspondence adapter.** The existing cross-revision adapter requires a
   complete printed drawing number and an explicit revision. These sheets carry a
   project number, a drawing title and printed dates, but neither a sheet number
   nor a revision letter. No production adapter supplies the duplicate-layout
   identity to `compare_dimension_pairs`.
3. **Record/report integration.** Adding a new comparison provenance type touches
   `_enrich_candidate`, the review contract, the PDF labels, the Results status
   helper and the version registry. That is a broad slice, not a bounded patch.

### Recommended next task (highest value first)

1. **Promote printed project + drawing title + scale + date to a conservative
   drawing identity** when a native title block supplies all of them, with
   explicit ambiguity refusal. This unlocks the duplicate-submission pair without
   weakening any existing identity rule.
2. **Add a duplicate-submission layout correspondence adapter** with exactly the
   conditions proven here: same printed project/title/scale, different printed
   date/source, page-structure Jaccard ≥ 0.95, identical dimension geometry. Feed
   it through `compare_dimension_pairs` and persist through the existing V1
   record path with a distinct advisory provenance.
3. **Separate merged page-scope views** (closed-frame/spatial-separation
   detection) for `case-USK24030047`.
4. **Machine-readable label identity** for Identity-H fonts without ToUnicode
   (glyph-shape matching or OCR corroboration), then label-pair binding.
5. **Do not infer scale** where no printed declaration exists; keep the truthful
   abstention and the reviewer-visible reason.

Do not convert a confirmed duplicate submission into a design-defect finding. It
is an equality unless the printed values differ.

---

## 10. Native application and regression

- **Native UI integration:** **NOT IMPLEMENTED / NOT VERIFIED.** No production
  comparison is written, so there is no new fact to display, mark, review, export
  or attribute. The DEV dimension inspector would show the new evidence fields
  only if the production detector were changed, which this increment deliberately
  does not do.
- **Installed MAIN data:** untouched.
- **0.9.5 accepted release:** untouched.
- **Regression:** focused `tests/test_core_q1_detection_quality.py` — **9 passed**
  (2.29 s). The full suite was not run because no production source changed.
- **Performance:** the read-only tools run in 1.36 s (subject gap), 0.55 s
  (candidate refusals) and 0.76 s (duplicate-layout scan) on the baseline data.
  No production runtime or memory impact.

---

## 11. Deliverables

| File | Contents |
|---|---|
| `GENERALIZATION_4_ENGINEERING_ACCEPTANCE.md` | This report |
| `GENERALIZATION_4_GROUND_TRUTH.json` | 14 bounded independently labelled rows + one positive pair |
| `GENERALIZATION_4_COMPARISON_EVIDENCE.json` | Candidate refusals, the comparator-level proof, and the production-blocker statement |
| `snapshots/generalization_4/measurements.json` | Every supported annotation's binding stage and the 11 cross-page candidate audit |
| `snapshots/generalization_4/candidate_refusals.json` | Reproduced reasons: merged view, section Jaccard, opaque font |
| `snapshots/generalization_4/duplicate_layout_proof.json` | The one real equal comparison with both source locations |
| `snapshots/generalization_4/duplicate_layout_scan.json` | All-set duplicate-layout scan (1 equal, 0 different) |
| `snapshots/generalization_4/tools/*.py` | Read-only reproduction tools |

### Reproduction

```powershell
$corpus = "C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final"
python snapshots\generalization_4\tools\measure_subject_gap.py --analysis $corpus --out snapshots\generalization_4\measurements.json
python snapshots\generalization_4\tools\verify_candidate_refusals.py --analysis $corpus --out snapshots\generalization_4\candidate_refusals.json
python snapshots\generalization_4\tools\admit_duplicate_layout_comparison.py --analysis $corpus --out snapshots\generalization_4\duplicate_layout_proof.json
python snapshots\generalization_4\tools\scan_duplicate_layouts.py --analysis $corpus --out snapshots\generalization_4\duplicate_layout_scan.json
python snapshots\generalization_4\tools\build_comparison_evidence.py --measurements snapshots\generalization_4\measurements.json --refusals snapshots\generalization_4\candidate_refusals.json --duplicate-proof snapshots\generalization_4\duplicate_layout_proof.json --duplicate-scan snapshots\generalization_4\duplicate_layout_scan.json --out GENERALIZATION_4_COMPARISON_EVIDENCE.json
python snapshots\generalization_4\tools\build_ground_truth.py --out GENERALIZATION_4_GROUND_TRUTH.json
```

---

## 12. Remaining limitations

- The proven comparison is an **equality between duplicate submissions**, not a
  detected design defect. It demonstrates identity and comparison mechanics, not
  discrepancy detection.
- Only **one** drawing family produced a provable pair. Cross-family transfer is
  not demonstrated.
- The view detector merges two clearly separate section views on
  `case-USK24030047` page 5; the same-page cross-view path cannot run there.
- Labels rendered with Identity-H subsets without ToUnicode are not readable as
  engineering identifiers. No OCR-derived identity was used for a comparison.
- Scale remains unresolved on large parts of the corpus; those annotations are
  retained but not converted into geometric comparisons.
- The audit's structural-return-stroke probe is diagnostic, not engineering
  truth; it is used only to explain the blocker, never to admit a comparison.
- This increment is a self-assessment. It is not independently reviewed,
  certified, released or installed.

---

## 13. Explicit non-actions

No production source, schema, configuration, installed MAIN data, USB contents,
installer, release or accepted artifact was changed. Nothing was pushed or
distributed. The 0.9.5 technical-drafter release remains untouched.

---

## 14. Successor: GENERALIZATION-4A production integration

The production-integration blocker recorded in this document is addressed by
**GENERALIZATION-4A** (`GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`,
`GENERALIZATION_4A_COMPARISON_EVIDENCE.json`, `snapshots/generalization_4a/`).
That slice adds a value-blind duplicate-submission correspondence adapter and
wires it through the existing V1 comparison/persistence/Results/report/
assistant paths. It admits the real `case-USK23070155` 1445 mm equality as a
persisted production comparison and refuses independently labelled unrelated
cases. It does **not** change the comparator, schema, provider, OCR/VLM or
installed data, and it is not arbitrary drawing-set generalization.
