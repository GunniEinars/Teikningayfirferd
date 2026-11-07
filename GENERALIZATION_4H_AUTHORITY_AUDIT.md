# GENERALIZATION-4H — Engineering Authority Audit, Review Coverage and Real-World Qualification

Date: 2026-11-07
Scope owner: project owner (G4H authorization)
Status: implemented in source, uncommitted, unreleased and **not independently reviewed**

This record preserves the G4H authority audit, the smallest corrections it
justified, the review-coverage presentation changes, and the real-data evidence
bound to the 44-sheet reference run.

## 1. Evidence base and method

- Authorized corpus: the 44-sheet native reference collection used by
  GENERALIZATION-4E/4F/4G.
- A fresh disposable run was built with `snapshots/core_q8/tools/reference_run.py`
  and the view-reference projection was measured read-only.
- Combined source digest: `6e553d311163cfb1edb41211289fe543bd05a4794e400a4fb3c8aca65c248a45`
  (44 source files with recorded SHA-256).
- Sanitization: committed evidence uses `SHEET-NNN` labels, counts, values,
  units, scales, short hashes and status strings. It contains no client drawing
  number, project identifier, file name, path or drawing image.
- Tools:
  - `snapshots/generalization_4h/tools/audit_authority.py`
  - `snapshots/generalization_4h/tools/build_qualification_package.py`
  - `snapshots/generalization_4h/tools/setup_gui.py`
  - `snapshots/generalization_4h/tools/cdp_eval.ps1`
- Machine evidence:
  - `snapshots/generalization_4h/data/authority-audit.json`
  - `snapshots/generalization_4h/data/drafter-qualification-package.json`
  - `snapshots/generalization_4h/data/pilot-evaluation-template.json`
  - `snapshots/generalization_4h/data/native-acceptance.json`

The fresh run reproduced the G4G figures exactly before the corrections: 744
references, 494 printed callouts, 289 admitted view links, 45 refused, 408
unresolved, 2 self references, 244 distinct view pairs, 10 target drawings and
13 equal type-level comparisons.

## 2. Phase 1 — audit of the G4G revision-authority change

### 2.1 Why 276 additional references were admitted

The G4G change separated two cases that the earlier guard conflated:

1. Two records of the same printed drawing with different revisions are a
   revision relationship. The link remains refused because the revision proof
   is not established.
2. A printed callout from one drawing to a **different** printed drawing remains
   valid navigation even when the two drawings carry different revision letters,
   because independent drawings have independent revision histories.

The 276 new admissions are exactly the second case. Each has:

- a printed target drawing identifier,
- a resolved target page that matches that printed identifier,
- a printed callout label,
- exactly one printed target view heading equal to that label,
- two different proven printed drawing bases.

No body-text mention, bare marker bubble without a unique target heading, or
unresolved target page was admitted.

### 2.2 Correctness checks

| Check | Result |
|---|---|
| Admitted links | 289 |
| Cross-drawing admitted links | 288 |
| Same-drawing admitted links (same printed base, same revision) | 1 |
| Admitted same-printed-base revision mismatch | 0 |
| Admitted unknown printed base | 0 |
| Resolved target pages matching the printed reference identifier | 744 / 744 |
| Ambiguous target-view candidates | 0 |

The 744/744 target check compares the normalized printed reference text with the
resolved target page's printed identity. No admitted or refused link pointed at a
page whose printed identity contradicted the callout.

The six requested categories are kept separate on this run:

| Category | Count | Meaning here |
|---|---:|---|
| Printed drawing reference | 289 admitted (744 printed records) | A printed reference with a resolved target in the set |
| Navigation relationship | 289 | Admitted callout occurrence linking a source view to a target view |
| Revision relationship (same printed base, different revision) | 0 admitted; 0 refused | No such pair reaches the view layer in this corpus; the rule remains and is synthetically tested |
| Same-drawing revision candidate | 0 | No same-base revision candidate is present |
| Engineering subject correspondence | 0 | No value-independent same-subject target is admitted |
| Comparison-ready property relationship | 0 | No property comparison is admissible from the navigation links |

“289” is therefore a navigation/occurrence count, not 289 engineering subject
correspondences; the distinct documentary relationships are 244.

### 2.3 Occurrences versus documentary relationships

The 289 admitted links are **289 reference occurrences**, not 289 distinct
documentary relationships:

- 244 distinct `(source page, source view, printed label, target page, target
  view, target heading)` relationships;
- 45 repeated occurrences over 39 relationships (maximum 3);
- all repeated occurrences have different printed bounding boxes, so they are
  genuine repeated callouts, not duplicated extraction rows;
- 63 target views are reached by more than one admitted link and 59 by more than
  one distinct source view; that is expected for a detail sheet referenced from
  several plans.

The Results reference card now states both the admitted-link count (289) and the
distinct view-pair count (244), so a count of occurrences cannot be mistaken for
a count of independent documentary relationships.

### 2.4 Competing targets and collapse

46 source `(page, view, printed label)` groups reach more than one target view.
Each competing group resolves to a different target page/view, every admitted
label is part of its target heading, and no target view is reached by differing
labels or headings. That is not evidence of one source reference collapsing onto
a neighbouring target. Whether two target drawings genuinely both contain the
same detail number remains a reviewer question, not an engine claim.

### 2.5 Unknown or unproven printed identity now fails closed

The G4G text said an unknown printed base fails closed, but the code classified
the base from `normalized_identifier` regardless of identity authority. A
filename-suggestion or OCR-only identifier is not proof of a *printed* base.

The smallest correction is in `view_references.py`:

- `_printed_identity_base` returns the base only when both sides carry the
  native/fused printed authority (`identifier_authority=native_printed`);
- a missing, filename-only or OCR-only authority is `unknown`;
- an unknown base with a revision difference keeps the revision refusal;
- same-revision navigation is unaffected, so legitimate coverage is not reduced.

On the real corpus every page is native printed (44/44), so the counts are
unchanged.

### 2.6 Revision review inquiries were inconsistent and are corrected

The drawing-set review classified any admitted link whose source and target
revisions differ as `revision_authority_unresolved`. That re-opened all 276
admitted cross-drawing navigation links as unresolved revision questions:

- before: `references_needing_review=467`, `revision_conflict_records=276`,
  `view_references_resolved=12`;
- after: `references_needing_review=191`, `revision_conflict_records=0`,
  `view_references_resolved=288`.

The corrected rule in `drawing_set_review.py` keeps the revision category for a
refused same-base or unknown-base mismatch, and no longer applies it to an
admitted link between two independent printed drawings. The remaining 191 review
items are truthful evidence gaps:

- 158 callout targets where no unique printed target view heading matches the
  label (20 groups);
- 33 callouts whose source view could not be grounded (6 groups).

They are navigation review items, not engineering-subject claims. The 45
projection-level refusals and the 33 drawing-set source-view items are different
populations: the drawing-set review classifies printed callouts only, while the
projection also evaluates non-callout/self/document-level rows earlier.

### 2.7 Reports and assistant

- The Results reference card labels the links as navigation: “Þetta er leiðsögn,
  ekki sönnun um sömu einingu”, with `Efniseiningar: 0` and `Heimanlegir: 0`.
- The reference detail modal shows the printed callout, both views, the revision
  difference (`G → C`, “Útgáfumunur aðskilinna teikninga”), both PDF panes, and
  “comparison: not attempted”.
- The management and detailed reports keep the drawing-set/navigation section
  separate from comparison results.
- The deterministic assistant never treats a navigation link as an engineering
  subject correspondence.

## 3. Phase 2 — authority of the 13 type-level comparisons

The 13 current records are **five distinct value claims**, repeated over three
target pages, not 13 independent engineering claims:

| Claim | Records | Scope | Property | Authority |
|---|---:|---|---|---|
| HEB160, horizontal, 190 mm = 190 mm | 1 | type_level | member_transverse_extent | deterministic native advisory |
| U1, horizontal, 2000 mm = 2000 mm | 3 | type_level | marked_element_extent | deterministic native advisory |
| U1, vertical, 2000 mm = 2000 mm | 3 | type_level | marked_element_extent | deterministic native advisory |
| U2, horizontal, 1500 mm = 1500 mm | 3 | type_level | marked_element_extent | deterministic native advisory |
| U2, vertical, 1500 mm = 1500 mm | 3 | type_level | marked_element_extent | deterministic native advisory |

Every record was checked against its persisted evidence:

- both sides are `status=supported` dimension annotations;
- both printed values equal the compared values;
- both declared scales are 1:50 and both units are mm;
- the relationship basis is `shared_section_reference_context`;
- the comparison scope is `type_level` and the provenance is
  `deterministic_native_advisory`;
- no record is a revision-change finding, a duplicate-submission claim or a
  cross-view/cross-revision finding.

Source PDF inspection (all 13 share five claims; the relevant pages were
rendered and inspected) confirms the classification:

- SHEET-010/011/012/013 are the four quarters of one foundation plan and carry
  the same U1 2000×2000 and U2 1500×1500 pad types at different positions.
- SHEET-016/017 are two quarters of the same plan with HEB160 posts and the
  190 mm transverse dimension.

Classification of each record:

- same physical component/property: **not proven and not claimed**;
- same specified component type: **yes** (U1/U2 printed mark, HEB160 profile);
- same material/profile declaration: **yes for HEB160 only** (HEB160 is the
  designation); U1/U2 are element marks, not material declarations;
- same geometric property within a known type scope: **yes**;
- uncertain identity: **no for the type-level claim itself**; physical-instance
  identity is deliberately outside the claim.

Presentation corrections:

- the Results comparison card now states that all admitted comparisons are
  type-level and do not establish the same physical component;
- each comparison detail shows “Auðkennisumfang: Gerðarstig — ekki einstakur
  líkamlegur hlutur”;
- the management and detailed reports state the same fact and print the
  five-distinct-claim count;
- the assistant's comparison-count answer now says “5 ólík gildisviðföng” and
  that the claims are type-level, not physical-instance agreements.

No type-level equality was converted into a finding, and no comparison was
reclassified as same-instance agreement.

## 4. Phase 3 — review coverage

The coverage card and both reports now expose persisted facts with explicit
denominators:

- 44 / 44 pages evaluated; 0 pages requiring an alternative/raster read; 0 OCR
  pages required or completed;
- 44 resolved printed identities, 0 ambiguous, 0 unresolved;
- 2,983 dimension annotations: 1,485 supported, 1,113 ambiguous, 217 observed,
  163 refused, 5 partial;
- 886 D-or-higher qualified geometric spans on 39 pages (884 stage D + 2
  stage E); 2 stage-E semantic subjects; 0 stage-F correspondences; 0 stage-G
  comparison-admitted subjects;
- 289 admitted view-link occurrences / 244 distinct view pairs / 10 target
  drawings / 104 target views; 0 target engineering subjects and 0 admissible
  property comparisons;
- 13 current comparisons / 5 distinct claims / 13 type-level records;
- 1 stored finding; 191 reference-review items (158 target-view-not-located +
  33 source-view-unresolved), in 26 groups.

The UI and the reports state explicitly that zero proposals do not mean a clean
engineering review. No completion percentage is invented where there is no
denominator.

## 5. Changes made (smallest coherent corrections)

- `view_references.py`: printed-base authority is required before a revision
  difference can be accepted as a cross-drawing navigation distinction; version
  `view-reference/1.5.0`.
- `drawing_set_review.py`: an admitted cross-drawing revision-difference link is
  navigation evidence, not a revision-authority conflict; version
  `drawing-set-review/1.1.0`.
- `analysis_coverage.py`: additive annotation-status and stage-D/E counts;
  `COVERAGE_VERSION` 1.8.0.
- `review_contract.py`: `by_current_scope`, `by_current_authority`,
  `distinct_current_claims`; `CONTRACT_VERSION` 1.37.0.
- `report_pdf.py`: coverage breakdown in both report kinds, distinct-claim and
  type-level notes; `REPORT_VERSION` 1.5.11.
- Results: coverage rows, zero-not-clean note, distinct-claim/scope/authority
  presentation, why-not-more block, reference occurrence/pair counts, navigation
  note, type-level note and identity-scope row.
- Review assistant: page-independent claim count and type-level scope qualifier.

## 6. Regression and safety

- Focused Python regression: 288 passed across view references, drawing-set
  review, G4A–G4G, CORE-Q5–Q7 and CORE 3A/3B.
- Isolated per-file full Python suite: 255 files, 3,054 passed, 9 skipped,
  3 failed — the three known baseline failures (1 `run_liveness.py: socket`
  import audit, 2 OCR title-block identity tests), 0 errors, 0 crashes,
  0 timeouts. The single-process full suite was not run.
- Report suites: 30 passed.
- Assistant suites: 74 passed.
- Desktop typecheck and layout: 146/146 checks passed.
- Rust: 173 unit + 3 integration passed, 1 ignored.
- Packaging gates: workspace, release-publication, qualification and toolchain
  scenarios passed.
- No OCR inference, provider request, VLM inference, schema migration,
  installer, release, push, tag or MAIN/USB change.

## 7. Next implementation decision from evidence

The real corpus now shows that navigation is well covered and truthfully
reported, while **engineering subject identity is the binding constraint**:
0 target engineering subjects, 0 same-subject matches and 0 property
comparisons across 289 navigation occurrences. More geometric matching is not
justified by this evidence. The next bounded decision should be selected from
the drafter qualification results (Phase 4/5), not from a new speculative
matching heuristic.

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
G4H authority/coverage/qualification scope. No new engineering comparison is
claimed, and native Save As, installed/frozen GUI and human qualification remain
NOT VERIFIED.
