# Drawing-Set Adaptation Plan

**Basis:** `DRAWING_SET_GENERALIZATION_AUDIT.md` and
`BASELINE_GENERALIZATION_RESULTS.md`.
**Constraint:** local/offline operation; deterministic engineering authority; no
external LLM/VLM/cloud dependency; no weakening of evidence gates; no
project-specific title-block or filename fixes.

The plan separates three questions that must not be collapsed:

1. **Document adaptation** — how is information represented?
2. **Engineering interpretation** — what does the information mean?
3. **Engineering verification** — are two supported facts consistent?

---

## 1. Priority order

### P0 (truthfulness, small): stop "rules complete" from reading as coverage

**Defect demonstrated:** old raster sets correctly report
`analysis_coverage.status=not_analyzed`, but also
`engineering_rules=complete` and
`native_dimension_comparison.engineering_complete=true` with
`pairs_considered=0`. A UI/PDF consumer can misread "complete" as full
engineering coverage.

**Reusable change:** separate "rules executed" from "engineering coverage
available"; when identity/subject/scale evidence is absent, report
`insufficient`/`not_applicable` for the engineering coverage field and keep the
top-level status authoritative. This is a presentation/contract correction, not
a comparator change.

**Qualification:** contract and PDF tests for old raster, modern partial and
fully analyzed runs; no change to findings, comparisons or review state.

### P1 (highest value, bounded): make the drawing set legible as a set

**Defect demonstrated:** modern title blocks are found, but the printed sheet
identity is not recovered; the engine falls back to a UUID filename and produces
false identity findings. On `case-USK23020107`, 75 title-block fields were
extracted with no `drawing_number`; on `case-USK23070155`, only 3/75 pages
recovered a printed string, and that string repeats.

**Reusable change:**

- Add a layout-independent **printed sheet-identity candidate** stage that
  considers the title block's explicit sheet/drawing cells (including labels
  such as `Teikning`, `Teiknunúmer`, `Númer`, `Drawing No.`, `Dwg No.` and
  unlabeled identifier cells in the title-block frame).
- Require **two independent supports** before admitting an identifier: a
  title-block position/structure and a drawing-number grammar or collection
  membership; never use a UUID/GUID or an arbitrary filename token.
- If more than one different candidate is admissible, persist
  `identity_status=ambiguous` and refuse; do not choose nearest.
- Persist field-level provenance (native/OCR, label, bbox, method, competing
  candidates) in the existing identity evidence.
- Add a set-level **identity reconciliation** pass: a repeated printed string
  across sheets is not a unique sheet number unless the set's own convention
  proves it; distinguish "series/project code" from "sheet number".
- Do not use archive metadata, filenames or the current engine's output as the
  answer key.

**Expected effect:** more printed identities, fewer false `R-E1`/`R-H1`/`R-A1`
findings, and a real basis for cross-sheet/cross-revision admission. It does not
by itself create comparisons.

**Qualification:** development/validation/held-out; a stale or ambiguous title
block must fail closed; existing synthetic identity and qualification suites must
remain green; existing 44-sheet reference output must be row-identical unless a
real identity is demonstrably corrected.

### P2 (high value, research-bounded): general printed-dimension subject binding

**Defect demonstrated:** 2,453 annotations, 0 comparison-eligible. The comparator
requires an explicit S-mark chain, closed footprint, printed mm declaration and
admitted scale. Modern drawings use general dimensions, detail callouts and
detail views.

**Reusable change:**

- Extend the existing `dimension_annotations` subject rule beyond the printed-mark
  case to **view-scoped general dimensions** only when:
  - the dimension line and both terminations are native geometry;
  - the drawn span agrees with an admitted local scale (not a page-global
    substitute);
  - the measured span is bounded by a closed footprint or an explicitly
    identified view boundary;
  - a native text/property label establishes the property and direction;
  - the subject is value-independent and the same identity can be found on a
    second supported view/sheet.
- Keep OCR-only or raster-only annotations advisory unless an independent
  deterministic geometry/scale detector corroborates them.
- If any of the above is missing, persist an explicit refusal/limitation; never
  fall back to nearest label or nearest line.

**Expected effect:** the first genuine comparisons on new sets. This is the
highest-value engineering change, but it must not be attempted until P1 gives a
trustworthy identity and view scope.

**Qualification:** independent synthetic scenes that carry a true equality and a
true discrepancy; negative scenes for nearest-wins, scale substitution,
footprint ambiguity and OCR-only labels; no change to existing comparison
semantics for S-mark chains.

### P3 (medium value): raster geometry and scale for scanned drawings

**Defect demonstrated:** 11 sets / 146 pages are raster-only; native analysis
locates nothing; OCR recovers printed values but no geometry corroboration.

**Reusable change:**

- A deterministic, local raster **line/termination detector** with independent
  scale evidence (scale bar or declared scale corroborated by a known grid/axis
  span) and subject binding.
- OCR values remain advisory until that detector corroborates them.
- Bound OCR page time; report partial OCR truthfully rather than silently
  truncating.

**Expected effect:** any engineering comparison on scanned sets. This is a
substantial computer-vision effort; it must not be approximated by trusting OCR
numbers or a model.

### P4 (medium value): relationship inference between drawings

**Defect demonstrated:** no admitted printed view reference resolved to a unique
target view with a shared subject; cross-revision needs printed identity and
explicit revisions.

**Reusable change:**

- Infer relationships only from explicit printed callouts, shared grid/section
  context or explicit drawing mentions.
- Require the target to resolve to exactly one view/sheet; ambiguity is a
  persisted refusal.
- Reuse the existing `view_references`/`cross_drawing` projections; do not create
  a second relationship store.
- Cross-revision remains stricter: printed title-block identity, explicit
  revisions, project/discipline agreement, current source bytes.

**Expected effect:** cross-sheet and cross-revision comparisons once P1–P2
provide identities and subjects.

### P5 (discipline-specific, only with ground truth): engineering checks

**Current state:** structural, plumbing and electrical drawings are recognized as
document types, but there are no general discipline-specific engineering rules
for member sizing, pipe slope/size, circuit counts, fire/accessibility, etc.

**Rule:** do not infer engineering correctness from drawing type. Each rule
requires:

- a deterministic fact extraction with provenance;
- an independently labelled ground-truth set;
- a stated tolerance/limit source;
- explicit abstention when the fact is missing.

Start with the narrowest high-value check per discipline, not a broad rule pack.

---

## 2. Document adaptation vs interpretation vs verification

| Layer | Allowed output | Must not do |
|---|---|---|
| Document adaptation | classification, identity candidates, view/scale candidates, OCR text | assert engineering equality/discrepancy |
| Engineering interpretation | subject/property/direction binding, unit/scale normalisation | assert consistency without two supported sides |
| Engineering verification | equal/different/incompatible comparison with evidence | hide ambiguity, choose nearest, use model confidence as authority |

The existing code already separates these layers. The plan extends the layers;
it does not merge them.

---

## 3. Set-level strategy selection

The engine should characterize an unfamiliar set before analysis and select a
supported strategy:

- per-page native text/vector vs raster (already recorded);
- per-page OCR requirement and local OCR budget;
- title-block candidate regions and identity authority (native/fused/OCR-only);
- page/sheet size and orientation (rotation-aware);
- declared scale cohort and per-view scale candidates;
- grid/section candidates;
- cross-sheet reference candidates;
- explicit "insufficient evidence" outcome.

The strategy must be deterministic and recorded in the review contract. It must
not include an external model. A set with no trustworthy identity/subject/scale
must be reported as `not_analyzed` or `partially_analyzed`, not as clean.

---

## 4. Partition and qualification gates

- Development sets: 11 (see manifest).
- Validation sets: 4.
- Held-out blind sets: 4; do not inspect their failures to design a fix.
- Partition at building/project-family level; never split a family.
- Every proposed change must pass:
  1. focused regression tests that fail against the previous implementation;
  2. the existing benchmark/synthetic suites;
  3. validation-set measurement;
  4. one held-out measurement only after the change is frozen.
- Precision/recall requires independent labels; the engine's own output is not a
  denominator.

---

## 5. What is explicitly not planned

- No external LLM/VLM/cloud dependency.
- No wholesale parser or comparator rewrite.
- No project-specific title-block, filename or drawing-number special cases.
- No weakening of scale, termination, identity or relationship gates to raise
  comparison counts.
- No conversion of read-only grid/reference classifications into comparisons
  without a new authorization and evidence.
- No release, installer, MAIN data change, USB change or Git push in this slice.

---

## 6. Recommended first implementation slice

**P1 only**, in a new authorized slice:

- layout-independent printed sheet-identity candidates with ambiguity refusal;
- set-level identity reconciliation (series code vs sheet number);
- UUID/GUID filenames never admitted (already corrected in this slice);
- no comparison admission change.

This is the smallest change that turns the modern sets from "no identity" into a
reviewable basis for later subject binding, without risking false engineering
claims. P2 should not begin until P1 is independently reviewed and measured on the
held-out partition.
