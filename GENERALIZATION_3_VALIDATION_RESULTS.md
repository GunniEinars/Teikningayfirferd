# GENERALIZATION-3 — VALIDATION RESULTS

**Date:** 2026-11-06
**Companion:** `GENERALIZATION_3_OCR_IDENTITY_ACCEPTANCE.md`
**Corpus:** `C:\Users\goe\Build\drawing-corpus\generalization-1` (originals immutable, stored once)
**Derived data:** `C:\Users\goe\Build\drawing-corpus\generalization-3` (outside Git)

This record separates **development/validation evidence** from **blind
qualification**. The four GENERALIZATION-1 validation families were inspected
during implementation; they are no longer blind. No untouched independent family
was acquired, so no blind-generalization claim is made.

---

## 1. Ground truth (independent of engine predictions)

Ground truth was read from the source title-block region, not derived from a
filename, a regex, or the engine's own prediction.

### 1.1 `case-157-85` (raster scan, six one-page PDFs)

| Source PDF | Printed drawing number (ground truth) | Source region | Final engine identity | Authority | Outcome |
|---|---|---|---|---|---|
| `157-85-1901-0001.pdf` | `85.01-101` | title block, number cell | — (candidate `85.01-1.01` not admitted) | unresolved | **abstained** |
| `157-85-1901-0002.pdf` | `85.01 1.02` | title block, `Teikn.nr.` + value | `85.01 1.02` | `ocr_supported` | **correct** |
| `157-85-1901-0003.pdf` | `85,01-1,03` | title block, `Teikn.nr.` + value | `85,01-1,03` | `ocr_supported` | **correct** |
| `157-85-1901-0004.pdf` | `85.01-1.04` | title block, `Teikn.nr.` + value | `85.01-1.04` | `ocr_supported` | **correct** |
| `157-85-1901-0005.pdf` | `85.01-1.05` | title block, `Teikn.nr.` + value | `85.01-1.05` | `ocr_supported` | **correct** |
| `157-85-1901-0006.pdf` | `85.01-106` | title block, `Teikn.nr.` + value | — (OCR read `85.01-106` correctly, but the diagonal cell was not associated) | unresolved | **abstained** |

The 600/1200 dpi source crops were used for the ground truth: `0001` prints
`85.01-101` (no decimal point in the tail), `0005` prints `85.01-1.05`, and
`0006` prints `85.01-106`.

### 1.2 `case-USK23050295` (mixed, broken native font encoding, two pages)

| Source page | Printed drawing number (ground truth) | Source region | Final engine identity | Authority | Outcome |
|---|---|---|---|---|---|
| page 1 | `(A+V)34-01` | upside-down title block, `NÚMER TEIKNINGAR` | `(A+V)34-01` | `ocr_supported` | **correct** |
| page 2 | `(A+V)34-02` | title block, `NÚMER TEIKNINGAR` | `(A+V)34-02` | `ocr_supported` | **correct** |

The broken native value on page 1 (`TE(AW)34-02`) was not used as authority.
The clean OCR value `(A+V)34-01` and the native project-number field `0533`
were preserved as separate evidence.

---

## 2. Stage-level baseline and final outcomes

For each page the stages were separated:

1. native text usable;
2. native text present but corrupt/untrustworthy;
3. no native text;
4. OCR text recognized correctly;
5. OCR text recognized but not associated with a title-block field;
6. field association succeeds but printed authority insufficient;
7. identity ambiguous;
8. identity correctly established.

### 2.1 Baseline (before this slice)

- `case-157-85`: no native text; OCR ran (baseline OCR path) but no identity was
  established. 0/6.
- `case-USK23050295`: native text existed and was decoded, but the drawing-number
  value was corrupt; 0/2.

### 2.2 Final

| Family | Pages | Correct identities | Wrong authoritative | Unresolved/abstained | Correct rate |
|---|---:|---:|---:|---:|---:|
| `case-157-85` | 6 | 4 | 0 | 2 | 66.7% |
| `case-USK23050295` | 2 | 2 | 0 | 0 | 100% |
| **Total** | **8** | **6** | **0** | **2** | **75.0%** |

- Correctly recovered printed identities: **6**
- Incorrect authoritative identities: **0**
- Unresolved identities: **2**
  - `0001`: OCR read `85.01-1.01` (wrong); the value was not admitted.
  - `0006`: OCR read `85.01-106` (correct); the diagonal cell was not
    associated, so the identity stayed unresolved.
- Correct drawing/sheet/revision distinction: the recovered values preserve the
  printed sheet suffix; no revision was invented. The two abstentions were not
  forced into a revision or duplicate.
- False duplicate findings: **0**.
- Cross-page identity consistency: `case-USK23050295` recovered the two distinct
  printed suffixes `-01` and `-02`; `case-157-85` recovered four distinct sheet
  suffixes and did not merge them.
- Native versus OCR contribution: 6 OCR-supported, 0 native, 0 fused.
- New downstream comparisons: **0**. No comparison admission was added.
- New downstream findings: **1 advisory R-H1 inquiry** on `case-157-85`
  (`drawing_set_consistency`, severity `inquiry`) because the recovered sheets
  use visibly different printed number formats. It is not a confirmed physical
  discrepancy and not a geometry comparison. `case-USK23050295`: 0 findings.
- Authority breakdown (`case-157-85`): 4 `ocr_supported`, 2 `unresolved`;
  `case-USK23050295`: 2 `ocr_supported`.
- Unexpected regressions: 0 in the measured sample; the change only adds
  field-context grammar and identity authority.

---

## 3. Authority and abstention evidence

For every admitted OCR identity, the persisted evidence contains:

- the recognised label (`N�MER TEIKNINGAR`, `Teikn.nr.`, …);
- the OCR value and its bounding box;
- the value slot (`below`, `below_overlap`, `page_frame_below`, …);
- the OCR confidence;
- the six qualification checks;
- the authority (`ocr_supported`) and authority reason.

Example (`case-USK23050295` page 1):

```json
{
  "identifier_authority": "ocr_supported",
  "identifier_authority_reason": "labelled title-block OCR value with unique admitted field context",
  "ocr_identity_qualification": {
    "status": "qualified",
    "checks": {
      "labelled_field": true,
      "single_admitted_candidate": true,
      "no_reported_ambiguity": true,
      "ocr_confidence": 0.9986,
      "ocr_confidence_ok": true,
      "field_context": true,
      "standalone_value": true,
      "label_text_reliable": true,
      "label_value_slot": "page_frame_below"
    }
  }
}
```

The two abstentions are also explicit: the raw OCR candidate is retained in
`titleblock_identifier`/`identifier_hypotheses`, `full_identifier` is `null`, and
coverage reports `ambiguous`/`unresolved` rather than a guessed sheet identity.

---

## 4. Runtime and peak memory

Measured by the production bridge on the isolated corpus copies.

| Run | Pages | Index wall time (includes OCR) | Notes |
|---|---:|---:|---|
| Baseline OCR `case-157-85` | 6 | 612.5 s | single-quarter-turn OCR, no identity consensus |
| Final OCR `case-157-85` | 6 | 808.1 s | four-quarter-turn title-block consensus + expanded title-block crop (+31.9% index wall time) |
| Final OCR `case-USK23050295` | 2 | 19.9-36.6 s | includes OCR and title-block consensus; cache/warm variance |

The four-quarter-turn title-block consensus is the main new OCR cost. It is
bounded to title-block regions; body tiles still use the existing rotation
policy and cache. The expanded title-block crop reduced repeated full-page work
because the title-block read is now complete in one bounded crop.

The pipeline runner's reported peak working set is the bridge shell, not the
in-process ONNX working set; it is not represented here as a precise OCR peak.
During the isolated real-OCR file the process working set reached about
0.8-0.97 GB (RapidOCR/ONNX Runtime) before the pre-existing timeout. That is a
real observation but not a corpus-run peak. This is a measurement limitation.

---

## 5. Cross-project PDF viewer regression

The correction is covered by `desktop/scripts/evidence_context_test.mjs` and a
source contract check:

- an old project's in-flight pane load cannot become current after a project
  switch;
- a same-project re-analysis (new run id) is a new generation;
- a selection change inside one run does not invalidate the loaded document;
- explicit teardown invalidates every outstanding await;
- the review view scopes by `projectId` + `runId` and re-checks the generation
  after every awaited pane operation;
- the old project-only `panesProjectId` state is gone.

`npm run test:evidence-context` passes. The actual native Tauri/WebView2
application was **not** launched in this session, so the rendered-app viewer
claim is **NOT VERIFIED**. No installed 0.9.5 data was touched.

---

## 6. Benchmark regressions

- Focused Python identity/OCR/rules/phase-5H/5I tests pass.
- The isolated per-file suite was stopped at the pre-existing
  `test_ocr_stage3_real.py` (900 s timeout; the killed child did not release its
  capture pipe). 64 files completed before the stop; the partial record is
  `snapshots/generalization_3/suite-isolated.json`. This is **not** a full-suite
  pass. The single-process suite was not run. The pre-existing
  `run_liveness.py: socket` audit failure is unchanged and is not caused by this
  slice. The two version-expectation files were updated and re-run after the
  suite; both pass.
- The 44-sheet reference collection source was not available in this
  environment. The 44-sheet rerun is **NOT VERIFIED**; no comparison or finding
  count from that family is claimed.
- No comparator, chain admission, scale, subject-binding, provider, OCR model,
  schema or installed-data change was made. `INDEX_RULE_VERSION` 2.8.0 and
  `RULE_SET_VERSION` 3.2.0 intentionally re-queue existing indexes.

---

## 7. Limitations

1. **Not blind.** The measured families were inspected during implementation.
   No untouched family was available; no blind generalisation claim is made.
2. **Small sample.** 8 pages / 2 families. Precision/recall are not population
   estimates.
3. **OCR digit ambiguity.** The source prints `85.01-101`; the production crop
   read `85.01-1.01` at the selected quarter turn. The authority policy abstained.
4. **Diagonal title-block cell association.** On `0006` the OCR read the correct
   `85.01-106`, but the label/value cells are diagonally offset and the current
   slot model did not associate them. This is a field-association limitation, not
   an OCR recognition failure.
5. **Runtime.** Four-quarter-turn title-block OCR is materially slower than a
   single-pass OCR. It is bounded and cached, but the OCR page budget remains the
   operational constraint.
6. **Viewer.** The native installed/source Tauri/WebView2 viewer exercise is not
   verified in this session.
7. **44-sheet reference.** Unavailable; not rerun.

---

## 8. Highest-impact next obstacle

Not another identifier grammar. The next constraint is **general-purpose
engineering subject binding and scale qualification**: locating a printed
dimension's real subject across unfamiliar views/sheets and proving the scale
that makes cross-sheet comparison legitimate. OCR identity recovery is
documentary evidence and must not be presented as engineering comparison
capability.
