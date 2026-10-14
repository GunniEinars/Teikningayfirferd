# PHASE 5F — Controlled Vision Qualification & Pilot Readiness

Engine: `Teikningayfirferð` (BIM drawing-analysis engine).
Target model for the pending vision qualification: **DeepSeek V4.1 Flash**
(`deepseek-flash`).
Status of live model execution in this phase: **NOT EXECUTED** — no fresh live
DeepSeek request was made. The plan is prepared and gated (Checkpoint E).

> Honesty statement. Nothing in this document is an independent engineering
> certification. "Deterministic" results are measured against a **synthetic**
> corpus. "AI-assisted" results are **pending**. The synthetic PDF report and its
> rendered pages are preserved as inspection artifacts. The OS-native save dialog
> remains **pending genuine user verification**. No real project drawing was used
> for any model-facing fixture.

---

## A. Frozen product baseline (CHECKPOINT A)

Re-verified by running the suites and inspecting artifacts on this machine.

| Item | Phase 5E claimed | Re-verified in 5F | Evidence |
|------|------------------|-------------------|----------|
| Python tests | 589 passed, 2 skipped | **589 passed, 2 skipped** (72.3 s) | `python -m pytest -q` |
| Rust tests | 36 passed | **36 passed** (33 unit + 3 integration, 0 failed) | `cargo test --features custom-protocol` |
| TypeScript | clean | **0 errors** | `npx tsc --noEmit` |
| Frontend build | clean | **clean** | `npm run build` (vite 8.3.4, 38 modules) |
| GNU release build | working | **artifact present + launches** | `bim-teikningar.exe` (7,338,496 B) + `WebView2Loader.dll` (160,880 B); window title `Teikningayfirferð — Yfirferð teikninga`, Responding = True |
| Deterministic benchmark | 24 cases | **24 cases** | `bim_engine.qualification.run_qualification()` |
| PDF reporting | valid Icelandic | **11 valid Icelandic pages** | `snapshots/phase5e/phase5e-synthetic-report.pdf` (SHA-256 matches its JSON) |
| Historical v7 databases | read-only | **read-only, schema v7** | 5 production DBs, `mode=ro`, `integrity_check=ok`, `foreign_key_check` empty, no `review_events` table |
| Review history + visual resume | functional | **test-verified** | `test_phase5b31_visual_resume.py`, `test_phase5d_report.py` pass |

Notes.
- The Cargo target directory is redirected out-of-tree to `C:\Users\<user>\Build\bim-target`
  via `.cargo/config.toml` because the workspace path is non-ASCII. This is
  expected; the release artifact is real and launches.
- No baseline discrepancy required a refactor. Every claimed number reproduced.

---

## B. Independent synthetic PDF-report inspection (CHECKPOINT B)

Artifact: `snapshots/phase5e/phase5e-synthetic-report.pdf` (128,266 B;
SHA-256 matches `phase5e-synthetic-report.json`). Rendered pages were preserved
under `snapshots/phase5e/pages/` and inspected programmatically with PyMuPDF and
visually by reading rendered pages (those rendered pages were removed during
repository sanitization). **Not regenerated** (no demonstrated defect required it).

| Check | Result |
|-------|--------|
| All pages render | PASS — 11/11 |
| Page numbering accurate | PASS — `Síða N af 11` on every page, N = 1…11, no anomalies |
| Icelandic text readable | PASS — 17 distinct non-ASCII Latin letters incl. `Ð Þ Æ Ö` |
| Evidence highlights ↔ source | PASS (with note) — red anchor boxes over the source/target drawing-number regions |
| Review statuses/notes ↔ persisted data | PASS (with limitation, below) |
| Overlapping labels / clipped content | PASS — none observed on the sampled pages |
| Blank pages | PASS — none |
| Confidential data / credentials | PASS — no key/token/secret patterns found |

Inspection observations (honest limitations, not defects):
1. **Reproducibility gap.** The script that seeded this synthetic report is not
   present in the repository; only the artifact and its JSON metadata are. The
   artifact was therefore inspected as-is and not reproduced.
2. **Environment-identifying text.** The metadata table embeds the local source
   path (`C:\Users\<user>\Build\...`) in the *Heimildamappa* row. This is a local
   filesystem path, **not** a credential, but it identifies the authoring
   machine — worth scrubbing before the report is shared outside this machine.
3. **Target-crop semantics.** For the two-target finding, both evidence crops are
   distinct regions of the single source sheet, but whether the target-side crop
   semantically corresponds to the *target* reference could not be independently
   confirmed from the image alone (see gap 1).

Acceptance: the report is correct, legible and safe to keep as an inspection
artifact. The OS-native save dialog was **not** exercised in front of a person:
**PENDING**.

---

## C. Frozen DeepSeek vision-qualification dataset (CHECKPOINT C)

New, clearly separated dataset — **not** a competing analysis engine. It reuses
the existing harness end-to-end.

- Module: `bim_review_engine/bim_engine/vision_qualification.py`
  (`VISION_QUALIFICATION_ID = "phase5f-vision-qualification"`,
  `VERSION = "1.0.0"`).
- Reuses `bim_engine.benchmark` (request → validation → scoring + leak guard),
  `bim_engine.visual_schema` (production prompts/validators) and the
  `benchmark_fixtures` rendering conventions. No new provider, no new pipeline.
- **16 frozen fixtures** (project prefix `77031`), all synthetic and
  non-confidential, covering all **ten** required categories:

  | Category | Fixtures |
  |----------|----------|
  | Plan/section reference relationships | `vq01`, `vq02` |
  | Structural/construction detail drawings | `vq03`, `vq04` |
  | Dimension contradictions | `vq05` |
  | Equivalent dimensions in different units | `vq06` |
  | Correct + incorrect elevation relationships | `vq07`, `vq08` |
  | Repeated section identifiers | `vq09`, `vq10` |
  | Unrelated structural elements | `vq11` |
  | Drawing revision differences | `vq12` |
  | Ambiguous / low-resolution annotations | `vq13`, `vq14` |
  | Clean negatives without contradictions | `vq15`, `vq16` |

- **Ground truth is separate from model inputs.** Expected outcomes live in
  `BenchmarkCase.expected` and are exposed only through `ground_truth()`; the
  model-facing stream is `model_inputs()` (prompts + image labels, no answers).
- **Leak guard fails closed.** `bim_engine.benchmark.audit_case_no_leak` runs on
  every fixture before any request; a probe that embeds its answer in the prompt
  is rejected (tested).
- Rendered inspection fixtures and the answer-bearing manifest are frozen under
  `snapshots/phase5f/` (see below).

Frozen artifacts written by `tools/generate_phase5f_vision_fixtures.py`:

```
snapshots/phase5f/phase5f-vision-qualification.json   (manifest + plan + metrics)
snapshots/phase5f/fixtures/<case_id>__<n>.png         (25 rendered sheets)
snapshots/phase5f/phase5f-deterministic-results.json  (Checkpoint D)
snapshots/phase5f/PHASE5F_USER_EVALUATION.md          (Checkpoint F)
```

---

## D. Quality metrics — deterministic vs pending AI-assisted (CHECKPOINT D)

### D1. Deterministic (measured now)

Source: `bim_engine.qualification.run_qualification()` →
`snapshots/phase5f/phase5f-deterministic-results.json`.

| Metric | Denominator | Result |
|--------|-------------|--------|
| Cases | 24 | 19 `pass`, **5 `abstained`** (model-only) |
| Precision | deterministic capabilities | **1.00** |
| Recall | deterministic capabilities | **1.00** |
| False positives | 24 | **0** |
| False negatives | 24 | **0** |
| Task failures | 24 | **0** |
| Processing coverage | 24 | **1.00** |

Abstained = the five capabilities the engine **honestly declines** without a
vision model: `dimension_extraction`, `equivalent_unit_values`,
`incompatible_datum_comparison`, `comparable_pair_classification`,
`unsupported_ai_claims`.

**Confidence limitation.** This is a 24-case *synthetic* corpus. A perfect
precision/recall here is **not** a real-world engineering-accuracy claim and must
not be extrapolated to 100% on real drawings.

### D2. AI-assisted (pending — not executed)

No live DeepSeek call was made. The twelve required measures are defined in
`vision_qualification.py` (`VISION_METRICS`) and will be filled from
`benchmark.run_benchmark` on the frozen fixtures. All remain **PENDING**:

| # | Measure | Source | Status |
|---|---------|--------|--------|
| 1 | Correct drawing identifiers | `_score_marker` | PENDING |
| 2 | Correct reference relationships | `_score_marker` | PENDING |
| 3 | Correct dimension extraction | structured extraction | PENDING |
| 4 | Comparable-pair classification | `_score_comparison` | PENDING |
| 5 | Verified contradiction detection | `false_negative` on planted cases | PENDING |
| 6 | Equivalent-units handling | `equivalent_units` category | PENDING |
| 7 | False positives / negatives | `false_positive` / `false_negative` | PENDING |
| 8 | Evidence-location accuracy | provenance + region checks | PENDING |
| 9 | Unsupported model claims | fabricated identifiers | PENDING |
| 10 | Honest uncertainty / abstention | `insufficient_evidence` / `unable_to_evaluate` | PENDING |
| 11 | Incomplete tasks / coverage | `requests` vs 16 | PENDING |
| 12 | Duration + request count | `report.duration_s` / `report.requests` | PENDING |

Deterministic (developer-reviewed, synthetic) historical candidate findings are
**not** independently confirmed engineering errors and are not counted as such.

---

## E. Proposed bounded live DeepSeek qualification (CHECKPOINT E)

Prepared as pure data (`vision_qualification_plan()`) and an opt-in test
(`tests/test_phase5f_live_vision_qualification.py`, **skipped by default**).
**No request is made in Phase 5F.**

| Parameter | Value |
|-----------|-------|
| Model | DeepSeek V4.1 Flash (`deepseek-flash`) |
| Frozen fixtures | 16 |
| Max API requests | 16 (one per fixture) |
| Max permitted expenditure | **USD 1.00** (upper bound; estimate-backed) |
| Budget expansion | **forbidden** without new explicit user authorization |
| Task categories | the ten vision categories (plan/section, detail, dimension contradiction, equivalent units, elevation, repeated section, unrelated elements, revision, ambiguous/low-res, clean negative) |
| Ground-truth method | `benchmark.run_benchmark` scoring vs frozen `expected`; never prompted |
| Stop conditions | request cap; cost ceiling; 2 consecutive transport errors; schema-invalid on more than half of completed requests |
| Confidentiality | all inputs synthetic; no real drawings; no credentials |
| Authorization | requires `BIM_LIVE_VISION_QUALIFICATION=1` **and** a configured `DEEPSEEK_API_KEY` |

---

## F. Practical user-evaluation procedure (CHECKPOINT F)

Full procedure: `snapshots/phase5f/PHASE5F_USER_EVALUATION.md`.

Compact workflow an engineering user runs on one Windows computer:

1. Launch the app; confirm Python + engine in Settings.
2. (If using assisted features) enter the AI key and run the connection test.
3. Register a non-confidential project folder → record time.
4. Create/confirm AI-assisted metadata → record time.
5. Run analysis → record duration.
6. Review findings → count findings, record per-finding review time and rejections.
7. Generate + inspect a PDF report → record time and save-dialog behaviour.

**All timings and counts are PENDING.** No timing is invented. The save dialog is
a human-verified item and stays PENDING until exercised in front of a person.

---

## G. Limited second-computer test readiness (CHECKPOINT G)

Verified requirements vs environment assumptions for one controlled run on a
second Windows machine:

| Requirement | Status | Detail |
|-------------|--------|--------|
| `bim-teikningar.exe` + `WebView2Loader.dll` | VERIFIED present | both files in the release folder |
| Python interpreter | VERIFIED resolution order | `BIM_PYTHON` → `python`/`python3` on PATH → `%LOCALAPPDATA%\Programs\Python\Python{313,312,311,310}` |
| PyMuPDF | ASSUMPTION | must be `pip install`-ed into that interpreter; not bundled |
| Bridge script location | **BLOCKER** | `resolve_script()` uses the compile-time `CARGO_MANIFEST_DIR`; on another machine set `BIM_BRIDGE_SCRIPT` (or rebuild on that path) |
| Engine file location | **BLOCKER** | `default_engine_data_dir()` also bakes the compile-time path; set `BIM_ENGINE_DIR`/Settings `engine_dir` (or rebuild) |
| User-scoped DPAPI credentials | VERIFIED design | `%USERPROFILE%\.teikningayfirferd\credentials\deepseek_api_key.dpapi`, `CryptProtectData`, per-user |
| First-run AI-key entry + connection test | VERIFIED present | Settings → `save_ai_key` / `test_ai_connection` |
| Local project storage | VERIFIED design | `%USERPROFILE%\.teikningayfirferd` (registry, settings, engine DBs) |
| Permissions / restricted accounts | ASSUMPTION | account needs a writable user profile; child processes run `CREATE_NO_WINDOW` |
| Clear Icelandic first-launch errors | VERIFIED in code | e.g. `Python-túlkur fannst ekki.`, `Python-brú fannst ekki á <path>` |

**The existing executable is NOT multi-machine self-contained.** Its bridge and
engine-data paths are baked at compile time to this machine's repository path.
The smallest reliable second-computer path is: copy `bim-teikningar.exe` +
`WebView2Loader.dll`, install Python + PyMuPDF, and provide `BIM_BRIDGE_SCRIPT`
and `BIM_ENGINE_DIR` (or rebuild on the target path). No installer/portable
package is built here (not authorized).

---

## H. Actual blockers and required fixes (CHECKPOINT H)

| # | Blocker | Severity | Affects | Required fix |
|---|---------|----------|---------|--------------|
| 1 | Bridge + engine-data absolute paths baked at compile time | Deployment | second computer only | set `BIM_BRIDGE_SCRIPT`/`BIM_ENGINE_DIR`, or rebuild on the target path |
| 2 | PyMuPDF not bundled | Deployment | second computer only | `pip install PyMuPDF` in the target interpreter |
| 3 | Synthetic report generator not in repo | Reproducibility | report regeneration | commit the generator (optional) |
| 4 | Report embeds local source path | Privacy (minor) | external sharing | scrub `Heimildamappa` before sharing |
| 5 | OS-native save dialog | Verification | user workflow | human verification (PENDING) |

No blocker affects **engineering correctness, evidence accuracy, credential
security, database integrity, review-history preservation, or report
correctness** on the current machine. No production code path was changed in
Phase 5F (Checkpoint H: nothing material to fix).

---

## I. Regression results (CHECKPOINT H)

- **Python:** `python -m pytest -q` → **599 passed, 3 skipped** (2 pre-existing +
  1 new opt-in live skip). The 10 new tests are
  `tests/test_phase5f_vision_qualification.py` (all pass,
  `tests/test_phase5f_live_vision_qualification.py` skipped by design).
- **Rust:** unchanged — 36 passed (33 + 3).
- **TypeScript / frontend:** unchanged — 0 errors, clean build.
- **Production code changes:** none. Phase 5F added only a new qualification
  module, its tests, a fixture generator, and snapshot artifacts. GNU target,
  DeepSeek model id, UI architecture and existing project data are untouched.
- **Offline harness proof:** the frozen vision dataset scores a ground-truth
  responder 16/16 correct (0 FP/FN) and detects a deliberately wrong responder
  (13 false positives, 7 false negatives).

---

## J. Recommendation

**Proceed with the controlled live DeepSeek quality test** (Checkpoint E), once
the user explicitly authorizes the run and the ≤ USD 1.00 / ≤ 16-request bound.
The fixtures, ground truth, leak guard, scoring path and stop conditions are
ready, so this is the smallest step that produces real AI-assisted evidence.

Separately, before any *second-computer* test, resolve blocker **H-1** (baked-in
bridge/engine paths) and **H-2** (PyMuPDF), and obtain genuine human verification
of the save dialog (**H-5**).

Do not treat the deterministic 1.00/1.00 as engineering accuracy, and do not
promote any PENDING item to "passed" without observing it.

### Final classification

**PHASE 5F ACCEPTED — QUALIFICATION PLAN AND PRODUCT BASELINE READY**

(Baseline reproduced; synthetic report inspected and preserved; frozen vision
dataset built with separated ground truth and a fail-closed leak guard;
deterministic results recorded; bounded live plan prepared but not executed; all
unobserved items honestly left PENDING; second-computer deployment blockers
enumerated for a future authorized step.)
