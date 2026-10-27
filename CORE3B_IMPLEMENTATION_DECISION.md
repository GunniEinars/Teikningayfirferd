# CORE 3B — IMPLEMENTATION DECISION

**Date:** 2026-10-27
**Role:** Principal Engineering Analysis Architect and Senior Python/Rust/Tauri Developer
**Scope:** preserve the independently accepted Core 3A implementation, then decide one
next Core 3 engineering-analysis slice. **No Core 3B code was implemented.**
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

This document is an engineering decision record, not an independent review. It does not
claim production accuracy, human certification, release readiness or installed-build
validation. Historical phase and acceptance documents remain the evidence of record.

---

## 0. Executive decision

**Part A:** The accepted Core 3A / Core 3A-R / Core 3A-F working tree matched the
independently accepted implementation. It was committed as one local checkpoint:

| Item | Value |
|---|---|
| Commit | `5a38828aea94c63271c8798a240475a480f9c58d` |
| Tree | `1cb22145a87732e93533eb29441ca91b6809893c` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree after checkpoint | clean |
| Push / merge / release / installer | none |

**Part B decision:** the next slice should be **Candidate 1, scoped to the only remaining
safe cross-sheet gap: an explicit cross-revision type-level S-chain comparison**
(“Core 3B”). The general cross-sheet comparison capability is not missing: same-revision
S-chains are already compared across sheets through persisted `shared_element_mark`
edges, and grid/level/concrete-cover families already compare over resolved page pairs.
The one cross-sheet **type-level chain** comparison still blocked by a deliberate safety
gate is the same drawing at two **explicit, distinct revisions**. That is the smallest
safe extension with genuine new engineering value.

**Candidate 2 (OCR-supported comparison)** is not the next slice. The highest-value OCR
comparison — an OCR reading admitted to an existing corroborated S-chain — is already
implemented and reachable in the source full review. The remaining general OCR
annotations are advisory precisely because they lack a value-independent comparison
subject. Admitting them needs a new evidence stage and carries materially higher
false-positive risk; it is neither a small change nor a safe first step.

---

## 1. Part A — Core 3A checkpoint

### 1.1 Baseline integrity

The repository was verified before any write:

| Item | Expected | Observed |
|---|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` | match |
| `git rev-parse HEAD` | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` | match |
| `HEAD^{tree}` | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` | match |
| Accepted Core 3A work | uncommitted working tree | confirmed uncommitted |
| Installed/production data | untouched | not read or written |

The accepted implementation was the working tree on top of that baseline, as recorded in
`CORE3AF_FINAL_INDEPENDENT_ACCEPTANCE.md` §1 and §11. The acceptance report states that
the source matched and that no correctness blocker remained.

### 1.2 Scope verification

The working tree contained exactly the documented Core 3A / Core 3A-R / Core 3A-F scope.
No unrelated source change was found.

**Modified tracked files (16):**

- `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `README.md`, `TESTING.md`
- `bim_review_engine/bim_engine/analysis_coverage.py`
- `bim_review_engine/bim_engine/detection.py`
- `bim_review_engine/bim_engine/native_dimension_comparison.py`
- `bim_review_engine/bim_engine/report_pdf.py`
- `bim_review_engine/bim_engine/review_contract.py`
- `bim_review_engine/bim_engine/skill_dimension.py`
- `bim_review_engine/tests/test_stage4b_p1_provenance.py`
- `desktop/scripts/layout_contract_test.mjs`
- `desktop/src/i18n.ts`, `desktop/src/types.ts`, `desktop/src/views/verkefni.ts`

**New implementation and tests (6):**

- `bim_review_engine/bim_engine/cross_view_comparison.py`
- `bim_review_engine/tests/_core3a_cross_view_fixture.py`
- `bim_review_engine/tests/test_core3a_cross_view.py`
- `bim_review_engine/tests/test_core3a_v1_v2_materialization.py`
- `bim_review_engine/tests/test_core3ar_correction.py`
- `bim_review_engine/tests/test_core3af_failure_propagation.py`

**New documentation and evidence (41):**

- `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`
- `CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md`
- `CORE3AR_CORRECTION_AND_VALIDATION.md`
- `CORE3AR_FINAL_INDEPENDENT_ACCEPTANCE.md`
- `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`
- `CORE3AF_FINAL_INDEPENDENT_ACCEPTANCE.md`
- `snapshots/core3af/` (2 JSON evidence files)
- `snapshots/core3ar/` (synthetic-only screenshots, rendered PDF pages, PDFs and
  reproducible fixture/CDP/report scripts; 33 files)

The diff hunks were inspected. They implement only: cross-view admission and evidence
orientation, quarantined-candidate coverage, cross-view failure propagation, the
corresponding contract/PDF/UI projection, version assertions, and the associated
tests/fixtures/evidence. No Rust, packaging, schema, provider, scheduler, OCR-model or
installed-shell source changed.

Version constants observed in the accepted tree:

| Constant | Value |
|---|---|
| `CONTRACT_VERSION` | `1.20.0` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.5.0` |
| `CROSS_VIEW_COMPARISON_VERSION` | `1.1.0` |
| `REPORT_VERSION` (`report_pdf.py`) | `1.5.1` |
| `COVERAGE_VERSION` | `1.6.0` |
| `INDEX_RULE_VERSION` | `2.6.0` |
| `SCHEMA_VERSION` | `18` |

These match `CORE3AF_FINAL_INDEPENDENT_ACCEPTANCE.md` §2. No schema migration, new
comparator, new evidence store or new pipeline was introduced.

### 1.3 Exclusions and data safety

The checkpoint contains no temporary database, SQLite file, log, build output,
`node_modules`, `target/`, installer, archive or real drawing. The only PDFs are the
`synthetic-core3ar-*.pdf` files explicitly permitted by the repository whitelist
(`!snapshots/**/synthetic-*.pdf`) and described as synthetic evidence in
`CORE3AR_CORRECTION_AND_VALIDATION.md` §5 and §7. No client/employer drawing content,
credential, DPAPI state, consent record, production database, historical SLN21/DEMO21
project or installed application data was read, written, migrated or committed.

### 1.4 Checkpoint

One local commit was created with the accepted file set only:

| Item | Value |
|---|---|
| Commit | `5a38828aea94c63271c8798a240475a480f9c58d` |
| Message | `Core3A: checkpoint accepted cross-view engineering comparison` |
| Tree | `1cb22145a87732e93533eb29441ca91b6809893c` |
| Parent | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` |
| Files changed | 63 (16 modified, 47 added) |
| Diff | 8,838 insertions, 53 deletions |
| Working tree after commit | clean (`git status --porcelain` empty) |
| Push / merge / tag / release / installer | none |

`CORE3B_IMPLEMENTATION_DECISION.md` is the decision deliverable created after the
checkpoint. It is intentionally not part of the Core 3A checkpoint commit, so the final
working tree contains that one untracked file and no source modification.

### 1.5 Focused verification performed for this checkpoint

The accepted implementation was re-exercised without touching production data:

| Command | Result |
|---|---|
| `python -m pytest tests/test_core3af_failure_propagation.py tests/test_core3ar_correction.py tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py tests/test_stage4b_p1_provenance.py -q` | **44 passed** in 51.56 s |
| `npm run typecheck` (desktop) | pass |
| `npm run test:layout` (desktop) | **109/109 checks passed**, `LAYOUT CONTRACT: PASSED` |

**NOT VERIFIED in this checkpoint pass:** the full Python suite, Rust suite, packaging
suites, native GUI re-launch and native Save-As dialog were not re-run. The independent
3A-F acceptance already recorded the focused and neighbouring evidence, and the checkpoint
is the same source tree that acceptance reviewed. This pass does not claim to repeat or
extend that independent review.

### 1.6 Documentation status note (non-blocking)

The accepted implementation documents (`AGENTS.md`, `CHANGELOG.md` and the Core 3A/3A-R
reports) were written before the final acceptance and still describe Core 3A/3A-R/3A-F as
“not independently reviewed” in places. The authoritative closure is
`CORE3AF_FINAL_INDEPENDENT_ACCEPTANCE.md`, which records the independent PASS and
recommends a local checkpoint. The checkpoint preserves the accepted evidence rather than
rewriting it. A later documentation-only status correction would be appropriate, but it
must not silently rewrite the historical acceptance evidence and is not part of this
decision slice.

### 1.7 Part A verdict

No source-integrity blocker was found. The accepted implementation, tests and permitted
evidence are secured in one local checkpoint. The working tree is clean. No push, merge,
release, installer or production-data operation occurred.

**CORE 3A CHECKPOINT SECURED.**

---

## 2. Part B — Candidate 1: cross-sheet engineering comparison

### 2.1 What already exists (source-proven)

Candidate 1 is **not** a greenfield capability. The current source already contains three
relevant existing paths (two cross-sheet, one same-sheet):

1. **Same-revision type-level S-chain comparison.** `tagged_dimensions.add_shared_element_edges`
   creates `shared_element_mark` edges between pages that carry the same validated,
   explicitly marked column chain and a compatible source-bound property. That edge is
   produced from chain evidence, not from a navigation callout. `native_dimension_comparison`
   then admits the pair through `_edge_subjects`, projects the chain observations through
   `native_tagged_dimension_observations`, and calls the existing
   `compare_dimension_pairs` with the admitted page pairs. This is ordinary active V1
   detection, enabled by the full-review profile.
2. **Grid-span, tagged-level and concrete-cover comparisons over resolved page pairs.**
   V1 visual skills and the V2 deterministic specialist use
   `compare_dimension_pairs(..., connected_pairs=graph.resolved_page_pairs())`. Those
   families already compare across different sheets when a resolved drawing relationship
   exists (and only then).
3. **Same-sheet cross-view comparison (Core 3A).** This is a distinct, narrower path for
   two identified views on one sheet. It does not change the page-level cross-sheet
   behavior.

Therefore, the question is not “can sheets be compared at all?” They can. The question is
which type-level comparison is still deliberately closed.

### 2.2 Answers to the required questions

#### 1. What identity evidence already exists?

- **Page/source identity:** `pages`/`run_pages`/`run_files` with content SHA-256, page
  index-derived `page_uid`, extraction status and source path.
- **Drawing identity:** `drawing_identities` and `titleblock_fields` provide the full
  identifier, normalized identifier, filename identifier, title-block identifier,
  revision/issue, project number, scale, discipline, category and method. The identity
  layer distinguishes agreement, disagreement, ambiguity and insufficient evidence.
- **Relationship evidence:** persisted `relationship_nodes`/`relationship_edges` for
  printed references, mentions, marker targets, identity-of-page and
  `shared_element_mark`. `cross_drawing.resolved_page_pairs()` is the authoritative
  resolved-pair set for the existing cross-page comparison families.
- **Subject evidence:** `dimension_chains` rows for validated, current, explicitly marked
  column chains (extractor 2.0.0; explicit mark, closed footprint, separate leader,
  dual-axis ticks, declared scale, printed-mm basis and printed class note). The
  `shared_element_mark` edge carries the mark, subject identifier and compared properties.
- **Canonical evidence:** `drawing_model`/collection projections used by V2 and the
  contract; persisted comparisons and findings in `visual_comparisons`/`visual_findings`.
- **Core 3A:** a same-sheet, view-scoped adapter over the same chains and comparator.

The identity evidence is sufficient to state “same drawing number and revision” or
“different explicit revision of the same drawing number” **only** when the title-block
fields are complete and unambiguous. It is not sufficient to state physical-instance
identity.

#### 2. Does an admitted reference prove equivalent engineering subjects, or only a drawing relationship?

**Only a drawing relationship.** A printed reference/callout resolves to a target page; it
is navigation evidence. It does not prove that a dimension or note on the source sheet
describes the same element type/property as a dimension or note on the target sheet. This
is exactly why `view_references._property_gate` remains closed: a navigation callout is
not a value-independent subject binding. The same distinction applies to resolved page
pairs for grid/level/cover: the edge makes the pair eligible, but the subject match still
comes from the dimension/annotation subject (axis-grid label, level tag + datum, element
class note, or explicit element mark), never from the callout alone.

`shared_element_mark` is stronger than a navigation reference because it is created from
the same explicit mark plus deterministic chain geometry on both pages. It is still a
**type-level** relationship, not a physical-instance identity.

#### 3. What would establish value-independent subject matching?

The subject key must not contain the value being compared. The existing S-chain subject is
already of this form:

- element type (`column`),
- explicit printed element mark (`COLUMN TYPE S2`),
- property (`cross_section_width` or `cross_section_depth`),
- direction (horizontal/vertical),
- unit and unit basis (`mm`, printed-mm declaration),
- geometry that binds the mark to the reading (closed footprint, separate leader,
  dual-axis extension ticks, declared scale, chain key),
- page/view scope.

For other families the existing subject keys are the axis-grid labels, the level tag plus
declared datum, and the element class for the concrete-cover note. None uses the compared
numeric value in the correspondence key. No new value-independent identity model is
required for the cross-revision slice.

#### 4. Can existing comparison logic be reused unchanged?

**Yes, for the comparison itself.** `compare_dimension_pairs` already supports:

- different pages through `connected_pairs` (the authoritative relationship set),
- same-page distinct views through the additive Core 3A `same_page_view_pairs`,
- subject grouping, unit/datum/scale compatibility and tolerance,
- `equal`/`different`/`not_comparable` outcomes and conflict candidates.

The native adapter already constructs the observations, calls the comparator and persists
comparisons/findings through the existing store. A cross-revision admission is a **pair
admission and provenance** change, not a comparator change.

#### 5. Which existing safety gates must remain closed?

- **Revision mismatch for every non-authorized family.** Only an explicit revision pair,
  proven from complete identity evidence, may be admitted — and only to the type-level
  chain comparison. Missing, placeholder, unparseable or ambiguous revisions stay refused.
- **Project mismatch, missing/ambiguous identity, source-content mismatch.** These remain
  hard refusals.
- **Reference/navigation is not identity.** Do not reopen `view_references` property
  comparison; do not use a callout as a subject binding.
- **No physical-instance identity.** Do not infer that two S2 readings are the same
  physical column.
- **Chain admission gates.** Only validated, current, explicitly marked, native (or
  correctly Level-C corroborated OCR) column chains with printed-mm basis and supported
  properties may enter.
- **Unit/datum/scale compatibility.** The comparator must continue to refuse
  incompatible evidence.
- **V2 policy.** Do not change V2 tagged-chain corroboration, materialization or question
  policy in this slice; V2 remains native-equivalent.
- **OCR evidence levels.** OCR confidence never establishes admission; Level A/B remain
  advisory.
- **Source freshness/currentness and human review.** A changed source must stale the
  finding; an accepted human review stays historical and is never deleted or reinterpreted.

#### 6. What is the smallest safe cross-sheet comparison that could be implemented?

**An explicit cross-revision type-level S-chain comparison.**

The infrastructure already has the two pieces needed:

- the `shared_element_mark` edge between pages carrying the same validated S-mark chain;
- complete title-block identity evidence with explicit revisions and project numbers.

The only missing admission is: when two pages are the **same base drawing at distinct,
explicit revisions**, same project, current source, no identity/revision ambiguity, and
the pair already carries a resolved `shared_element_mark` edge, admit that pair to the
existing type-level chain comparison. Nothing else changes. The result is an advisory
“the same marked type changed between revisions” comparison, not a confirmed design error
and not a physical-instance match.

**Do not** implement this as a general relaxation of `refusal_for_pair`. Add a narrowly
scoped admission path (or a separate helper) with an explicit revision-pair proof, so every
other caller and family keeps the historical refusal.

#### 7. What new evidence, if any, is genuinely required?

Only one new piece of **relationship evidence** is genuinely required: a conservative,
explicit **revision-pair proof**:

- the normalized base drawing identifier is equal,
- both revisions are present, explicit, non-placeholder and distinct,
- the project number is present, identical and unambiguous,
- the admitted identity is not `disagree`/`ambiguous`/`conflict`,
- both pages are current source and belong to the same run and the same project number.

No new geometric evidence is required: the existing S-chain geometry and
`shared_element_mark` edge already establish the type-level subject. No new parser,
comparator, schema table or OCR path is required.

A new persisted `drawing_revision_of` graph edge is **optional**, not the smallest step.
It would be useful if later slices need revision-pair routing in V2, but the narrowest
safe implementation can derive the revision-pair proof from existing title-block evidence
inside the native adapter and persist the proof in the existing comparison JSON.

### 2.3 Candidate 1 boundary conclusion

The broad phrase “cross-sheet engineering comparison” is already implemented for:

- same-revision explicit S-chains (shared-mark edges),
- grid spans, tagged levels and concrete-cover notes over resolved page pairs.

Re-implementing those would duplicate existing capability and create a parallel truth.
The only remaining safe cross-sheet type-level chain comparison is the explicit revision
pair. That is Candidate 1’s real, bounded content.

---

## 3. Part B — Candidate 2: OCR-supported engineering comparison

### 3.1 Current OCR evidence flow (source-proven)

| Stage | Module | What it does | Comparison status |
|---|---|---|---|
| Local OCR runtime | `ocr_engine.py`, `ocr_integration.py`, `ocr_policy.py` | Pinned RapidOCR/ONNX, native-first routing, content-addressed cache, rotation/deskew, region planning | No comparison by itself |
| General dimension annotation | `dimension_annotations.py` | Stage A located value; Stage B dimension-line/termination geometry; Stage C geometric association; Stage D printed-note-bound local detail | `comparison_eligible=False`; never writes comparisons |
| OCR admission | `ocr_engineering_evidence.py` | Level A advisory, Level B geometry-corroborated advisory, Level C comparison-admitted only through an existing admitted chain | Level C only |
| OCR-assisted chain | `tagged_dimensions.py`, `ocr_engineering_evidence.py` | An OCR reading may become a chain only when native footprint, leader, dual-axis ticks, scale, printed-mm declaration and class note corroborate it; exact OCR observation id is bound; comparison context must be native | Enters the existing V1 chain comparison |
| V1 native adapter | `native_dimension_comparison.py` | `_admitted_observations(include_ocr=True)` adds `DIM_BASIS_OCR_CORROBORATED_CHAIN` | V1 only |
| V2 | `drawing_model.py`, `specialist_planning.py` | `include_ocr=False`; native-equivalent | OCR not consumed |
| Full review | `offline_review.py`, `desktop/bridge/bim_bridge.py` | Source full review enables native comparison and OCR engineering comparison; frozen builds still fail closed without the qualification marker | Source-reachable; installed build gated |

### 3.2 Answers to the required questions

#### 1. Which OCR-derived measurements already enter real V1 comparisons?

Only **OCR-corroborated tagged S-chains**. The OCR number must be bound by exact
observation id to an already admitted element-bound chain, with:

- the chain's own native evidence (footprint, leader, dimension terminations, scale,
  printed-mm unit basis and class note) as the comparison authority; the annotation's own
  line association may remain ambiguous,
- an existing admitted chain with element mark, property and printed-mm unit basis,
- `ocr_fusion_status == OCR_ONLY` (a native/OCR conflict alternative is never admitted),
- all comparison-context components explicitly native (element mark, class note, unit
  declaration, scale, footprint, leader, terminations),
- full OCR provenance (observation id, source-file SHA-256, render id).

A standalone OCR annotation whose own dimension line, terminations and scale are also
corroborated reaches Level B; it reaches Level C only when the exact observation is bound
to the admitted chain.

Those observations enter `compare_dimension_pairs` through the existing V1 native adapter
when `include_ocr=True`. This is real, existing capability, not a proposal.

#### 2. Which OCR annotations are stored but advisory only?

- General Stage A–D `dimension_annotations`.
- OCR Level A observations (located text only).
- OCR Level B observations (geometry/scale-corroborated but no admitted element-bound
  chain, or an OCR conflict alternative).
- Stage C geometric associations and Stage D note-bound local detail. Stage D has a
  type-level element class and width/depth properties, but it is explicitly
  `identity_scope=type_level_local_detail`, `comparison_eligible=False`, and it names the
  limitation “not a cross-drawing comparison”.
- Any OCR-only value whose corroboration is incomplete.

#### 3. What exact evidence admission requirement prevents broader comparison?

A standalone OCR annotation leaves the purely located class only with independent native
geometry and scale (Level B). **Comparison** admission (Level C) additionally requires a
value-independent comparison subject: an existing admitted element-bound chain. The chain
supplies the explicit element mark, element class, property, direction, printed-mm basis
and geometry. OCR confidence is never an admission input. Without the chain, the
annotation remains Level B even when its own dimension line, terminations and scale are
corroborated.

The code is explicit: `dimension_annotations` says it never admits a comparison;
`ocr_engineering_evidence._admission_for` returns `comparison_admitted=True` only for the
`existing_admitted_chain` + `OCR_ONLY` + native-context case. This is a deliberate
evidence requirement, not an implementation accident.

#### 4. Can existing native corroboration and geometry mechanisms be reused?

**Yes.** `dimension_annotations` Stage A–D, the `tagged_dimensions` chain extractor and
its `chain_evidence_compatibility`/`chain_context_is_native` gates,
`ocr_engineering_evidence` provenance/linkage, the comparator and the native adapter are
all reusable. No second OCR pipeline is needed or justified.

#### 5. What is the smallest safe improvement that produces genuinely useful additional engineering comparisons?

There is **no comparably small, safe improvement** that adds new OCR comparison subjects
without new admission evidence. The honest candidates are:

- **Not recommended:** set V2 `include_ocr=True`. This lets the existing V2 scheduler
  consume OCR evidence but does not create a new comparison subject; it risks duplicate
  questions and changes the deliberate V2 native-equivalence policy. It is a policy change,
  not an engineering-capability gain.
- **Not allowed:** relax the missing-class-note or missing-mm gates to admit more OCR
  chains. That weakens the independent evidence requirement and invites false
  positives; it is explicitly outside the accepted OCR discipline.
- **Smallest defensible extension (still a new slice):** a narrowly bounded Stage E for
  **note-bound local detail only when an explicit printed element mark is also present**
  in the same view/footprint, and only against the same explicit mark on a related sheet.
  Stage D already provides the element class, width/depth, view keys and footprint; the
  missing piece is a value-independent identity strong enough to compare. That is new
  subject evidence, not a wiring change, and it needs its own authorization, fixtures and
  false-positive review.

In short: the OCR capability that is genuinely useful today is already connected for
corroborated S-chains. The remaining gap is an evidence-admission problem, not a missing
call site.

#### 6. How would false OCR readings be prevented from generating authoritative findings?

The current design already answers this:

- OCR confidence is never authority.
- Native vector geometry, terminations, scale agreement and the admitted chain are
  required.
- Exact OCR observation-id binding prevents a nearby/reused OCR read from attaching to a
  different chain.
- Native/OCR conflict alternatives are refused rather than promoted.
- Level A/B remain advisory and never write a comparison.
- The value is never part of the correspondence key.
- Findings remain advisory, type-level and human-reviewed.

Any future Stage E must preserve all of these and add the explicit mark/identity gate. A
confidence threshold alone is never sufficient.

#### 7. What is already implemented but disconnected?

- **Stage D note-bound local detail** in `dimension_annotations` is computed and persisted
  with element class, width/depth, view keys, note text, footprint and scale evidence, but
  `comparison_eligible=False` and no comparison consumer reads it as a subject.
- **Level B geometry-corroborated OCR annotations** are stored with provenance but have
  no admitted chain, so they remain advisory.
- **`dimension_annotations`** is read for coverage/evidence summaries and the read-only
  view-reference projection, not for comparison admission.
- **V2 `include_ocr=False`** is deliberate; V2 does not consume OCR.
- **The installed/frozen build** cannot activate OCR without the qualification marker,
  even though the source full review can.

The strongest disconnected candidate is Stage D. It is disconnected for a good reason:
the note family alone does not prove that two sheets describe the same type. Connecting it
without an explicit mark would be over-admission.

### 3.3 Candidate 2 boundary conclusion

OCR-supported comparison is already real for the one nested, independently corroborated
S-chain case. Broader OCR comparison is blocked by the absence of a value-independent
subject, not by a missing OCR call. The smallest genuinely useful extension (Stage E with
an explicit mark) is larger, riskier and less reachable than Candidate 1. It should follow
the native cross-revision slice, and only after a new authorization.

---

## 4. Part C — Engineering-value decision

### 4.1 Comparison matrix

| Criterion | Candidate 1 — cross-sheet (remaining gap: explicit revision pair) | Candidate 2 — OCR-supported comparison |
|---|---|---|
| **Expected practical engineering value** | **High.** Revision control is a core review task. Detects an S-mark dimension change between two explicit revisions of the same drawing without a new parser. Common in real revision sets. | **Medium.** The high-value corroborated S-chain case already works. Broader note-bound OCR would help scanned/mixed sets, but its best narrow case (explicit marked columns) is already covered by the chain path. |
| **Existing implementation reuse** | **Very high.** Identity/revision evidence, `shared_element_mark` edges, validated chains, comparator, finding store, currentness, review, contract/PDF/UI all reusable. | **High for the chain path, lower for the remaining path.** Stage A–D, OCR provenance and comparator are reusable, but the missing subject needs a new admission stage. |
| **Required new code** | **Small.** A conservative base-identifier/revision-pair proof, a narrowly scoped admission path, provenance fields, wording, counts and tests. No comparator/schema change. | **Medium-large.** A new Stage E subject admission, new fixtures, false-positive controls, and possibly a change to where annotations are consumed. |
| **Evidence reliability** | **High.** Native title-block identity plus deterministic geometry; no model/OCR text in the decision. | **Medium.** OCR text is probabilistic; corroboration is deterministic but the reading itself can be wrong. |
| **False-positive risk** | **Medium, controllable.** Revision changes can be intentional; the finding is advisory and must say “revision difference”, not “design error”. Base/revision parsing variants are the main risk. | **Higher.** OCR misreads, note-family ambiguity, and accidental comparison of different types are the main risks. Level C gates reduce but do not remove them. |
| **Integration complexity** | **Low-medium.** Native adapter + contract/PDF/UI + tests. No new graph node required. | **Medium-high.** Indexing/annotation admission + comparison subject + reporting + OCR qualification/installed gate. |
| **Testability** | **High.** Two synthetic one-page revisions with explicit title-block fields; changed/unchanged/unrelated/ambiguous controls; deterministic replay. | **Medium.** Real OCR fixtures need the pinned engine; synthetic OCR output can drift; more variables. |
| **Normal offline desktop reachability** | **High.** Native only; no OCR model, no provider, no OCR qualification marker. Reaches the source full review. Installed 0.7.9 remains unverified for the unreleased Core 2/3 source integration. | **Lower.** Source-qualified OCR; frozen/installed builds fail closed without the OCR qualification marker. |
| **What it would unlock later** | A revision-pair vocabulary that can also carry OCR-corroborated chains later. | Better scanned-set coverage, but only after a new subject admission. |

### 4.2 Why Candidate 1 should precede Candidate 2

1. **It extends a real capability instead of rebuilding one.** The repository already
   compares same-revision S-chains across sheets and compares grid/level/cover over
   resolved page pairs. The revision gate is the only explicit cross-sheet type-level
   chain gate still closed by policy. Opening it narrowly adds a new engineering question
   without a new architecture.
2. **The evidence is already deterministic.** Base drawing number, explicit revision,
   project and source identity come from the title-block/index layer. The S-chain subject
   is already value-independent. No OCR/model uncertainty is introduced.
3. **The comparator does not change.** `compare_dimension_pairs` already handles the pair,
   subject, units, datum and tolerance. The slice adds admission and provenance, not a
   second comparison algorithm.
4. **The false-positive risk is explainable.** A revision difference can be intentional;
   the output is an advisory candidate for human review, not a confirmed defect. That is
   the same authority model already accepted for type-level contradictions.
5. **It is testable and observable.** Two synthetic revisions with controlled title-block
   fields and one S-mark chain produce deterministic positive and negative cases, and the
   existing Results/PDF surfaces can show both revisions with exact evidence.
6. **It preserves the OCR discipline.** OCR remains optional, Level-C-only for chains, and
   native-equivalent in V2. The revision-pair admission can later carry OCR-corroborated
   chains without weakening any OCR evidence gate.
7. **OCR’s remaining gap is not a small wiring change.** The general annotations are
   advisory because they lack a subject. Making them comparable requires new identity
   evidence (an explicit mark or equivalent). That is a larger and riskier slice than the
   revision pair, and it should not be the first extension after Core 3A.

### 4.3 Recommendation

**Implement Candidate 1 as Core 3B: an explicit cross-revision type-level S-chain
comparison (same base drawing, distinct explicit revisions), scoped to the existing
V1 native comparison adapter.** Do not implement it in this assignment.

---

## 5. Core 3B proposed boundary (not implemented)

### 5.1 Scope statement

When two pages in the same run:

- belong to the same project with complete, unambiguous project identity;
- are the same base drawing number;
- carry distinct, explicit, non-placeholder revisions;
- have no identity/revision ambiguity or source-content mismatch;
- already have a resolved `shared_element_mark` edge for the same explicit S-mark,
  element class, property and direction;
- carry current, admitted type-level chains with compatible unit/unit basis and scale;

then admit that pair to the existing `compare_dimension_pairs` type-level comparison and
persist an advisory revision-pair comparison/finding. All other revision mismatches remain
refused. No other comparison family is opened.

### 5.2 Exact files/functions to reuse

| Need | Existing owner |
|---|---|
| Drawing number, revision, project, agreement/ambiguity | `bim_engine/drawing_identity.py` (`DrawingIdentity`, `identity_parts`), `bim_engine/profiles.py` (`identifier_parts`, `norm_identifier`) |
| Title-block field evidence | `bim_engine/titleblock.py`, `titleblock_fields` rows; `native_dimension_comparison._contexts` already re-reads issue/revision/project |
| Persisted type-level chains | `bim_engine/tagged_dimensions.py` (`add_shared_element_edges`, `chain_evidence_compatibility`, `chain_context_is_native`, `TAGGED_DIMENSION_EXTRACTOR_VERSION`) |
| Relationship graph and resolved pairs | `bim_engine/cross_drawing.py` (`build_cross_drawing_graph`, `resolved_page_pairs`), `constants.EDGE_SHARED_ELEMENT_MARK` |
| Page context and revision refusal | `bim_engine/native_dimension_comparison.py` (`_contexts`, `_PageContext.refusal_for_pair`, `REFUSAL_REVISION_*`) |
| Observation projection | `bim_engine/skill_dimension.py` (`native_tagged_dimension_observations`, `dimension_subject`) |
| Comparison | `bim_engine/skill_dimension.py` (`compare_dimension_pairs`, `build_dimension_candidate`) |
| Durable comparison/finding | `bim_engine/visual_store.py` (`record_comparison_once`, `upsert_visual_finding`) |
| Provenance/reporting | `bim_engine/native_dimension_comparison.py` (`_comparison_record`, `_persist_record`, `_enrich_candidate`, `NativeComparisonReport`), `bim_engine/review_contract.py`, `bim_engine/report_pdf.py` |
| UI wording/types | `desktop/src/views/verkefni.ts`, `desktop/src/types.ts`, `desktop/src/i18n.ts` |
| Test pattern | `bim_review_engine/tests/test_stage4b2_native_dimension_comparison.py` (`_sheet`, `_fixture`, `_detect`) |

### 5.3 Smallest implementation boundary

1. Add a conservative helper (for example in `drawing_identity.py` or the native adapter)
   that proves an **explicit revision pair**:
   - derive the base drawing identifier without inventing or dropping digits/separators;
   - require the same normalized base;
   - require both revisions to be explicit, non-placeholder and distinct;
   - require identical, unambiguous project numbers;
   - require a non-conflicting, non-ambiguous admitted identity and current source;
   - return a stable basis/reason or fail closed.
2. Add a narrowly scoped admission to the native pair loop. Keep
   `_PageContext.refusal_for_pair` default behavior unchanged; either add an opt-in
   `allow_explicit_revision_pair` argument or a separate `admission_for_pair` helper used
   only by the type-level chain path.
3. Admit only subjects already present in `_edge_subjects` (resolved
   `shared_element_mark`), with the same element mark/class/property/direction/unit.
4. Persist the proof in the existing comparison JSON:
   - `correspondence_basis = "explicit_element_mark+shared_element_mark_edge+revision_pair"`;
   - a `revision_pair` block with base identifier, source/target revision, proof basis,
     page IDs and source identifiers;
   - keep the existing source/target, chain keys, values, unit, scale and coordinates.
5. Keep the finding authority advisory and type-level; wording must say “same drawing,
   different explicit revisions” and “requires human review”, never “confirmed design
   error” or “physical column identity”.
6. Add additive report/contract counts (revision pairs considered/admitted/refused,
   revision-pair findings) without changing the existing page-level counts.
7. Bump only the changed behavioural contracts: likely
   `NATIVE_DIMENSION_COMPARISON_VERSION` 1.6.0, `CONTRACT_VERSION` 1.21.0 and
   `REPORT_VERSION` 1.5.2 if the PDF text changes. `INDEX_RULE_VERSION` stays 2.6.0;
   schema stays v18; `COVERAGE_VERSION` changes only if the coverage summary shape
   changes.

### 5.4 Known blockers and prerequisites

- **Base-identifier derivation must be proven, not guessed.** Identifiers may embed a
  revision suffix (`...-A41`), carry revision only in the issue/revision field, or use
  office-specific grammar. A wrong base could pair unrelated drawings. If the base is not
  provable by the existing grammar/candidate evidence, refuse.
- **Do not confuse a revision suffix with a sheet/sequence component.** Test identifiers
  with numeric segments, multi-part bases and revision-like suffixes.
- **R-E1 duplicate-identity interaction.** Two revisions may be reported as duplicate
  identity depending on the identifier evidence. Do not silence R-E1; verify that the
  revision pair still behaves correctly and that the comparison does not hide a real
  duplicate/conflict.
- **Source status for multi-page files.** `_contexts.source_ok` requires the page hash to
  equal the run-file hash. Verify the intended revision sources (single-page files are the
  clean case; multi-page behavior must not be assumed).
- **Currentness.** Both pages' evidence must be current. A change to either revision must
  make the revision-pair finding stale and withhold confirmed-current counts, preserving
  human review exactly as the existing lifecycle does.
- **Human review identity.** A changed value is a new value-specific claim; an accepted
  review on an older claim is historical, not silently carried to the new claim.
- **V2 remains unchanged.** V2 may not materialize the same claim; do not add a second
  materializer or change its corroboration policy.
- **No new graph type unless justified.** The adapter-level proof is the smallest safe
  path. A `drawing_revision_of` edge can be a later, separately authorized improvement if
  V2 routing needs it.

### 5.5 Synthetic positive fixtures

1. **Changed width, unchanged depth.** Same base drawing number, revisions A and B, same
   project, S2 width 500 → 550, depth 500 → 500. Expect one advisory width finding, one
   equal depth comparison, both source/target revisions and chain keys persisted.
2. **Changed depth only.** Same setup with depth changed. Expect one advisory depth
   finding; width equal.
3. **Multiple marks.** One mark changed, one unchanged. Only the changed mark produces a
   finding; the unchanged mark remains an equal comparison.
4. **OCR-assisted revision pair (optional, after the native slice).** One side is an
   OCR-corroborated chain admitted through the existing Level C path; the revision-pair
   proof still works, and the finding is projected as `v1_ocr_assisted`, not purely
   native.

### 5.6 Synthetic negative fixtures

1. **Different base drawing numbers**, same S2 500 vs 550. No revision pair; no finding.
2. **Same base, revision missing.** Fail closed; explicit refusal; no finding.
3. **Same base, revision placeholder** (`-`, `N/A`, `?`, blank). Fail closed.
4. **Same base, ambiguous/conflicting revision evidence.** Fail closed.
5. **Same base, different project numbers.** Fail closed.
6. **Missing/ambiguous identity or source-content mismatch.** Fail closed.
7. **Unrelated drawing with a different mark (for example S3) or a non-admitted
   chain.** No shared-mark subject; no finding.
8. **Same revision, equal values.** Existing equal comparison; no finding; no behavior
   change.
9. **Same revision, different values.** Existing same-revision behavior remains; this
   slice must not alter it.
10. **Incompatible unit/datum/property.** Comparator refusal; no finding.
11. **One revision source changed after the comparison.** Finding stale,
    `confirmed_current=0`, accepted review preserved, no duplicate.
12. **Repeated detection.** Same fingerprints; 0 inserted; N refreshed; no duplicate.
13. **Intentional design change.** The finding remains an advisory revision difference,
    not a confirmed error; a human rejection is preserved.
14. **V2 on the same run.** No duplicate V1 finding and no changed V2 materialization
    policy.

### 5.7 Realistic engineering validation requirements

- Use a small **sanitized real or realistic** two-revision pair with an explicit S-mark
  column detail; no production data, no client-identifying content.
- Verify the changed value is actually different in the two revisions and that the finding
  points to the correct page, revision, view, chain and coordinates.
- Include at least one intentional revision change and one likely transcription error;
  both must be reported as review candidates, not as confirmed defects.
- Confirm that unrelated sheets sharing an S-mark are not paired merely because the mark
  matches.
- If a real anonymized pair cannot be used, state the synthetic-only limitation and do not
  claim real-world accuracy.
- Exercise the native source full-review path and the actual Results/PDF surfaces; the
  native Save-As dialog may remain NOT VERIFIED if not automated.

### 5.8 Objective acceptance criteria

1. A changed width/depth on an explicit revision pair yields exactly one advisory finding
   per changed property; unchanged properties yield equal comparisons.
2. Every persisted comparison/finding identifies both pages, both revisions, the base
   identifier, both chain keys, values, units, scale, coordinates and the
   `revision_pair` proof.
3. No finding is produced for unrelated drawings, missing/placeholder/ambiguous
   revisions, project mismatch, identity mismatch, unsupported evidence or incompatible
   units/datum.
4. No physical-instance or confirmed-defect claim appears in Results, contract or PDF; the
   wording says “revision difference” and “requires human review”.
5. Repeated detection keeps the same fingerprints and inserts no duplicate.
6. A source change makes the affected finding stale, withholds confirmed current, and
   preserves human review.
7. Contract/PDF/UI coverage is truthful if the revision pair is refused or the pass
   fails; no full-coverage claim is made.
8. No schema migration or `INDEX_RULE_VERSION` change; no new comparator, provider, OCR
   pipeline, scheduler or installed-shell change.
9. Focused Python tests, the neighbouring V1/V2 suites, desktop typecheck/layout and the
   source full review are green. The full suite and Rust/packaging suites are run before
   any release claim.
10. The implementation is declared ready only for independent adversarial review, not as
    production-certified.

### 5.9 What must not be rebuilt

- The identity/title-block parser and admission.
- The dimension-chain extractor and its Level C geometry gates.
- `compare_dimension_pairs` or a second comparator.
- The relationship graph, `shared_element_mark` creation or a second subject graph.
- The evidence store, comparison store, finding fingerprint/lifecycle, currentness or
  human-review mechanism.
- The contract/PDF pipeline as a new reporting system.
- V2 orchestration, provider boundary, scheduler or materialization policy.
- The OCR engine, OCR fusion, Stage A–D detector or the Level C admission.
- The schema or a migration framework.

### 5.10 If OCR were chosen instead (deferred boundary)

If a later authorization selects OCR, the smallest defensible extension is **not** “turn
on more OCR”. It is a bounded **Stage E** admission for Stage D note-bound local detail
that also carries an explicit printed element mark (or an equally strong value-independent
type identifier), compared only against the same explicit mark on a related sheet. It must
reuse Stage A–D, `structural_notes`, `tagged_dimensions`, the comparator and the existing
finding lifecycle; it must add no new OCR engine, no confidence-based promotion and no
general element recognition. That slice is larger and riskier than Core 3B and should not
start until Core 3B is accepted.

---

## 6. Safety and non-goals

- No Core 3B implementation was performed.
- No production data, installed database, `%LOCALAPPDATA%\Teikningayfirferd`, historical
  SLN21/DEMO21 project, credential store, DPAPI state or cloud consent was read or written.
- No provider, network, cloud AI service or external transmission was used.
- No release, installer, packaging, push, merge or deployment was performed.
- The only Git operation was the authorized local Core 3A checkpoint.
- The decision does not authorize Core 3B, Core 3C, OCR activation, a new release or a
  change to V2 policy.

---

## 7. Final verdict

**PROVEN:** the accepted Core 3A/3A-R/3A-F implementation was present in the working tree,
matched the accepted scope and version constants, passed the focused 44-test suite plus
desktop typecheck and 109/109 layout checks, and is now committed locally at
`5a38828aea94c63271c8798a240475a480f9c58d` / tree
`1cb22145a87732e93533eb29441ca91b6809893c`.

**IMPLEMENTED:** one local Core 3A checkpoint containing the accepted implementation,
tests, six Core 3A/3A-R/3A-F documents and the synthetic `snapshots/core3af` /
`snapshots/core3ar` evidence.

**VERIFIED:** the accepted Core 3A focused tests were re-run (44 passed); desktop
typecheck and 109/109 layout checks passed. The cross-sheet S-chain path, the resolved-pair
cross-sheet families, the revision refusal gate, the OCR Level C admission path and the
Stage D advisory gate were read in the current source; they were not all re-executed by
this pass.

**NOT VERIFIED:** the full Python/Rust/packaging suites were not re-run in this pass; the
native GUI and Save-As dialog were not re-exercised; no real-drawing accuracy, physical
instance identity or installed-build claim is made.

**LIMITATIONS:** the accepted documentation still labels 3A/3A-R/3A-F as “not independently
reviewed” in places because it predates the final acceptance report; this is a
documentation-status staleness, not a source discrepancy. Cross-revision parsing variants,
R-E1 duplicate-identity interaction, multi-page source status and currentness when both
revisions coexist are explicit prerequisites for Core 3B.

**CORE 3A CHECKPOINT SECURED — CORE 3B IMPLEMENTATION RECOMMENDATION READY**
