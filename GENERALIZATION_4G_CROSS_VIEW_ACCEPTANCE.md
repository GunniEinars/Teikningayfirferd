# GENERALIZATION-4G — CROSS-DRAWING PRINTED REFERENCES AND REAL-CORPUS SUBJECT-CORRESPONDENCE QUALIFICATION

Date: 2026-11-07
Status: implemented in source, uncommitted, unreleased, not independently reviewed.
Verdict: **IMPLEMENTATION BLOCKED on the requested same-component/same-property
cross-view milestone.** The bounded cross-drawing printed-reference distinction
is implemented, verified and ready for adversarial review.

> **G4H correction (2026-11-07).** GENERALIZATION-4H audited this change. The
> navigation distinction is retained, but two authority details were corrected:
> the printed base now requires proven native/fused printed authority before a
> cross-drawing revision difference is accepted, and the drawing-set review no
> longer re-opens an admitted cross-drawing revision-difference link as an
> unresolved revision question. See `GENERALIZATION_4H_AUTHORITY_AUDIT.md`. The
> G4G counts (289 admitted / 244 distinct view pairs / 0 subjects / 0
> comparisons) are unchanged; `references_needing_review` is corrected from 467
> to 191 and `revision_conflict_records` from 276 to 0.

## 1. What was asked and what was found

GENERALIZATION-4G asked for a real, independently justified same-component or
same-property cross-view relationship that was previously unavailable, with a
comparison only when the evidence supports it, and with refusals for unsupported
claims.

Both authorized real corpora were searched before any production change:

| Corpus | Size | Cross-drawing printed callouts | Same-subject cross-view correspondence |
|---|---|---:|---:|
| Preserved 19-family corpus | 469 pages / 2,453 annotations / 82 supported / 80 stage D / 2 stage E / 496 views | 0 | 0 |
| Preserved 44-sheet native reference collection | 44 pages / 44 identities / 2,983 annotations / 1,485 supported / 70 subject observations / 10 distinct identities / 13 equal type-level comparisons | 494 | 0 |

The 19-family corpus has one callout family; its callouts are local/same-page and
the G4F F.3 pointer is region/assembly scope with no target stage-E subject. The
44-sheet collection has many real cross-drawing detail references, but no source
callout carries a native leader to a unique source component, and the target
details carry type-level components only. **No real same-component or
same-property cross-view case is available at the required evidence level.**

The mandatory checkpoint therefore applies: no new heuristic was invented around
F.3, and no speculative open-geometry subject was promoted.

## 2. The real evidence gap, precisely

### 2.1 Cross-drawing callouts have no source pointer

The 44-sheet cross-drawing convention is a printed balloon (for example `4`)
above a printed target drawing number, with a leader to the relevant drawing
group. It is not the local dotted-callout convention that G4E/G4F localizes. The
engine's `printed_callouts` / `source_pointer` path requires a real leader and a
closed local component; a cross-drawing balloon is text plus a navigation
reference. Choosing the nearest component was explicitly rejected: G4F forbids
proximity-only subject selection.

### 2.2 The plan pad dimensions have no admitted geometric span

The real U1/U2 plan spans were refused by the termination-anchor check:
`recorded_terminations_do_not_bound_the_recorded_span`. Without an admitted
stage-D footprint there is nothing to bind to a grid node. On the relevant sheets
the confirmed grid axes are vertical-only, so no grid intersection exists. A
grid-qualified column/pad identity is therefore not provable from the persisted
evidence.

### 2.3 The target details carry type, not instance

The target details show type-level components (a profile type and a measured
extent). A shared profile label is not global instance identity (G4E). The
source and target extents that exist are different property directions, so no
same-property pair is available. This is correctly a negative case, not a missed
comparison.

### 2.4 No independent drafter/engineer sign-off

The review is a developer visual and persisted-evidence check. No qualified
technical drafter or engineer was available in this session to certify a
physical-instance identity. Any future same-subject claim still needs that
independent sign-off.

## 3. The bounded correction that the real evidence did justify

While qualifying the real cross-drawing references, a genuine over-refusal was
found and corrected.

`view_references.py` used the Phase 21 title-block revision guard for **all**
view links. That guard was written for two revisions of the **same** printed
drawing (CORE 3B owns that proof). Two independent drawings have independent
revision histories; a printed detail callout between them is explicit
navigation evidence, and a revision difference does not invalidate it.

The guard is now a **same-printed-base** guard:

- same normalized printed drawing + different revisions → still refused
  (`source_target_revision_mismatch`; CORE 3B owns it);
- different normalized printed drawings + different revisions → admitted as a
  cross-drawing view reference, with both revisions and
  `revision_difference_accepted=true` persisted;
- unknown printed base + different revisions → still refused (fail closed).

The link's authority is unchanged: `comparison_admitted=false`,
`comparison_record_written=false`, no subject identity, no property binding, no
finding. The existing unique-target-view, bare-marker, source-view-grounding,
scale, direction and comparison gates remain in force.

### Versions

- `VIEW_REFERENCE_VERSION` `view-reference/1.3.0` → `view-reference/1.4.0`
- `CONTRACT_VERSION` `1.35.0` → `1.36.0`
- `INDEX_RULE_VERSION` stays 2.9.10 (no extraction or annotation evidence changed)
- Schema v18 unchanged.

The read-only projection, the bridge link record, the Results view-reference
inspector and the desktop types expose `revision_relationship` and
`revision_difference_accepted`. The detail modal shows the revision difference
(for example `G → C`) under the target-heading row.

## 4. Real measurements

### 4.1 Before → after on the 44-sheet collection

| Metric | Before | After |
|---|---:|---:|
| View links admitted | 13 | **289** |
| View links refused | 321 | 45 |
| View links unresolved | 408 | 408 |
| Self references | 2 | 2 |
| Distinct source views | 3 | 18 |
| Distinct target views | 10 | 104 |
| Distinct target drawings | 2 | 10 |
| Distinct view pairs | 13 | **244** |
| Reciprocal printed page references | 10 | **224** |
| Native source subject candidates | 21 | 1,003 |
| Native target subject candidates | 0 | 0 |
| Native subject matches | 0 | 0 |
| Comparisons written | 13 | 13 |
| Findings | 0 | 0 |

The 276 new admissions are exactly the cross-drawing revision-difference links.
All 13 prior admissions are preserved (12 cross-drawing same-revision and 1
same-drawing link). The 45 remaining refusals are real source-view-unresolved
references; the 408 unresolved are target-view-not-located or non-callout
references. No target engineering subject exists, so no comparison is possible.

### 4.2 Engineering outcomes are unchanged

The fresh 44-sheet run after the correction is identical in engineering content:

- 44 pages / 44 identities / 1,485 supported annotations / 70 subject
  observations / 10 distinct identities;
- 13 equal type-level comparisons / 0 different / 0 incompatible / 0 findings;
- `cross_view_status=completed`, 0 cross-view pairs considered/admitted;
- `view_reference_status=not_applicable`, 0 subject pairs considered/admitted;
- `engineering_complete=true`.

### 4.3 The 19-family corpus is row-identical

The five local callouts in the 19-family callout family are preserved; every
other family has zero view links; zero cross-drawing revision-difference links
exist there.
The G4A `1445 mm` equality and the G4C/D/E/F evidence are unchanged.

### 4.4 Runtime and memory

- Full 44-sheet run: extract 4.67 s, index 13.85 s, detect 0.76 s, total 19.28 s.
- View-reference projection: 1.148 s; process peak working set 210.1 MB.
- The projection still evaluates the same 744 references; the extra work is the
  native source-subject evaluation for the newly admitted source views. No
  extraction, indexing, OCR, provider or scheduler work was added.

## 5. Real positive examples and independent ground truth

The real positive examples are **view-reference** relationships, not same-subject
claims. Four are recorded in `GENERALIZATION_4G_GROUND_TRUTH.json`:

| ID | Source | Target | Printed label | Target heading | Revisions | Reciprocal | Outcome |
|---|---|---|---|---|---|---:|---|
| GT-01 | SHEET-037 | SHEET-044 | 4 | 4 SNIÐ | B → A | yes | admitted view reference |
| GT-02 | SHEET-032 | SHEET-041 | 4 | 4 SNIÐ | B → A | yes | admitted view reference |
| GT-03 | SHEET-038 | SHEET-041 | 3 | 3 SNIÐ | B → A | no | admitted view reference |
| GT-04 | SHEET-016 | SHEET-021 | 1 | 1 SNIÐ | F → F | yes | preserved prior link |

The independent reason is printed content, not values: the source prints the
detail label over the target drawing number; the target prints the matching
detail heading; in three cases the target heading also prints the reciprocal
source drawing number. Rendered local crops were inspected for GT-01. The target
detail is a steel connection detail, not a uniquely identified source member.
**No same-component or same-property identity is proven.**

## 6. Negative and adversarial evaluation

The production projection refuses or leaves unresolved, correctly:

- a same-printed-base revision pair (revised test; CORE 3B owns it);
- two target views with the same printed label;
- a bare marker bubble with no printed title/scale note;
- a callout outside every grounded source view;
- an unknown printed base with a revision difference;
- a target drawing with no matching printed view heading;
- the real 45 source-view-unresolved and 408 target-unresolved references.

The correction cannot bypass the subject or comparison gates: on the real run it
creates zero target subjects, zero native matches, zero property comparisons and
zero findings. Same-type/different-direction and same-type/unrelated-component
cases remain non-comparisons. OCR-only and advisory dimensions remain
inadmissible.

## 7. Native integration

The actual Tauri/WebView2 debug source app was exercised against isolated
`BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` roots. No installed data, MAIN database,
DEMO21, USB, provider credential or production project was touched.

- Project A (44-sheet collection): Results showed 44/44 pages, 13 equal
  comparisons, 1 stored finding, 0 V2 work and 0 OCR pages. The view-reference
  section showed **289 supported**, 0 ambiguous, 45 refused, 408 unresolved, 104
  target views, 0 engineering subjects and 0 eligible comparisons.
- A cross-drawing detail modal showed the source and target PDF panes, one
  evidence box per pane, the target detail heading, the reciprocal page
  reference, the new revision-difference note (`G → C` in the inspected example)
  and `comparison not attempted`.
- Project B (a different real family, 4 PDFs / 20 pages / 5 local callouts / 0
  comparisons): its Results and view-reference section showed its own run and no
  project-A content.
- After a full app stop and relaunch, the project and run persisted and the
  view-reference section again reported 289 supported links.
- Both production report builders rendered from the same isolated run:
  management 5 pages, detailed 40 pages, 1 finding included, 0 warnings.
- The deterministic assistant answered truthfully: 13 comparisons, 13 equal, 0
  different, 0 refused, 0 unresolved, 0 incomplete, local/offline.
- No provider call was made. Native Save As and console-error capture were not
  automated in this slice.

## 8. Tests and regressions

| Suite | Result |
|---|---|
| Focused Python (view references, G4A–F, CORE-Q5/Q6/Q7, Stage 4B-P1) | 182 passed |
| New G4G tests | 8 passed |
| Desktop typecheck | passed |
| Desktop layout contract | 146/146 passed |
| Rust | 173 unit + 3 integration passed, 1 ignored |
| Packaging contracts | workspace_paths, release_publish, qualification, toolchain passed |
| Isolated Python suite | 254 files: 3,047 passed, 9 skipped, 3 failed (known baseline only), 0 crashes, 0 timeouts — see `snapshots/generalization_4g/suite-isolated.json` |

The new tests prove:

- cross-drawing, cross-revision, unique-target reference → admitted and persisted;
- same-printed-base revision pair → still refused;
- cross-drawing same-revision → legacy basis unchanged;
- unknown printed base → fail closed;
- ambiguous target view, bare marker, ungrounded source view → still refused;
- no subject/comparison authority is created by the revision distinction.

### Worker concurrency investigation

`tests/test_stage4c2_worker_pilot.py` passed 12/12 in isolation and the
load-sensitive observation test passed 10/10 repeated isolated runs. The prior
G4F failure was the timing-sensitive `max_active >= 2` observation under heavy
suite load; the engineering-equivalence, no-duplicate-work and provider-count
assertions passed. No worker defect was reproduced, no assertion was weakened
and no production code was changed.

## 9. Limitations and remaining blockers

- **The requested milestone is not met.** No real same-component or
  same-property cross-view relationship is proven.
- No new comparison is admitted; the 13 pre-existing equal type-level
  comparisons are unchanged.
- The drawing-set review still flags the 276 cross-drawing revision differences
  as open revision-authority review questions. The view-reference projection
  admits them as navigation evidence only; the two views are not presented as
  the same component.
- The real evidence is confined to one 44-sheet native reference family; it does
  not demonstrate transfer across unrelated real families for a same-subject
  relationship.
- There is no independent human engineer/drafter certification.
- Native Save As and console-error capture were not automated.
- The installed/frozen GUI, installer, release, USB and production data were not
  touched or re-verified.

## 10. Recommendation

The next highest-value workstream is **not** more callout heuristics. It is the
missing evidence stage that the real data identified:

1. a deterministic cross-drawing detail-callout pointer detector that can
   localize a numbered balloon's leader to native source geometry without
   nearest-element guessing; or
2. a deterministic grid-node component binding, but only after the plan pad
   dimension spans pass the termination-anchor gate and a horizontal grid axis
   with a real intersection exists in the persisted evidence.

Either would need a new independent positive example (preferably a second
unrelated family) and a qualified drafter/engineer sign-off before any
same-component claim. Until then, the system should keep reporting these links
as navigation/context evidence and refuse same-subject/comparison claims.

## 11. Deliverables

- `GENERALIZATION_4G_CROSS_VIEW_ACCEPTANCE.md` (this document)
- `GENERALIZATION_4G_GROUND_TRUTH.json`
- `GENERALIZATION_4G_CORRESPONDENCE_EVIDENCE.json`
- `snapshots/generalization_4g/` (sanitized measurement, native acceptance,
  GUI tools, README)
- Source changes: `bim_engine/view_references.py`,
  `bim_engine/review_contract.py`, `desktop/bridge/bim_bridge.py`,
  `desktop/src/types.ts`, `desktop/src/i18n.ts`,
  `desktop/src/views/nidurstodur.ts`, plus the G4G test file and version pins.

No Git push, production installer, tag, MAIN upgrade, USB modification or public
distribution was performed.
