# STAGE 3 FROZEN-COMMIT ACCEPTANCE REVIEW

**Bound to commit `f8de9c6e8142f9afac47c22cf15897606cfe8615`**
**Tree `2fed873e9dd6fa1c4530935051fb10cc65f5d2e8`**
**Tag `stage3-review-candidate-2026-10-23` (annotated object `a8a76bea7090443d6a53e0d015c01b575d45b56e`)**

---

## 1. Reviewer and independence classification

- **Role:** independent adversarial technical reviewer, read-only acceptance review.
- **Reviewer identity:** Kilo reviewer session (model `deepseek/deepseek-flash`). No human/organizational reviewer identity was supplied or used.
- **Implementation participation:** none. I did not implement Stage 1–3, did not edit source, documentation, Git history, tests, data, recovery checkpoints or release artifacts, and made no commits, tags, pushes or builds.
- **Independence under `AGENTS.md`:** this is a separate reviewing session with no implementation role and therefore satisfies the *technical* separation expected for an adversarial gate. It is **not** organizational approval. A separate AI session does not create the separate organizational sign-off required by the task and the repository’s release process.
- **Organizational sign-off:** **not obtained**.

All work was performed against the authoritative repository root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`. Production data, installed MAIN 0.7.8, accepted installer 0.7.9, DEMO21, recovery checkpoints and remote Git state were not modified.

---

## 2. Verified commit, tag and tree

Verified directly:

| Item | Verified value |
|---|---|
| `git rev-parse --show-toplevel` | authoritative repository root |
| `HEAD` | `f8de9c6e8142f9afac47c22cf15897606cfe8615` |
| Branch | `review/stage3-source-freeze-2026-10-23` (no upstream) |
| Commit tree | `2fed873e9dd6fa1c4530935051fb10cc65f5d2e8` |
| Tag object type | `tag` (annotated) |
| Tag object target | `f8de9c6e8142f9afac47c22cf15897606cfe8615` |
| Tag resolves to commit | `f8de9c6e8142f9afac47c22cf15897606cfe8615` |
| Parent | `000e95fad5bc1289e51670997dc23e2d4931547e` |
| Working tree | clean before and after review |

The review was not redirected to a later HEAD or working tree. No remote operation was performed; the manifest records no push and no remote tag.

**Checkpoint integrity (outside the repository):**

| Artifact | Observed SHA-256 | Matches manifest |
|---|---|---|
| `MANIFEST.sha256` | `991B624DC58AD0DEA6FEEBB4C81F6FD2CA03817F7C771DE5A2102C963E77994A` | yes |
| `working-tree-source.zip` | `1E2A22C9EF39D095DC9DAE920E2777924FBD2C90F4220E25667BC122E56F7270` | yes |
| `repo-head.bundle` | `36C0DEFBFAFFC479AA49FE36F47808FF93B67BB0E5F3372813A5C99DE35AA176` | yes |
| `STAGE3_REVIEW_MANIFEST.md` | `FC86F60ED69DBC0AD9188004CB65DFC4888CA897F288ABC67DF1A4ABD44A13DD` | yes |

`git bundle verify` reports the bundle is okay and records a complete history.

---

## 3. Source and model integrity

- `SCHEMA_VERSION = 17`, `INDEX_RULE_VERSION = "2.6.0"`, `VISUAL_SCHEMA_VERSION = "4.3.0"`.
- `ocr_experimental_enabled` and `ocr_fusion_enabled` both default to `False`.
- `QUALIFICATION_AUTHORIZED` is absent; the frozen build therefore fails closed for OCR.
- OCR modules contain no network transport imports; models are loaded only from explicit local paths.
- Vendored model hashes recomputed and matched exactly:

| Model | SHA-256 |
|---|---|
| `PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| `PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |

These match `ocr_models/manifest.json`, the checkpoint `MODEL_SHA256.txt`, `MODEL_LICENSES.md` and the commit.

I additionally verified the rebaselined Phase 5H registry entry: the committed `constants.py` SHA-256 is `401B38CF9E2C835B5E547C1F041FA8B3C5DA937E4CC14B13D8B1039D6F967E2E`, matching the registry.

---

## 4. Test commands and actual results

All commands were run against the frozen commit.

### Python engine — full suite

```powershell
cd bim_review_engine
python -m pytest tests -q
```

**2063 passed, 12 skipped in 899.96 s (0:14:59).**

This matches the earlier PHASE37 evidence of 2,063 passed / 12 skipped. The skips were not counted as passes; the four real-model skips were exercised separately in the OCR venv below.

### Python engine — focused closure group

```powershell
python -m pytest tests\test_stage3_closure_2026_10_23.py tests\test_stage3_remediation_2026_10_23.py tests\test_stage3_narrow_closure_2026_10_23.py tests\test_stage3_two_blocker_2026_10_23.py tests\test_stage3_snapshot_lifecycle_2026_10_23.py tests\test_migration.py tests\test_native_generalization.py tests\test_ocr_engine.py tests\test_ocr_fusion.py tests\test_ocr_integration.py tests\test_ocr_policy.py tests\test_ocr_qualification.py tests\test_ocr_remediation.py tests\test_ocr_storage.py tests\test_detection.py -q
```

**212 passed, 5 skipped in 54.89 s.**

The narrower A1/B1 group:

```powershell
python -m pytest tests\test_stage3_two_blocker_2026_10_23.py tests\test_stage3_narrow_closure_2026_10_23.py tests\test_stage3_snapshot_lifecycle_2026_10_23.py tests\test_migration.py -q
```

**55 passed in 22.26 s.**

### Real local OCR / qualification (network blocked)

```powershell
cd bim_review_engine
..\.venv-ocr\Scripts\python.exe -m pytest tests\test_ocr_stage3_real.py -q
..\.venv-ocr\Scripts\python.exe -m pytest tests\test_ocr_qualification.py -q
```

**Real OCR: 23 passed in 749.39 s (0:12:29), 0 skipped.**
**Qualification: 5 passed in 4.37 s.**

The real tests execute actual local RapidOCR/ONNX inference with the pinned models. Their `_index` path is wrapped in `block_python_network()`, which raises on any Python socket connect/DNS lookup. Model bytes are local and hash-verified.

### Desktop

| Command | Result |
|---|---|
| `npm run typecheck` | passed |
| `npm run test:layout` | 99/99 checks passed |
| `npm run test:analysis` | 5 states passed |
| `npm run test:analysis-copy` | 11 exact strings + 20 neutral labels passed |

### Rust/Tauri

```powershell
cd desktop/src-tauri
$env:PATH="C:\msys64\mingw64\bin;$env:PATH"
cargo test
```

**154 unit + 3 integration passed = 157 passed, 1 ignored.**

### Packaging safety contracts

All four scripts were executed: `workspace_paths.tests.ps1`, `release_publish.tests.ps1`, `qualification.tests.ps1`, `toolchain.tests.ps1`.

All scenarios passed. Exactly **two host-dependent skips** were observed:
1. release-publication symlink scenario — symlink creation not permitted on this host;
2. qualification historical-artifact scenario — no historical release artifact present.

No skipped scenario was reported as a pass.

---

## 5. Historical pass attribution result

**Result: PASS.**

Inspected production code in `analysis_coverage.py` and the genuine-v16 regression fixtures in `test_stage3_two_blocker_2026_10_23.py`.

For a v16 pass with no snapshot/pass marker, attribution now requires:

1. completed pass with parseable `started_at`/`completed_at`;
2. `started_at <= identity.created_at <= completed_at`;
3. no other pass window containing that time; missing/unparseable boundaries are treated as possible overlap;
4. the current pass recorded `resolved`;
5. source SHA-256 agreement when both sides carry one.

A v17 snapshot or explicit `coverage_pass_id` remains authoritative. Otherwise the page is reported as `stale_identity_pages` + `unresolved_pages`; no historical row is rewritten or deleted.

The regression suite passes, including the later-live-identity A1 reproduction, missing completion, missing identity timestamp, overlapping windows, migration preservation and failed same-run re-index.

I also ran independent negative probes against disposable v16→v17 databases:

| Probe | Observed result |
|---|---|
| Pass-row source hash differs from identity evidence hash | `selected=0`, `resolved=0`, `stale=1`, `partially_analyzed` |
| Another pass has an unparseable `started_at` | `selected=0`, `resolved=0`, `stale=1`, `partially_analyzed` |
| Identity created in a later pass window | not attributed to the earlier pass |

The historical-uncertainty path fails closed as required.

### Low-severity robustness observation (non-blocking)

A query with an **explicitly requested but nonexistent** `pass_id` falls back to the run-scoped legacy table and can report:

```text
status=fully_analyzed, pass_id=null, selected=1, resolved=1
```

It does not attribute the identity to any historical pass and the returned `pass_id` is `null`, making the fallback detectable. All current production callers use pass IDs read from `analysis_run_passes`; no external bridge/CLI command accepts a user-supplied pass ID. Recommendation: when a pass ID is supplied and pass history exists but that pass is absent, return `NOT_EVALUATED` or raise rather than falling back. This is not a Stage 3 blocker.

---

## 6. Persisted ambiguity / coverage result

**Result: PASS.**

`identity_status_from_evidence` is the single shared decision for native, fused and OCR paths. It evaluates explicit ambiguity and **admitted competing title-block hypotheses before `full_identifier`**. Only admitted `titleblock_label`/`titleblock_spatial` hypotheses count; unadmitted OCR noise cannot create a conflict.

The same decision is used by:

- native indexing (`indexing.py`) with downgrade of `fully_analyzed` for ambiguous/unresolved/insufficient applicable identities;
- OCR/fused interpretation (`ocr_integration.identity_status_for`);
- coverage projection (`analysis_coverage.build_coverage_summary`);
- persisted interpretation (`ocr_store.record_interpretation`), which downgrades fully analyzed pages for `ambiguous`, `unresolved` and `insufficient`.

Verified in the B1 regression: admitted native `A-101` + OCR `A-201` persists:

```text
analysis_run_pass_completeness: identity_status=ambiguous, page_status=partially_analyzed
analysis_run_completeness:      identity_status=ambiguous, page_status=partially_analyzed
drawing_identities:             full_identifier=A-101, titleblock_identifier=A-101
identity_coverage:              selected=1, resolved=0, ambiguous=1,
                                conflicting=1, competing_titleblock=1
coverage_status:                partially_analyzed
```

Native selection is retained; both admitted observations remain evidence; the competing value is not promoted to a graph key, reference target or finding. A title-block reference resolves only to self and is excluded from relationship edges.

My independent probe confirmed an `insufficient` applicable identity also downgrades to `partially_analyzed` (not only `unresolved`/`ambiguous`).

---

## 7. Native/OCR fusion and source-integrity verification

**Result: PASS for the exercised cases.**

- **Native authority:** fusion suppresses only same-text/same-location OCR duplicates; native text is never replaced. A native/OCR disagreement retains both observations. A native-backed candidate outranks an OCR-only candidate unless a filename match resolves the pool.
- **Distinct references:** dedupe is local to same text and position; repeated text at different positions is preserved.
- **Provenance:** OCR spans use synthetic block addresses above realistic native block numbers; OCR lines retain region, generation, model, render and confidence provenance. Fused references record OCR/fused methods and confidence.
- **Rotated/mixed content:** real local OCR tests pass for raster, mixed scanned/native, 90/180/270 rotated, 5° skewed, provenance and bbox mapping. The deskew-required case remains a measured limitation; the fallback branch is proven with a fake engine, not a real identity-requiring fixture.
- **Invalidated evidence:** observation retrieval requires an explicit `region_id`/`generation_id`/`analysis_run_id`; failed/superseded regions are excluded by default. A mid-page source change marks the current generation’s regions failed, clears the collected observations and prevents OCR-derived identity/references from being persisted as current.
- **Source snapshots:** source is resolved and SHA-256-verified before any durable OCR row; copied into a per-runtime snapshot whose hash is rechecked; rendering/inference reads only the snapshot. Runtime roots carry an ownership marker (kind, layout, random root id, PID, host, run id). Cleanup is marker-guarded, active-run preserving, symlink/junction refusing, entry/byte-bounded and disk-budget bounded. Snapshot hash/source markers are carried into pass coverage rows.

The real OCR suite’s honest limitation remains: in the `native A-101` / real OCR `A-201` fixture, the OCR competing value is retained in evidence but is not admitted as a scored title-block candidate in that geometry. The admitted-conflict projection is proven with the deterministic fused fixture, not that real fixture.

---

## 8. Existing engineering-system regression results

**Result: PASS on the executed suites; real-corpus behaviour NOT VERIFIED.**

Confirmed preserved:

- PyMuPDF text/vector extraction (`extraction.py` still imports `fitz`);
- Shapely/GEOS geometry (hard dependency, unchanged);
- dimension chains, view/scale evidence and engineering rules (unchanged files; full suite);
- drawing references, reconciliation and relationship graph (full suite);
- snapshots/crops, coordinate mapping and evidence anchors (full suite);
- deterministic detection, findings, review and reporting (full suite);
- V2 orchestration/evidence/visual paths (full suite);
- optional DeepSeek multimodal pathway and content-bound consent (unchanged; full suite, no live provider call);
- Stage 2 native generalisation and `INDEX_RULE_VERSION 2.6.0` (focused and full suites);
- OCR remains OFF by default and is not packaged; the bridge and Rust launcher strip ambient OCR environment flags.

The full 2,063-test suite is the strongest available regression evidence. The real 44-drawing corpus, dense A0 performance and installed GUI were not exercised and remain separately documented limitations.

---

## 9. Confirmed blockers

**None found.**

No confirmed correctness or security blocker was reproduced in:

- historical v16 pass attribution;
- persisted ambiguity/partial coverage;
- native/OCR authority and conflict retention;
- source-hash/snapshot/invalidated-evidence handling;
- pass/generation isolation;
- migration additivity;
- existing engine regression.

Two non-blocking findings are recorded:

1. **Documentation defect (release-gate correction):** `ARCHITECTURE.md` line 107 still says “Current schema version: **14**” and line 97 refers only to `_SCHEMA_V1_SQL … _SCHEMA_V14_SQL`, while `constants.SCHEMA_VERSION` is 17 and §19.4 correctly documents v15–v17. Runtime behaviour is unaffected, but the documentation gate should be corrected before any release.
2. **Low-severity API robustness edge:** the unknown-`pass_id` fallback described in §5. No production caller supplies an external pass ID; no historical row is misattributed.

---

## 10. Non-blocking limitations

- Real 44-drawing corpus: **NOT VERIFIED**.
- Dense A0 recognition/performance: **NOT VERIFIED**; not re-benchmarked in this review.
- Real deskew necessity: **NOT VERIFIED**; existing real fixture reads upright; fallback is fake-engine-proven.
- Real OCR competing-title-block admission in the specific mixed fixture: documented limitation; deterministic fused fixture is the proof.
- Historical v16 passes without snapshot/marker cannot be given retroactive certainty; they remain stale/unresolved when provenance is unprovable.
- Snapshot cleanup after a hard crash is deferred to the next OCR runtime start.
- V2 OCR job-layer pause/resume: not wired for OCR; remains a documented release blocker.
- Stage 6 installer packaging: OCR is not packaged; not started.
- Operator-facing identity-coverage display: the desktop UI labels were intentionally not changed in Stage 3; coverage is exposed through the bridge/CLI diagnostic payload (`analysis_coverage`, `coverage_status`, `overall_status`). Code comment explicitly states this scope.
- Documentation stale-version line noted above.

---

## 11. PASS / FAIL / NOT VERIFIED matrix

| Acceptance area | Classification | Evidence |
|---|---|---|
| Exact frozen commit/tag/tree | **PASS** | SHA/tree/tag resolution; clean tree |
| Source/checkpoint/model integrity | **PASS** | Hashes recomputed and matched |
| Historical v16 pass attribution | **PASS** | Code, A1 regressions, independent probes |
| Missing/overlapping/unparseable provenance | **PASS** | Fails closed to stale/unresolved |
| Persisted ambiguity and partial coverage | **PASS** | Pass/run rows and aggregate assertions |
| Pass-scoped coverage and snapshot isolation | **PASS** | Closure/narrow/two-blocker tests |
| Native authority / conflict retention | **PASS** | Fusion code and tests |
| Real rotated/mixed local OCR | **PASS (synthetic real OCR)** | 23 real tests, network blocked |
| Source snapshot/invalidation lifecycle | **PASS** | Lifecycle tests and code inspection |
| Analysis truthfulness dimensions | **PASS (engine level)** | Three-dimensional coverage model |
| Full Python regression | **PASS** | 2,063 passed, 12 skipped |
| Desktop contracts | **PASS** | Typecheck + contracts |
| Rust/Tauri | **PASS** | 157 passed, 1 ignored |
| Packaging safety | **PASS (2 host skips)** | All scenarios |
| Real 44-drawing corpus | **NOT VERIFIED** | Documented limitation |
| Dense A0 / real deskew necessity | **NOT VERIFIED** | Documented limitation |
| V2 OCR job-layer pause/resume | **NOT VERIFIED** | Documented release blocker |
| Stage 6 installer packaging | **NOT VERIFIED / not started** | Out of Stage 3 source scope |
| Organizational approval | **NOT OBTAINED** | No separate sign-off |
| Stage 4 authorization | **NOT GRANTED** | Policy forbids automatic start |

---

## 12. Organizational approval status

**Not obtained.**

This report is a technical acceptance review. It does not constitute a release certificate, organizational approval or independent human sign-off. The repository’s policy requires an independent adversarial review and an explicit release decision; the latter has not happened here.

---

## 13. May Stage 4 begin?

**No, not under the repository’s actual policy.**

The frozen Stage 3 source passes this technical review, but:

- `AGENTS.md` explicitly says “Do not begin Stage 4 automatically” and “Do not enable OCR in normal analysis, do not start Stage 4–7”;
- organizational sign-off is outstanding;
- OCR remains default OFF and is not packaged;
- the documented release blockers (real corpus/A0, V2 OCR job-layer pause/resume, Stage 6 packaging) remain open.

Stage 4 may begin only after an explicit operator decision following organizational acceptance. This review did not start it and does not authorize it.

---

**STAGE 3 FROZEN-COMMIT TECHNICAL REVIEW PASSED**