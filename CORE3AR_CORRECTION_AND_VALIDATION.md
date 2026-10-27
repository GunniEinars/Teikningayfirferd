# CORE 3A-R — Cross-View Evidence Correctness, Coverage and Reporting Repair

**Status:** IMPLEMENTED IN SOURCE — UNRELEASED, UNPUSHED, NOT INDEPENDENTLY REVIEWED
**Date:** 2026-10-26
**Baseline:** `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`
**Independent finding that this slice corrects:**
`CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md` (F1, F2, F3)

This is an implementer's report and evidence record. It is **not** an
independent adversarial review, human/organisational certification, release
authorisation or a claim of real-world drawing accuracy. The fixtures are
synthetic and contain no client drawing content.

---

## 1. Verified Git state

Verified before editing and again at the end:

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| `HEAD` | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` |
| `HEAD^{tree}` | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` |
| Pre-Core-3A baseline named by the task | `e1d2e545…` / `9e1a255a…` — matches |
| Branch state | working tree contains the uncommitted Core 3A slice plus this Core 3A-R correction |
| Commit / push / merge | none |
| Installed data | not read, written, migrated, reindexed or resumed |
| DEMO21 / SLN21 | not used |

Modified files in the working tree (Core 3A + Core 3A-R, not yet committed):

```
AGENTS.md
ARCHITECTURE.md
CHANGELOG.md
README.md
TESTING.md
bim_review_engine/bim_engine/analysis_coverage.py
bim_review_engine/bim_engine/detection.py
bim_review_engine/bim_engine/native_dimension_comparison.py
bim_review_engine/bim_engine/report_pdf.py
bim_review_engine/bim_engine/review_contract.py
bim_review_engine/bim_engine/skill_dimension.py
bim_review_engine/tests/test_stage4b_p1_provenance.py
desktop/scripts/layout_contract_test.mjs
desktop/src/i18n.ts
desktop/src/types.ts
desktop/src/views/verkefni.ts
```

New files:

```
CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md      (pre-correction, now superseded)
CORE3A_INDEPENDENT_ENGINEERING_ACCEPTANCE.md     (independent finding)
CORE3AR_CORRECTION_AND_VALIDATION.md             (this file)
bim_review_engine/bim_engine/cross_view_comparison.py
bim_review_engine/tests/_core3a_cross_view_fixture.py
bim_review_engine/tests/test_core3a_cross_view.py
bim_review_engine/tests/test_core3a_v1_v2_materialization.py
bim_review_engine/tests/test_core3ar_correction.py
snapshots/core3ar/…
```

Only `snapshots/core3ar/` is new untracked evidence. No unrelated rule, schema,
comparator, provider or scheduler file was changed.

---

## 2. Root causes

### F1 — comparator orientation and evidence attribution (P0)

The canonical evidence path is:

```
dimension_chains rows
  → build_cross_view_inputs
  → CrossViewAnalysis.pair_evidence (anchor-oriented)
  → compare_dimension_pairs (value-ordered source/target)
  → _run_cross_view_pass record/finding
  → review_contract finding + comparisons
  → report_pdf management/detailed
```

`build_cross_view_inputs` selected `views[0]` (lexicographically first view key)
as the **anchor** and stored `source_view`, `target_view`, `source_chain_key`,
`target_chain_key` and `applied_scale_denominator` in that anchor order.
`CrossViewAnalysis.evidence_for` then looked up the direct key and, on a miss,
returned the **reverse key unchanged**:

```python
return dict(self.pair_evidence.get(key) or self.pair_evidence.get(reverse) or {})
```

The authoritative comparator (`compare_dimension_pairs`) orders a subject group
by **value**, so its `source` is the lower value and its `target` the higher
value. When the anchor view was not the lower-value view, the record combined:

- `source`/`target` from the comparator (correct values and coordinates), with
- `cross_view.source_view`/`source_chain_key` from the anchor view (the other
  view).

That produced exactly the reported swap: 500 attributed to the first view and
550 to the second, and a persisted `comparison.source.chain_key` that disagreed
with `cross_view.source_chain_key`. The defect was in **evidence orientation**,
not in the comparator, the admission gates or the numerical comparison.

### F2 — quarantined evidence was invisible (P0)

`build_cross_view_inputs` called `_chain_eligible` first and `continue`d for any
chain whose validation status was not `VALID_OK`. A same-mark S-chain missing the
printed column-class note or the explicit millimetre declaration was therefore
discarded **before** `assign_chain_to_view` could establish that it belonged to a
second closed-frame view. No refusal event was written, so
`NativeComparisonReport.engineering_complete` remained true and the native
coverage summary looked complete. The evidence was not absent; it had been
quarantined.

### F3 — counting units and management PDF (P1)

`cross_view_pairs_admitted` historically counts **engineering property
comparisons**, not views and not view pairs. The UI string used `{n}` as
`{n} skýr sjónarhorn` (a count of views), and the management PDF only rendered a
70-character category-table example. Neither the view headings nor the two
readings were shown in the management report. The detailed report had only the
prose `detail_is` text.

---

## 3. Implementation

### 3.1 F1 — pair-bound evidence

`bim_review_engine/bim_engine/cross_view_comparison.py`

- `CrossViewAnalysis.evidence_for(a, b)` now:
  1. looks up the direct `(page, element, property, a.view, b.view)` key;
  2. otherwise looks up the reverse key and returns
     `_reorient_pair_evidence(...)`;
  3. re-validates the result with `_evidence_matches_pair(oriented, a, b)`;
  4. returns `{}` if neither orientation proves both view keys and both chain
     keys. The caller then writes no comparison and no finding.
- `_reorient_pair_evidence` swaps the **whole pair**: `source_view` ↔
  `target_view`, `source_chain_key` ↔ `target_chain_key`, and
  `applied_scale_denominator` is taken from the new source view. It does not swap
  only presentation labels.
- The persisted `comparison.source`/`target` values and coordinates remain the
  authoritative comparator anchors. The `cross_view` block is now exactly the
  same orientation.
- `_run_cross_view_pass` stores the oriented evidence in `_comparison_record`;
  the enriched finding, contract item and PDF block therefore all read one
  orientation.

No change was made to `compare_dimension_pairs`, its numerical comparison, the
admission gates or the finding fingerprint.

**Source/target reconciliation proved by:**

- `test_cross_view_orientation_is_bound_to_the_comparator_pair` — 500/550,
  550/500 and reversed draw enumeration. For every finding:
  `comparison.source.value`, `comparison.source.view_key`,
  `comparison.source.evidence_geometry.chain_key`, the persisted chain value,
  the PDF coordinates and `cross_view.source_view.view_heading` all name the same
  reading; likewise for the target.
- `test_evidence_for_reorients_a_reverse_pair_and_fails_closed_on_a_mismatch` —
  forces a reverse-oriented stored pair and asserts the whole swap (view, chain,
  applied scale); a wrong chain key or a mismatched stored chain key returns
  `{}`.
- `test_cross_view_orientation_is_bound_to_the_comparator_pair` also asserts
  `cross_view_distinct_views=2`, `cross_view_view_pairs_admitted=1` and
  `cross_view_property_comparisons_admitted=2`, so the units are explicit.
- `test_equal_cross_view_values_create_no_finding_in_either_order`,
  `test_repeated_comparison_keeps_orientation_and_fingerprints` and
  `test_changed_source_preserves_review_and_stored_orientation`.
- `_assert_orientation` additionally checks the contract projection:
  `attribution_consistent=true`, matching view keys/headings/values/chain keys
  on both sides.

### 3.2 F2 — truthful quarantined coverage

`cross_view_comparison.py`

- `chain_view_membership(detection, tag_bbox, footprint)` extracts the
  geometry-only part of `assign_chain_to_view` and returns the single closed-frame
  view that contains the whole chain, or a fail-closed reason. It is used for
  **rejected** rows without admitting them.
- `_chain_candidate_shape` recognises a row that could be a same-mark cross-view
  S-chain (current extractor version, explicit mark, mm unit, allowed
  width/depth property, compatible chain evidence, allowed origin) while
  deliberately ignoring the two gates that can quarantine it (verified class note
  and printed-mm basis).
- `_note_quarantined_candidates` groups rejected candidates by
  `(element_mark, property_name)` and emits one
  `quarantined_cross_view_candidate` limitation per
  `(mark, property, validation_status)` only when that subject appears in at
  least two distinct identified views. It:
  - does not admit the row;
  - does not create a comparison or finding;
  - does not count a rejected row that merely duplicates an admitted value in
    the same view;
  - does not count an annotation present in only one view (unrelated evidence);
  - includes `validation_status`, `validation_note`, `element_type`,
    `unit_basis`, `view_keys`, `chain_key` and the value in the refusal example.
- `CrossViewInputs`/`NativeComparisonReport` expose
  `cross_view_quarantined_candidates` (limitations, not raw rows) and the new
  counting fields.
- `engineering_complete` is false when a relevant candidate is quarantined;
  `cross_view_limited` is true.

`bim_review_engine/bim_engine/analysis_coverage.py`

- `build_coverage_summary(..., extra_limitations=())` appends caller-supplied
  limitation text (deduplicated) and forces `overall_status` to
  `partially_analyzed` when such a limitation exists. No new coverage field or
  schema was added.

`bim_review_engine/bim_engine/detection.py`

- `_cross_view_coverage_limitations` converts the report counts into two
  non-overlapping coverage lines: quarantined candidates and other refused
  candidates (`refusal_events - quarantined`). The stored `analysis_coverage`
  receives them, and `all_rules_complete` now also fails on cross-view refusals
  and quarantines.

`bim_review_engine/bim_engine/review_contract.py`

- The projected coverage also treats cross-view refusals/quarantines as an
  engineering gap, passes the same extra limitation text to
  `build_coverage_summary`, and adds a dedicated contract note. The generic
  refusal note now reports `refusal_events - quarantined` so the same limitation
  is not reported twice.
- Cross-view findings are now included in
  `additional_reportable_findings`, so a run with cross-view findings is
  `analyzed_with_findings`, not `analyzed_with_no_reportable_findings`.

`bim_review_engine/bim_engine/report_pdf.py`

- `_limitations` reports one quarantine limitation line and one non-quarantine
  refusal line (`max(0, refusal_events - quarantined)`), never both for the same
  event.

**Coverage reconciliation proved by:**

- Missing class note and missing mm each produce exactly **2**
  `quarantined_cross_view_candidate` limitations (width/depth), **0** findings,
  `engineering_complete=false`, `cross_view_limited=true`,
  `analysis_coverage.overall_status=partially_analyzed`, and the quarantine text
  in both `contract.notes` and `analysis_coverage.limitations`.
- Duplicate quarantined chains (3 rows per property across 2 views) still produce
  **2** limitations, not 4 or 6.
- Unrelated S99 in only one view: valid S2 pair still yields 2 findings, 0
  quarantine limitations, `engineering_complete=true`, coverage
  `analyzed_with_findings`.
- One project with a valid sheet and a quarantined sheet: valid findings remain
  current, the quarantined sheet adds 2 limitations, coverage is partial.
- A blanked element mark: the affected property is not compared, no same-mark
  candidate is invented, no false quarantine limitation is claimed, the other
  property remains a valid comparison, and the old finding is no longer current.
- The Results coverage card visibly lists: “2 same-sheet cross-view candidate(s)
  were preserved but quarantined by the chain extractor … it is not absent
  evidence: engineering review coverage is partial.”

### 3.3 F3 — counting units and cross-view evidence in PDFs

`desktop/src/views/verkefni.ts`

- `nativeCrossViewCoverage` and `crossViewStage` use explicit units:
  - `cross_view_distinct_views` — views;
  - `cross_view_view_pairs_admitted` — view pairs;
  - `cross_view_property_comparisons_admitted` — engineering property
    comparisons;
  - `cross_view_refusal_events` — refused/unresolved limitation events (already
    includes quarantined candidates and `pairs_refused`; never summed again).
- The V1 `no_relationships`, `completed_successfully` and V2 coverage branches
  all show the cross-view result. A mixed run no longer hides it behind V2 page-pair
  coverage.
- Copy (Icelandic) now says “{v} sjónarhorn í {p} sjónarhornapari … {n}
  eiginleikasamanburði”, never “{n} sjónarhorn”.

`desktop/src/i18n.ts`, `desktop/src/types.ts`

- The three cross-view strings carry `{v}`, `{p}`, `{n}`, `{r}`, `{d}`.
- The new count fields are typed as optional contract fields.

`bim_review_engine/bim_engine/review_contract.py`

- `_cross_view_finding_projection` adds a structured `cross_view` object to each
  cross-view finding: scope, advisory authority, element, property, direction,
  shared mark, unit basis, drawing identifier, page uid/index/path, and for each
  side the view key, heading, region, chain key, value, raw value, unit, PDF
  coordinates and `attribution_consistent`.
- It reads headings/chain identity from `comparison.cross_view` only when that
  record names the same view and chain as the authoritative anchor; otherwise it
  reports `attribution_consistent=false` and does not silently pair the wrong
  heading with a value.

`bim_review_engine/bim_engine/report_pdf.py`

- `_cross_view_evidence_block` renders a wrapped block (not a fixed-width table):

  ```
  Samanburður milli sjónarhorna á sömu teikningu (gerðarstig)
  Viðfang: COLUMN TYPE S2 · eiginleiki: breidd · stefna: horizontal
  Teikning: 21031-TC-902-20000-1-00-A41 · blaðsíða 1 · skrá cross.pdf
  Sjónarhorn 1 „<full heading>“: 550 mm · staðsetning 213.9, 255.2 pt · keðja …
  Sjónarhorn 2 „<full heading>“: 560 mm · staðsetning 714.2, 255.7 pt · keðja …
  Samræmi sjónarhorna og keðja var staðfest … Þetta er aðeins vísbending …
  ```

- The detailed report calls the block from `_finding_block`.
- The management report adds a dedicated “Sömu teikning — mismunandi
  sjónarhorn” section after the category table rather than redesigning the
  template. The category table's one-line example remains a short summary; the
  dedicated section below it carries the full, wrapped evidence.
- Long headings wrap; the report never clips them. `REPORT_VERSION` is **1.5.0**.

**Reporting/counting proved by:**

- `test_pdfs_preserve_full_headings_values_and_provenance` renders the actual PDFs
  for both value orientations and asserts, in normalized rendered text, the exact
  `„<long heading>“: <value> mm` pair for both sides, the element, drawing,
  page, advisory wording, the dedicated management section and the two evidence
  blocks. It also asserts every extracted text line lies inside the page box.
- `snapshots/core3ar/synthetic-core3ar-oriented-management.page3.png` shows the
  full long headings and both values without clipping.
- `desktop/scripts/layout_contract_test.mjs` asserts the three counting fields are
  used, the old “{n} skýr sjónarhorn” copy is gone, and mixed completed runs use
  `crossViewStage`.

### 3.4 Version contract

| Constant | Before | After |
|---|---|---|
| `CONTRACT_VERSION` | 1.18.0 | **1.19.0** |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.4.0 | **1.5.0** |
| `CROSS_VIEW_COMPARISON_VERSION` | 1.0.0 | **1.1.0** |
| `REPORT_VERSION` (`report_pdf.py`) | 1.4.0 | **1.5.0** |
| `COVERAGE_VERSION` | 1.6.0 | 1.6.0 (no output-shape change) |
| `INDEX_RULE_VERSION` | 2.6.0 | 2.6.0 |
| schema | v18 | v18 |

No schema, migration, comparator, provider, OCR engine, scheduler or
bridge/installer change.

---

## 4. Exact regression results

### Python

```
python -m pytest tests/test_core3ar_correction.py -q
15 passed

python -m pytest tests/test_core3a_cross_view.py tests/test_core3a_v1_v2_materialization.py tests/test_stage4b_p1_provenance.py tests/test_stage4b2_native_dimension_comparison.py tests/test_stage4b2r_remediation.py tests/test_offline_core1rf.py tests/test_offline_core1rg.py tests/test_core3ar_correction.py -q
```

The focused Core 3A/Core 3A-R/provenance group passes.

Full suite:

```
python -m pytest tests -q
2339 passed, 14 skipped
```

One intermediate full-suite run hit a Windows `PermissionError` while
`test_offline_core2rf.py` renamed a temporary source directory; the same test
passed immediately on retry and the final full-suite run above was clean. No
source change was made for that environment-level directory-handle flake.

### Desktop

```
npm run typecheck            # pass (tsc --noEmit)
npm run test:layout          # 107/107 checks passed, LAYOUT CONTRACT: PASSED
npm run test:localization    # pass
npm run test:analysis        # pass
npm run test:review-status   # pass
npm run test:analysis-copy   # pass
npm run test:state           # pass
```

### Rust / packaging

No Rust source changed. `cargo tauri dev` compiled the debug application from
the authoritative tree and launched the real Tauri/WebView2 window. No packaging
or release command was run.

---

## 5. Real Tauri/WebView2 acceptance

The app was launched from the corrected source with isolated roots:

```
BIM_APP_ROOT=%TEMP%\kilo\core3ar\gui\app
BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\core3ar\gui\engine
WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\core3ar\webview2
BIM_V2_DEV=1
BIM_V2_SYNTHETIC_ROOTS=%TEMP%\kilo\core3ar\gui
BIM_DEBUG_WS_PORT=9333
```

The synthetic projects and fixture builders are
`snapshots/core3ar/setup_gui.py` and
`snapshots/core3ar/add_equal_project.py`. The WebView2 page was driven over CDP
(`snapshots/core3ar/cdp.mjs`, `cdp_metrics.mjs`) at real desktop viewports. The
normal offline full-review action (`Innbyggt verkfræðigreiningarlag (heild)`) was
clicked; no provider was configured and no cloud consent was granted.

| Check | Result | Evidence |
|---|---|---|
| Correct source values under correct view headings | **PASS** | `03-comparison-detail.png`: source 500 at `712.5, 252.3 pt` under “2 SNID … B-B”; target 550 at `213.9, 255.2 pt` under “1 SNID … A-A”. Fresh run after source change: “1 SNID … A-A” 550 vs “2 SNID … B-B” 560 (`13-fresh-run-results.png`). |
| Exact evidence coordinates | **PASS** | The detail pane shows the source/target coordinates and both chain evidence texts; the coordinates match the persisted chains. |
| Equal comparisons create no false finding | **PASS** | `CORE3AR Equal` full review: 2 comparisons, 2 equal, 0 findings (`04-equal-results.png`). |
| Unsupported/quarantined evidence fails closed | **PASS** | `CORE3AR Quarantined`: 0 comparisons, 0 findings, partial coverage (`06-quarantined-results.png`). |
| Refused evidence produces truthful incomplete coverage | **PASS** | Coverage card: “Hlutaþekja — verkfræðilegri yfirferð er ekki lokið”; limitation count 4 and the explicit quarantine line (`07-quarantined-limitations.png`). |
| UI labels use correct units | **PASS** | “2 sjónarhorn í 1 sjónarhornapari borin saman í 2 eiginleikasamanburði”; “2 atriði gátu ekki verið staðfest” for the quarantined project. |
| Management and detailed PDFs preserve provenance | **PASS (rendered)** | `synthetic-core3ar-oriented-management.pdf` / `-detailed.pdf`: full headings, 550 vs 560, coordinates, chain keys, advisory text; no line outside the page box. `synthetic-core3ar-quarantined-management.pdf` shows the quarantine limitation. |
| Review actions continue to work | **PASS** | Finding #1 accepted with note “CORE 3A-R GUI acceptance: orientation confirmed”; `visual_findings.review_status=accepted`, `reviewed_by=STOFA\goe`, `reviewed_at=2026-10-26T19:58:15.563924+00:00`; Results shows 1 reviewed. |
| Source changes invalidate affected findings | **PASS** | After overwriting the source PDF, Results shows “VIÐVÖRUN: Upprunateikningar hafa breyst … sýndar sem úreltar. Mannleg yfirferð er varðveitt.” and 1 reviewed / 1 needs review (`12-source-changed.png`). A fresh GUI full review then created a new run with 550 vs 560. |
| No external provider invoked | **PASS** | The isolated project database has 0 rows in `visual_model_responses`, `visual_usage` and `visual_model_configs`; the V2 orchestration row is `insufficient` with zero provider/pending counts. No API key or cloud consent was configured. |
| Native GUI report save dialog | **NOT VERIFIED** | Not automated. The PDFs were rendered by the production report builder from the GUI-persisted run and inspected as rendered images. |

### Screenshots (retained)

```
snapshots/core3ar/00-start.png
snapshots/core3ar/02-results.png
snapshots/core3ar/03-comparison-detail.png       # correct side-by-side detail
snapshots/core3ar/04-equal-results.png           # equal: 2 equal, 0 findings
snapshots/core3ar/05-quarantined-stage.png       # corrected units + partial
snapshots/core3ar/06-quarantined-results.png     # 0 comparisons, 0 findings
snapshots/core3ar/07-quarantined-limitations.png # quarantine limitation visible
snapshots/core3ar/08-results-1180x720.png
snapshots/core3ar/09-results-1560x980.png
snapshots/core3ar/10-review-view.png
snapshots/core3ar/11-review-saved.png
snapshots/core3ar/12-source-changed.png
snapshots/core3ar/13-fresh-run-results.png
snapshots/core3ar/14-project-stage-1180x720.png  # corrected units at 1180x720
```

### Rendered PDF evidence (retained, synthetic only)

```
snapshots/core3ar/synthetic-core3ar-oriented-management.pdf
snapshots/core3ar/synthetic-core3ar-oriented-detailed.pdf
snapshots/core3ar/synthetic-core3ar-quarantined-management.pdf
snapshots/core3ar/synthetic-core3ar-quarantined-detailed.pdf
snapshots/core3ar/synthetic-core3ar-oriented-management.page3.png
snapshots/core3ar/synthetic-core3ar-oriented-management.page4.png
snapshots/core3ar/synthetic-core3ar-oriented-detailed.page6.png
snapshots/core3ar/synthetic-core3ar-oriented-detailed.page7.png
snapshots/core3ar/synthetic-core3ar-quarantined-management.page2.png
snapshots/core3ar/synthetic-core3ar-quarantined-management.page3.png
```

`snapshots/core3ar/verify_pdfs.py` rendered and checked the PDFs:

```
oriented-management     5 pages, cross-view pages 3-4 (0-based [2,3]), problems []
oriented-detailed       8 pages, cross-view pages 6-7 (0-based [5,6]), problems []
quarantined-management  4 pages, quarantine note true, finding false, problems []
quarantined-detailed    5 pages, quarantine note true, finding false, problems []
```

The PDF text layer does not map every Icelandic glyph to Unicode (extraction
shows `�` in some body paragraphs), but the rendered images show the intended
glyphs and the key heading/value pairs are extractable. The visual check and the
normalized string checks are therefore reported separately.

---

## 6. Remaining limitations and unverified scenarios

- **Native save dialog.** The GUI report button uses a native Tauri dialog; it was
  not automated. The PDF evidence comes from the production report builder on the
  same GUI-persisted run and from rendered images. This specific action is NOT
  VERIFIED.
- **V2 in the development run.** `BIM_V2_DEV=1` makes the development full review
  run the V2 engineering stage as well. It produced one conditional question and
  an `insufficient` V2 outcome, which is outside this slice. V1 cross-view
  comparisons were correct and current; the V2 stage remains partial by its
  existing policy.
- **Cross-view rule scope is unchanged.** Only same-sheet, same explicit S-mark,
  same element class/property/direction, two closed-frame views with compatible
  explicit scales and a printed mm basis. The `view_references` note-based
  property gate remains closed; a navigation callout is not subject identity; V2
  remains native-equivalent and does not materialise tagged-chain claims.
- **Type-level claims only.** A finding says the two view-scoped type readings
  differ; it does not identify a specific physical column or confirm a design
  error. Human review is required.
- **No independent acceptance.** This report is the implementer's evidence. It
  does not claim independent review, human certification, release readiness or
  production accuracy.
- **History is preserved.** The pre-correction Core 3A finding and its accepted
  review remain as historical rows. The fresh run after the source change is a
  new run; the old review is not deleted or reinterpreted.

---

## 7. Final working tree state

All changes remain uncommitted and unpushed. `HEAD` is still
`e1d2e5459f55926926de6e192e866ebf3cb0f90a` / tree
`9e1a255a83fd447f66e6df0e70e33fc4103ee595`. The working tree contains the
files listed in §1, plus the synthetic evidence in `snapshots/core3ar/`. The
repository's `*.pdf` ignore rule is satisfied by the `synthetic-` prefix; the
retained PDFs contain only synthetic fixture content.

No installed or production database, credential store, consent record or
DEMO21/SLN21 project was touched. No provider, cloud call, release, installer,
tag, merge or push occurred.

---

**CORE 3A-R IMPLEMENTED — READY FOR INDEPENDENT ACCEPTANCE**
