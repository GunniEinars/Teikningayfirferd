# CORE 3A — First Cross-View Engineering Comparison

**Status:** IMPLEMENTED IN SOURCE — UNRELEASED, UNPUSHED, NOT INDEPENDENTLY REVIEWED
**Date:** 2026-10-26
**Scope:** one bounded same-sheet cross-view type-level engineering comparison,
reusing the accepted evidence, comparator, finding and report architecture.

This is an implementer's report. It is not an independent adversarial review,
human/organisational certification, release authorisation or a claim of
real-world drawing accuracy. The synthetic fixtures prove admission and
fail-closed behaviour, not that every real drawing package is interpreted
correctly.

> **CORRECTION (2026-10-26):** the independent acceptance recorded in
> `CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md` confirmed three defects in this
> report's claims: F1 swapped cross-view source attribution when the anchor view
> was not the comparator's first (lower-value) side; F2 left relevant quarantined
> same-mark evidence invisible while reporting complete engineering coverage; and
> F3 truncated cross-view evidence in the management PDF and labelled a property
> comparison count as a count of views. The implementation, versions and results
> in this file are the **pre-correction** state and must not be used as the
> current acceptance basis. The current state is documented in
> `CORE3AR_CORRECTION_AND_VALIDATION.md` (contract 1.19.0, V1 comparison 1.5.0,
> cross-view adapter 1.1.0, PDF report 1.5.0).

---

## 1. Verified starting source state

Verified before any edit:

| Item | Value |
|---|---|
| Authoritative repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| HEAD | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` |
| Tree | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` |
| Accepted Core 2 checkpoint | `52300e6d8a8ed3d3594fb281f6899cbb1273c258` |
| Working tree at start | clean (`git status --porcelain` empty) |
| `INDEX_RULE_VERSION` | `2.6.0` |
| Schema | v18 |
| Review contract | `1.17.0` |
| V1 native comparison | `1.3.0` |

The baseline document `ENGINEERING_CAPABILITY_BASELINE_PRE_CORE3.md` was read but
the production code was treated as authoritative. No broader repository audit
was repeated. Installed data, `%LOCALAPPDATA%\Teikningayfirferd`, historical
SLN21/DEMO21 projects, credentials, DPAPI, cloud consent and IT settings were not
read or modified. No provider or network call was made.

---

## 2. Exact reuse boundary

The implementation extends these existing owners; it does not replace them.

| Concern | Existing owner reused | What CORE 3A does |
|---|---|---|
| View identity and view regions | `drawing_views.py` (`DrawingViewDetection.assignment_for`, `closed_frame`, printed heading, explicit scale) | Reconstructs a read-only detection from persisted `drawing_views` rows and asks it to assign a chain's tag/footprint to exactly one view |
| Persisted type-level chains | `tagged_dimensions.py` (`dimension_chains`, extractor v2.0.0, explicit mark + closed footprint + leader + dual-axis ticks + scale + printed class note) | Uses the already-admitted chain rows; no new parser, mark vocabulary or component recognition |
| Chain-to-observation projection | `skill_dimension._tagged_chain_dimensions` / `native_tagged_dimension_observations` | Adds an optional `view_by_chain_key` mapping so the same rows can be grouped per view instead of per page; the default page-level behaviour is unchanged |
| Comparator | `skill_dimension.compare_dimension_pairs` | Adds an opt-in `same_page_view_pairs` argument; the default still refuses every same-page pair. No second comparator. |
| V1 integration and durable lifecycle | `native_dimension_comparison.py`, `VisualStore.record_comparison_once`, `VisualStore.upsert_visual_finding` | Runs a bounded cross-view pass inside the same native comparison container and finding fingerprint lifecycle |
| Producer provenance | `finding_provenance.py` (`native_dimension_comparison_version` → `v1_native`) | Keeps the canonical producer `v1_native`; adds `pipeline=v1_cross_view`, `scope=same_sheet_distinct_views` |
| Source freshness and human review | `review_contract.py`, existing `machine_stale`/`current_confirmation`/review audit | No new freshness or review mechanism; source change invalidates the finding exactly like other native findings |
| Contract | `review_contract.native_dimension_comparison` projection | Adds cross-view counts and refuses `engineering_complete=true` on any cross-view refusal |
| Results/PDF | existing finding detail/`detail_is`, `report_pdf.py` | Same drawing/different view wording, exact values/coordinates and type-level caution |
| V2 | existing `dimension_consistency` specialist and evidence validator | Not re-wired. V2 remains native-equivalent and its observed tagged-chain limitation is documented, not changed |

The new module `bim_engine/cross_view_comparison.py` is an adapter over these
owners. It introduces no comparator, evidence database, relationship graph,
orchestrator, finding lifecycle or OCR subsystem.

---

## 3. Why cross-view property comparison was previously closed

The relevant code is `bim_engine/view_references.py`. The closure is not merely a
missing call site.

### 3.1 The property gate requires a value-independent subject identity that does not exist

`_property_gate` (around `view_references.py:838`) requires the source and target
views to carry the **same explicit engineering subject/property signature**:

```python
def _subject_signature(subject):
    return (
        subject.element_type,
        normalize_label(subject.note_text),
        tuple(sorted((p.name, p.value, p.unit) for p in subject.properties)),
    )
```

The signature includes the printed property **value** and the note text (which
also contains the size, e.g. `Steypt súla 500x500mm`). A genuine discrepancy
(`500` vs `550`) therefore changes the signature and the gate returns
`COMPARISON_REFUSED` with:

> "source and target views do not carry the same explicit engineering
> subject/property signature"

This is the core reason the old route cannot detect a discrepancy: the only
available subject identity is also the value being compared. It can confirm an
identical note; it cannot compare a changed one.

### 3.2 The source view must independently identify the subject

Even for an identical signature, `_property_gate` refuses when the source view
does not independently identify the subject/property. The refusal is explicit:

> "the callout is only a view reference; the source view does not independently
> identify an engineering subject/property, so no property comparison is
> admitted"

A printed callout is navigation evidence, not subject identity. The baseline
§13.3 correctly identified the missing prerequisite: a source-view
subject/property binding for a small class of printed target notes. That
prerequisite still does not exist.

### 3.3 The projection is deliberately read-only

`ViewReference.to_dict` hard-codes:

```python
"comparison_eligible": self.comparison_status == COMPARISON_ADMISSIBLE_TYPE_LEVEL,
"comparison_admitted": False,
"comparison_record_written": False,
```

`COMPARISON_NOT_WRITTEN = "projection_only_not_written"` documents the status.
The module is a validated navigation projection; it never writes a comparison.

### 3.4 View edges cannot create page comparisons

`reconcile.py` deliberately keeps the view-edge type outside
`RELATIONSHIP_EDGE_TYPES` (around line 280) so a view reference cannot create a
page-level comparison or change accepted page comparison records.

### 3.5 Type-level is not physical-instance identity

The code and the baseline both state that a view reference does not prove two
views depict the same physical component. Physical-instance identity and
cross-revision comparison remain unimplemented.

**Conclusion.** The closure combines:

- **insufficient identity evidence** (no value-independent source subject),
- **explicit architectural safety policy** (navigation is not identity; view
  edges are excluded from comparison scheduling), and
- **incomplete implementation** (no writer for the gate).

Units/scales are already checked and are not the blocker. Unsupported property
semantics and incompatible coordinate systems are not the primary reason for
this specific gate.

**Preserved restriction.** CORE 3A does **not** reopen this gate. The note-based
view-reference property comparison remains closed. CORE 3A implements a
different, safer relationship: two distinct views on one sheet carrying the same
**explicit element mark** (an existing type-level identity), with the existing
S-chain geometry. A callout is not used as identity.

---

## 4. V1/V2 materialization ambiguity — resolved

### 4.1 Method

The accepted Core 2R-F evidence did not distinguish whether V2:

1. generated and correctly suppressed duplicates;
2. updated existing comparison/evidence records;
3. did not execute the comparison; or
4. produced an unresolved question instead of a finding.

A focused regression test now reads the durable records:
`tests/test_core3a_v1_v2_materialization.py`. It uses the existing Core 2 bridge
fixture and changes no deduplication or validation semantics.

### 4.2 Observed result

| Observation | Persisted evidence |
|---|---|
| V2 executed `dimension_consistency` | one result with `candidate_count=2` and contradictions for `COLUMN TYPE S2`, `cross_section_width` and `cross_section_depth` |
| V2 persisted comparisons | 2 rows with `comparison_kind='v2_dimension_consistency'` |
| V2 evidence validation | `assessed=2`, `admitted=0`; both `classification='unsupported_claim'`, `materialize=false`, `independent_native_corroboration=false`, reason includes "the claim is only supported by restating itself; repetition is not evidence" |
| V2 questions | 2 open `additional_evidence_required` questions for `COLUMN TYPE S2` width/depth |
| Findings | exactly 2 operator-facing rows; canonical `pipeline=v1_native`; each row has `provenance_variants` containing both `v1_native` and `v2_deterministic` |
| Duplicates | no third finding; fingerprints unique |

### 4.3 Conclusion

The correct answer is **a combination of (2) and (4)**, not (1) or (3):

- V2 did execute the comparison and persisted its own comparison records.
- V2 attached its producer variant to the same logical finding row.
- V2 did **not** independently materialise a duplicate; its own evidence
  validator classified the tagged-chain claim as unsupported and opened an
  explicit question.

The immediate cause is not deduplication. `v2_engineering_policy.native_corroboration_for_basis`
lists native axis span, printed measurement, tagged level and specification note,
but **not** `DIM_BASIS_NATIVE_TAGGED_CHAIN`. V2 therefore does not regard a
tagged-chain claim as independently native-corroborated and refuses to promote
it. This is a V2 policy gap.

**Not changed in CORE 3A.** Changing that policy would alter V2 materialisation
semantics and could create a duplicate/question without adding engineering
value. It is recorded as a limitation and a candidate for a separately
authorised slice. CORE 3A remains V1-native for this claim.

---

## 5. Implemented rule

### 5.1 Rule family

**CORE 3A same-sheet cross-view type-level S-chain comparison.**

Two readings are admitted to the comparison only when all of the following hold:

1. The page has at least two persisted `drawing_views`.
2. Both views are `region_basis = closed_frame`, have a printed `heading`, a
   `heading_bbox`, `scale_status = explicit` and a non-empty
   `applicable_scales`.
3. The chain's printed **tag bbox** and its measured **footprint** each resolve
   through the existing `DrawingViewDetection.assignment_for` to the same view.
4. The assignment class is `frame_containment` with `status = explicit`; a
   center-only, nearest-view or declaration-anchor fallback is not accepted.
5. Both boxes are fully inside the view region (0.5 pt tolerance).
6. The chain is a validated, current, admitted chain with:
   - `extractor_version = 2.0.0`,
   - `validation_status = validated`,
   - `element_type = column`,
   - `unit = mm`, `unit_basis = printed_mm_declaration`,
   - property `cross_section_width` or `cross_section_depth`,
   - a non-empty explicit element mark,
   - current component provenance and evidence-admission compatibility.
7. The chain's printed scale is one of the view's explicit applicable scales.
8. Both views have the **same** applicable scale set.
9. The two readings share the same explicit mark, element class, property,
   direction, unit and unit basis.
10. Exactly one comparable reading exists per view and subject. A repeated
    identical chain is collapsed to one reading; a repeated chain with different
    values is a `same_view_disagreement` refusal.
11. The page is the same page. No cross-page view inference is performed.

An OCR-origin chain is considered only when the caller has explicitly enabled
the existing Offline Core 1R `include_ocr` path and the chain retains the
distinct `DIM_BASIS_OCR_CORROBORATED_CHAIN` basis. OCR confidence never
establishes admission; the existing Level C native gates still apply.

### 5.2 Comparator extension

`compare_dimension_pairs` gained:

```python
same_page_view_pairs: frozenset[frozenset[tuple[str, str]]] | None = None
```

Semantics:

- default `None`: every same-page pair is refused exactly as before;
- a pair is allowed only when both observations carry different non-empty
  `view_key` values and the exact `(page_uid, view_key)` pair is present;
- same-view pairs remain refused;
- cross-page behaviour and the existing relationship rule are unchanged.

`DimensionObservation` gained an optional `view_key` field. Existing callers do
not set it, so their behaviour is exactly page-level.

### 5.3 Execution and persistence

The pass runs inside the normal V1 native comparison step, which is part of the
source offline full-review path (`extract → index → detect → visual`). It uses
the same comparison container and finding store:

- `comparison_family = dimension_consistency`
- `pipeline = v1_cross_view`
- `scope = same_sheet_distinct_views`
- `correspondence_basis = explicit_element_mark+same_sheet_distinct_views`
- `comparison_method = skill_dimension.compare_dimension_pairs`
- `native_dimension_comparison_version = 1.4.0`
- `cross_view_comparison_version = 1.0.0`
- producer projection: `v1_native` for a native-only claim

When either side is an OCR-corroborated chain admitted through the existing
Offline Core 1R path, the pipeline is `v1_ocr_assisted` and the producer
projection is `v1_ocr_assisted`; `scope=same_sheet_distinct_views` and the
`cross_view` evidence still identify the cross-view rule. An OCR-assisted claim
is never projected as purely native.

The finding fingerprint is salted with the exact view pair, so two different
view pairs with the same values/coordinates cannot collapse into one finding.
Repeated detection of the same pair refreshes the same fingerprint; it does not
insert a duplicate.

### 5.4 Finding wording

Icelandic, honest about scope:

> Mögulegt ósamræmi í málsetningu (breidd) milli sjónarhorna á sömu teikningu
> (gerðarstig)

> Í sjónarhorninu „1 SNIÐ“ á sömu teikningu var COLUMN TYPE S2 breidd mæld 500
> mm. Í sjónarhorninu „2 SNIÐ“ var sama skýra S-merkingin mæld 550 mm. Bæði
> sjónarhornin eru afmörkuð með lokuðum ramma, prentaðri fyrirsögn og sama skýra
> mælikvarða ... Þetta er gerðarstigssamanburður, ekki staðfesting á einstakri
> steypu eða súlu.

The reviewer action asks the reviewer to confirm that the two views are
independent and that the S-mark denotes the same defined type, then compare the
dimension with the design documents.

### 5.5 Contract and UI truthfulness

`review_contract` now exposes under `native_dimension_comparison`:

`cross_view_status`, `cross_view_version`, pages/pairs considered/admitted/refused,
refusal events, equal/different/incompatible comparisons, finding count, refusal
counts and reason. `engineering_complete` is false if:

- the native pass is incomplete or stale,
- any page-level pair was refused,
- the cross-view pass failed,
- any cross-view pair was refused, or
- any cross-view refusal event occurred.

The project page previously said, for a single-sheet cross-view run:

> "Engin tengsl milli teikninga fundust ... ekkert var til að bera saman."

That was misleading. It now reads (actual Tauri GUI text):

> "Engin tengsl milli teikninga fundust, en innan sömu teikningar voru 2 skýr
> sjónarhorn borin saman á gerðarstigi; 2 ósamræmi fannst. Þetta er vísbending
> sem krefst mannlegrar yfirferðar, ekki staðfest hönnunarvilla."

The Results comparison table shows the same drawing on both sides, the two view
headings, `500 (500 mm) → 550 (550 mm)`, exact page/point coordinates and
`Staðfest staðbundin textagreining` (verified local text analysis). Both PDF
kinds use the same finding detail.

---

## 6. Explicitly unsupported scenarios

CORE 3A does **not** do any of the following:

- Reopen the `view_references` note-based property comparison. The source-view
  value-independent subject binding is still missing.
- Treat a printed navigation callout as proof that two dimensions describe the
  same physical component.
- Infer physical-instance identity from labels, proximity, a shared sheet or a
  shared detail number.
- Compare across pages through a view link. The cross-view pass is same-sheet
  only; cross-page comparison remains the existing page-level path.
- Compare views without closed-frame regions, printed headings and explicit
  scales.
- Accept a chain whose tag or footprint crosses a view boundary, whose view
  membership is ambiguous, or whose scale is not the view scale.
- Compare different marks, different element classes, different properties or
  different directions.
- Promote OCR-only/Level A/B annotations. OCR-involved chains remain subject to
  the existing Level C gates; OCR confidence is never admission.
- Change V2 tagged-chain corroboration, V2 materialisation, deduplication or
  question policy.
- Add cross-revision comparison, general component recognition (wall/beam/slab),
  new OCR features or performance refactoring.
- Claim real-world accuracy from synthetic fixtures.

---

## 7. Fixtures and test results

### 7.1 Synthetic fixture

`tests/_core3a_cross_view_fixture.py` builds one isolated A1-like sheet with:

- two closed view frames,
- a printed heading and `1:50` declaration in each view,
- one explicit S-mark column chain in each view,
- a printed column-class note and a `5000 mm` declaration,
- an ordinary title block,
- optional second chain in view A (same or different value).

No client drawing content is used.

### 7.2 Controls and observed results

| Case | Observation |
|---|---|
| Matching cross-view property (500/500) | 2 performed equal comparisons (width/depth), 0 findings, `cross_view_equal_comparisons=2` |
| Genuine supported discrepancy (500/550) | 2 advisory findings (one per property), exact values 500/550, both view headings, chain keys, tag/footprint boxes and view regions |
| Ambiguous/missing view membership (one view without a closed frame; no frames) | 0 findings; `view_membership_not_closed_frame` refusal; `engineering_complete=false` |
| Different subject (S2 vs S3) | 0 admitted pairs, 0 findings |
| Unsupported evidence (no column-class note; no printed-mm declaration) | 0 admitted pairs, 0 findings |
| Repeated identical chain in one view | still exactly 2 findings (not 4); duplicate chain is one reading |
| Repeated chain with a different value in one view | 0 findings; `same_view_disagreement` refusal |
| Repeated detection | same 2 fingerprints; 0 inserted; 2 refreshed; no duplicate |
| Changed source PDF | previous finding `machine_stale=true`; `confirmed_current=0`; accepted review and note preserved |
| Comparator unit test | default same-page pair refused; exact admitted view pair compared; same-view pair refused |

Ordinary differences in view representation (different headings/positions) are
not findings: the finding requires the same explicit mark/property/direction and
a value difference. Equal values produce a completed equal comparison, not a
finding.

### 7.3 Focused commands and results

```powershell
cd bim_review_engine
python -m pytest tests/test_core3a_cross_view.py -q
# 9 passed
python -m pytest tests/test_core3a_v1_v2_materialization.py -q
# 1 passed
python -m pytest tests -q
# 2324 passed, 14 skipped
```

Desktop:

```powershell
cd desktop
npm run typecheck
npm run test:layout          # 105/105 passed
npm run test:analysis        # Analysis assistance status OK: 5 states
npm run test:analysis-copy   # 11 exact strings, 20 neutral labels, consent preserved
```

Rust: `cargo test` — **165 passed, 1 ignored** (162 library + 3 integration;
the ignored test is the existing forced-termination helper). Packaging:
`workspace_paths`, `release_publish`, `qualification` and `toolchain` scenario
suites all passed. No Rust or packaging source was changed by CORE 3A.

### 7.4 What the tests do not prove

- No real engineering drawing set was used. The fixtures are synthetic.
- No accuracy rate, precision/recall or production false-positive rate is
  claimed.
- The V2 tagged-chain materialisation gap is reproduced and documented, not
  fixed.
- The same-sheet rule is narrow: it requires closed frames, headings, explicit
  scales and the existing S-chain gates; many real views will not qualify.
- The cross-view synthetic fixture is native-only. The OCR-corroborated
  cross-view path uses the existing `include_ocr` adapter and has a
  provenance/attribution unit test, but no separate two-view OCR fixture was
  added in this slice.

---

## 8. Real Tauri GUI qualification

The actual Tauri WebView2 application was launched in an isolated development
configuration:

```powershell
$env:BIM_APP_ROOT="C:\Users\goe\AppData\Local\Temp\kilo\core3a-gui\app"
$env:BIM_ENGINE_DATA_ROOT="C:\Users\goe\AppData\Local\Temp\kilo\core3a-gui\engine"
$env:BIM_DEBUG_WS_PORT="9222"
cd desktop
cargo tauri dev
```

A synthetic project was produced by the production engine pipeline and registered
read-only in the disposable registry (`prj-0000000000000001`). The run used no
provider, no OCR model and no network. The final run id was
`run-20261026-182156-23e2da9d`.

Observed in the actual GUI (via the WebView2 DevTools protocol):

- Project page: the corrected same-sheet comparison message with `2 skýr
  sjónarhorn`, `2 ósamræmi`, `Lokið`, and the explicit advisory/not-confirmed
  caution.
- Results page: "Samanburðir teikninga 2 af 2"; both rows show the same drawing
  on both sides, `COLUMN TYPE S2 / Þverbreidd` and `/ Þverdýpt`,
  `500 (500 mm) → 550 (550 mm)`, page 1 coordinates
  `212.5, 252.3 pt` and `713.9, 255.2 pt` (width), and `176.0, 213.8 pt` /
  `676.0, 215.3 pt` (depth); quality `Staðfest staðbundin textagreining`;
  authority `Punktstaðsetning`; 0 confirmed findings, 2 possible differences.
- The GUI showed no AI authorization, no OCR activation and no external provider.

**Boundary:** the GUI run was registered by seeding the disposable registry, not
by exercising the native file-picker import flow. The GUI rendering, contract
consumption and Results interaction were real; the import-dialog path was not
automated. No installed or production data was touched.

---

## 9. Finding and provenance example

Width finding from the isolated GUI run (compacted; geometry objects shortened):

```json
{
  "pipeline": "v1_cross_view",
  "scope": "same_sheet_distinct_views",
  "correspondence_basis": "explicit_element_mark+same_sheet_distinct_views",
  "cross_view_comparison_version": "1.0.0",
  "native_dimension_comparison_version": "1.4.0",
  "source_view_key": "5db14ae34ee49966e4b55604",
  "target_view_key": "84c26efd019c7869d681db25",
  "source_value": 500.0,
  "target_value": 550.0,
  "source": {
    "page_uid": "f5ae25fb…",
    "source_identifier": "21031-TC-902-20000-1-00-A41",
    "element_identifier": "COLUMN TYPE S2",
    "property_name": "cross_section_width",
    "direction": "horizontal",
    "unit": "mm",
    "unit_basis": "printed_mm_declaration",
    "basis": "native_tagged_dimension_chain",
    "validation_status": "validated",
    "pdf_x": 212.5115,
    "pdf_y": 252.346,
    "view_key": "5db14ae34ee49966e4b55604",
    "evidence_geometry": {
      "chain_key": "0ad58a8ef5898bb4a901a020fd690d16f0f03830c223e162456a9a443de71c08",
      "element_mark": "S2",
      "scale": "1:50",
      "tag_bbox": [160.0, 231.83, 169.2948, 242.2724],
      "footprint": [200.0, 200.0, 228.3465, 228.3464]
    }
  },
  "target": {
    "page_uid": "f5ae25fb…",
    "source_identifier": "21031-TC-902-20000-1-00-A41",
    "element_identifier": "COLUMN TYPE S2",
    "property_name": "cross_section_width",
    "direction": "horizontal",
    "unit": "mm",
    "unit_basis": "printed_mm_declaration",
    "basis": "native_tagged_dimension_chain",
    "validation_status": "validated",
    "pdf_x": 713.929,
    "pdf_y": 255.181,
    "view_key": "84c26efd019c7869d681db25",
    "evidence_geometry": {
      "chain_key": "670fb7a8c1b6dc2d1af32aabf34771331ada3f5c9d1a90b281c0601d8197c43d",
      "element_mark": "S2",
      "scale": "1:50",
      "tag_bbox": [660.0, 231.83, 669.2948, 242.2724],
      "footprint": [700.0, 200.0, 731.1811, 231.1811]
    }
  },
  "cross_view": {
    "version": "1.0.0",
    "scope": "same_sheet_distinct_views",
    "correspondence_basis": "explicit_element_mark+same_sheet_distinct_views",
    "assignment_basis": "closed_frame_containment",
    "shared_element_mark": "S2",
    "unit": "mm",
    "unit_basis": "printed_mm_declaration",
    "applied_scale_denominator": 50,
    "source_view": {
      "view_key": "5db14ae34ee49966e4b55604",
      "view_heading": "1 SNIÐ",
      "view_heading_bbox": [70.0, 88.175, 105.453, 103.289],
      "view_region": [60.0, 80.0, 520.0, 460.0],
      "view_region_basis": "closed_frame",
      "view_scope_kind": "detail",
      "applicable_scales": [50],
      "tag_assignment_class": "frame_containment",
      "footprint_assignment_class": "frame_containment",
      "tag_scale_authority": "view_declaration",
      "footprint_scale_authority": "view_declaration"
    },
    "target_view": {
      "view_key": "84c26efd019c7869d681db25",
      "view_heading": "2 SNIÐ",
      "view_heading_bbox": [570.0, 88.175, 605.453, 103.289],
      "view_region": [560.0, 80.0, 1020.0, 460.0],
      "view_region_basis": "closed_frame",
      "view_scope_kind": "detail",
      "applicable_scales": [50],
      "tag_assignment_class": "frame_containment",
      "footprint_assignment_class": "frame_containment",
      "tag_scale_authority": "view_declaration",
      "footprint_scale_authority": "view_declaration"
    }
  }
}
```

The finding title and detail explicitly say the comparison is between two views
on the same drawing, that the subject is a type-level S-mark, and that it is an
advisory candidate requiring human review. It does not claim a physical-instance
match or a confirmed design error.

---

## 10. Source freshness and human review

- CORE 3A uses the existing V1 native comparison container and the existing
  index/evidence-version gate. A changed source PDF makes the finding
  `machine_stale`, sets `confirmed_current=0`, removes it from current-confirmed
  PDF export and shows the existing Icelandic source-change warning.
- The accepted human review status and note are preserved as historical.
- Re-indexing alone does not reactivate a stale finding; the ordinary fresh
  comparison/materialisation path does, with the same fingerprint and no
  duplicate.
- The cross-view pass does not introduce a new revision rule, a new source hash
  or a new review event.

---

## 11. Remaining engineering limitations

1. **Narrow reachability.** The rule requires two closed-frame views with printed
   headings, explicit and identical scale sets, and the existing admitted S-chain
   geometry. Many real sheets will not qualify. No rate of real-world
   application is claimed.
2. **Same-sheet only.** Cross-page view inference is not implemented. Cross-page
   comparison remains the existing page-level path.
3. **No value-independent view-reference subject.** The baseline §13.3 route
   remains blocked. The smallest safe next step would be an explicit, separately
   admitted source-view subject/property binding (for example an explicit
   element mark plus a printed note bound to the same local view), not a
   relaxation of `_subject_signature`.
4. **No physical-instance identity.** The comparison is type-level. Two readings
   of S2 are not proven to be the same physical column.
5. **V2 tagged-chain materialisation gap.** V2 executes the comparison and writes
   records but its evidence validator does not treat
   `native_tagged_dimension_chain` as independently native-corroborated, so it
   opens questions instead of materialising the tagged-chain finding. This is a
   V2 policy gap, not deduplication; changing it requires a separate
   authorisation and its own regression evidence.
6. **Closed-frame dependency.** A view without a closed frame, or a tag/footprint
   that crosses a frame boundary, fails closed even if a human would consider the
   association obvious.
7. **Synthetic-only accuracy evidence.** No real engineering drawing set was
   used for this acceptance. The fixtures prove correct admission, correct
   non-detection and fail-closed behaviour only.
8. **GUI import flow not automated.** The actual Tauri GUI was exercised with a
   preseeded disposable registry; the native folder-picker import flow was not
   automated in this slice.
9. **Installed shell not activated.** This is a source/development slice. No
   installer, package, release or push was produced or performed.

---

## 12. Source modifications and Git state

### 12.1 Added

- `bim_review_engine/bim_engine/cross_view_comparison.py`
- `bim_review_engine/tests/_core3a_cross_view_fixture.py`
- `bim_review_engine/tests/test_core3a_cross_view.py`
- `bim_review_engine/tests/test_core3a_v1_v2_materialization.py`
- `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md` (this report)

### 12.2 Modified

- `bim_review_engine/bim_engine/skill_dimension.py` — optional `view_key`,
  optional `view_by_chain_key`, opt-in same-page view pair in the existing
  comparator; default behaviour unchanged.
- `bim_review_engine/bim_engine/native_dimension_comparison.py` — cross-view
  pass orchestration, record/finding persistence, cross-view report/contract
  counts, finding wording; V1 comparison version 1.4.0.
- `bim_review_engine/bim_engine/review_contract.py` — cross-view coverage
  projection and notes; `engineering_complete` includes cross-view refusals;
  `CONTRACT_VERSION` 1.18.0.
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` — contract-version
  assertion updated to 1.18.0.
- `desktop/src/types.ts`, `desktop/src/i18n.ts`,
  `desktop/src/views/verkefni.ts` — truthful same-sheet comparison stage and
  cross-view contract fields.
- `desktop/scripts/layout_contract_test.mjs` — regression check that the UI does
  not revert to "nothing to compare" for a same-sheet cross-view run.
- `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `AGENTS.md`, `CHANGELOG.md` —
  current documentation.

### 12.3 Versions and schema

| Contract | Value |
|---|---|
| `CONTRACT_VERSION` | `1.18.0` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.4.0` |
| `CROSS_VIEW_COMPARISON_VERSION` | `1.0.0` |
| `INDEX_RULE_VERSION` | `2.6.0` (unchanged) |
| Schema | v18 (unchanged) |
| `DIMENSION_ADAPTER_VERSION` | unchanged |
| `COVERAGE_VERSION` | unchanged |

No schema migration, comparator replacement, second evidence store, second
relationship graph, second orchestrator, second finding lifecycle, OCR change,
provider change, bridge/installer change or installed-shell change.

### 12.4 Git state at report time

The repository is **uncommitted** and **unpushed**. No commit, merge, tag,
push, release or install was performed. `git status --porcelain -uall` shows the
modified/added files listed above. The starting HEAD/tree remain
`e1d2e5459f55926926de6e192e866ebf3cb0f90a` /
`9e1a255a83fd447f66e6df0e70e33fc4103ee595`; CORE 3A exists only in the working
tree for independent review.

---

## 13. Acceptance checklist

| # | Acceptance | Result |
|---|---|---|
| 1 | New rule runs through normal offline full-review architecture | Yes — V1 native comparison inside `detect`, included in the source offline full review; synthetic and GUI runs |
| 2 | Intended discrepancy detected | Yes — 500 vs 550 produces one advisory finding per property |
| 3 | Matching engineering properties do not create findings | Yes — 2 equal comparisons, 0 findings |
| 4 | Ambiguous identities fail closed | Yes — no finding; persisted refusal; `engineering_complete=false` |
| 5 | Evidence precise and traceable | Yes — page, view key/heading/region, chain key, tag bbox, footprint, scale, exact PDF coordinates, comparator and versions |
| 6 | Existing V1/V2 findings remain correct | Yes — full Python and desktop regressions; V1/V2 materialisation test |
| 7 | No duplicate materialization | Yes — repeated detection keeps the same fingerprints; V2 creates no third finding |
| 8 | Source changes invalidate affected findings | Yes — `machine_stale`, `confirmed_current=0`, review preserved |
| 9 | Results and PDF describe the finding honestly | Yes — same drawing/different views, type-level/advisory wording in Results and both PDF kinds; GUI project stage corrected |
| 10 | No remote inference or provider required | Yes — deterministic local path; no provider/network/OCR model in the GUI run |

---

## 14. Final verdict

**CORE 3A IMPLEMENTED — READY FOR INDEPENDENT ENGINEERING VALIDATION**
