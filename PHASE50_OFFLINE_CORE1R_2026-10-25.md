# PHASE 50 — OFFLINE CORE 1R (2026-10-25)

**OCR-to-engineering integration and autonomous routing verification**

Status: **implemented in source, tested locally, unreleased, not pushed and not
independently reviewed.** Production data, installed 0.7.9, credentials,
providers and release artifacts were not touched.

Final classification:

**`OFFLINE CORE 1R PASSED — READY FOR INDEPENDENT VERIFICATION`**

This is an implementer's self-assessment. It is not an independent review, not
human/organizational certification, and not release authorization. The prior
`OFFLINE CORE 1 PARTIAL — SPECIFIC INTEGRATION GAP REMAINS` verdict in
`PHASE49_OFFLINE_CORE1_2026-10-25.md` is preserved unchanged as historical
evidence.

---

## 1. Baseline and recovery checkpoint

| Item | Value |
|---|---|
| Authoritative root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Baseline HEAD | `308a0a193f4b45b2c662119b3e62c517a591a430` |
| Baseline tree | `87f7064555e0a641339712546399a3d0670c2344` |
| Branch | `stage3-review-candidate-2026-10-23-35-g308a0a1` |
| Worktree before edits | clean (`git status --porcelain` empty) |
| Pre-edit bundle | `C:\Users\goe\AppData\Local\Temp\kilo\offline-core1r-pre-edit-20261025\repo.bundle` |
| Bundle SHA-256 | `8A992386403B8746530C94EB44D418153B9EA25D2F469073E447F89C746A830B` |

The Offline Core 1 commits (`f8d13d1`, `9577244`, `0d195ee`, `308a0a1`) are
ancestors of the baseline. No prior source change was reverted.

---

## 2. The integration that was missing

Offline Core 1 persisted OCR dimension annotations with full provenance, but
every annotation remained `comparison_eligible = 0` and no V1 rule or V2
comparison consumed the value. Offline Core 1R closes that specific gap without
rebuilding the engine:

```text
native extraction + existing OCR policy/runtime/cache/fusion
  -> admitted OCR-only numeric span (existing confidence gate)
  -> existing tagged-dimension detector
       · native explicit element mark + closed footprint + separate leader
       · dual-axis dimension lines and extension ticks
       · drawn-size / declared-scale agreement
       · printed mm declaration + element-class note
  -> dimension_chains row with evidence_origin="ocr" and full OCR provenance
  -> existing V1 type-level consumer
       compare_dimension_pairs over persisted shared_element_mark edges
  -> visual_comparisons + existing visual_findings identity
```

The printed number is the **only** OCR input. Every gate that establishes
comparability is native and independent. OCR confidence is never part of the
admission decision. A native/OCR conflict alternative is deliberately **not**
promoted into the chain detector: native text remains authoritative.

### 2.1 Admission levels

| Level | Definition | Persisted outcome | Comparison |
|---|---|---|---|
| **A** | OCR text only; no grounded geometry or engineering context | located advisory annotation | never compared |
| **B** | OCR text with a grounded view, supported line/termination or note/footprint context, but not the full independent geometry + scale agreement | advisory annotation; explicit reason | never compared |
| **C** | OCR text plus independent native geometry, dimension terminations, scale agreement and an admitted element-bound chain | `engineering_level=C`, `comparison_admission=admitted_to_existing_v1_type_level_comparison` | may enter the existing V1 comparison as an advisory human-review candidate |

`comparison_eligible` is now `1` only for a Level C OCR annotation whose exact
OCR observation id is bound to an admitted chain (`binding=ocr_observation_id`).
That annotation is still not a verified physical dimension and is never a
confirmed defect. A high confidence score alone cannot produce Level C.

### 2.2 Version and compatibility contracts

| Contract | Before | After | Why |
|---|---|---|---|
| `OCR_ENGINEERING_EVIDENCE_VERSION` | 1.0.0 | **1.1.0** | levels, chain binding, comparison-admission evidence |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.1.0 | **1.2.0** | OCR-assisted observation source and provenance |
| `COVERAGE_VERSION` | 1.4.0 | **1.5.0** | `comparison_admitted` count and limitation |
| `DIM_BASIS_OCR_CORROBORATED_CHAIN` | — | new | distinct from a fully native text reading |
| `TAGGED_DIMENSION_EXTRACTOR_VERSION` | 2.0.0 | 2.0.0 | native-only chain output is unchanged |
| `INDEX_RULE_VERSION` | 2.6.0 | 2.6.0 | native-only index output is unchanged |
| Schema | v17 | v17 | **no schema or migration change** |

The Phase 5H baseline and Phase 5I integrity records were re-baselined for the
new `constants.py` hash with an explicit logged reason; the frozen 11/16
evaluation artifacts are byte-for-byte unchanged.

---

## 3. Demonstration pair (the required downstream proof)

Fixture: `bim_review_engine/tests/_offline_core1r_fixture.py`.
It writes a real PDF with a fully native tagged S2 chain, then removes **only**
the printed middle width number from the native text layer and places `500` or
`550` in a real raster image. The element mark, footprint, leader, extension
ticks, scale `1:50`, printed `5000 mm` declaration and column-class note remain
native.

| Control | Sheets | Result |
|---|---|---|
| **Matching** | A native 500 / B raster 500 | 2 equal comparisons; 1 OCR-assisted (width); **0 findings** |
| **Contradictory** | A native 500 / C raster 550 | 2 different comparisons; **exactly 1 OCR-assisted finding** (width); the depth difference is a separate native finding; no duplicate stream |
| **Insufficient geometry** | A native 500 / B raster 500 with no footprint/leader/ticks | no chain, no comparison, no finding; the 0.99-confidence number stays Level A/B advisory |
| **Conflict alternative** | OCR conflicts with native text | not promoted to a chain candidate; native remains authoritative |

Observed in the deterministic suite:

```text
matching:      ocr_observations=1  ocr_assisted_comparisons=1  different=0  findings=0
contradiction:  ocr_observations=1  ocr_assisted_comparisons=1  different=2  findings=2
                (1 OCR-assisted width + 1 native depth; ocr_assisted_findings=1)
```

The OCR-assisted finding carries:

```json
{
  "pipeline": "v1_ocr_assisted",
  "evidence_class": "ocr_geometry_corroborated",
  "provenance_class": "deterministic_ocr_corroborated",
  "evidence_authority": "ocr_corroborated_candidate",
  "ocr_assisted": true,
  "ocr_corroborated_sides": ["source" or "target"],
  "type_level_scope_note_is": "…skilgreindri gerð, ekki einstakri einingu…"
}
```

The reviewer-facing text names the OCR origin, states that geometry/scale
supported it, and states that it is not a confirmed defect. The finding keeps
`severity=inquiry`, `confidence=possible_inconsistency`.

### 3.1 Provenance preserved

Each OCR chain and annotation keeps: OCR observation id, region id/key,
confidence, engine/version, model id/hash, manifest id, preprocessing/version,
render id, page uid/index, source file SHA-256, raw and normalized text,
orientation, and local PDF bbox/polygon. The chain also keeps the native
footprint, leader, extension ticks, scale and geometry provenance. The
annotation bbox equals the source OCR bbox exactly in the synthetic pair.

---

## 4. Autonomous routing: what is actually code-supported

| Required case | Supported by | Evidence |
|---|---|---|
| Native-sufficient page: no unnecessary OCR | existing `ocr_policy` native-sufficiency + region need | page A is never OCRed in `test_offline_core1r`; 1/8/11 in the 12-page fixture |
| Raster-only page: local OCR | existing policy `full_page`/tile plan | page B is OCRed; 3/5/6/7/10 in the fixture |
| Mixed native/raster: inspect relevant raster evidence | existing region need + title-block/body candidates | 4/12 in the fixture |
| Unfamiliar title block: generalized recognition + OCR | Stage 2 + Stage 3 | `test_native_generalization`, Stage 3 real rotated/skew/mixed tests |
| OCR-derived identity/reference feeds existing logic | Stage 3 fusion into existing parsers | `test_offline_core1_fixture` (`F-606`), Stage 3 real reference tests |
| Engineering-evidence gap: bounded OCR | existing planner is the resolution path | raster pages with a missing numeric/text layer |
| Reliable existing evidence: reuse, no duplicate inference | durable OCR cache + index reuse | fake-engine warm reindex; real-engine warm test with a refusing engine |
| Unresolved/ambiguous: stop honestly | coverage/completeness and ambiguity provenance | `unread`/`partially_analyzed`, ambiguity tests |

**Not implemented in this slice (documented, not claimed):**

- a new generalized "targeted additional examination" loop that re-renders or
  re-crops a region beyond the existing OCR plan/deskew policy;
- recursive analysis or unbounded retries;
- V2 consumption of OCR-corroborated values (V2 stays native-equivalent);
- automatic arbitration between disagreeing native and OCR numeric values
  (the native value remains authoritative and the OCR alternative is advisory);
- installed-GUI OCR activation.

---

## 5. Requested fixture cases 1–10

| # | Case | Proof |
|---|---|---|
| 1 | genuinely rotated scanned drawing | existing real Stage 3 90/180/270 identity/bbox/reference tests; new unit proof that a rotated OCR span cannot form an orthogonal chain |
| 2 | skewed raster drawing | existing real Stage 3 5° skew/deskew tests; the engineering chain requires orthogonal native geometry |
| 3 | unfamiliar raster title block | Stage 2 native + Stage 3 real raster/scanned title blocks |
| 4 | multiple plausible drawing identifiers | existing competing/ambiguous title-block tests (`test_stage3_narrow_closure…`, `test_native_generalization…`) |
| 5 | ambiguous OCR digits 1/7, 0/8, 3/8 | existing OCR ambiguity layer and `test_real_ambiguous_zero_oh_identifier_is_preserved`; the R1 bridge does not resolve ambiguity or force a value |
| 6 | OCR/native disagreement | native wins; the OCR alternative is advisory and is not promoted to a chain |
| 7 | matching OCR-assisted engineering dimensions | new matching control: equal comparison, no finding |
| 8 | contradictory OCR-assisted engineering dimensions | new contradictory control: one OCR-assisted advisory finding |
| 9 | clean negative engineering comparison | native depth equal comparison on the matching pair; no finding |
| 10 | OCR failure/unusable evidence | 0.99-confidence no-geometry control and the existing low-confidence/blank/no-text cases |

A genuinely rotated/skewed **engineering dimension** is not admitted to the
orthogonal chain comparison; it remains OCR evidence only. That is a deliberate
limitation, not an identity-read failure.

---

## 6. Coverage reconciliation (12-page fixture)

The unchanged Offline Core 1 fixture reports:

```text
pages: 12 registered / 12 evaluated
OCR required: 8 pages
OCR completed with usable text: 3 pages
OCR regions required: 28
  completed text reads: 9 (inspection_status=text_present)
  content-bearing regions inspected with no recognized text: 19
    (status=no_text, inspection_status=content_no_text)
  confidently blank regions: 0 (inspection_status=inspected_no_text)
  never inspected: 0 (inspection_status=not_inspected)
  OCR failed: 0 (inspection_status=ocr_failed)
  pending/running: 0
page dispositions: 7 fully_analyzed, 2 partially_analyzed, 3 unread
```

The 19 `no_text` regions are an **expected fixture-engine limit**: the
deterministic per-page test engine emits only configured lines, so tiles it was
not told to fill are inspected and return no line. They are not silently
dropped or pending, and they are **not** `inspected_no_text` (confidently blank)
regions. `ocr_regions_unread=19` is the existing truth label for "required region
with no text read"; the R1 change does not reclassify them as read. Real OCR on
the new pair produced a real text read and a real chain.

Coverage remains `partially_analyzed`; task completion and OCR success are never
reported as engineering completeness. OCR text is not counted as a completed
comparison, and a persisted annotation is not a completed comparison.

---

## 7. Real pinned-model proof, performance and cancellation

Real local OCR, pinned RapidOCR/ONNX models, Python network blocked:

- `test_offline_core1_real.py` — **2 passed in 21.5–22.3 s**.
- The new real engineering pair: cold index **~1.5–2.1 s** (after model
  initialisation), warm re-index **~0.10–0.15 s**, **1** real inference, then the
  same contradictory advisory finding. The first single-test run, including
  model load and initialization overhead, took **17.09 s**.
- The warm run used a fresh runtime with an engine that raises if called; the
  durable cache served every region, so no duplicate inference occurred.
- The real test constructs no provider and uses `_ocr_network.block_python_network`.
- A deterministic test monkeypatches the visual/live provider factories to
  raise; index + detect still complete and produce the OCR-assisted finding.

Boundedness:

- region-first planning; page/region and pixel/DPI budgets are existing;
- one engine per indexing run; cache lookup precedes render/inference;
- cancellation is honoured at safe page/region boundaries;
- an in-flight ONNX inference call **cannot be interrupted**; there is no hard
  per-call timeout claim. A cancelled run leaves unprocessed regions pending and
  is reported interrupted, never completed;
- no new concurrency was added.

---

### 7.1 Normal source CLI execution (actual commands)

The same two-sheet contradictory pair was run through the normal source CLI, not
only the test controllers:

```text
python -m bim_engine --data-dir <isolated> --offline-ocr run --source <synthetic-src>
python -m bim_engine --data-dir <isolated> --offline-ocr index --run-id <id>
python -m bim_engine --data-dir <isolated> --offline-ocr detect --run-id <id>
python -m bim_engine --data-dir <isolated> visual-findings --run-id <id>
```

Observed: extract 2/2 pages; index completed with 2 identities, 2 references and
2 graph pages; persisted `dimension_chains` contain a native depth and an
**OCR-origin width** on the raster sheet; persisted `visual_comparisons` contain
one `v1_ocr_assisted` width difference and one `v1_native` depth difference;
`visual-findings` lists two distinct type-level findings (breidd = OCR-assisted,
dýpt = native), each traceable through `visual-finding --visual-finding-id`.
The Phase 3 `detect` summary remains deliberately **Phase 3-rule-scoped**: it
reports `CANDIDATE FINDINGS: 0` for its nine deterministic rules and separately
reports the deferred visual records. The type-level comparison findings are
visual findings, surfaced by `visual-findings`, the review contract and the PDF
report; they are not lost or counted as Phase 3 candidates. This layering is
documented rather than merged into the Phase 3 report.

V2 was not activated in the CLI proof. V2 native behaviour is covered by the
existing V2 regression suites and by the explicit assertion that the V2 drawing
adapter excludes the OCR chain.

## 8. V1/V2 cooperation and preserved behaviour

- **V1:** the existing `native_dimension_comparison` pass runs when
  `ocr_engineering_comparison_enabled` (set by `--offline-ocr`) or the Stage
  4B-2 native flag is on. It consumes only validated native chains plus
  geometry-corroborated OCR chains when `include_ocr` is explicit.
- **V2:** `extract_native_dimensions` / the drawing model keep the default
  `include_ocr=False`, so V2 native findings are unchanged and V2 does not
  inherit an OCR chain. `test_offline_core1r` asserts the V2 adapter sees only
  the native depth observation on the raster page.
- Native-only chain extraction, native V1 comparisons, the skill versions, the
  finding fingerprints, and human review decisions are preserved. Detection
  re-runs are idempotent and keep an `accepted` review status.
- No duplicate finding stream: the OCR-assisted finding uses the same existing
  candidate/fingerprint/`upsert_visual_finding` path; one finding per subject
  and direction.

---

## 9. Qualification vs installed activation

| Layer | State |
|---|---|
| A. Real source indexing integration | implemented; `--offline-ocr` sets the Stage 1/3/1R flags |
| B. Normal source full-review orchestration | `extract` → `index` → `detect` uses the same source pipeline; V1 comparison runs because the flag is set |
| C. Qualification-mode desktop/bridge | **not wired**; the desktop bridge is deliberately unchanged |
| D. Installed frozen production | **fail-closed unchanged**; `ocr_feature` still requires the qualification marker and strips ambient flags in an installed build |

Exact wiring for the later installation stage (not applied here):

1. Add a qualification-only `offline_ocr` boolean to the desktop `JobOptions`,
   set only when the build is the DEV/qualification distribution and the
   operator explicitly requests OCR.
2. In `desktop/src-tauri/src/jobs.rs::pipeline_args`, for the `extract`,
   `index`, `detect` (and later `visual`) steps, emit the **global** switch
   before the subcommand, e.g. `["--offline-ocr", "pipeline", "--data-dir", …]`
   (or add `--offline-ocr` to the `pipeline` subparser so it can follow it).
3. Keep `crate::paths::is_installed()` stripping `BIM_OCR_EXPERIMENTAL` /
   `BIM_OCR_FUSION`. A release build must still refuse OCR without
   `ocr_models/QUALIFICATION_AUTHORIZED`; the bridge flag is not a replacement
   for that marker.
4. Add a bridge contract test asserting a release build never emits
   `--offline-ocr`, and a qualification build emits it only on the explicit
   action. Do not activate it in the ordinary installed UI before independent
   acceptance.

Installed 0.7.9 is untouched and cannot use this path.

---

## 10. Tests actually run

| Suite | Result |
|---|---|
| Full Python regression (`python -m pytest tests -q`) | **2242 passed, 13 skipped in 1146.45 s** |
| Focused integration (`test_offline_core1*`, tagged chains, 4B-2, annotations) | passed |
| New `test_offline_core1r.py` | **10 passed** |
| Real OCR (`test_offline_core1_real.py`, isolated OCR venv) | **2 passed in 21.5–22.3 s** |
| Desktop typecheck | passed |
| Desktop layout contract | **103/103** |
| Desktop analysis / analysis-copy | passed |
| Packaging workspace/publish/qualification/toolchain | all scenarios passed |

The historical test that caught the `constants.py` change was not weakened; it
was updated through the repository's existing explicitly logged re-baseline
mechanism (Phase 5H baseline + Phase 5I integrity entry and transition), and the
frozen Phase 5F/5G evaluation artifacts were not modified.

---

## 11. Remaining limitations

- Not a 116/200/500-drawing qualification; only synthetic fixtures and one
  real-OCR pair were run.
- Not a rotated/skewed **engineering-dimension** corpus proof. Rotated/skewed
  identity, reference, transform and bbox behavior is inherited from Stage 3
  real tests; an orthogonal native chain is required for Level C.
- Ambiguous OCR digits are preserved, not resolved; the bridge never guesses.
- V2 does not consume OCR-corroborated values in this slice.
- No new schema, migration, index-rule bump, scheduler, OCR engine, comparator
  or finding pipeline.
- An in-flight OCR inference cannot be hard-cancelled.
- The desktop bridge is not wired and installed 0.7.9 is unchanged.
- This report is not an independent review or a release authorization.

---

## 12. Remaining Offline Core 2–5

- **Offline Core 2:** universal input/page accountability (non-PDF, zero-page
  corrupt PDF, duplicate content, wizard scope, honest completion summaries).
- **Offline Core 3:** broader deterministic evidence consumption (dimension and
  view rules, admitted relationships), including a separately authorized V2
  OCR-corroborated path if the evidence supports it.
- **Offline Core 4:** 116/200/500-drawing end-to-end qualification with exact
  accountability, findings, runtime/memory, restart and zero provider requests.
- **Offline Core 5:** packaging, migration rehearsal on disposable copies,
  installed Windows GUI qualification, independent acceptance and a separate
  release authorization.

Do not begin these automatically.

---

## 13. Changed files (source)

- `bim_review_engine/bim_engine/constants.py` — OCR-corroborated chain basis.
- `bim_review_engine/bim_engine/config.py`, `cli.py` — qualification comparison
  flag.
- `bim_review_engine/bim_engine/ocr_engineering_evidence.py` — levels, chain
  binding, comparison admission, candidate spans, counts.
- `bim_review_engine/bim_engine/tagged_dimensions.py` — OCR-origin span/chain
  provenance; OCR-only chain admission; shared-edge origin evidence.
- `bim_review_engine/bim_engine/skill_dimension.py` — OCR observation basis,
  native-equivalent default, candidate wording.
- `bim_review_engine/bim_engine/native_dimension_comparison.py` — OCR
  observation admission, provenance, accounting, idempotent findings.
- `bim_review_engine/bim_engine/indexing.py`, `detection.py` — OCR-only numeric
  spans into the existing chain detector; comparison gating.
- `bim_review_engine/bim_engine/analysis_coverage.py` — comparison-admitted
  count and limitation.
- `bim_review_engine/bim_engine/review_contract.py`, `report_pdf.py`,
  `desktop/src/{i18n.ts,presentation_is.json,views/nidurstodur.ts}` — truthful
  OCR-assisted authority/provenance projection.
- `snapshots/phase5h/…`, `snapshots/phase5i/…` — logged hash re-baseline for
  `constants.py` only; frozen evaluation artifacts unchanged.
- New tests: `tests/_offline_core1r_fixture.py`, `tests/test_offline_core1r.py`;
  extended `tests/test_offline_core1_fixture.py` and
  `tests/test_offline_core1_real.py`.

---

## 14. Final status

**`OFFLINE CORE 1R PASSED — READY FOR INDEPENDENT VERIFICATION`**

The standalone source application now uses OCR-supplied numbers in a real
deterministic engineering comparison when — and only when — independent native
geometry, dimension terminations, scale and element identity corroborate them.
Matching values produce no finding; a contradictory value produces one
traceable advisory finding; insufficient evidence stays limited. This is ready
for targeted independent verification, not for release.

---

## 15. 1R-C correction note (2026-10-25)

This report is retained as the historical 1R implementation record. The
independent 1R adversarial review returned **PARTIAL** with confirmed defects
D-1–D-5. Do not read the 1R final status above as acceptance. The bounded
correction is recorded additively in
`PHASE51_OFFLINE_CORE1RC_2026-10-25.md` and changes:

- OCR chain candidates to a bare supported dimension number (no `S2`,
  `5000 mm`, class note, identifier or scale as a subject);
- native-only context for element mark/class/unit/scale plus per-component
  provenance and V2 isolation;
- corroborated-without-chain Level C to Level B;
- OCR-assisted finding producer/origin/class/staleness/PDF projection;
- real same-engine warm-cache proof and explicit OCR failure state;
- the OCR region terminology above (`content_no_text` vs
  `inspected_no_text`).

The 1R capability is preserved; it is not independently reviewed or released.
