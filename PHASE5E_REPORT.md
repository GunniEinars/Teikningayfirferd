# PHASE 5E — PRODUCT ACCEPTANCE & CONTROLLED ENGINEERING VALIDATION

**Date:** 2026-10-09
**Scope:** assessment, benchmark expansion, targeted fixes, regression. No
architectural expansion, no installers, no deployment.
**Live DeepSeek execution:** **NOT RUN** (not authorized by the instruction; a
separate request + spending ceiling is required).

---

## 0. Summary of what was actually done

| Area | Result |
| --- | --- |
| Expanded deterministic engineering benchmark (Checkpoint B) | Implemented (24 cases) + verified, FP=0/FN=0 |
| Deterministic correctness defect found and fixed (R-D1) | Implemented + verified against production copy |
| PDF report artifact produced for visual inspection | 11-page synthetic report, Icelandic, paginated |
| PDF GUI save-dialog acceptance | **NOT automated** → manual checklist required |
| Python regression suite | 589 passed, 2 skipped |
| Rust regression suite (GNU target) | 33 unit + 3 integration = 36 passed |
| TypeScript typecheck | 0 errors |
| Frontend production build | Success (vite 8.3.4) |
| GNU-only Tauri release build | Success → `bim-teikningar.exe` + `WebView2Loader.dll` |
| Native app launch | Verified (Icelandic window title, responding) |
| Production historical database | Read-only, schema v7 intact, integrity ok |
| DeepSeek-assisted benchmark | Prepared, **not executed** |
| Real-project pilot | Procedure prepared, **not executed** |

Classification (see §K): **PHASE 5E PARTIAL — SPECIFIC GAPS REMAIN.**

---

## A. PDF GUI acceptance (Checkpoint A)

### What was verified

* The GNU release executable launches and stays responsive; the main window
  title renders Icelandic correctly (`Teikningayfirferð — Yfirferð teikninga`).
* The report is produced by the production path
  `report_pdf.build_review_report_pdf` through the bridge command
  `review-report` (invoked by the Tauri command `generate_review_report`).
* Report scope selection, output naming, page numbering, Icelandic typography,
  status classification, source/target evidence and the "no overwrite / no DB
  mutation" guarantees are all covered by the passing Phase 5D report tests and
  by the artifact in §B.

### What was NOT verified (and must not be reported as passed)

* The **OS-native Windows save dialog** (`dialog:allow-save`) and the visible
  **"Búa til yfirferðarskýrslu"** button click-path. A native file dialog cannot
  be driven reliably by automation, so acceptance is **pending human
  verification**. The backend `review-report` command was tested directly, but
  per the instruction that is *not* grounds to call GUI acceptance passed.

### Manual acceptance checklist (requires a human at the keyboard)

Run the release executable, open a project with reviewed findings, then:

1. Click **„Búa til yfirferðarskýrslu“** → the OS save dialog appears.
2. Choose **scope** (staðfestar / yfirfarnar / allar) and confirm the checkbox
   subsets change with the scope.
3. In the save dialog choose a folder and a file name; confirm **.pdf** is the
   default extension and the proposed name matches the project.
4. Confirm the toast „Skýrsla vistuð: …“ shows the **actual** chosen path.
5. Confirm the file exists at that path and opens as a valid PDF.
6. Confirm **„Opna skýrslu“** opens the just-created file in the default viewer.
7. In the report confirm: heading **YFIRFERÐARSKÝRSLA**; Icelandic characters
   (Á Ð É Í Ó Ú Ý Þ Æ Ö) render correctly; footer on **every** page reads
   **„Síða N af M“** with N covering 1..M; each finding shows its status
   classification; source and target evidence crops appear where available.
8. Confirm the original source PDF is byte-unchanged (compare SHA-256) and the
   project database is unchanged (no new tables / no schema migration).

---

## B. Actual synthetic report artifact

* **File:** `snapshots/phase5e/phase5e-synthetic-report.pdf`
* **Metadata:** `snapshots/phase5e/phase5e-synthetic-report.json`
* **Rendered pages:** *(removed during repository sanitization — the rendered
  pages embedded the real designer name and project number; the PDF itself is
  not tracked)*

Facts observed from the artifact (non-confidential synthetic data only):

| Property | Value |
| --- | --- |
| Pages | 11 |
| Findings included | 6 (one per review group: confirmed, investigation, unreviewed, rejected ×2, stale) |
| Page numbering | `Síða i af 11` present on all 11 pages (verified programmatically) |
| Icelandic typography | Correct (verified in rendered pages) |
| Evidence images | 11 (source + target crops; red anchor box present) |
| Review history | „Söguskrá yfirferðar“ table present |
| Source PDF modified? | No (SHA-256 unchanged) |
| Database mutated? | No (asserted by `test_pdf_export_does_not_migrate_or_touch_sources`) |

> Note: Phase 5D referred to a 7-page synthetic report. The Phase 5E artifact is
> 11 pages because it includes both source and target evidence imagery for every
> finding. The content and guarantees are a superset of the Phase 5D report; the
> page count differs by composition, and the true page count (11) is reported
> here rather than "7".

---

## C. Engineering benchmark design (Checkpoint B)

The frozen qualification corpus (`bim_engine/qualification.py`) was expanded from
10 to **24 cases**, all with **ground truth declared in code before execution**
and never embedded in the fixture inputs.

Drawing styles / complexity now covered:

* Structural plans (`Grunnmynd`), wall elevations (`Ásýnd veggja`), detail sheets
  (`Snið, deili`), a second drawing series (`…-20100-3-10-…`), title-block
  metadata including a revision/issue code (`Útgáfa: T01`), dimensional
  annotations, and deliberately varied arity/complexity.

Known genuine contradictions (must be found):

* Identity mismatch file-vs-title-block (`R-A1`), duplicate identity (`R-E1`),
  known-kind section-marker-to-two-targets conflict (`R-B1`), broken reciprocal
  marker relationship (`R-F1`), unresolved/malformed reference (`R-D1`),
  set-convention arity violation (`R-H1`).

Known-correct relationships (must **not** produce findings):

* Repeated marker to the same target, external/other-project reference,
  reciprocal plan↔elevation pair, multiple distinct markers to one elevation,
  clean detail series, revision metadata, plan-to-detail callout pair.

Ground truth is kept out of model inputs by construction: the deterministic
harness never calls a model, and the model plan (§C.2) sends only a redacted
prompt contract, never the expected answer.

### C.1 Deterministic-processing results (measured)

| Metric | Value |
| --- | --- |
| Cases | 24 |
| True positives | 10 |
| False positives | 0 |
| False negatives | 0 |
| Honest abstentions | 5 |
| Task failures | 0 |
| Processing coverage | 1.0 (all cases completed) |
| Precision / Recall | 1.0 / 1.0 |
| Evidence-anchor accuracy | 0.952 |
| Runtime | 0.261 s for the whole corpus |

Per-capability outcomes (`capability_summary`) and the full run are persisted in
`snapshots/phase5e/phase5e-qualification.json` / `.md`.

### C.2 DeepSeek-assisted processing (prepared, not executed)

Reported **separately** and **NOT measured**. The model path is a bounded,
separately-authorized run (`qualification.model_assisted_plan`, budgeted by
`max_requests`/`max_cost`). Capabilities that can *only* be assessed with the
model — dimension extraction, dimensional contradiction, equivalent units,
incompatible datum comparison, comparable-pair/section-identity classification,
and unsupported-claim detection — are marked `requires_model` in the capability
summary and are **not** claimed as covered by the deterministic run.

> **Do not generalise the deterministic figures to real engineering accuracy.**
> The corpus is small and synthetic.

---

## D. Measured accuracy and coverage (Checkpoint B, deterministic)

* Precision 1.0, recall 1.0 on 10 planted/correct relationships; **0 false
  positives** and **0 false negatives** across 24 cases.
* Evidence-location anchor accuracy 0.952 (mean per-case anchor ratio across the
  7 cases that carry expected findings; six at 1.0, one at 0.667 — from
  `_evidence_anchor_ratio`).
* Honest abstentions: 5 (the unimplemented capabilities above), each recorded as
  abstention, never as success.
* Coverage: 100% of cases completed (no partial/task failures).
* **Production developer-reviewed validation** (`tools/validate_findings.py`,
  read-only, schema v7): R-B1 = 20 (TP 20, FP 0), R-D1 = 18 (TP 18, FP 0),
  zero-findings rules `R-A1/R-E1/R-E2/R-F1/R-G1/R-H1` all 0, bounds OK,
  precision/recall 1.0 → **ALL DEVELOPER-REVIEWED CHECKS PASS** (explicitly *not*
  independent engineer validation).

Model-assisted accuracy is **not measured** (see §C.2).

---

## E. Practical user workflow measurements (Checkpoint C)

**Method:** backend operations were measured directly; native-GUI click-through
was not automated, so interaction counts are derived from the frontend code and
are labelled as such. All times are single-run observations on this machine.

| Step | Observed |
| --- | --- |
| Select drawing folder → **inspect** | `inspect_folder` (local); folder must contain ≥1 PDF to advance |
| Deterministic analysis, 40 synthetic sheets (`extract→index→detect`) | extract 0.69 s · index 0.55 s · detect 0.39 s = **1.63 s total** (~0.04 s/sheet) |
| Deterministic qualification, 24 cases | 0.26 s |
| Review a finding | no automated measurement; each decision is 1 action (+ optional note) |
| Report collect (production, all) | 0.04 s |
| Report generate, scope confirmed/reviewed (0 findings) | ~1.17 s, 6 pages |
| Report generate, scope all + evidence (38 findings) | **15.66 s**, 106 pages, 160 evidence crops |
| Open report | local `open` of the generated file |

Interaction count (derived from `desktop/src/views/verkefni.ts` and
`nidurstodur.ts`):

* New project wizard = **3 steps** (folder → method → confirm); minimum ~4
  clicks (open wizard, choose folder + advance, choose method + advance, create).
* AI-assisted draft adds one action (needs DeepSeek authorization).
* Start analysis: choose level + **„Byrja“** (Grunngreining enabled; Myndgreining
  and Ítarleg are visibly disabled with an Icelandic reason).
* Per finding: **Staðfesta / Hafna / Frekari rannsókn / Leyst** (+ optional note).
* Report: scope select + up to 6 include-checkboxes + **„Búa til yfirferðarskýrslu“**
  + native save + **„Opna skýrslu“**.

**No time-savings or improvement-over-manual-review claim is made.** No valid
same-scope comparison was measured.

---

## F. Identified usability defects / observations

1. **(Fixed) Misleading deterministic finding.** A reference that resolved to
   ≥2 exact sheets (a genuine duplicate identity) was reported by `R-D1` as a
   **missing drawing** — factually wrong, because the drawing *is* in the
   collection. This was a real false-positive source. Fixed (§I).
2. **Order-dependent set convention under ties.** `R-H1` derives the canonical
   identifier arity from the most common arity; with a 50/50 split between two
   arities the flagged sheet depends on iteration order. Low probability on real
   sets; documented, not changed (scope discipline).
3. **Confusing capability status.** „Myndgreining“ / „Ítarleg“ are disabled with
   a reason; users may not realise the whole AI-assisted accuracy is therefore
   unmeasured. Recommend making the disabled state explicit in the report header.
4. **No progress granularity for report generation.** A 15 s, 106-page report
   shows only „Bý til skýrslu…“. Recommend a simple spinner/label per phase.
5. **Review workload is untracked.** The UI does not record time-per-finding, so
   workload must be measured manually (see §G).

These are targeted observations, not a redesign proposal.

---

## G. Controlled real-project qualification procedure (Checkpoint D)

**Full procedure:** `snapshots/phase5e/PHASE5E_REAL_PROJECT_QUALIFICATION.md`
(**not executed** in Phase 5E).

Key rules it enforces:

* Local inspection ≠ cloud transmission; **data-owner authorization** is
  required before any drawing is sent to DeepSeek.
* If cloud authorization is unavailable → **local-only** evaluation, and the
  visual/dimension/unit/datum/comparable-pair capabilities are reported as
  **not assessed**, never passed.
* Start with a small selection (6–12 sheets), one relationship (plan ↔ its
  elevations), and a **written ground-truth key created before execution**.
* An experienced engineer independently reviews findings; record true/false/
  ambiguous, missed discrepancies, evidence quality, workload, and incomplete
  coverage. Findings and labels are never altered to fit a desired outcome.

---

## H. Readiness for limited colleague testing (Checkpoint E)

**Not ready as a self-contained employee installer.** It is a development-shaped
executable. Blockers to a controlled test on another employee's Windows machine:

| Blocker | Detail |
| --- | --- |
| Python interpreter dependency | The app shells out to a system `python` (`bridge.rs::resolve_python`); none is bundled. |
| Python packages | PyMuPDF (and `requests` for the AI path) must be installed in that interpreter. |
| Bridge script | Resolved from the **compile-time manifest path** or `BIM_BRIDGE_SCRIPT`; must be shipped and pointed at. |
| Native GNU executable | Built and runs, but only on `x86_64-pc-windows-gnu`; not packaged. |
| Required DLL | `WebView2Loader.dll` is emitted next to the exe by `tauri-build`; must ship alongside. |
| WebView2 runtime | `webviewInstallMode = skip` — assumes the Evergreen runtime is already present. |
| DPAPI credential storage | Per-Windows-user; a key saved by one user cannot be used by another. |
| DeepSeek key | Must be configured per user (Stillingar) or via `DEEPSEEK_API_KEY` for dev. |
| File/dir permissions | Data lives under `%USERPROFILE%\.teikningayfirferd\` (deliberately outside Store-Python virtualized trees). |
| Engine dependency availability | Engine source must be present on the target machine (`BIM_ENGINE_DIR`/settings). |
| First launch | Performs a Python + engine `StartupCheck`; if Python is missing it reports a truthful Icelandic error rather than pretending to work. |
| Project portability | Projects reference absolute source roots; relinking requires matching content hashes. |
| Confidential-data authorization | Cloud processing requires documented data-owner consent (see §G). |

`bundle.active = false` — **no installer, no self-update, no enterprise
distribution** was built (as required). The current release executable is **not**
claimable as a self-contained employee installer.

---

## I. Actual implementation / dependency blockers resolved this phase

**Fixed defect (production change):** `bim_engine/rules.py` — rule `R-D1`.

* **Problem (demonstrated):** a reference that resolved to **two or more exact**
  sheets (a duplicate identifier that `R-E1`/`R-E2` already report) was also
  emitted by `R-D1` as *„Tilvísun í teikningu sem finnst ekki í safninu“* — a
  false claim that the drawing is absent.
* **Fix (narrow):** `R-D1` now delegates to `R-E2` **only when ≥2 exact
  candidates** exist. Ambiguity caused by **partial** matches alone remains a
  normal unresolved reference and keeps its structural class (malformed /
  missing / external).
* **Production safety verified:** re-running detection over a **copy** of the
  real v7 database reproduces the developer-reviewed output exactly — `R-B1 = 20`,
  `R-D1 = 18` with identical classes — while the misleading case is removed.

Supporting changes (test/benchmark only, no behaviour change to production
rules beyond `R-D1`):

* `bim_engine/qualification.py`: expanded corpus (10→24 cases), richer title-block
  fixtures (type/title/category), section-glyph callouts, per-capability summary
  and processing-coverage reporting. Version `1.0.0 → 1.1.0`.
* `tests/test_phase5e_qualification.py`: new regression suite (7 tests), including
  the R-D1 fix boundary (exact-duplicate suppressed; partial-ambiguity retained).
* `tests/test_phase5d_qualification.py`: abstention assertion generalized for the
  expanded corpus.

---

## J. Regression and integrity results (Checkpoint F)

| Check | Command | Result |
| --- | --- | --- |
| Python engine suite | `python -m pytest -q` | **589 passed, 2 skipped** |
| Rust suite (GNU) | `cargo test --features custom-protocol` | **33 unit + 3 integration = 36 passed, 0 failed** |
| TypeScript | `npx tsc --noEmit` | **0 errors** |
| Frontend build | `vite build` | **success** |
| GNU release build | `cargo build --release --features custom-protocol` | **success** (2m16s); `bim-teikningar.exe` 7,338,496 B + `WebView2Loader.dll` 160,880 B |
| App launch | release exe | window „Teikningayfirferð — Yfirferð teikninga“, Responding = True |
| Secure API key | Rust `credentials`/`bridge` tests | stored>env precedence, DPAPI round-trip, never in argv/logs — all pass |
| Source-file integrity | report tests + hash checks | original PDFs unchanged |
| Strict historical read-only | `test_phase5d_report::test_v7_without_review_events_reports_honestly` | pass |
| Production DB integrity (read-only) | `PRAGMA integrity_check` / `foreign_key_check` | `ok` / 0 rows |
| Production schema | `meta.schema_version` | still `7`; `review_events` absent (not migrated) |
| Production findings validation | `tools/validate_findings.py` | ALL developer-reviewed checks pass |
| Human-review audit history | report tests | round-trips exactly, incl. Icelandic |
| Stop/resume, partial analysis | Rust `jobs` tests | pass |
| PDF report correctness | `test_phase5d_report.py` | pass |

---

## K. Recommended targeted fixes (and classification)

Priority-ordered, all small:

1. **GUI acceptance run (human).** Execute the §A checklist once on the release
   executable and record the result. This is the single blocking gap for
   Checkpoint A.
2. **Surface capability limits in the report header.** When the visual pass did
   not run, state in the report that dimensions/units/datums/comparable pairs
   were not assessed. (Honesty + matches §F.3.)
3. **Report-generation progress feedback** for large, evidence-heavy reports
   (§F.4).
4. **`R-H1` tie-break determinism** (choose canonical arity by a deterministic
   key, e.g. highest arity, when counts tie) — only if it ever matters on real
   data (§F.2).
5. **Optional review-workload capture** (time-per-finding) to make §G measurable
   without manual stopwatches (§F.5).

Not recommended in this phase: installers, self-update, enterprise distribution,
architectural refactoring.

### Classification

- **PHASE 5E ACCEPTED — PRODUCT ACCEPTANCE BASELINE VERIFIED** — not claimed: the
  native save-dialog GUI path is not human-verified and the model/real-project
  accuracy is not measured.
- **PHASE 5E FAILED — CRITICAL PRODUCT OR DATA-INTEGRITY PROBLEM** — not the
  case: no critical defect was found; all integrity/regression checks pass and
  the one demonstrated correctness defect was fixed and verified.
- **PHASE 5E PARTIAL — SPECIFIC GAPS REMAIN** — **this report.**

**Remaining specific gaps:** (1) manual GUI acceptance of the save dialog;
(2) DeepSeek-assisted accuracy not measured (not authorized); (3) real-project
pilot not executed (procedure delivered); (4) no self-contained installer
(readiness blockers documented).

---

## Provenance and honesty statement

* **PROVEN:** regression/integrity results, the GNU build, the app launch, the
  production validator results, the benchmark figures, and the R-D1 defect +
  fix (reproduced on a production-database copy) were observed directly.
* **IMPLEMENTED:** the expanded benchmark, the `R-D1` fix, and the new tests.
* **VERIFIED:** Python 589 pass, Rust 36 pass, TS 0 errors, frontend + GNU builds,
  app launch, artifact rendering (11 pages, pagination, Icelandic), production
  read-only integrity, benchmark FP=0/FN=0.
* **NOT VERIFIED:** native save-dialog GUI path (needs a human); DeepSeek-assisted
  accuracy (not authorized); real-project accuracy (procedure only); behaviour on
  a different Windows machine (readiness blockers above).
* **LIMITATIONS:** the synthetic corpus is small; deterministic precision/recall
  of 1.0 on it does **not** establish real-world engineering accuracy; no
  time-savings or manual-review improvement is claimed.

**END OF PHASE 5E. Implementation, testing and reporting complete.**
