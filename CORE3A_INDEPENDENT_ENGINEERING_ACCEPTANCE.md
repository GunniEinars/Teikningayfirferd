# CORE 3A — INDEPENDENT ENGINEERING ACCEPTANCE

**Task:** Independent engineering validation and acceptance of the first
same-sheet cross-view type-level S-chain comparison.
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Date:** 2026-10-26
**Reviewer role:** Independent engineering software validation / deterministic
evidence review. This report is not a release authorisation or a claim about
real-world drawing accuracy.

---

## 1. Verified source fingerprint

| Item | Value |
|---|---|
| Pre-Core-3A HEAD (expected and observed) | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` |
| Pre-Core-3A tree (expected and observed) | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` |
| Working tree | Core 3A patch present, **uncommitted and unpushed** |
| Tracked-diff fingerprint (`git diff \| git hash-object --stdin`) | `1495dc9497be5c0e4d9b90a4e89b3fbfad81ef67` |
| Schema | v18 (unchanged) |
| `INDEX_RULE_VERSION` | `2.6.0` (unchanged) |
| `SCHEMA_VERSION` | 18 (unchanged) |
| `CONTRACT_VERSION` | `1.18.0` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.4.0` |
| `CROSS_VIEW_COMPARISON_VERSION` | `1.0.0` |

SHA-256 of the changed/new implementation and test files verified in this pass:

```text
5f0947f4888c32894591f7b1cda6aa1180a3956b9e8a6824ff76e37e3117c83b  bim_review_engine/bim_engine/cross_view_comparison.py
7971113837e6ef983220b82953ada90e2511809cc7870a3c911800abee4269a9  bim_review_engine/bim_engine/native_dimension_comparison.py
eaa56df2867b4ea492152bb8f0e86d908ec73eb2aae629783a1d4da755d3f121  bim_review_engine/bim_engine/skill_dimension.py
c849b0f873e193f7dd3d63ffd819d8ce0e89276ad00fe7fda6abcd9219169b81  bim_review_engine/bim_engine/review_contract.py
af9b8da55dc71661f2bef4870565df6089ee9cc816ecca702537e92dfc4fc798  bim_review_engine/tests/_core3a_cross_view_fixture.py
320813050e3b81af032e926d054c673c436a443bea5f92f71aa5233745d5b4ef  bim_review_engine/tests/test_core3a_cross_view.py
3eac91e23e05104f79c1f3807220d59364948686a1649e9f98d636eeaa74593a  bim_review_engine/tests/test_core3a_v1_v2_materialization.py
744a18b791f74b92d21e72abfb96f0416d286dfe843df3f66154bf51cd59b04c  desktop/src/views/verkefni.ts
7d16781dbf35a93097cc38d3dd88b96e33104c440496bbb3bdcbe2235401d93f  desktop/src/types.ts
e792f4901c698a240906c179015f5090586710bc22344fcd3fdff29bbd4d3aca  desktop/src/i18n.ts
```

### 1.1 Scope integrity

The patch changes exactly the scope documented in
`CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`:

- New adapter: `cross_view_comparison.py`.
- Additive projection/comparator arguments in `skill_dimension.py`; the default
  same-page refusal is unchanged.
- Cross-view orchestration and accounting in
  `native_dimension_comparison.py`.
- Cross-view coverage projection in `review_contract.py`.
- UI types/copy/stage projection and one layout contract check.
- Tests, fixture and documentation.

No change was found in schema, migrations, `INDEX_RULE_VERSION`, provider,
OCR model, scheduler, bridge/installer, Rust or packaging source. The accepted
Core 2 checkpoint is present in history (`52300e6…`) and the Core 2R-F
source-freshness/status behavior was not rewritten. The focused neighboring
regression tests below passed.

No commit, reset, push, merge, release or install was performed. This review
used only disposable temporary roots under `%TEMP%`; no installed application,
production database (`%LOCALAPPDATA%\Teikningayfirferd`) or historical
SLN21/DEMO21 project was read, written, migrated, reindexed, reset or resumed.

---

## 2. What the rule actually proves

The admission path was read end to end:

`dimension_chains` rows
→ `_chain_eligible`
→ `assign_chain_to_view` using persisted `drawing_views`
→ `DrawingViewDetection.assignment_for`
→ full tag/footprint containment and explicit scale agreement
→ `native_tagged_dimension_observations(view_by_chain_key=…)`
→ `compare_dimension_pairs(same_page_view_pairs=…)`
→ `visual_comparisons` / `visual_findings`.

The evidence proves:

- two persisted closed-frame views on the same page;
- each view has a printed heading, explicit scale and non-empty applicable scale;
- the chain's tag bbox and measured footprint are both fully inside the same
  view (0.5 pt tolerance) and resolve through `frame_containment`/`explicit`;
- the chain is a validated current admitted S-mark column chain with printed mm
  basis, printed class note, dual-axis dimensions, separate leader and a scale
  that is one of the view's scales;
- both views have the same applicable scale tuple;
- the two readings share `COLUMN TYPE <mark>`, property, direction, unit and
  unit basis;
- exactly one admitted reading exists per view and subject (a repeated identical
  chain collapses; different values in one view are quarantined);
- the same explicit element mark is read as a **type-level** identity, not a
  physical-instance identity.

It does **not** prove:

- that the two views depict the same physical column or concrete placement;
- that the two views have the same semantic orientation (plan vs section,
  rotated/reflected view);
- that a reused mark denotes the same type in a defective drawing set;
- that the drawing package is correct or that the reviewer should confirm the
  discrepancy without checking the design documents.

The finding wording correctly says “type-level”, “same drawing / different
views”, “advisory” and “not a confirmed design error”. The physical-instance
claim is not made. The rule is therefore a legitimate type-level contradiction
**only when the two view/value attributions are correct**; Section 5 shows that
attribution is not reliable in one ordering.

### 2.1 Element class

The supported extractor only admits `element_type=column` with a verified
printed column-class note. A non-column “same mark, different class” chain
cannot enter the cross-view comparison, so the no-finding outcome is enforced by
non-admission. The rule does not independently compare two different supported
classes because no second supported class exists in this slice.

### 2.2 Semantic orientation limitation

`property_name` is assigned by page axis (`horizontal` → width,
`vertical` → depth) by the existing chain adapter. The rule does not require the
two views to have the same `scope_kind` or a plan/section/rotation relationship.
A plan and a rotated section carrying the same S2 mark could therefore compare
axis-aligned values that are not the same engineering property. This is a
remaining engineering-meaning gap; the synthetic fixtures do not exercise it.

---

## 3. Commands and scenarios actually executed

### 3.1 Focused/neighboring tests

```text
python -m pytest tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py -q
10 passed

python -m pytest tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py \
  tests/test_stage4b_p1_provenance.py tests/test_stage4b2_native_dimension_comparison.py \
  tests/test_stage4b2r_remediation.py tests/test_offline_core1rf.py tests/test_offline_core1rg.py -q
86 passed
```

Desktop:

```text
npm run typecheck        PASS
npm run test:layout      105/105 PASS (LAYOUT CONTRACT: PASSED)
```

The full 2,324-test Python suite, Rust tests and packaging scripts were **not
repeated**. The implementer’s reported totals are therefore not independently
confirmed in this pass.

### 3.2 Independent probes

All probes used isolated `tmp_path` databases and synthetic PDFs. No production
data was used.

| Probe | Purpose |
|---|---|
| Two-view 500/500 | Equal comparison, no finding |
| Two-view 500/550 | Supported discrepancy, two property findings |
| Forced view-key order (`a-high-view`=550, `b-low-view`=500) | Deterministic provenance-orientation reproducer |
| Reversed unforced order (550/500, repeated) | Observed the same defect intermittently when the anchor view carried the higher value |
| Open frame / no second frame | Fail-closed view membership |
| Duplicate identical chain in one view | One reading, no duplicate finding |
| Duplicate different-value chain in one view | `same_view_disagreement`, no finding |
| Source mutation | `machine_stale`, `confirmed_current=0`, review preserved |
| Repeat detection | Same fingerprints, 0 inserted, 2 refreshed |
| Missing column note / missing mm declaration | Quarantined chain evidence; coverage truthfulness probe |
| Conflicting scale / missing heading / shifted frame boundary | Custom synthetic sheets; chain extraction refused, no finding |
| Source bridge `pipeline --step visual --offline-full-review` | Contract, detailed PDF, management PDF, reopen |
| V2 on the single-sheet cross-view run | Duplicate/materialization behavior |
| Three-view sheet | Attempted; chains were not extracted by the fixture, so runtime multiple-view behavior is NOT VERIFIED |

---

## 4. PASS / FAIL / NOT VERIFIED matrix

| # | Required scenario | Result | Evidence |
|---|---|---|---|
| 1 | Same subject and equal dimensions — no finding | **PASS** | 2 equal comparisons, 0 findings, contract cross-view equal count 2 |
| 2a | Supported 500/550 discrepancy — finding | **PASS** | 2 advisory findings, one per property, exact values present |
| 2b | The finding points to the exact two views and the correct value per view | **FAIL** | F1: when the anchor view carries the larger value, headings/values are swapped and chain keys disagree |
| 3 | Same printed mark, different element class — no finding | **PASS by non-admission** | Only verified column chains can enter; no second supported class exists. Not exercised with a second class runtime fixture |
| 4 | Similar geometry, different property — no finding | **PASS by grouping/code inspection** | `dimension_subject` and property grouping never compare width with depth. No dedicated runtime fixture |
| 5 | Ambiguous or duplicated subject identity — fail closed | **PASS** | Open frame/no views refusal; same-view different values → `same_view_disagreement`; duplicate identical chain collapses |
| 6 | Missing/conflicting/unsupported scale — fail closed | **PASS (no finding) / FAIL coverage** | No finding; but the cross-view report says completed with 0 refusals and `engineering_complete=true` (F2) |
| 7 | Missing/ambiguous heading or open frame — fail closed | **PASS (open frame) / PARTIAL** | Open frame refusal verified. Missing-heading synthetic chain was not extracted; no cross-view refusal; coverage still complete (F2) |
| 8 | Boundary containment — deterministic | **PARTIAL / NOT VERIFIED for the exact refusal path** | Shifted-frame synthetic sheet produced no chain, so `chain_geometry_crosses_view_boundary` was not reached. `_inside` and `assignment_for` are deterministic by inspection |
| 9 | Repeated dimension chains — no fabricated finding | **PASS** | Same-value duplicate = one reading; different-value duplicate = refusal, 0 findings |
| 10 | Multiple valid views — only admitted pairs compared | **NOT VERIFIED at runtime** | 3-view synthetic sheet did not extract chains. Code uses an anchor-star (`views[0]` against each other view), not all pairs; count semantics noted below |
| 11 | Source mutation — affected findings stale | **PASS** | `machine_stale=true`, `confirmed_current=0`, accepted review/note preserved |
| 12 | Resume/repeat — no duplicate materialization | **PASS** | Same two fingerprints, 0 inserted, 2 refreshed, no third finding |
| 13 | Contract and detailed PDF preserve meaning | **PASS for the non-reversed case** | Detailed PDF contains both headings, 500/550 and the cross-view scope |
| 14 | Management PDF preserves the same detail | **PARTIAL / FAIL as documented** | The management table truncates the title and omits the values and full headings |
| 15 | Normal source full-review path reaches the rule | **PASS** | Bridge `visual --offline-full-review` completed; cross-view contract/findings present |
| 16 | Actual native Tauri/WebView2 GUI | **NOT VERIFIED** | Not independently launched in this pass |

---

## 5. Confirmed defect F1 — view/value attribution reversal (ACCEPTANCE BLOCKER)

### 5.1 Code path

`cross_view_comparison.build_cross_view_inputs` builds pair evidence with
`source_view = left_assignment` (the anchor view, `views[0]` sorted by
`view_key`) and `target_view = right_assignment`:

```text
cross_view_comparison.py:656   "source_view": left_assignment.to_dict(),
cross_view_comparison.py:713   return dict(self.pair_evidence.get(key) or self.pair_evidence.get(reverse) or {})
```

`compare_dimension_pairs` sorts the subject group by page then **value**:

```text
skill_dimension.py:2166   group = sorted(group, key=lambda o: (o.page_uid, o.value, o.raw_value))
```

`CrossViewAnalysis.evidence_for` accepts the reverse lookup, so it returns the
anchor-oriented evidence even when the comparator’s `conflict.source` is the
other view. `_run_cross_view_pass` then passes `source=conflict.source` with that
anchor-oriented evidence. `_enrich_candidate` combines the anchor heading with
the comparator source value:

```text
native_dimension_comparison.py:1096   source_heading = ... cross_view["source_view"]["view_heading"]
native_dimension_comparison.py:1107   source_value = record["source"]["value"]
native_dimension_comparison.py:1021   "source_view_key": cross_view["source_view"]["view_key"]
```

Whenever the lexicographically first view key belongs to the view carrying the
**larger** value, the finding’s heading/value pair is reversed. View keys are
stable hashes over the page UID and view geometry, so the adverse ordering is not
tied to a particular drawing layout. It occurred in one of two unforced
reversed-value runs and was forced deterministically below. The adverse
condition is therefore reachable from ordinary data, not only a contrived
value order.

### 5.2 Deterministic reproducer

1. Build the synthetic two-view sheet with view A = 550 mm and view B = 500 mm
   (`build_cross_view_column_pdf(size_a=550, size_b=500)`).
2. Index the PDF without detection.
3. Relabel the persisted `drawing_views.view_key` values so the view carrying
   550 is `a-high-view` and the view carrying 500 is `b-low-view`.
4. Run detection.
5. Read `visual_findings.comparison_json` for either property.

Observed persisted finding:

```text
comparison source: 500.0 view b-low-view
comparison target: 550.0 view a-high-view
cross source view: a-high-view 1 SNIÐ chain 67a23d3a71e2
cross target view: b-low-view 2 SNIÐ chain a004e63e5667
comparison source chain a004e63e5667
comparison target chain 67a23d3a71e2
detail: Í sjónarhorninu „1 SNIÐ“ ... var COLUMN TYPE S2 breidd mæld 500.0 mm.
        Í sjónarhorninu „2 SNIÐ“ ... 550.0 mm.
```

The actual values are view 1 = 550 and view 2 = 500. The detail reverses them.
The finding is internally inconsistent:

- `comparison.source.view_key` is `b-low-view`, but
  `comparison.source_view_key` (enriched) is `a-high-view`;
- `comparison.cross_view.source_chain_key` is the 550 chain, while
  `comparison.source.evidence_geometry.chain_key` is the 500 chain;
- the detailed PDF and the Results detail use the same reversed wording.

This is not only a cosmetic label issue. The machine-readable finding and the
human-readable evidence disagree about which view and which chain produced which
value. A reviewer following the text would open the wrong view for the 500 mm
reading. It fails the requirement that a valid discrepancy point to the exact
two admitted views and the correct dimension evidence.

### 5.3 Minimal correction boundary (not implemented)

Orient the cross-view evidence to the actual pair used by the comparator, at the
evidence-projection layer only:

- in `CrossViewAnalysis.evidence_for`, when the reverse lookup is used, swap
  `source_view`/`target_view` and `source_chain_key`/`target_chain_key` so the
  returned evidence is oriented to the requested `(a, b)`; or
- in `_run_cross_view_pass`, swap the evidence when
  `evidence["source_view"]["view_key"] != source.view_key`.

Then ensure `_enrich_candidate` takes `source_view_key`/`target_view_key` and
headings from the same orientation as the `source`/`target` anchors. Add a
regression test that forces the anchor view to carry the larger value, asserting:

- `comparison.source.view_key == comparison.cross_view.source_view.view_key`;
- `comparison.source.evidence_geometry.chain_key == comparison.cross_view.source_chain_key`;
- the detail names 550 in the 550 view and 500 in the 500 view.

Do not change admission, value ordering, fingerprint salting or the comparator.

---

## 6. Confirmed defect F2 — quarantined same-mark evidence is silently omitted

### 6.1 Observation

The synthetic two-view sheet with the column-class note removed (or the printed
mm declaration removed) produces four persisted chain rows:

```text
Counter({'quarantined_unverified_identifier': 4})
```

`_chain_eligible` returns false for these rows before assignment, so
`build_cross_view_inputs` records no view refusal and no observation. The
cross-view report is:

```text
cross_view_status: completed
cross_view_pages_considered: 1
cross_view_pairs_considered: 0
cross_view_pairs_admitted: 0
cross_view_pairs_refused: 0
cross_view_refusal_events: 0
cross_view_reason: no_admitted_same_sheet_view_pairs
engineering_complete: true
```

The review contract then reports:

```text
engineering_complete: true
analysis_coverage.status: analyzed_with_no_reportable_findings
analysis_coverage.limitations: ["native evidence is complete; OCR not required", ...]
```

The same result was observed for custom conflicting-scale, missing-heading and
shifted-boundary sheets: the chain extractor refused extraction, the cross-view
pass reported zero pairs/refusals, and `engineering_complete` remained true.

### 6.2 Why this matters

The new rule does not distinguish “there was no candidate” from “there was a
same-mark candidate whose evidence was quarantined.” The persisted chain rows and
the extractor's candidate reason are available, but the cross-view accounting
does not surface them. The note “no explicitly marked type-level column subject
… was present” is technically about admitted subjects, but
`engineering_complete=true` and “native evidence is complete” overstate coverage.

This is a truthfulness gap, not a false finding. It does not admit unsupported
evidence; it hides a refusal from the new coverage projection.

### 6.3 Minimal correction boundary (not implemented)

- When a page has at least two identified views, surface eligible-looking
  same-mark chain rows that fail `_chain_eligible` as `cross_view` refusal events
  with their persisted `validation_status`/`validation_note`, or set
  `cross_view_status="limited"` and make `engineering_complete=false`.
- Keep the rows non-comparable and produce no finding.
- Alternatively, if unadmitted chains are intentionally outside the cross-view
  rule, remove the “native evidence is complete” claim for this case and make
  the limitation explicit in the contract and PDF.
- Add a regression test for missing class note and missing mm declaration
  asserting `engineering_complete=false` (or an explicit limited status) and no
  cross-view finding.

---

## 7. Confirmed reporting issues F3 (non-blocking)

1. **Management PDF.** The detailed PDF contains both view headings, 500 and 550.
   The management PDF’s “Fyrirspurnir sem þarfnast skoðunar” table truncates the
   finding title and omits the values and full headings. The implementer report’s
   statement that “both PDF kinds use the same finding detail” is therefore
   overstated. A management summary may intentionally omit details, but the
   documentation should say so, or the table should include the exact view/value
   evidence.
2. **UI count semantics.** `nativeCrossViewCoverage()` uses
   `cross_view_pairs_admitted`, which counts subject/property comparisons, and
   the Icelandic copy describes it as “{n} skýr sjónarhorn” (n clear views). In
   the two-view/two-property fixture the values coincide (2); with more than two
   views the count would describe comparisons, not views. The field name
   “pairs” also suggests view pairs while there is only one distinct view pair
   in the two-view case.
3. **UI trigger scope.** The corrected project-stage message is applied only when
   `visual.comparison_summary.state === "no_relationships"`. A mixed run with
   page relationships and same-sheet cross-view findings may not show the
   cross-view count on the project page, although Results/PDF do.

---

## 8. Comparator and provenance reuse

Confirmed:

- The implementation calls the authoritative
  `skill_dimension.compare_dimension_pairs`; it does not introduce a second
  comparator or a second evidence store.
- `DimensionObservation.view_key` is additive; callers that do not set it keep
  the historical page-level behavior and same-page refusal.
- `same_page_view_pairs` is a narrowly scoped exception: same-page pairs remain
  refused unless both observations carry different non-empty view keys and the
  exact `(page_uid, view_key)` pair is present.
- Canonical persisted coordinates, tag/footprint boxes, view regions, chain
  keys, scale, unit basis and source identifiers are projected into the finding
  when the ordering is non-adverse.
- The finding fingerprint is salted with the two view keys, so different view
  pairs with identical values/coordinates do not collapse. Repeated detection
  refreshes the same fingerprint and creates no duplicate.
- Human review status and note survive source mutation; the finding becomes
  machine-stale and is excluded from confirmed-current counts.
- The detailed PDF and the contract expose the same-drawing/different-view,
  type-level/advisory meaning.

Not confirmed:

- Exact view/value/chain attribution for every ordering (F1).
- Truthful `engineering_complete` when same-mark chain evidence is quarantined
  (F2).
- Management PDF value/heading preservation (F3).
- View-pair versus property-comparison count wording (F3).

---

## 9. V1/V2 materialization policy

### 9.1 Page-level fixture (implementer test reproduced)

`tests/test_core3a_v1_v2_materialization.py` passed. The durable records show:

- V2 `dimension_consistency` executed with 2 contradictions
  (`COLUMN TYPE S2`, width and depth);
- 2 `v2_dimension_consistency` comparison rows were persisted;
- `evidence_finding_validation` assessed 2, admitted 0, classified both as
  `unsupported_claim`, `materialize=false`,
  `independent_native_corroboration=false`, with a reason containing
  “restating itself; repetition is not evidence”;
- 2 open `additional_evidence_required` questions;
- exactly 2 operator-facing V1 findings, each carrying both `v1_native` and
  `v2_deterministic` provenance variants;
- no third finding and unique fingerprints.

### 9.2 Single-sheet cross-view fixture

V2 on the cross-view sheet produced 0 `dimension_consistency` candidates and one
open `dimensions_not_comparable` question for the page’s quarantined readings.
It created no duplicate V1 finding. V2 does not see the new cross-view pair as a
cross-view comparison because its adapter does not receive the view projection.

### 9.3 Classification of the `native_tagged_dimension_chain` omission

The omission is best classified as an **incomplete evidence-authority mapping**,
with a conservative fail-closed effect — not a deduplication defect and not a
new Core 3A integration defect:

- `v2_engineering_policy.native_corroboration_for_basis` says “only a
  model-localised reading is not native corroboration” and enumerates axis span,
  printed measurement, tagged level and specification note, but omits
  `DIM_BASIS_NATIVE_TAGGED_CHAIN`.
- V1’s `_to_structured` marks a tagged-chain observation as native-corroborated
  (it is neither model-localized nor OCR).
- V2’s `specialist_planning` uses `native_corroboration_for_basis` for both
  sides of a conflict, so a conflict whose only evidence is an admitted native
  tagged chain is treated as not independently native-corroborated and opens a
  question instead of materializing.
- This is conservative (no false confirmation) but it means V2 cannot promote
  the same native claim V1 materializes.

The Core 3A slice correctly leaves this policy unchanged. A future authorized
V2 slice would need to decide whether adding `DIM_BASIS_NATIVE_TAGGED_CHAIN` is
semantically correct, with its own duplicate/question regression evidence. It
should not be folded into a cross-view correctness fix.

---

## 10. Desktop / GUI qualification

**What was actually run:** the source bridge path
`pipeline --step visual --offline-full-review` against an isolated synthetic run.
The run completed, the contract exposed the cross-view fields, two V1 findings
were present with `producer=v1_native`, and the detailed PDF contained both view
headings and the 500/550 values. Reopening a fresh `Database` preserved the
findings and status. No provider, network or OCR model was used in the
cross-view fixture.

**What was not run:** the actual Windows Tauri/WebView2 development application
was not independently launched in this acceptance pass. Therefore the following
are **NOT VERIFIED**:

- the native `heild` Full Review action in the GUI;
- Results interaction and finding review in the GUI;
- reopening the project in the GUI;
- GUI rendering of the corrected project-stage message;
- any installed/frozen shell behavior.

The implementer’s GUI account in
`CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md` is implementer evidence, not
independent acceptance. The source bridge and code inspection do not substitute
for native GUI qualification.

---

## 11. Remaining engineering capability gaps

1. **Narrow reachability.** Closed frames, printed headings, explicit identical
   scale sets and the existing admitted S-chain gates are required. Many real
   sheets will not qualify.
2. **Same-sheet only.** No cross-page view inference; page-level comparison
   remains the only cross-page route.
3. **No physical-instance identity.** The comparison is type-level. Two S2
   readings are not proven to be the same physical column.
4. **No view-reference subject binding.** The `view_references` note-based
   property gate remains closed; a navigation callout is not identity.
5. **Semantic orientation.** Page-axis width/depth does not encode plan vs
   section, rotation or reflection. A rotated/orthogonal view could compare
   axis-aligned values that are not the same engineering property.
6. **V2 tagged-chain mapping.** V2 still refuses to treat an admitted tagged
   chain as independently native-corroborated and opens questions instead of
   materializing; V2 does not perform the new cross-view comparison.
7. **Quarantined-evidence coverage.** Same-mark chain rows that fail admission
   are silently absent from the cross-view refusal accounting (F2).
8. **Multiple-view runtime.** The anchor-star code path is present, but a
   three-view synthetic chain fixture was not successfully extracted; runtime
   behavior and count wording for more than two views are not verified.
9. **Synthetic-only accuracy evidence.** No real drawing set was used. No
   precision/recall or real-world false-positive rate is claimed.
10. **GUI and release boundary.** No installed GUI, packaging or release was
    exercised.

---

## 12. Recommended next development boundary

The next slice should be a bounded correction slice, not a scope expansion:

1. Fix F1 at the evidence-projection layer (evidence orientation to the actual
   comparator pair) and add the forced-anchor regression test.
2. Fix F2 by surfacing quarantined same-mark candidates as refusals/limited
   coverage, without admitting them, and add the missing-note/missing-mm
   regression.
3. Fix F3 reporting/copy: management PDF detail or an explicit limitation, and
   separate view-pair counts from property-comparison counts.
4. Re-run the focused Core 3A suite, neighboring V1/V2 evidence tests, desktop
   typecheck/layout and the source bridge full review.
5. Only after those pass, consider the independently authorized next Core 3
   capability. Do not reopen the view-reference property gate or change the V2
   corroboration policy inside the correction slice.

---

## 13. Final disposition

**PROVEN:** the new rule is reached through the normal source V1/offline
full-review path; equal readings produce no finding; a 500/550 difference
produces two advisory findings; ambiguous view membership, same-view
disagreement, source mutation and repeat detection behave as documented for the
tested cases.

**FAILED:** the finding’s view/value/chain attribution is reversed when the
anchor view carries the larger value; the cross-view coverage claims completeness
when same-mark chain evidence is quarantined; the management PDF and UI count
wording do not preserve the exact comparison meaning.

**NOT VERIFIED:** actual native Tauri/WebView2 GUI, real drawings, >2 views at
runtime, OCR two-view path, full Python/Rust/packaging suites, installed shell.

**LIMITATIONS:** same-sheet only, type-level only, no physical-instance identity,
no semantic orientation model, V2 tagged-chain mapping gap, narrow reachability.

---

The blocker is F1: a valid cross-view discrepancy can name the correct two
views but attach the wrong value and chain to each view. Minimal reproducer and
correction boundary are in Section 5. The next slice must correct the evidence
orientation before Core 3A can be accepted.

**B — CORE 3A NOT ACCEPTED — SPECIFIC CORRECTNESS BLOCKER**
