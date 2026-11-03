# CORE-Q9 — Verified Grid-Span Subject Association

**Date:** 2026-11-02
**Slice:** CORE-Q9 (read-only investigation; at most one bounded correction)
**Result:** **NO-CHANGE — evidence gate passed, bounded-implementation gate blocked**
**Final verdict:** **IMPLEMENTATION BLOCKED — NO-CHANGE**

---

## A. Repository baseline and CORE-Q8 preservation

| Item | Value |
|---|---|
| Start HEAD | `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` |
| Start tree | `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| End HEAD | `1c97bcaf32f6941db0ac4c910c550b2c9243eecf` (unchanged) |
| End tree | `bb48f495ca609e9733cbe33d3947d6ce1a0a8e62` (unchanged) |
| Production changes | none |
| Commits | none |
| Push / tag / package / install | none |

**CORE-Q8 artifacts preserved.** The 15 untracked CORE-Q8 paths were present
before this slice and are unchanged:

| Artifact | SHA-256 |
|---|---|
| `CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md` | `628A5B03…41AF` |
| `snapshots/core_q8/regression.json` | `EE096B1E…BEF1` |
| `snapshots/core_q8/real-funnel.json` | `853744D7…E3DC` |
| `snapshots/core_q8/fixture-results.json` | `5FCDE83D…FA7D` |

The remaining CORE-Q8 test, tool and snapshot files were not edited. CORE-Q9
adds only `CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md` and
`snapshots/core_q9/`.

**PROVEN.** No reset, clean, checkout, stash or production-data access was
performed. The reference collection was read through an isolated disposable
run directory; `%LOCALAPPDATA%\Teikningayfirferd` was never opened.

---

## B. Current-code capability inventory

| Capability | Owner | State | Evidence |
|---|---|---|---|
| Native dimension extraction | `bim_engine/skill_dimension.py` → `extract_native_dimensions` | IMPLEMENTED, INTEGRATED, TESTED | Native observations on the real run; `tests/test_native_generalization.py`, `test_spatial_dimension_engine.py` |
| Grid-axis label extraction | `skill_dimension._axis_labels` | INCOMPLETE | Accepts only **single-character** labels: letter `A`–`H` in the top 25 %, digit `1`–`9` in the left 25 %; rejects the real `A8`/`A9` labels. Probe on the clearest plan sheet found **0** axes. |
| Grid-line geometry | `storage.page_geometry` (solid segments/ticks) | MISSING as a semantic grid model | No persisted grid line, bubble centroid or dash-dot line class; only dimension/extension geometry. |
| Grid bracket/spacing geometry | `skill_dimension._bracket`, `_valid_v_pair`, `_valid_h_pair` | INCOMPLETE | Brackets a dimension **token position** between consecutive labels; it is not an endpoint-to-grid-line verification. |
| Canonical grid vocabulary | `bim_engine/v2_element_binding.py` → `parse_grid_span`, `axis_token`, `grid_span_declaration_state`, `direction_for_element`, `verify_span_binding` | IMPLEMENTED, INTEGRATED, TESTED; INCOMPLETE for real labels | `_AXIS_LETTERS = A–H`, `_AXIS_DIGITS = 1–9`; `parse_grid_span("GRID A8-A9")` → `None`; `grid_span_declaration_state` → `not_a_grid_span`. |
| Tagged dimension chains | `skill_dimension` tagged-chain path | IMPLEMENTED, TESTED | `tests/test_tagged_dimension_chains.py`; not grid-specific. |
| Subject identity normalization | `dimension_subject`, `profiles.norm_identifier` | IMPLEMENTED | `(identifier, property, direction)` key; no grid subject is produced. |
| View / drawing reference resolution | `cross_drawing.build_cross_drawing_graph`, `view_references`, `_shared_section_context_pairs` | IMPLEMENTED, TESTED | 108 resolved page pairs; 13 existing comparisons; `tests/test_view_references.py`, `test_core_q5…q7`. |
| Source evidence / provenance | `evidence_geometry`, comparison `deterministic_json` anchors | IMPLEMENTED | Two-sided anchors and per-chain evidence; no grid-span evidence shape. |
| Native comparison admission | `native_dimension_comparison._admitted_observations`, `_general_annotation_subjects`, `compare_dimension_pairs` | IMPLEMENTED, TESTED; MISSING grid subject class | The V1 general-annotation adapter requires `mark_association.status == "associated"`; grid annotations have no mark association and are skipped. |
| Type-level vs instance-level scope | `TYPELEVEL:` subject prefix, `scope=type_level` | IMPLEMENTED | Existing advisory type-level comparisons. |
| Refusal / limitations | `mark_refusal`, comparison refusal codes, coverage limitations | IMPLEMENTED, TESTED | 475 refused endpoint candidates in the inventory; fixture refusal controls. |

**PROVEN.** A grid-span identity representation does **not** exist in the
reusable V1 comparison vocabulary. The only canonical grid parser is the V2
single-token parser, and it explicitly classifies a multi-character token as
`not_a_grid_span`. The native extractor's single-character axis rule therefore
finds no grid on the real plan sheets.

---

## C. Read-only grid-span inventory

**Method.** On an isolated 44-sheet native run, for every `supported`
`dimension_annotations` row:

1. Read both measured boundary coordinates and the dimension-line coordinate.
2. Read printed axis labels in the outer 4 %–12 % border band (outside the ISO
   sheet-zone ruler), of the form `<letter><digits>`, with a family carrying at
   least two distinct numeric labels on the page.
3. Require each endpoint to map to exactly one distinct label of the same
   family and border band, within 6 pt (analysis tolerance only).
4. Refuse a missing, competing, degenerate or incompatible label.

The tool is `snapshots/core_q9/tools/grid_span_inventory.py`; the output is
`snapshots/core_q9/grid-span-inventory.json`.

| Metric | Count |
|---|---|
| Pages with multi-character axis labels | 37 |
| Pages with confirmed endpoint matches | 20 |
| Confirmed endpoint matches (raw) | **127** |
| Refused endpoint candidates | **475** (474 no axis at an endpoint; 1 same axis at both ends) |
| Distinct `(sheet, orientation, axis pair, edge)` groups | 108 |
| Outermost-selected grid-span candidates | **108** (84 horizontal, 24 vertical) |
| Secondary/inset alternatives excluded | 19 (7 different-value, 12 duplicate-value) |
| Repeat groups | **13** (7 horizontal pairs × 12 sheets; 6 vertical pairs × 4 sheets) |
| Independently verified repeat relationships | **4** |

**Axis population.** The real sheets use one multi-character family
(`A1`…`A15`): `A1`–`A7` appear on the left border as horizontal grid lines, and
`A8`–`A15` appear on the top border as vertical grid lines. The canonical
single-character model can represent neither direction.

**Classification.**

| Class | Population |
|---|---|
| Confirmed structural grid spans (endpoint-on-axis, scale-agreeing, outermost) — **inventory only, not production admission** | 108 selected candidates; 4 relationships independently verified |
| Candidate spans pending independent review (all components extracted, not rendered in this slice) | 9 repeat groups (`A12`–`A15`, `A1`–`A7`) → **CANDIDATE_PENDING_REVIEW** |
| Ambiguous spans | 1 same-axis-at-both-ends; competing labels refused by construction |
| Non-grid dimensions | 474 endpoint candidates with no axis; 7 true inset/secondary values |
| OCR-only / insufficient authority | 0 in this native collection; the OCR-only fixture is refused |

**The inset hazard is real.** At `A9`–`A10`, three supported, scale-agreeing
dimensions have endpoints within 6 pt of the same axis pair: `5820`
(grid-to-grid), `5670`, and `5520` (inset/face dimensions). At `A14`–`A15`,
`8549` (grid) and `8520` (inset) both match. A production rule based on
endpoint proximity alone would bind the wrong dimension to the grid identity.
The inventory's outermost-selection is analysis only; it is **not** proposed as
a production admission rule.

**PROVEN.** Valid repeated grid spans exist in the reference collection.
**PROVEN.** The current production path emits **0** grid comparisons from them.

---

## D. Ground-truth repeat-span evaluation

Independently inspectable PDF evidence was rendered and inspected for the two
related plan quadrants `SHEET-010` and `SHEET-012` (separate parts of one
foundation plan; the existing comparison already joins them through the
`shared_section_reference_context` rule).

| Axis pair | Direction | Printed span | Sheets with the same selected value | Classification |
|---|---|---|---|---|
| `A8`–`A9` | horizontal | 7380 | 12 (verified pair: 010↔012) | **VERIFIED_COMPARABLE** |
| `A9`–`A10` | horizontal | 5820 | 12 (verified pair: 010↔012) | **VERIFIED_COMPARABLE** |
| `A10`–`A11` | horizontal | 7400 | 12 (verified pair: 010↔012) | **VERIFIED_COMPARABLE** |
| `A11`–`A12` | horizontal | 7580 | 12 (verified pair: 010↔012) | **VERIFIED_COMPARABLE** |
| `A12`–`A13` | horizontal | 7580 | 12 | CANDIDATE_PENDING_REVIEW |
| `A13`–`A14` | horizontal | 7400 | 12 | CANDIDATE_PENDING_REVIEW |
| `A14`–`A15` | horizontal | 8549 | 12 | CANDIDATE_PENDING_REVIEW |
| `A1`–`A2` | vertical | 5500 | 4 | CANDIDATE_PENDING_REVIEW |
| `A2`–`A3` | vertical | 7345 | 4 | CANDIDATE_PENDING_REVIEW |
| `A3`–`A4` | vertical | 7345 | 4 | CANDIDATE_PENDING_REVIEW |
| `A4`–`A5` | vertical | 7345 | 4 | CANDIDATE_PENDING_REVIEW |
| `A5`–`A6` | vertical | 7345 | 4 | CANDIDATE_PENDING_REVIEW |
| `A6`–`A7` | vertical | 5500 | 4 | CANDIDATE_PENDING_REVIEW |

**Why the four are verified.** On both rendered sheets the top-edge axis
bubbles `A8`–`A12` sit at the same x coordinates, and the extension lines of the
four top dimensions terminate on those coordinates. The values agree. The
sheets are already related by the existing shared section reference, and that
same pair already carries four of the 13 existing `U1`/`U2` comparisons.

**Why the rest are pending.** They are independently extracted and
value-consistent, but this slice rendered only the 010/012 pair. They are not
called verified. No pair is called comparable because a numerical value
matches; the axis-pair evidence is independent of the value.

**Correct refusals.** The `5670`/`5520`/`8520` different-value secondary
readings are `CORRECT_REFUSAL` for a grid-span identity (the `5670` and `8520`
cases were also visually identified as inset/face readings; `5520` is retained
as secondary pending review). The 474 no-axis candidates are not grid
dimensions. The one same-axis case is refused.

**PENDING_ENGINEER_REVIEW.** The two real candidate cross-view comparisons
reported by CORE-Q8 remain pending and were not promoted.

---

## E. Implementation gate decision

| Gate | Result |
|---|---|
| Repeated real grid spans exist | **PASS** (4 verified relationships; 13 repeat groups) |
| The axis pair is independently established, not from spacing | **PASS** for the verified four |
| Reproducible missing capability | **PASS** (canonical parser rejects `A8`; V1 adapter emits no grid subject) |
| One bounded correction reusing existing infrastructure | **FAIL** |
| No proximity/value-based subject authority | **FAIL** for endpoint-only matching (inset hazard) |
| No parallel grid model | Would require either a canonical model redesign or a parallel extractor |
| Truthful type-level presentation without contract/PDF/UI expansion | Not available in the current vocabulary |

**Decision:** the evidence gate passes, but the safe-bounded-correction gate
fails. **NO-CHANGE.**

---

## F. Grid-span identity and evidence contract (design prerequisite)

No contract is implemented. The prerequisite contract is:

```
grid_system_id     = normalized project + building/grid-family context
axis_pair_id       = unordered normalized {axis_a, axis_b} within grid_system_id
property           = grid_span_length          (never marked_element_extent,
                                                 member_transverse_extent,
                                                 view_overall_extent or
                                                 cross_section_width)
direction          = horizontal | vertical   (from displayed geometry, not the
                                               token's character class)
observation_view   = persisted view_key
relationship       = existing graph / shared-section / printed view reference
admission          = existing comparator, advisory type-level only
element_type       = grid_axis_span
provenance         = both axis labels (text, bbox, family, border, coordinate),
                     both dimension endpoints, dimension-line coordinate,
                     declared scale and scale error, view_key,
                     annotation_key, grid-vs-inset selection basis
```

Required before implementation:

1. **Canonical multi-character axis model.** Extend the shared
   `_axis_labels`/`parse_grid_span`/V2 binding vocabulary to
   `<family><number>` labels, with edge-based orientation (top/bottom = vertical
   grid line; left/right = horizontal grid line). Do not introduce a parallel
   V1-only extractor.
2. **Grid-line geometry authority.** Use the bubble centroid or the drawn grid
   line, not the text-bbox centre (observed label offsets up to 3.2 pt), and
   require the dimension extension line to terminate on that line.
3. **Deterministic grid-vs-inset classifier.** A validated outermost/chain rule
   (or equivalent) that selects the grid-to-grid reading and refuses
   `5670`/`5520`/`8520`-class insets. This must be independently engineer-checked.
4. **Grid-system scope.** Identical `A8` labels in unrelated structures must not
   converge. The existing relationship gate is necessary but not sufficient for
   a persistent subject identity.
5. **Truthful presentation.** Contract, Results and both PDFs must say
   "grid axis span", not "explicitly marked element"; a grid span is not a
   member, wall or column.
6. **Engineer review** of the four verified repeats and the pending cross-view
   candidates.

---

## G. Adversarial PDF fixtures

`snapshots/core_q9/tools/grid_fixture_matrix.py` writes real PDFs and runs the
production extraction → indexing → detection path. Results:
`snapshots/core_q9/fixture-results.json`.

| # | Case | Engineering expectation | Observed current behaviour | Match |
|---|---|---|---|---|
| 1 | Same `A8`–`A9`, equal 7380, related | admit equal grid comparison | 0 comparisons; 2 supported annotations | **No — missing capability** |
| 2 | Same `A8`–`A9`, 7380 vs 7900 | admit different | 0 comparisons | **No — missed discrepancy** |
| 3 | Different pairs (`A8`–`A9` vs `A10`–`A11`), equal 7380 | refuse | 0 comparisons | Yes (correct refusal) |
| 4 | Same labels, different projects/systems | refuse | 0 comparisons | Yes |
| 5 | Missing `A9` | refuse | 0 comparisons | Yes |
| 6 | Competing `A9` labels | refuse | 0 comparisons | Yes |
| 7 | Grid line present, endpoints offset 50 pt | refuse | 0 comparisons | Yes |
| 8 | Duplicate/overlapping axis labels | refuse | 0 comparisons | Yes |
| 9 | Rotated page (90°) | admit equal | 0 comparisons; 2 supported | **No — missing capability** |
| 10 | Reversed axis order | admit equal (canonical sort) | 0 comparisons | **No — missing capability** |
| 11 | Same labels, horizontal vs vertical | refuse | 0 comparisons | Yes |
| 12 | Printed 7380, drawn span 10 % long | refuse (scale) | 1 ambiguous annotation; 0 comparisons | Yes |
| 13 | Raster-only axis labels | refuse (OCR-only) | 0 comparisons | Yes |
| 14 | Marked member `Z1` adjacent to grid | member remains, no grid replacement | `TYPELEVEL:Z1` `comparable_equal`; 0 grid | Yes |
| 15 | Matching span, no relationship | refuse | 0 comparisons | Yes |

**Interpretation.** All 15 fixtures exercised the extraction path; 14 produced
at least one supported annotation, and case 12 correctly produced an ambiguous
(scale-disagreeing) annotation. The four admission cases fail because the
capability is absent, not because a grid rule is wrong. The ten refusal controls are correct
current behaviour but are *vacuous* with respect to a grid rule: they show that
the absent capability produces no false admissions. Case 14 proves the existing
marked-member path still admits `TYPELEVEL:Z1` alongside grid geometry.

**Synthetic success was not used to justify a production binding.**

---

## H. One bounded correction or NO-CHANGE

**NO-CHANGE.**

No production source, test, schema, contract, version constant, comparator,
provider, OCR model, scheduler, bridge, installer or installed data was
modified. The only additions are this report and read-only snapshot artifacts.

**Why not one bounded correction.** A correct grid-span subject cannot be
expressed in the current canonical vocabulary: the real labels are
multi-character, the parser deliberately rejects them, and the V1 adapter has no
grid subject class. Adding one safely would require the six-item redesign in
§F, plus independent engineer validation of the grid-vs-inset selection. Fitting
that into CORE-Q9 would replace the canonical grid vocabulary and add a new
comparison subject class across contract/PDF/UI — a broader architectural change
than the slice permits. Endpoint proximity is demonstrably unsafe (seven
different-value secondary/inset readings would bind to the grid pair).

---

## I. Before/after measurements

| Metric | Before | After |
|---|---|---|
| Confirmed grid-span observations | 0 production (108 read-only inventory candidates) | 0 production (NO-CHANGE) |
| Independently verified repeat-span pairs | 0 production (4 in the read-only inventory) | 0 production (NO-CHANGE) |
| Correct subject bindings | 0 grid | 0 grid |
| Incorrect subject bindings | 0 | 0 |
| Equal comparisons | 13 | 13 |
| True discrepancies detected | 0 real known; 1 synthetic planted | 0 real known; 1 synthetic planted (still missed) |
| False discrepancies | 0 | 0 |
| Correct refusals | 10/10 synthetic controls; 475 endpoint candidates; 7 different-value secondary/inset readings | 10/10 synthetic controls; 475 endpoint candidates; 7 different-value secondary/inset readings |
| Invalid comparison admissions | 0 | 0 |
| Two-sided evidence completeness | 13/13 existing comparisons | 13/13 existing comparisons |
| Processing time | 23.98 s total (44-sheet disposable run) | 23.98 s total (no production change) |

No comparison is counted as correct merely because its numerical values match.

---

## J. 44-sheet regression

Fresh native-only run on an isolated copy of the reference collection
(`snapshots/core_q9/regression.json`):

| Metric | Value |
|---|---|
| Pages / drawing identities | 44 / 44 |
| Annotation status | supported 1602, ambiguous 997, observed 217, partial 5, refused 162 |
| Subject observations / distinct identities | 55 / 6 |
| Comparisons | **13 equal**, 0 different, 0 findings |
| `engineering_complete` | true |
| Existing comparison records | **field-identical to CORE-Q8** |
| Timing (s) | extract 8.24, index 15.26, detect 0.48, total 23.98 |

The four verified grid pairs are in `SHEET-010` ↔ `SHEET-012`, a pair that
already carries the existing `U1`/`U2` comparisons through the shared section
context. The 13 existing comparisons are preserved unchanged.

**VERIFIED.** The regression is identical to CORE-Q8; no previously admitted
result changed.

---

## K. Tests and known limitations

**Tests executed**

| Suite | Result |
|---|---|
| Focused grouped run, 23 files | **338 passed** in 125.72 s |
| Evidence/review-contract run, 5 files | **52 passed** in 9.23 s |
| Fresh-process isolated run, 28 files (`snapshots/core_q9/suite-isolated.json`) | **390 passed**, 0 failed, 0 errors, 0 crashes, 0 timeouts |
| CORE-Q1…Q8, CORE 3A/3B, view references, grid binding, evidence serialization | included above |
| 44-sheet real regression | 13/13 equal, 0 different, 0 findings |

**Limitations**

- The full 236-file single-process Python suite was **not** run. The
  long-lived CPython native access violation (`0xc0000005` in
  `python312.dll`) is unresolved; partitioned/fresh-process coverage must never
  be reported as a single-process full-suite pass.
- The pre-existing `run_liveness.py: socket` offline-security audit failure
  remains visible. It was not run or weakened in this slice.
- The 9 unrendered repeat groups and the two CORE-Q8 cross-view candidates
  remain **PENDING_ENGINEER_REVIEW**.
- The fixture matrix is synthetic characterization, not real-project accuracy.
- No installed GUI, installer, package, provider, OCR, VLM or network path was
  exercised.
- The inventory's 6 pt endpoint tolerance and outermost selection are analysis
  rules only; they are not production admission rules.

**NOT VERIFIED.** Any production grid-span comparison, any real discrepancy
detection from grid spans, any installed/UI behaviour.

---

## L. Single recommended next engineering task

**Build the canonical multi-character axis-label and grid-line geometry model,
then validate a deterministic grid-span-vs-inset classifier against the four
verified `A8`–`A12` repeats and the seven inset negatives, before any subject
admission.**

That is one coherent slice: it supplies the vocabulary and geometry authority
that the current model lacks, and its acceptance gate is the existing 44-sheet
regression plus an engineer-confirmed grid-vs-inset classification. A separate
later slice can then add the `grid_axis_span` subject and comparison projection.

---

## Evidence labels

| Label | Statement |
|---|---|
| **PROVEN** | The real collection uses multi-character `A1`–`A15` axis labels; the canonical parser returns `None`/`not_a_grid_span` for `GRID A8-A9`; the V1 adapter emits 0 grid subjects; 4 repeat relationships are independently verified; endpoint-only matching binds inset dimensions. |
| **IMPLEMENTED** | Nothing in production. Read-only inventory and fixture tools only. |
| **VERIFIED** | 44-sheet regression field-identical to CORE-Q8 (13 equal, 0 different, 0 findings); 390 tests pass in grouped and fresh-process modes; 15/15 fixtures exercised the pipeline; 10/10 refusal controls and the member control behave correctly. |
| **NOT VERIFIED** | Any production grid comparison; real discrepancy detection from grid spans; installed UI/installer behaviour. |
| **BLOCKED** | A safe bounded grid-span correction is blocked by the single-character canonical grid model, absent grid-line geometry authority, the grid-vs-inset property ambiguity, missing grid-system scope, and absent truthful grid presentation. |

## Artifacts

- `CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md`
- `snapshots/core_q9/README.md`
- `snapshots/core_q9/grid-span-inventory.json`
- `snapshots/core_q9/fixture-results.json`
- `snapshots/core_q9/regression.json`
- `snapshots/core_q9/before-after.json`
- `snapshots/core_q9/suite-isolated.json`
- `snapshots/core_q9/tools/grid_span_inventory.py`
- `snapshots/core_q9/tools/grid_fixture_matrix.py`

**Final verdict: IMPLEMENTATION BLOCKED — NO-CHANGE.**
