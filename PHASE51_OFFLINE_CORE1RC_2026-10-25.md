# PHASE 51 — Offline Core 1R-C: OCR evidence-provenance and finding-attribution correction (2026-10-25)

**Status: implemented in source, tested, committed locally; unreleased, not
pushed and not independently reviewed.**

**Implementer's classification:**
`OFFLINE CORE 1R-C IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK`

This is an implementer's self-assessment, not an independent review, release
authorization, installer or production certification. The original independent
1R review returned **PARTIAL** and remains the authoritative record of D-1–D-5.
This report records the bounded correction additively; it does not rewrite that
review or claim acceptance.

---

## 1. Authorization and verified baseline

Authorized scope: fix the five confirmed Offline Core 1R defects (D-1 through
D-5) without a new architecture, engine, schema, comparator, provider path,
desktop bridge, installer or production-data change. Do not begin Offline Core 2.

Verified repository:

```text
root: C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða
HEAD: b50d9aba8d19b4decc984e27750b70ff633997e9
tree: b61387ce30af55537ac5d33a56d1f58c13931abd
worktree: clean (0 modified/untracked) at start
```

The expected implementation commit `599086b413f27ae04bd80096391a756b7a4ee88e`
and documentation successor were present in history. The worktree was clean and
no stash existed.

**Pre-edit recovery checkpoint**

```text
bundle: C:\Users\goe\AppData\Local\Temp\kilo\offline-core1rc-pre-edit-20261025\repo.bundle
size:   31,478,196 bytes
SHA256: 0CB7B8C5E7F05A8F1400C5F7AE2DB08807A38E19A1C4CBC8230BD29DB6101CB8
```

A baseline source export was also used read-only for the D-1 before/after proof:

```text
C:\Users\goe\AppData\Local\Temp\kilo\offline-core1rc-pre-edit-20261025\baseline
```

Nothing in the installed application, `%LOCALAPPDATA%\Teikningayfirferd`, the
paused/stopped historical projects, customer drawings, credentials, DPAPI,
provider endpoints or release artifacts was accessed or modified.

---

## 2. D-1 — true composite evidence provenance

### 2.1 Confirmed failure on the baseline

A read-only baseline export (`b50d9ab`) was run against the same synthetic
geometry with the native `S2` removed and an OCR `S2` supplied at the mark bbox.
The baseline produced:

```json
{
  "candidate_texts": ["550", "S2", "5000 mm", "STEYPTAR SÚLUR S1 TIL S11"],
  "chains": [
    {"property_name": "cross_section_depth", "value": 500.0,
     "evidence_origin": "native", "element_mark": "S2"},
    {"property_name": "cross_section_width", "value": 500.0,
     "evidence_origin": "native", "element_mark": "S2"}
  ]
}
```

That is the confirmed defect: OCR text was admitted as a numeric chain candidate
regardless of role/format, and the resulting chain was labelled entirely native
because `evidence_origin` reflected only the dimension segment.

### 2.2 Confirmed correction on the current tree

The same script against the corrected tree produced:

```json
{
  "candidate_texts": ["550"],
  "chains": []
}
```

### 2.3 Candidate filtering

`tagged_dimensions.is_supported_dimension_number_text` is now the single
candidate parser for the supported format: a bare 2–5 digit millimetre value in
the accepted 50–20 000 range. `ocr_engineering_evidence.comparison_candidate_spans`
requires:

- `ocr_fusion_status=ocr_only` (a native/OCR conflict alternative is never promoted);
- `evidence_origin=ocr`;
- an OCR role that can carry a dimension value (`dimensions`, `callouts`, `body`,
  `unknown`; title-block/reference/notes text is excluded);
- `is_supported_dimension_number_text(text)`.

Consequently `S2`, `5000 mm`, class notes containing digits, identifiers and
scale strings remain inspectable OCR evidence but cannot enter the dimension-number
slot or establish a comparison subject.

### 2.4 Context authority and per-component provenance

Inside `detect_tagged_dimension_evidence`:

- element marks must be native-backed (`native` or `fused`);
- the printed millimetre declaration must be native-backed;
- the element-class note must be native-backed;
- the declared scale has an explicit origin; an OCR-only scale quarantines the
  chain;
- an OCR-involved chain whose scale is not native-verified is quarantined;
- every chain persists `component_provenance`:
  `dimension_value`, `element_mark`, `element_class_note`, `unit_declaration`,
  `scale`, `footprint_geometry`, `leader`, `dimension_terminations`,
  `comparison_context`;
- every chain persists `comparison_context_origin` (`native`, `ocr` or
  `unverified`);
- `evidence_origin` is `ocr` when any comparison-relevant component is OCR, so a
  hybrid chain is never presented as entirely native;
- `TaggedDimensionChain` persists both fields in `chain_json`.

A legacy OCR chain with no explicit native-only context record fails closed: it is
preserved but not comparison-admitted.

### 2.5 V2 isolation

`skill_dimension._tagged_chain_dimensions` now carries
`comparison_context_origin` and `component_provenance`, force-quarantines an
OCR-origin chain whose context is not explicitly `native`, and the existing V2
`include_ocr=False` path excludes OCR-origin chains. The V1 anchor path
(`ocr_engineering_evidence._link_by_ocr_observation`) also requires explicit
native context for mark/class/unit/scale/geometry/leader/terminations. V2 is not
an OCR comparison engine and no duplicate comparison stream was introduced.

### 2.6 Negative regression

`tests/test_offline_core1r.py` adds:

- `test_comparison_candidates_require_a_supported_dimension_value` — only `550`
  survives from `550`, `S2`, `5000 mm`, class note, `1:50`, and notes/title-block
  roles.
- `test_ocr_element_mark_cannot_establish_a_native_chain` — OCR `S2` at the exact
  mark bbox with native geometry produces **no chain**; the native-mark control
  still admits width/depth.
- `test_ocr_unit_class_and_scale_do_not_admit_comparison` — OCR-only unit/class
  leaves the chain quarantined; OCR-only scale quarantines an otherwise native
  chain, records `scale=ocr` and `comparison_context_origin=ocr`, and is labelled
  `evidence_origin=ocr`.
- `test_ocr_unit_alone_cannot_replace_a_missing_native_declaration` — native
  mark/class/scale + OCR-only `5000 mm` keeps `unit_basis=unverified_unit`,
  records `unit_declaration=ocr`, and remains quarantined.
- `test_ocr_class_note_alone_cannot_replace_a_missing_native_note` — native
  mark/unit/scale + OCR-only class note keeps the class unverified, records
  `element_class_note=ocr`, and remains quarantined.
- `test_missing_or_contradictory_scale_does_not_admit_a_chain` — a missing scale
  produces no chain; a contradictory `1:100` scale fails the drawn-size agreement
  and produces no chain.
- `test_hybrid_ocr_identity_keeps_observations_but_no_native_chain` — native `S2`
  removed, OCR supplies `S2` + width `550`; no chain, no V2 observation, no
  finding, while OCR lines retain `S2`/`550`, the width annotation remains
  advisory (Level A/B) and comparison-ineligible.

---

## 3. D-2 — finding attribution and reporting

`finding_provenance` now registers the existing OCR-assisted V1 pipeline:

| Field | Corrected value |
|---|---|
| producer | `v1_ocr_assisted` |
| origin | `v1_ocr_assisted_comparison` |
| provenance class | `deterministic_ocr_corroborated` |
| provider authority | deterministic |
| canonical preference | OCR producer outranks a legacy/misclassified V2 variant of the same claim |

`review_contract` treats `v1_ocr_assisted` as a V1 comparison producer for
staleness. A current comparison pass yields `machine_stale=False`; an old pass
yields stale because its run is old, not because its producer was unrecognised.
Legacy rows without `projection_producer` now infer from the persisted pipeline
before falling back to the container phase.

`report_pdf` labels the origin:

```text
Vélræn samanburður - V1 skilgreind gerð (OCR-studningur)
```

and treats it as deterministic (not as V2 or as purely native evidence).

`test_ocr_assisted_finding_producer_review_and_pdf_label` proves:

- OCR finding producer/origin/class and `machine_stale=False`;
- native finding remains `v1_native` / `native_dimension_comparison` /
  `deterministic_native`;
- an `accepted` review survives a detection rerun with the **same fingerprint**,
  remains accepted and stays current;
- the PDF contains `OCR-studningur` and no V2 label.

The existing finding fingerprint/identity path was preserved; no new finding
identity was introduced.

---

## 4. D-3 — Level C means admitted

`ocr_engineering_evidence._admission_for` now returns:

- **Level B**, `comparison_admitted=False`, for a corroborated annotation with no
  admitted element-bound chain (reason states Level C is reserved for an
  observation actually admitted to the existing comparison);
- **Level C**, `comparison_admitted=True`, only when the exact OCR observation id
  is bound to an admitted chain with explicit native-only context.

`test_corroborated_annotation_without_a_chain_is_level_b` exercises both branches
through the production `_admission_for` function.

---

## 5. D-4 — real same-engine cache proof and explicit failure

### 5.1 Real warm test repaired

The previous real test used a refusing engine with a different identity
(`refusing`/`0`), which forced a cache miss; a swallowed exception then let the
test pass on old findings. The repaired test:

- captures the cold engine manifest and constructs a refusing engine with the
  **same** `engine_id`, `engine_version`, manifest id and model hashes;
- asserts the cold run invokes inference;
- asserts the warm run invokes **zero** inference (`warm_call_count == 0`);
- queries persisted `dimension_chains` after the warm re-index and requires the
  OCR width chain (`value=550`, `evidence_origin=ocr`,
  `comparison_context_origin=native`);
- requires the width annotation to remain `comparison_eligible=1` with an OCR
  provenance observation id and an `admitted_to_…` admission;
- runs a fresh detection pass and requires
  `ocr_assisted_comparisons >= 1`, `ocr_assisted_findings == 1`;
- builds the review contract and requires one current `v1_ocr_assisted` finding
  with `machine_stale=False`.

The checked warm path therefore proves cache reuse **and** that the warm analysis
recovered the OCR chain/comparison; it cannot pass on a stale finding row.

### 5.2 Explicit failure state

At the indexing boundary:

- an outer OCR exception records `ocr_execution_status=failed` and
  `ocr_failure` on the identity;
- a region/engine failure carried in the OCR outcome records
  `ocr_execution_status=limited`, the bounded error list and
  `stage=region_inference`;
- an OCR failure forces the page out of `fully_analyzed` and adds a specific
  reason;
- region persistence already records `status=failed` /
  `inspection_status=ocr_failed`;
- no retry loop or model download was added.

`test_forced_ocr_engine_failure_is_explicit_and_not_false_success` deletes the OCR
cache, runs a same-identity engine that raises, and asserts:

- inference was attempted (cache miss is real);
- `ocr_regions` contains `ocr_failed`/`failed`;
- identity evidence is `ocr_execution_status=limited` with the synthetic error;
- the page status is not `fully_analyzed` and the reason mentions the OCR failure;
- the OCR width chain is gone;
- a fresh detection pass reports zero OCR-assisted comparisons/findings;
- the previously `accepted` human review is preserved but `machine_stale=True`,
  with producer still `v1_ocr_assisted`.

Thus an old finding is never presented as proof of a new successful OCR pass.

---

## 6. D-5 — OCR status terminology

The persisted state already distinguishes execution `status` from
`inspection_status`. The 1R report and tests now name the states explicitly:

| State | Execution status | Inspection status | Meaning |
|---|---|---|---|
| text read | `completed` | `text_present` | OCR recognized text |
| content, no text | `no_text` | `content_no_text` | inspected; visible content; OCR recognized no text; still unread |
| confidently blank | `inspected_no_text` | `inspected_no_text` | inspected without inference; accounted for, not a text read |
| never inspected | pending/unread as applicable | `not_inspected` | no inspection occurred |
| OCR failed | `failed` | `ocr_failed` | engine/inference failure; explicit limited/failed disposition |

The 12-page fixture reconciliation is now exact:

```text
required: 28
text_present: 9
content_no_text: 19   (status=no_text)
inspected_no_text: 0
not_inspected: 0
ocr_failed: 0
pending/running: 0
```

The 19 are **not** `inspected_no_text`; they are content-bearing regions where the
deterministic fixture engine returned no line. `analysis_coverage` adds explicit
limitations distinguishing “visible content but no recognized text” from
“confidently blank and inspected without inference”.

`PHASE50` retains its history with an additively appended correction note and the
specific coverage wording corrected.

---

## 7. Preserved behavior

The correction does not reduce the 1R capability:

- matching OCR-assisted dimensions still produce no false discrepancy;
- contradictory, sufficiently corroborated dimensions still produce exactly one
  justified advisory finding;
- high OCR confidence without geometry is still insufficient;
- unverified/ambiguous identity or context cannot establish comparison eligibility;
- OCR/native conflicts remain distinguishable and native text remains authoritative;
- different projects/issues remain uncoupled;
- native V1 comparisons remain correct;
- V2 native-only processing remains isolated (`include_ocr=False`);
- reruns preserve finding fingerprints and accepted human review;
- native-sufficient pages do not require OCR;
- the correct same-engine cache path performs no repeated inference.

---

## 8. Verification evidence

Executed on this working tree:

| Suite | Result |
|---|---|
| Full Python suite (`bim_review_engine`: `python -m pytest tests -q`) | **2252 passed, 13 skipped in 1013.07 s** |
| Focused 1R suite (`tests/test_offline_core1r.py`) | **20 passed in 7.91 s** |
| Related deterministic suites (`test_offline_core1.py`, `test_offline_core1_fixture.py`, `test_stage4b2_native_dimension_comparison.py`, `test_stage4b2r_remediation.py`, `test_stage4b_p1_provenance.py`) | **69 passed in 36.69 s** |
| Real pinned-model OCR (`tests/test_offline_core1_real.py`, `.venv-ocr`) | **2 passed in 22.90 s** |
| Desktop `npm run typecheck` | passed (no output) |
| Desktop `npm run test:layout` | **103/103 checks passed; LAYOUT CONTRACT: PASSED** |
| Desktop `npm run test:analysis` | **Analysis assistance status OK: 5 states** |
| Desktop `npm run test:analysis-copy` | **11 exact strings, 20 neutral labels, consent disclosure preserved** |

The 13 skips are the same pre-existing real-model/qualification skips as the 1R
baseline (which reported 2242 passed, 13 skipped); this correction adds 10 passing
tests. The real OCR file runs with the existing network block and constructs no
provider. No live DeepSeek/cloud endpoint, credential, DPAPI store or installer
was used.

The baseline D-1 proof above used a read-only `git archive` export; the current
proof used the working tree. Both used isolated synthetic PDFs and temporary
databases.

---

## 9. Exact changed files (implementation commit `98847679e7bbb8bd229a25931e1b9b8ddd9f52c2`)

```text
bim_review_engine/bim_engine/analysis_coverage.py
bim_review_engine/bim_engine/finding_provenance.py
bim_review_engine/bim_engine/indexing.py
bim_review_engine/bim_engine/ocr_engineering_evidence.py
bim_review_engine/bim_engine/report_pdf.py
bim_review_engine/bim_engine/review_contract.py
bim_review_engine/bim_engine/skill_dimension.py
bim_review_engine/bim_engine/tagged_dimensions.py
bim_review_engine/tests/_offline_core1r_fixture.py
bim_review_engine/tests/test_offline_core1_fixture.py
bim_review_engine/tests/test_offline_core1_real.py
bim_review_engine/tests/test_offline_core1r.py
```

Commit sequence on this working branch:

- `98847679e7bbb8bd229a25931e1b9b8ddd9f52c2` — implementation and primary tests;
- `1c0945726aea4273e0c1d4f415d7339f0d788f3f` — documentation record;
- `393f1512aa3fd36afa0a287d39822a9ecd403a6d` — isolated OCR
  unit/class/scale context controls and count updates.

A final documentation addendum commit records this list; see `git log` for the
exact current HEAD.

Versions:

- `OCR_ENGINEERING_EVIDENCE_VERSION` **1.2.0**
- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.2.0 (unchanged by this correction)
- `OCR_INTEGRATION_VERSION` 1.1.0 (unchanged)
- `INDEX_RULE_VERSION` 2.6.0 (unchanged)
- schema v17 (no migration)
- no new table, no second pipeline, no provider path, no OCR model change.

---

## 10. Remaining normal-application gaps (explicit)

This correction remains **source-only**:

- the complete normal desktop full-review orchestration with active OCR is still
  not established;
- the desktop bridge is deliberately not wired, so installed 0.7.9 cannot
  activate this path;
- frozen builds still fail closed without the explicit OCR qualification marker;
- V2 OCR-number consumption remains outside the current scope;
- rotated/skewed real-corpus OCR engineering admission remains unproven beyond
  synthetic fixtures;
- 116/200/500-drawing qualification, installer packaging and a production-data
  run remain future gates;
- no installed GUI, production database or customer drawing was touched.

These gaps must be closed by the later offline-first integration and packaging
stages before tester delivery. They are not claimed here.

---

## 11. Readiness

The five confirmed 1R defects have bounded corrections in the existing
architecture, with focused adversarial controls and a real same-engine warm-cache
proof. The change is ready for **one targeted independent recheck** of D-1–D-5 and
the preserved-behavior controls. It is not independently reviewed, not a release,
not an installer and not a production certification.

**`OFFLINE CORE 1R-C IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK`**
