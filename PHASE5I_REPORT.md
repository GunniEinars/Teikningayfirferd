# PHASE 5I — Independent Quality Gate & Pre-Pilot Stabilization

Engine: `Teikningayfirferð` (BIM drawing-analysis engine).
Model (unchanged): **DeepSeek V4.1 Flash** (`deepseek-flash`).
Live model execution in this phase: **NOT EXECUTED — zero HTTP calls.**

> Honesty statement. This is an offline, deterministic quality-gate phase. No live
> accuracy claim is made. The frozen Phase 5G 11/16 result and every Phase 5F/5G/5H
> artifact are referenced by hash only and were never rewritten. The offline
> figures below measure the **validation → qualification → persistence chain** and
> the independent holdout dataset — not a fresh model run. This is engineering
> self-assessment, not an independent certification.

---

## A. Phase 5H baseline and source integrity

**Source baseline (Checkpoint A).** The workspace was not a Git repository. A safe
local baseline was created:

- `git init` at the project root; **no remote** configured, nothing pushed.
- Baseline commit: **`4f6fd7a`** — *"Phase 5I baseline: recoverable source snapshot"*
  (243 files: engine, tests, tools, desktop shell, reports, frozen JSON artifacts,
  synthetic fixture images).
- **Excluded** via `.gitignore` (verified absent from the staged tree): the
  confidential `Drawings (images and pdf)/` collection (`*.pdf`), the project
  SQLite databases (`*.sqlite3*`), DPAPI/API credentials (`.env`, `*.key`,
  `*.pem`), generated engine data (`bim_review_engine/data/`), build outputs
  (`node_modules/`, `dist/`, `**/target/`), archives (`*.zip`) and Agent Manager
  state.
- The staged tree was scanned and contains **no** `Drawings/`, `/data/`,
  `node_modules`, `/target/`, `.env`, `.sqlite3`, `.zip` or `agent-manager` entries.

**Frozen-artifact protection (immutability guard).** `snapshots/phase5h/phase5h-baseline-manifest.json`
records the SHA-256 of the frozen artifacts. Re-verified at the start of Phase 5I —
**all 4 frozen artifacts matched**:

| Frozen artifact | SHA-256 (prefix) | Status |
|---|---|---|
| `snapshots/phase5g/phase5g-live-vision.json` | `264c399e76d2…` | intact |
| `snapshots/phase5g/phase5g-preflight.json` | `ed152e4dbdbf…` | intact |
| `snapshots/phase5f/phase5f-vision-qualification.json` | `b110fb852e62…` | intact |
| `snapshots/phase5f/phase5f-deterministic-results.json` | `5675c7647e2f…` | intact |

A new guard (`tests/test_phase5i_frozen_artifacts.py`) now **fails closed** if any
frozen 5F/5G/5H artifact *or* any Phase 5H production/test file is modified after
the baseline. It was verified that **all 10 Phase 5H changed-code hashes are
unchanged** (0 mismatches). The Phase 5G 11/16 result is untouched and is still
quoted only as a frozen reference.

---

## B. Adversarial review of contextual validation

Reviewed the actual implementation of `classify_reference_identifier` and
`verify_identifier_evidence` (`bim_engine/visual_schema.py`), the classification
constants, the short-label path, and the relationship gate in
`qualify_potential` (`bim_engine/visual_discovery.py`), including the production
caller `VisualController._materialize_discovery`.

Findings (proven by direct probes and the existing 27 Phase 5H tests, all passing):

- **Ordering is fail-safe.** A value matching the drawing-number grammar is
  classified `drawing_identifier` *first*, so a real drawing number can never be
  reclassified as a scale/view title/project number: `…-2-10-E01` and a
  `…-…-REV2` variant both classify as drawing identifiers.
- **Legitimate short identifiers are preserved.** `E01`, `S02`, `001`, `B12`,
  `D`, `1` classify as `section_marker` and are **not** rejected by the contextual
  path — they remain governed by the existing short-label corroboration rule.
- **Project-specific full identifiers are preserved.** An unknown full number is
  retained as `unverified_target_reference` (a possible external reference), not
  rejected.
- **Unsupported contextual values are refused.** `GRUNNMYND1:50`, `1:50`,
  `GRUNNMYND`, `SNID 3` → `scale_label`/`view_title` →
  `contextual_label_not_reference`; `77031` (leading group of a known
  identifier) → `project_number` → refused; `DET01`/`DET 01` → `body_annotation` →
  provisional unless the manifest or native source text corroborates it.
- **No model prose counts as corroboration** — only the manifest/reference graph
  or extracted native text.
- **The project number is derived, not hard-coded** (`ValidationContext.project_number_like`),
  so a different project format is handled without editing code.

**Key non-negotiable verified:** a valid *unresolved* reference still produces a
candidate finding. A full missing number (`looks_like_drawing_number`) materialises;
a short target grounded by the reference graph (`target_known`) or by native text
(`source_corroborated`) materialises; and the persisted path was proven end-to-end
(a genuine missing reference produced exactly **1** persisted, human-review-required
finding through the controller + database).

**Adversarial limitation recorded.** A *genuine short unresolved* reference with
**no** graph grounding and **no** native-text corroboration is deliberately held
back as provisional (not promoted). This is the intended fail-safe for
short-numbering projects; the holdout tests the preservation route (grounded /
corroborated) explicitly.

**Fewer findings ≠ higher accuracy.** The independent evaluation below shows the
old logic produced *more* findings (8) than the new logic (3), but 5 of the old
findings were false positives while recall stayed identical — precision rose from
0.375 to 1.0 without suppressing any genuine discrepancy.

---

## C. Frozen independent holdout dataset (Checkpoint C)

New module `bim_engine/vision_qualification_holdout.py`
(`phase5i-independent-holdout`, version **1.0.0**). It changes nothing in the
Phase 5F v1 (`1.0.0`) or Phase 5H v2 (`2.0.0`) datasets (both asserted unchanged).

- **9 synthetic fixtures**, a **different project prefix (`40881`)** and different
  labels than both the four Phase 5G failures and the v2 dataset; provenance marks
  each as `used_to_design_safeguards: false`.
- Expected answers, source values and evidence locations are recorded **before**
  any run and live only in `BenchmarkCase.expected`; `model_inputs()` excludes
  ground truth and `audit_all()` fails closed on any leak.
- Fixtures are **frozen and hashed** (SHA-256 of every rendered PNG) in
  `snapshots/phase5i/holdout-manifest.json`.

Content coverage (all confirmed present):

| Requirement | Fixture |
|---|---|
| Legitimate **short** identifier | `ho_short_reference_t04` (`T04`) |
| Full project-specific identifier | `ho_full_reference_section` (`40881-KR-101-30000-2-20-T04`) |
| Title-block text resembling a reference | `ho_titleblock_lookalike_clean` |
| Genuine missing drawing reference | `ho_genuine_missing_detail` |
| Clean sheet, ordinary section markers | `ho_clean_section_markers` |
| Controlled comparable dimensions | `ho_dimension_consistent_same_element`, `ho_dimension_contradiction_same_element` |
| Non-comparable dimensions | `ho_dimension_noncomparable_elements` |
| Ambiguous relationship | `ho_ambiguous_callout_relationship` |

---

## D. Raw output vs. final system output (Checkpoint D)

Two independent offline evaluations (`bim_engine/phase5i_evaluation.py`, results in
`snapshots/phase5i/phase5i-evaluation.json`).

### D.1 Safeguard containment on raw vs. final — old vs. new on the *same* payloads

8 payloads (5 unsupported raw errors, 3 genuine positives) run through the
production `validate_discovery` + `qualify_potential`; the pre-Phase-5H behaviour is
reproduced by `legacy_*` **on the identical raw bytes** (a documented
reconstruction of the removed logic, not historical code).

| Stage | New system | Legacy reconstruction |
|---|---|---|
| Raw error claims | 5 | 5 |
| Rejected by **validation** | 2 | 0 |
| Rejected by **qualification** | 3 | 0 |
| Preserved as **provisional** (unverified ref, not promoted) | 1 | 0 |
| **Errors reaching final findings** | **0** | **5** |
| Genuine discrepancies **preserved** | **3** | 3 |
| Genuine discrepancies **suppressed** | **0** | 0 |
| Coverage (expected vs. processed) | 8/8 = 1.0 | 8/8 = 1.0 |
| Precision (final) | **1.0** (3/3) | 0.375 (3/8) |
| Recall (final) | **1.0** (3/3) | 1.0 (3/3) |

Every case is labelled raw-error / rejected-by-validation / rejected-by-qualification
/ provisional / reaching-final / genuine-preserved / genuine-suppressed with actual
denominators. The legacy baseline is a **limited approximation** of the pre-5H
behaviour (it models the missing relationship-target grounding gate and the
contextual-classification refusal on the *same* raw payloads; it is not a run of
historical code), and its false-positive count derives from the grounding gate
Phase 5H actually added.

### D.2 Independent holdout through the real benchmark harness

| Responder | Cases | Correct | FP | FN | Uncertain | Schema-valid |
|---|---|---|---|---|---|---|
| Ground-truth responder | 9 | **9/9** | 0 | 0 | 0 | 9 |
| Adversarial responder | 9 | 0/9 | **8** | **5** | 0 | 9 |

Per-case dispositions are recorded in `phase5i-evaluation.json`
(`perfect_cases`, `flawed_cases`). This proves the harness scores correct output as
correct and classifies adversarial raw errors as raw model errors.

**Boundary.** These are offline scripted/adversarial responders plus a
reconstruction — **not** a live model run. No live accuracy claim is made.

### D.3 Post-review corrections (adversarial quality-gate review)

An independent review of the working-tree changes found no critical issues but
several correctness/methodology gaps; the following WARNING-level items (plus three
scoped suggestions) were corrected, each with a regression test:

1. **Truncated-response classification.** A truncated response is never parsed, so
   `schema_valid` is `False`; the disposition logic now tests truncation *before*
   `schema_invalid`, so incomplete output is no longer mislabelled as a schema error.
2. **Meaningful coverage.** `coverage` is now `items_processed / items_expected`
   (8/8), not the tautological `rows/rows`, and `items_expected`/`items_processed`
   are reported.
3. **Stage partition.** A raw error rejected *before* a potential is created is now
   attributed to the validation stage, so the partition
   `validation + qualification == raw_error_claims` is structural rather than
   incidental.
4. **Legacy reconstruction fidelity.** `legacy_validate_status` now uses the real
   short-label shape test (a 5-digit project number is no longer misclassified as a
   short label), and `legacy_qualify` consumes the reconstructed status. The
   comparison is explicitly labelled a **limited approximation** of the removed
   behaviour, and the unsupported "mirrors the pre-5H logic" claim was removed.
5. **Replay grounding.** `replay_validation` now accepts and forwards
   `target_known`/`source_corroborated`, so a genuine short target grounded only by
   the reference graph or native text replays as materialised (proven by test).
6. **Retention sanitisation.** The provider-controlled `usage.raw` object is no
   longer stored and `finish_reason` is redacted, closing a gap between the module's
   stated guarantee and its behaviour.
7. **Reproducible artifacts.** The generator no longer embeds wall-clock
   timestamps and the retention example uses a fixed recording timestamp; two
   consecutive runs produce byte-identical output (verified by hash).
8. **Content-aware holdout coverage** now validates actual case content (expected
   values, task kind, provenance category) instead of hard-coded case ids, and the
   untrusted-status vocabulary is imported from `constants.VALID_UNTRUSTED` instead
   of being re-declared.

A focused adversarial re-review of the corrected areas returned **no findings**.
The corrected metrics are unchanged where they should be (new precision/recall
1.0/1.0; legacy 0.375/1.0) and the frozen 5F/5G/5H artifacts remain untouched.

---

## E. Raw-response retention mechanism (Checkpoint E)

New module `bim_engine/raw_response_store.py`, wired into the benchmark harness as
an **optional, additive** hook (`run_benchmark(..., raw_recorder=...)`); it never
influences scoring.

Each retained record stores (for synthetic fixtures): the redacted raw structured
response; provider/model/model-version; prompt version, response-schema version and
the reasoning/thinking/image-detail config; SHA-256 of the system prompt, user
prompt and every image (bytes are never stored); finish reason, HTTP status,
transport status, error, truncation flag, attempts/latency, request fingerprint; a
safe usage subset; and the recording timestamp. A `decisions` block (validation
statuses, reference kinds, qualification results, materialised findings) is
attached so the document alone supports **deterministic offline replay**
(`replay_validation`).

**Never stored:** API keys, `Authorization` headers, image bytes, or the
provider-controlled `usage.raw` object. Stored free text (raw response, error and
`finish_reason`) is scrubbed through `redact_text`; a test proves a hard-coded
secret is replaced with `[REDACTED]` and that no bearer-token shape survives.
`replay_validation` accepts the run's grounding inputs (`grounded_targets` /
`corroborated_targets`) so it reproduces the Phase 5H qualification, including for
genuine short targets grounded only by the reference graph or native text.

A working example (built from an **offline scripted** run — synthetic only) is in
`snapshots/phase5i/phase5i-raw-retention-example.json` (9 records + 9 decision
blocks), and is **byte-reproducible** on regeneration (fixed recording timestamp).
Historical Phase 5G results were not modified and no missing original response was
fabricated.

---

## F. Proposed bounded live DeepSeek execution (Checkpoint F — plan only)

Full plan: `snapshots/phase5i/phase5i-live-plan.json`. **Not executed.**

| Parameter | Value |
|---|---|
| Model | `deepseek-flash` (DeepSeek V4.1 Flash), `https://api.deepseek.com` |
| Datasets | Phase 5H v2 (14 fixtures) + Phase 5I holdout (9 fixtures) = **23 scored cases** |
| Thinking | **disabled** (`thinking=false`, `reasoning_effort="none"`) — explicit & recorded |
| Other config | `image_detail=high`, JSON mode on, `max_output_tokens=2048`, **`max_retries=0`** |
| HTTP attempt ceiling | **exactly 23** (1 attempt/case; every attempt including failures counts) |
| Spending ceiling | **USD 0.50** strict (worst-case estimate ≈ **USD 0.046**; no expansion) |
| Stop conditions | attempt cap; cost ceiling; 2 consecutive transport errors; schema-invalid on >½ of completed cases |
| Confidentiality | all inputs synthetic; no real drawings; no credentials |
| Ground truth | scored against each dataset's frozen `expected`; never prompted |
| Retention | every request/response retained via the Phase 5I mechanism |

**Configuration caveat (recorded):** Phase 5G ran `thinking=disabled,
max_output_tokens=1024`; this plan uses `max_output_tokens=2048`. The configurations
**differ**, so aggregate scores must **not** be presented as a directly controlled
model-performance comparison against Phase 5G.

**Requires explicit user authorization before execution.**

---

## G. Regression results (Checkpoint G)

| Suite | Command | Result |
|---|---|---|
| Python | `python -m pytest -q` | **658 passed, 3 skipped** (baseline 626/3; **+32** new: Phase 5I suite + review regression guards) |
| Rust | `cargo test --features custom-protocol` | **36 passed** (33 unit + 3 integration), 0 failed |
| TypeScript | `npx tsc --noEmit` | **0 errors** |
| Frontend | `npm run build` | **clean** (38 modules) |
| GNU release | `cargo build --release --target x86_64-pc-windows-gnu` | **OK**; `bim-teikningar.exe` = 3,705,344 bytes |

Product-requirement coverage exercised by the suites (all green):
Windows Tauri 2 GNU target (`x86_64-pc-windows-gnu`); per-user DPAPI credential
storage (`credentials.rs` — `CryptProtectData` via `crypt32.dll`, tested roundtrip);
DeepSeek V4.1 Flash configuration; content-bound cloud authorization
(`authorization.rs` — fingerprint + scope + single-use `consume`); visual-analysis
resume; historical SQLite read-only behavior and migration; human-review audit
history; source-PDF integrity; professional PDF report generation.
**No live model call was made.**

---

## H. Portable Windows test-build plan (Checkpoint H — planning only)

Goal: a build an ordinary employee can install on another Windows PC without admin
rights or a developer toolchain. **No installer was built and no deployment started.**

1. **Remove compile-time development paths.** `bridge.rs` resolves Python/the bridge
   through dev-time fallbacks and `settings.rs`/registry overrides. Replace with a
   **bundled-resource-first** resolver (Tauri resource dir → bundled engine), keeping
   override settings as a last resort. Keep `.cargo/config.toml` (GNU target + ASCII
   target dir) only for building, never as a runtime dependency.
2. **Bundle the Python engine and dependencies.** Freeze `bim_engine` + `desktop/bridge/bim_bridge.py`
   into a single self-contained executable (PyInstaller one-folder is simplest and
   most reliable for native deps), or embed an embeddable CPython plus a vendored
   `site-packages`. Ship **no** system-Python dependency.
3. **PyMuPDF availability.** Ensure the PyInstaller spec collects `fitz`, its native
   `_fitz`/MuPDF DLLs and any data files; validate rendering on a clean VM (no
   MSYS2/Visual C++ assumptions). Add a startup self-check that imports `fitz` and
   opens a tiny in-memory PDF.
4. **WebView2 runtime.** Tauri 2 requires WebView2; use
   `webviewInstallMode: embedBootstrapper` (or `offlineInstaller`) so non-admin
   machines without WebView2 still work; detect and prompt if absent.
5. **GNU-compatible packaging.** Build the `x86_64-pc-windows-gnu` target and package
   with Tauri's NSIS bundler (or ship a portable ZIP). NSIS is per-user capable;
   document that MSYS2 is a **build-time** dependency only.
6. **Restricted corporate accounts.** Install per-user under `%LOCALAPPDATA%`; write
   no `HKLM` registry keys; no machine-wide services; assume a locked-down profile
   and no elevated rights.
7. **Secure API-key setup on first launch.** A first-run step collects the DeepSeek
   key and stores it with **per-user DPAPI** (existing `credentials.rs`), never in a
   config file or log; presence-only checks thereafter.
8. **Reliable project-folder selection.** Use the native folder dialog
   (`tauri-plugin-dialog`); persist the canonical path; validate read/permission and
   handle UNC/long paths; keep the project registry in `%LOCALAPPDATA%`.
9. **First-run diagnostics.** A diagnostic screen that checks: engine executable
   present and runnable; PyMuPDF import + render; WebView2 present; data dir
   writable; DPAPI store/retrieve roundtrip; optional connectivity check that sends
   no drawing or key. Emit a local diagnostics report.
10. **Preserve project data during upgrades.** Keep user state
    (`registry.json`, `settings.json`, DPAPI credential, project folders) **outside**
    the install directory; the installer replaces program files only and never
    deletes user data; registry writes are atomic with a backup; add a forward-only
    migration with a pre-migration backup.

---

## I. Phase 5H safeguard quality summary

| Signal | Phase 5H (designed-against cases) | Phase 5I (independent) |
|---|---|---|
| Final false positives on unsupported refs | 0 | **0** (new); 5 (legacy reconstruction) |
| Genuine discrepancies suppressed | 0 | **0** |
| Final precision / recall | n/a | **1.0 / 1.0** (denominators 3/3) |
| Independent holdout, ground-truth responder | n/a | **9/9** |
| Independent holdout, adversarial responder detected | n/a | 8 FP, 5 FN flagged |
| Post-review adversarial re-review of corrected areas | n/a | **no findings** |

Genuine positives remain detectable at the **persisted** layer: a real missing
reference produced exactly one human-review-required finding through the controller
and database; a bare marker produced none.

---

## J. Final readiness assessment

**Delivered:** recoverable Git baseline with confidential data excluded; frozen
5F/5G/5H integrity guard; adversarial verification that the Phase 5H safeguards
reject unsupported references while preserving legitimate short / project-specific
identifiers and genuine unresolved references; a frozen, hashed, independent
9-fixture holdout dataset; a raw-vs-final evaluation separating every failure stage
with a limited-approximation old-vs-new comparison on the same raw data; a
credential-free, replayable raw-response retention mechanism; byte-reproducible
Phase 5I artifacts; a bounded live-run plan; full Python/Rust/TypeScript/frontend/GNU
regressions; and a post-review correction pass (all WARNING findings plus three
scoped suggestions) verified by regression tests and a clean adversarial re-review.

**Boundaries (honest):** no live model call was made; the raw-vs-final figures use
scripted/adversarial responders plus a **limited approximation** of the pre-5H
behaviour (not historical code), so they measure the *system*, not a fresh model;
genuine short unresolved references without graph or native-text grounding are
intentionally held provisional (fail-safe, documented); the live plan differs from
the Phase 5G configuration and must not be read as a controlled model comparison;
and the portable build remains a plan, not an artifact.

**Not verified here (requires other environment / authorization):** live DeepSeek
behaviour under the proposed configuration; installation on a clean corporate PC;
WebView2 presence and PyMuPDF bundling on that PC.

### Final classification

**PHASE 5I ACCEPTED — QUALITY GATE PREPARED**

No architecture expansion, no new providers, no installer, no cost dashboard, no
change to the engineering rules, no confidential drawing transmission, and no live
model call were performed.
