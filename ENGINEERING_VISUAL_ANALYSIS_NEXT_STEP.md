# Engineering Visual Analysis — Next Step

**Status:** read-only investigation and bounded local proof of concept. No source change, installer build, release, installation, or external provider call was made. The only repository file created by this task is this document; PoC scripts, crops, and raw model responses were written to the temporary directory outside the repository.

**Evidence base**

- Source at `HEAD b39cdd52589ffcb117004f7246549d2fcf46726b` (tree `3e20aed7a4a8fe7297478df660fdf90d4048fc19`).
- Frozen run of the native case in `C:\Users\goe\TEIKNINGAYFIRFERD_REAL_WORLD_TEST_SUITE\07_TEST_OUTPUTS_081_CORRECTED\<native-case>\frozen\` (44 A1 sheets, `run-20261028-175335-4ae88e42`).
- Control run of the legacy 116-sheet case in `...\07_TEST_OUTPUTS_081_CORRECTED\legacy_full_116\frozen\`.
- Local model runtime: Ollama `qwen3-vl:4b-instruct`, already present on this machine, reached only at `127.0.0.1:11434`.
- Crops rendered with the repository's existing PyMuPDF stack. Ground truth came from the persisted native text spans in the same run database, not from hand-copied values.

**Confidentiality:** this document contains no drawing content, client/project names, addresses, sheet titles, or drawing numbers. Sheets are described generically. The identifiers remain in the local evidence store.

**Evidence labels used below**

- **Proven** — observed directly in source, persisted data, or an executed command.
- **Implemented** — present in source.
- **Verified** — exercised by the evidence cited here.
- **Not verified** — requires another environment, a GPU, an installed GUI session, or a manual engineering audit.

**Verification status at a glance**

- **Proven (read-only source/data inspection):** the 44-page run counts, 44/44 identity agreement, 579 resolved references, 108 candidate page pairs, 442 annotations on 4 pages, 3,357 readings / 3,234 incomparable / 123 comparable, 0 shared subjects, 43 mandatory questions, the 10.001 pt font gate, 2,984 candidates under a 4–14 pt band, 973 line candidates, and the legacy 334 comparisons / 38 findings.
- **Verified (executed locally):** the three VLM crops, their timings, token counts, memory, JSON validity, and the absence of element associations in the section crop.
- **Not verified:** installed-GUI behaviour, GPU inference, candidate 2, raster-only sheets, the full installed collection beyond the 44-sheet case, a full V1 visual pass, and a human engineering audit of the PoC crops.
- **Implemented:** no source change in this task.

---

## Executive summary

The 44-sheet run does not fail because the comparison engine is missing or because drawing-to-drawing relationships are absent. It fails because **the system cannot bind printed dimensions to identifiable building elements** in this producer's drawing style.

The strongest evidence:

- The drawing graph is healthy: 44/44 identities agree, 744 references resolve with 0 unresolved, 2,242 relationship edges, and **108 candidate page pairs**.
- The comparison engine works when subjects exist: the legacy 116-sheet control produced **334 element-level comparisons** (for example the same column type and cross-section across sheets).
- On the 44-sheet set, **3,357 numeric readings** were extracted, but **3,234 were incomparable**; only **123** became comparable, all of them as anonymous grid spans on 6 pages. **No candidate page pair shared a comparable subject**, so 108 pairs were marked `pairs_not_eligible` and **0 pair-scoped requirements were planned**.
- A separate and cheap defect hides most of the drawing's numeric evidence: the persisted annotation detector accepts native text only when `4.0 <= size < 10.0` pt. The upright sheets use **10.001 pt** text (verified on representative pages), so all 40 upright pages produced zero persisted annotations. The four rotated sheets use ≈9.9 pt and therefore produced the entire visible **442-annotation** total. A read-only re-run of the same filters with the band widened to 14 pt found **2,984 candidate numeric spans**, of which **973 already have plausible dimension-line geometry** on the same pages.

A local Qwen3-VL 4B proof of concept was executed on real crops. It can transcribe large printed values from a moderately dense crop, but it **did not associate any dimension with an element** (all 12 completed associations were `null`), produced invalid JSON at the token budget in both dense tests, and took **4m48s to 14m47s per crop** on this CPU-only laptop. The existing Ollama provider's default 180 s timeout would fail these crops even if wired in.

The bottleneck is therefore **deterministic element and dimension association** (Option C), not vision. Existing capabilities (Option A) are necessary prerequisites and should be fixed first, but they cannot by themselves create element-level comparisons. The local VLM (Option B) demonstrated transcription but no engineering association and no material benefit on the target hardware.

---

## 1. Existing capability inventory

### 1.1 How the inventory was established

I read the source modules below and queried the persisted run databases read-only. Counts are from `frozen\data\bim_review.sqlite3`; coverage statements are from `frozen\review-contract.json`. "Legacy control" means the 116-sheet steel/concrete case, which uses a different drawing style and explicit element marks.

**Scope note.** The measured native case is a 44-sheet selection from the installed collection; the installed Results screen reports the same 44 pages, 442 annotations, 0 comparisons and 43 questions, so the local evidence matches the reported run. This document does not claim to have analyzed every file in the installed project; it explains the 44-page outcome that the technician actually sees.

### 1.2 Capability table

| Capability | Implementation (source evidence) | Native-case observation | Status |
|---|---|---|---|
| Native PDF extraction (text + vector geometry) | `extraction.py::extract_page`, vector primitives persisted per page | 44/44 pages extracted; the 40 upright pages carry 261–5,318 vector segments each | Implemented, verified |
| Persisted numeric dimension annotations | `dimension_annotations.py::detect_dimension_annotations` (stages A–E described in the module docstring) | 442 annotations on only 4/44 pages; all are stage A ("located value, no line") | Implemented, **partially invoked** |
| OCR | `ocr_engine.py`, `ocr_engineering_evidence.py`; native-first fusion policy | 4/4 OCR-required (rotated) pages completed; **0 OCR engineering annotations** contributed | Implemented, integrated, not contributing here |
| Explicit tagged dimension chains (S-marks) | `tagged_dimensions.py` | 0 chains and 0 candidates | Implemented; style-specific; not applicable |
| Drawing/view detection | `drawing_views.py::detect_drawing_views` | 292 view rows: 266 declaration anchors, 25 page-scope single-declaration, 1 page-scope no-declaration; **0 closed-frame views** | Implemented; weak on this producer |
| Title-block identity | `drawing_identities`, identity/agreement logic | 44/44 agree; 0 ambiguous/placeholder | Implemented, verified, strong |
| Reference extraction and resolution | `references` table, `cross_drawing.py` | 744 references, 579 unique resolved, 165 self, **0 unresolved** | Implemented, verified, strong |
| Drawing relationship graph | `cross_drawing.py::candidate_pairs` / `resolved_page_pairs` | 2,242 edges; **108 candidate page pairs** | Implemented, verified |
| Element/subject binding | `v2_element_binding.py::verify_span_binding` / `reconstruct_span_binding`; grid-span only | 123 comparable readings on 6 pages, all anonymous grid spans (`GRID A-C`, etc.); 3,234 incomparable | Implemented, **narrow** |
| V1 native comparison | `native_dimension_comparison.py`; `skill_dimension.py::compare_dimension_pairs` | 0 pairs considered, 0 comparisons; `engineering_complete=true` is vacuous | Implemented; works on legacy control |
| Cross-view comparison | `cross_view_comparison.py` | 0 view pairs; 266 declaration anchors counted as "views" | Implemented; not applicable |
| Cross-revision comparison | `native_dimension_comparison.py` (cross-revision section) | `not_applicable`, reason `no_proven_explicit_revision_pair` | Implemented; not applicable |
| Local visual rendering/planning/controller | `visual_rendering.py`, `visual_planning.py` (adaptive tiling), `visual_controller.py` | 1 visual run, **0 tasks, 0 renders**; `coverage.available=false` ("no visual analysis pass") | Implemented; **not exercised** |
| Local VLM provider | `vision.py::OllamaVisionProvider` (127.0.0.1, explicit authorization, default `timeout_s=180`, `supports_json_schema=False`) | Not invoked by the installed V2 offline path | Implemented; **not exercised on real drawings** |
| V2 provider/live pilot | `v2_provider_integration.py`, `v2_live_pilot.py` | No provider configured or called (`analysis_mode.v2.provider=null`, `provider_accounting=null`) | Implemented, default OFF |
| Engineering comparison rules | `skill_dimension.py::DimensionObservation.comparable` and `compare_dimension_pairs` | 0 comparisons on the native case; 334 on legacy | Implemented, tested |
| Coverage and unresolved-question logic | `analysis_coverage.py::build_coverage_summary`; `specialist_planning.py::_non_comparable_questions`; `v2_question_coverage.py` | 43 mandatory page questions; top-level `analysis_coverage.engineering_rules="complete"` while V2 is partial | Implemented; **truthfulness gap** |
| Results and PDF evidence | `review_contract.py`, `report_pdf.py`, `desktop/src/views/nidurstodur.ts`, `desktop/src/review_status.ts` | Counts and V2 "partial" note shown; the 43 questions are shown only as a count, not as actionable items | Implemented |

### 1.3 Reuse points for any proposed work

The following components should be reused rather than replaced:

- **Evidence store:** `dimension_annotations`, `dimension_chains`, `visual_comparisons`, `visual_findings`, `references`, `relationship_edges`.
- **Comparator:** `skill_dimension.compare_dimension_pairs` already handles equal/different/ambiguous values, unit families, direction, same-page refusal, and advisory authority.
- **Subject verification:** `v2_element_binding.verify_span_binding`/`reconstruct_span_binding` already refuses a model-proposed element unless the axis labels, band, and value are geometrically consistent.
- **Visual schema:** `visual_schema.py` already defines the structured region-reading contract (`drawing_type`, `elements`, `dimensions`, `comparisons`, `cross_references`, `discrepancies`).
- **Coverage/PDF:** `analysis_coverage`, `review_contract`, and `report_pdf` already carry evidence provenance, limitations, and review state.

No new pipeline is needed. The missing layer is an **association adapter** between printed dimension evidence and a deterministic element identity.

---

## 2. Root causes of the 44-sheet partial analysis

### 2.1 The five numbers in the Results screen

| Display | Persisted evidence | Meaning |
|---|---|---|
| 44 analyzed pages | 44 `pages`, 44 identities agree | All selected sheets were extracted and identified |
| 442 numeric annotations | 442 rows in `dimension_annotations`, on 4 pages | **Not** the number of dimensions in the set; an artifact of one font-size filter |
| 0 V2 drawing pairs | 108 candidate pairs, **0 planned pair requirements** | The graph found relationships; the subject gate found no shared comparable subject |
| 0 admitted comparison pairs | 3,357 readings, 3,234 incomparable, 123 comparable, 0 paired | The comparator had no valid pair input |
| 43 unresolved mandatory questions | 43 `v2_questions`, origin `dimensions_not_comparable` | One page-level question per page except the one page with a comparable reading and no quarantined token |

### 2.2 Root cause 1 — a font-size threshold silently discards 40 pages of dimensions

`dimension_annotations.py:1059`:

```python
size_ok = 4.0 <= span.size < 10.0
```

A wider band is allowed only for OCR-origin spans (`OCR_ANNOTATION_MAX_SIZE_PT`), never for native vector text. The upright sheets that dominate the set use **10.001 pt** dimension text (verified on three representative upright pages); all 40 upright pages produced zero persisted annotations under the gate. The four rotated sheets use **≈9.9 pt**, which is why every persisted annotation comes from those four pages.

Read-only re-run of the same filters (same `_text_span`, `_number` regex, title-block exclusion, value range, and `_candidate_lines`) on the persisted spans and geometry:

| Measure | Count |
|---|---|
| Candidate numeric spans with the current `<10 pt` band | ≈443 pass the band; 442 persisted after the remaining filters |
| Candidate numeric spans with a 4–14 pt band | **2,984** |
| Of those, at 10.0–12.0 pt (currently discarded) | **≈2,535** |
| Of the 2,984, spans with at least one plausible dimension-line candidate | **973** |
| Rotated pages with any line candidates | 0 (vector binding is disabled for rotated pages) |
| Largest single-page opportunity | 111 line-bindable spans on one upright sheet |

This is not a conservative refusal with an audit reason; the values disappear before the reviewer sees them. The existing test suite has a producer identity regression test but no test for this font band.

**Caveat:** "line candidate" is not yet an admitted Stage B annotation. The real detector also requires termination geometry and scale agreement. But 973 is a large enough upper bound to show that the threshold, not the drawing, is the first blocker.

**Noise risk:** one upright sheet is a rebar schedule with 137 numeric spans and 111 line candidates. Those are real bar-shape dimensions, not plan dimensions. A widened band must exclude schedule/detail-sheet numbers from plan associations, or keep them as stage A only.

### 2.3 Root cause 2 — the general annotation layer is not an input to comparison

The module docstring for `dimension_annotations.py` says it "never admits a comparison and never writes to the comparison tables." The V2 dimension skill reads:

- native axis-span readings (`skill_dimension.py::_native_axis_span_dimensions`), and
- persisted tagged chains (`_tagged_chain_dimensions`).

It does **not** read `dimension_annotations`. Therefore fixing the font band improves coverage and reviewer evidence but does not, by itself, create a comparison. A small adapter would be required to project admitted stage C/D annotations into `DimensionObservation`s with an `element_identifier`.

### 2.4 Root cause 3 — the only comparable subject is an anonymous grid span

`DimensionObservation.comparable()` requires an `element_identifier` (`skill_dimension.py:426`). On the native case, the only readings that acquired one were axis-span readings:

- 3,357 readings total.
- 123 comparable, on 6 pages.
- Every comparable subject is a grid pair such as `GRID A-C`, `GRID 5-5`, `GRID B-A`; the property is `span_length`.
- Many are degenerate (the same axis twice).
- No building element (beam, column, wall, slab, profile) is ever the subject.

Computed against the 108 graph pairs: **0 pairs share a comparable subject**. The pair gate is therefore behaving correctly; its input is too thin.

### 2.5 Root cause 4 — no element identity in this producer's style

- 494 markers were detected, but every one is `marker_kind=unknown`.
- 0 tagged dimension chains.
- 0 element types on the 442 annotations.
- The drawing uses profile labels (`RHS…`, `SHS…`, `UPN…`), plates, rebar notes, levels, grid axes, and detail callouts. None of these is a unique element identifier in the current model.
- The same profile label can occur on many unrelated members. Using the profile as the element key would create false matches, so the comparator's refusal is correct.

This is the fundamental gap: the engine needs a deterministic identity such as "member at level L, between axes X–Y, with profile P and property D" before it can compare anything meaningful.

### 2.6 Root cause 5 — view and revision capabilities are not applicable here

- `cross_view`: 18 pages considered; the 266 "views" it counted are scale-declaration anchors, not closed frames. Result: `no_admitted_same_sheet_view_pairs`.
- `cross_revision`: one revision per sheet in this set; `no_proven_explicit_revision_pair`.
- This is expected, not a failure. These capabilities cannot be the primary path for a single-revision, multi-sheet plan/section set.

### 2.7 Root cause 6 — coverage truthfulness

The contract simultaneously reports:

- `analysis_coverage.engineering_rules = "complete"` and `limitations = ["native evidence is complete; OCR not required"]`;
- `analysis_mode.v2.engineering_complete = false`, `partial_coverage = true`, `unresolved_mandatory = 43`, `durable_status = "insufficient"`;
- `reconciliation.complete = false`, `outstanding_work = 43`;
- `native_dimension_comparison.engineering_complete = true` with `pairs_considered = 0`.

The Results mode note is truthful ("partial, 43 unresolved mandatory"), but the top-level coverage object and the zero-pair completeness flag are not. A technician can see "complete engineering rules" while nothing was compared. This must be corrected before any new capability is measured.

### 2.8 Root cause 7 — the questions are not actionable

The 43 questions are page-scoped, origin `dimensions_not_comparable`. Their statement contains the page hash and the count of unresolved readings, but not:

- the drawing number,
- the location or subject,
- which specific values or associations are missing,
- what would resolve the question.

The Results screen shows only the count. This is not a useful technician workflow.

### 2.9 What is not the cause

- **Not a processing failure:** all 88 V2 requirements completed; 0 failed; no provider was configured or called.
- **Not a missing drawing relationship:** 579 references resolved; 108 page pairs exist.
- **Not a broken comparator:** the legacy control produced 334 element-level comparisons.
- **Not an OCR failure:** OCR completed on the 4 pages that requested it; it simply contributed no engineering evidence.
- **Not a missing visual pass failure:** the run mode never invoked the V1 visual pass; `coverage.available=false`.

**On the "partial visual analysis coverage" label:** it comes from V2's `partial_coverage=true` (43 mandatory questions), not from a failed V1 visual pass. The V1 visual pass had 0 tasks and 0 renders; `coverage.available=false`. The label is therefore truthful about V2, but it is not evidence that a visual model ran and failed.
### 2.10 Root-cause classification

| Category | Finding |
|---|---|
| Genuine unsupported visual interpretation | Dimension line → element association; section/detail semantics |
| Missing building-element recognition | Yes: no beam/column/wall/profile identity; markers unknown; 0 chains |
| Missing or weak drawing-to-drawing relationships | **No**: 579 references resolved, 108 pairs |
| Unsupported dimension/subject association | **Primary cause**: 3,234 incomparable; 0 shared subjects |
| Existing capability not invoked/integrated | Yes: 10.001 pt font gate; annotation layer not used by comparison; V1 visual not invoked in V2 mode |
| Actual processing failure | None (88/88 completed); silent filtering is the failure mode |
| Expected conservative refusal | 3,234 incomparable readings are mostly notes/labels/schedules; refusing them is correct, but the page-level question is too coarse |

---

## 3. Local vision candidates and hardware feasibility

### 3.1 Reference hardware (measured)

| Item | Value |
|---|---|
| CPU | Intel Core Ultra 7 255U, 12 cores / 14 threads |
| GPU | Intel Arc integrated; no NVIDIA GPU |
| RAM | 31.4 GB |
| OS | Windows 11 |
| Inference runtime | Ollama with `llamacpp` runner |
| Model resident | `qwen3-vl:4b-instruct`, 4.3 GB, context 8192 |
| Compute path observed | **100% CPU** (no GPU offload) |

### 3.2 Candidate 1 — Qwen3-VL 4B Instruct (run)

- **Runtime compatibility:** llama.cpp merged Qwen3-VL support (dense and MoE) in PR #16780; Ollama uses a llama.cpp runner. This is a genuine llama.cpp-supported VLM, not a generic image benchmark.
- **Weights/licence:** Apache-2.0 (model card and repository licence). Redistribution of the model is permitted with the licence/notice; the application would still need to ship the licence and a model-provenance record.
- **Footprint:** 3.3 GB download; 4.3 GB resident model; the `llama-server` runner working set was ≈6.7 GB with an 8192 context and image tokens.
- **Speed:** 3.1–5.1 output tokens/s; image encoding 28–41 s per 1024-token image batch. A 1.5 MP crop took 193 s; a 4.5 MP crop took 887 s.
- **Strengths observed:** accurate transcription of large printed values and title-block text; cautious `null` when asked for an association it could not see.
- **Weaknesses observed:** no reliable field semantics (dates treated as dimensions, revision letters as grid labels); invalid JSON at the token budget; repetitive ungrounded entries on a dense plan; no element association.

### 3.3 Candidate 2 — Qwen2.5-VL 7B (not run)

- **Runtime compatibility:** llama.cpp supports the Qwen2.5-VL family; the 3B/7B sizes are commonly distributed under Apache-2.0 (verify the exact model card before redistribution).
- **Footprint:** roughly 5–6 GB at Q4 (estimate); roughly 2× slower than 4B on this CPU (estimate).
- **Why not run:** no local weights, and the task forbids installation/download during this investigation. It is a reasonable next candidate only if a GPU or a much smaller crop strategy is available.
- **Expected trade-off:** better recognition on dense text, but still CPU-bound and still dependent on deterministic grounding for any authoritative claim.

### 3.4 Other realistic candidates

- **MiniCPM-V 2.6 (8B):** document/OCR-oriented and llama.cpp-supported, but a custom model licence (verify before redistribution) and roughly 2× the 4B cost (estimate). Not run.
- Other llama.cpp-supported document/vision models were not evaluated because no local weights were available and downloading was out of scope. The two candidates above are sufficient to establish the CPU-only feasibility answer for this task.

### 3.5 Feasibility conclusion

A local 4B VLM is **technically runnable offline** on this laptop. It is **not operationally practical** for a 44-sheet full review:

- one 1.9 MP crop ≈ 5 min;
- one 4.5 MP crop ≈ 15 min;
- the existing Ollama provider's default 180 s timeout, so even a title-block-sized crop can time out;
- a full review needs many crops per sheet to keep 10 pt text legible;
- the model does not produce the association that the engineering task needs.

A GPU would change the speed picture, but the target is ordinary Windows laptops, and the installed machine has no discrete GPU.

---

## 4. Real proof-of-concept results

### 4.1 Method

- Selected three representative regions from the 44-sheet native set:
  1. the title block of an upright A1 sheet (≈1.5 MP render),
  2. a dense plan region with grid axes, dimension lines, rebar notes, and detail callouts (≈4.5 MP render),
  3. a steel canopy section/detail region with profile labels, levels, and dimensions (≈1.9 MP render).
- Rendered at 180–200 DPI with PyMuPDF, preserving the page's displayed orientation.
- Ground truth: the persisted native text spans in the same run, filtered to the crop rectangle.
- Prompt: a strict JSON schema, temperature 0, “report only visible text; do not guess; put uncertainty in `uncertain`.”
- Invocation: local `http://127.0.0.1:11434/api/chat` only. No external provider, no network destination other than loopback.

### 4.2 Title-block result

| Metric | Result |
|---|---|
| Elapsed | 192.97 s |
| Prompt tokens | 1,729 |
| Output tokens | 607 |
| Prompt evaluation | 90.9 s |
| Generation | 95.0 s |
| JSON validity | Valid |
| Identity fields | Correct sheet number, project number, discipline, title, and address text |
| Semantic field assignment | Wrong: revision dates were returned as “dimension values”; revision letters as “grid labels”; the drawing type was read as the signature label |
| Engineering value | None beyond the native text layer, which already resolves identity 44/44 |

### 4.3 Dense-plan result

| Metric | Result |
|---|---|
| Elapsed | 887.07 s (14m47s) |
| Prompt tokens | 4,277 |
| Output tokens | 1,400 (hit the cap) |
| Image encoding + prompt evaluation | 409.6 s |
| Generation | 477.1 s (≈3.1 tokens/s) |
| JSON validity | **Invalid** (truncated/repetition) |
| Entries returned | 51 “dimension” entries |
| Distinct values returned | **3** — the values 150, 200 and 500, each repeated 17 times |
| Ground-truth distinct printed numbers in the crop | 43 |
| Other distinct printed numbers found | **0 of 40** (the 3 returned values are repeated note/annotation values, not grounded dimension-line readings) |
| Hallucination character | No invented numerals, but repetitive ungrounded entries with empty nearby labels; the real dimension lines were not read |

This is a failure for the intended task. The model latched onto the most repetitive note text and could not resolve the dense dimension network at the effective image-token budget.

### 4.4 Section/detail result

| Metric | Result |
|---|---|
| Elapsed | 287.56 s (4m48s) |
| Prompt tokens | 2,176 |
| Output tokens | 700 (hit the cap) |
| Prompt evaluation | 141.6 s |
| Generation | 145.3 s (≈4.8 tokens/s) |
| JSON validity | **Invalid** (truncated mid-string) |
| Values returned | 13, all printed values (three levels and ten dimensions) |
| Dimension→element associations | **0** — all completed `measures_element` fields were `null`; all `association_evidence` fields were `null` |
| Missed values | The value at the crop edge and one small connection dimension |
| Engineering value | Value transcription is good; the requested association was not produced |

The model's caution is preferable to a guess, but it confirms the core point: **vision alone does not supply the association**. It would still need the same axis/level/profile/geometry binding that the deterministic engine already has.

### 4.5 What the PoC did not test

- Candidate 2 (7B) and other models: no local weights; installation was prohibited.
- GPU inference: no discrete GPU; Ollama reported 100% CPU.
- Raster-only/scanned sheets: not part of the 44-sheet native case.
- The repository's own adaptive-tiling visual planner: 0 tasks/renders in both real runs; not exercised.
- A full-page A1 read: deliberately avoided; the tests used crops, as required.

---

## 5. Engineering comparisons demonstrated or not

### 5.1 What the engine already demonstrates on real data

The legacy 116-sheet control produced:

- 3,269 annotations on 115 pages;
- 8 validated tagged chains;
- 179 dimension requirements (116 page-scoped + 63 relationship-scoped);
- **334 element-level comparisons** (all equal), for example the same column type/cross-section on multiple sheets;
- 38 reference findings (20 conflicting marker targets, 18 missing/unresolved targets).

This proves the comparison machinery and the relationship graph are not the bottleneck.

### 5.2 What the 44-sheet run demonstrates

- 108 candidate page pairs;
- 0 planned pair requirements;
- 0 comparisons;
- 0 V1 chains;
- 0 cross-view pairs;
- 0 cross-revision pairs;
- 43 mandatory page questions.

The absence is **not** “no relationships”; it is “no shared comparable subject.”

### 5.3 Did the VLM demonstrate a new grounded comparison?

**No.**

- Dense plan: invalid JSON and 0 of the 40 other distinct printed numbers.
- Section/detail: 13 correct values, 0 element associations, invalid JSON.
- Title block: correct identity, wrong semantics.
- No cross-drawing relationship or comparison was produced that the current installed pipeline did not already have.

The closest positive result is transcription of large values in a moderately dense crop. The native text layer already provides those values exactly, so this is not a material engineering benefit.

### 5.4 Option comparison

| Option | What it can deliver now | Limitation | Verdict |
|---|---|---|---|
| **A. Fix/connect existing capabilities** | More annotations (≈2,984 candidates; 973 line-bindable); correct coverage reporting; possibly more grid-span comparisons | Does not create element identity; the general annotation layer is not consumed by the comparator; 0 shared subjects remains | **Necessary, not sufficient** |
| **B. Add a small local VLM** | Readable transcription of large values/labels; cautious refusals | 5–15 min per crop on this CPU; 180 s provider timeout; invalid JSON; 0 associations; no cross-drawing comparison | **Not demonstrated; not recommended now** |
| **C. Deterministic engineering association** | A real element identity and dimension association for this producer; reuse of the existing comparator, evidence store, coverage, and PDF | Requires bounded new parsing/association rules and tests | **Required for the engineering value** |

---

## 6. Performance and accuracy findings

### 6.1 Deterministic engine (reference)

- The native comparison stage took **128.7 ms** on the 44-sheet run.
- All 88 V2 requirements completed; 0 failed; no provider was configured or called.
- The relationship graph resolved 579 unique references with 0 unresolved in the same run.
- The bottleneck is not compute; it is missing subject evidence.

### 6.2 Local VLM (Qwen3-VL 4B, CPU)

| Crop | Pixels | Elapsed | Prompt tokens | Output tokens | Validity | Association accuracy |
|---|---:|---:|---:|---:|---|---|
| Title block | ≈1.5 MP | 193 s | 1,729 | 607 | Valid JSON | Correct identity; wrong field semantics |
| Dense plan | ≈4.5 MP | 887 s | 4,277 | 1,400 (cap) | Invalid | 0/40 other distinct values; 3 values repeated without labels |
| Section/detail | ≈1.9 MP | 288 s | 2,176 | 700 (cap) | Invalid | 13/13 values correct; 0/13 associations |

Memory: 4.3 GB resident model; ≈6.7 GB runner working set with 8192 context. Compute: 100% CPU; no GPU offload.

### 6.3 Operational implication

A 44-sheet review at one 1.9 MP crop per sheet would take roughly **3.5 hours** on this laptop; at four crops per sheet it would take roughly **14 hours**. This is not acceptable for an ordinary Windows laptop workflow. The existing visual provider's 180 s timeout would fail even the title-block crop.

### 6.4 Accuracy conclusion

- **Value transcription:** good on a moderately dense crop (13/13), poor on a dense plan (3/43 distinct, all repeated note/annotation values rather than the dimension-line values).
- **Field semantics:** poor (dates as dimensions, revision letters as grid axes, drawing type misclassified).
- **Element association:** none (0/13 in the section test).
- **Structured output:** unreliable at the token budget; both dense tests were invalid JSON.
- **Hallucination:** no invented numerals in these samples, but repetitive ungrounded entries on the dense plan. The larger risk is omission and false confidence, not fabricated digits.

---

## 7. Recommended smallest implementation

**Recommendation: C — deterministic engineering association, delivered as a bounded increment.** The VLM is not part of the default path.

The increment has four parts. Parts 1–2 are corrections/connections of existing capabilities; part 3 is the fundamental association work; part 4 is presentation. No schema change is proposed.

### Part 1 — Correct the evidence base (no schema)

1. Replace the hard native band with a documented native band that admits this producer's 10.001 pt text (for example 4–14 pt) **plus** an explicit schedule/table guard:
   - keep schedule sheets (rebar schedules, general notes) out of plan associations;
   - keep all located values as stage A unless the existing Stage B/C/D geometry checks pass;
   - record the font-band exclusion count in coverage so the reviewer can see what was filtered.
2. Add regression tests for:
   - 10.001 pt upright producer text is admitted;
   - 9.9 pt rotated text is still admitted;
   - a schedule page does not become a plan-dimension source;
   - title-block numbers remain excluded.
3. Make coverage truthful:
   - `analysis_coverage` must not say "complete" when `analysis_mode.v2.engineering_complete` is false or mandatory questions remain;
   - `native_dimension_comparison.engineering_complete` must not be true when `pairs_considered=0`; use a reason such as `no_comparable_subjects`;
   - add `pairs_not_eligible` reasons by subject gate (no subject / unrelated pages / incompatible unit / datum missing).

### Part 2 — Connect the existing general annotation layer

Project admitted stage C/D annotations into the existing `DimensionObservation` contract, with:

- `element_identifier` derived from a closed footprint / size note / element label, not from the value alone;
- `property_name` and `direction` from the annotation geometry;
- `basis=DIM_BASIS_NATIVE_MEASUREMENT` (or the existing appropriate constant);
- full provenance: text bbox, line/termination geometry, view key, scale, annotation key.

Reuse `compare_dimension_pairs`; do not write a second comparator.

### Part 3 — Add a producer-specific element identity (the core work)

For this drawing style, build a deterministic identity from evidence the drawings already print:

- **Profile/type:** `RHS…`, `SHS…`, `UPN…`, `HEB…`, plate thickness, rebar grade/spacing — parsed from native text with existing notation helpers.
- **Level/datum:** printed level tags (for example a metre value with an explicit datum), reused from the existing level logic.
- **Grid span:** the existing axis-span binding, extended to the in-drawing axes that sit near the sheet border, while excluding the ISO frame ruler.
- **Element/location:** the dimension line, extension lines, closed footprint, and the label’s geometric relation.

Admit an element only when the profile/label and the geometry agree. Compose an identity such as:

```
level:<datum>|span:<axisA>-<axisB>|profile:<normalized-profile>|property:<width|depth|length>
```

The exact schema is an engineering decision for the implementation slice; the invariant is that the identity must be derived from printed evidence and must be stable across the related sheets. A profile label alone is not an identity.

Then feed both sides into the existing comparator. Equal values are coverage; different values are advisory findings with the existing review lifecycle. No model output becomes authoritative.

### Part 4 — Make the result visible and actionable

- Results: "N comparisons across M sheets; K element identities; J equal, L different."
- Questions: drawing number, page location, subject, missing evidence, and the specific action that would resolve it.
- PDF: the same evidence in the detailed report; the management report must not say "full engineering coverage" when comparisons are absent.
- Preserve accepted reviews, notes, and historical rows.

### Explicit non-goals

- No new parallel pipeline.
- No new scheduler or provider.
- No schema migration.
- No weakening of the comparison gate to force pairs.
- No VLM in the default path.
- No claim that the 43 questions are “coverage” or that `engineering_complete` is true with zero pairs.
- No installer, release, or installed-data change in this increment.

**Sequencing.** Do Part 1 and re-run the 44-sheet case before writing any new association code. If the subject count is still near zero, do Part 2 and measure again. Invest in Part 3 only for the element types that the measurement shows are recoverable; do not build a broad ontology up front. Part 4 follows the measured result.

### Optional later use of the VLM

If a VLM is used later, use the existing `OllamaVisionProvider` and `visual_schema` on **on-demand, small, high-resolution crops** only, with:

- an explicit local-model authorization;
- a realistic timeout (the current 180 s is insufficient on CPU);
- schema validation and bounded repair;
- native grounding before any claim;
- advisory authority only.

It should not be part of the routine full-set analysis until it can demonstrate a grounded association on the reference laptop.

---

## 8. Acceptance criteria for user-visible improvement

These are proposed gates for the next increment, not achieved results.

### 8.1 Coverage truthfulness

- `analysis_coverage` and `analysis_mode.v2` agree on completeness.
- `native_dimension_comparison.engineering_complete` is false (with a reason) when `pairs_considered=0`.
- No screen or PDF says "full engineering coverage" while mandatory questions remain.
- All 43 current page questions are replaced by actionable questions with drawing number, location, subject, and missing evidence.

### 8.2 Evidence coverage on the 44-sheet set

- At least **40/44** pages have at least one admitted numeric annotation (today: 4/44).
- At least **1,000** admitted annotations (today: 442), including at least **900** with a plausible dimension-line candidate (today: 0 admitted on upright pages).
- Schedule/notes sheets are excluded from plan associations; their numbers remain visible as stage A or schedule evidence.

### 8.3 Engineering comparisons

- At least **20** admitted cross-sheet comparisons across at least **6** sheet pairs.
- At least one comparison in each of: foundation plans, first-floor plans, second-floor plans, roof plans, and a section-vs-plan pair.
- Every comparison carries: both drawing identities, page coordinates, element identity, property, direction, printed values, units, relationship basis, and evidence provenance.
- Equal and different outcomes are both reported; a different value is an advisory finding, not a design-defect claim.

### 8.4 Precision and safety

- A manual audit of 20 comparisons shows **0 false associations** and at least **95%** acceptable element identities.
- No invented values; every value maps to a native text span or an admitted OCR span.
- Accepted human reviews and notes are preserved; no duplicate findings.
- No external provider request; no network destination other than loopback if the local VLM is used.

### 8.5 Regression

- The legacy 116-sheet control retains its 334 comparisons and 38 findings (or a documented, reviewed improvement).
- Existing identity/reference outcomes remain 44/44 and 0 unresolved.
- No schema migration is required.

### 8.6 Performance

- The 44-sheet deterministic run remains under **10 minutes** on the reference laptop.
- The optional VLM path is not in the default run; when invoked on demand, it must complete within a documented per-crop budget and fail closed with a visible limitation, never a silent fallback.

### 8.7 Minimum user-visible outcome

A technician opening Results for this set should see, without reading logs:

- how many sheets were analyzed;
- how many numeric annotations were located and how many were bound to geometry;
- how many cross-sheet comparisons were made, across which sheet pairs;
- the equal/different counts and the evidence for each;
- the remaining questions with a drawing number and a location;
- an explicit "not complete" statement when the above are insufficient.

---

## Final recommendation

The evidence does not support Option A alone: fixing the font band and axis coverage will improve the evidence base and may produce grid-span comparisons, but it will not create the element identity that the engineering comparison needs. The evidence does not support Option B now: the local 4B VLM can transcribe large values but did not associate any dimension with an element, produced invalid structured output at the token budget, and is 5–15 minutes per crop on the target CPU-only laptop. The comparison engine and the drawing graph are already working; the missing layer is deterministic dimension-to-element association.

**C — MORE FUNDAMENTAL ENGINEERING ASSOCIATION WORK IS REQUIRED**
