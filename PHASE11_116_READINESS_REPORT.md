# PHASE 11 — 116-DOCUMENT ENGINEERING WORKFLOW READINESS

Status: **offline engineering work complete; the live/real-document gates remain
explicitly unexecuted and require operator authorization.**

This report is the deliverable for the task *"116-Document End-to-End Product
Readiness"*. It distinguishes **PROVEN**, **IMPLEMENTED**, **VERIFIED**, **NOT
VERIFIED** and **LIMITATIONS**.

- **Authoritative root** (`git rev-parse --show-toplevel`):
  `…/Yfirferð teikninga númera sniða` (the `…sníða` sibling was not used).
- **Starting revision:** `3ca7ad539f3f8ad42e5c6ff64f31c71165cc7bd2`
  ("fix(v2): source-grounded grid-span relationship reconciliation"), clean tree.
- **No live provider call was made.** V2 remains disabled by default. No
  installer was built. No installed database, SLN21/DEMO21 project or real
  client drawing was accessed, opened, resumed, migrated or copied.

---

## A. The existing end-to-end 116-PDF product path and its gaps

**PROVEN** (traced in code). A registered project is analysed through exactly one
Rust command and one bridge pipeline:

```
verkefni.ts  startAnalysis(heild|grunn)
  → commands.rs:start_analysis → jobs.rs:JobManager (steps: extract,index,detect[,visual])
  → bridge bim_bridge.py cmd_pipeline → ProcessingController / IndexingController /
    DetectionController / VisualController
```

| Stage | Owner | Classification |
|---|---|---|
| Project creation + PDF registration | `commands.rs:create_project`, `bridge list-folder`/`scan`, `discovery.py` (enumerate + SHA-256), `controller.py` | (a) exercised end-to-end |
| Extraction (text/geometry, no OCR) | `extraction.py`, `controller.py` | (a) exercised end-to-end |
| Indexing (identity, markers, references) + reconcile | `indexing.py`, `reconcile.py` | (a) exercised end-to-end (reconcile folded into `index`) |
| Deterministic detection/rules → findings | `detection.py`, `rules.py`, `findings_store.py` | (a) exercised end-to-end |
| Visual planning/execution/store/comparison | `visual_planning.py`, `visual_controller.py`, `visual_store.py`, `visual_comparison.py` | (a) exercised end-to-end for an authorized `heild` run; (b) heavily unit-tested |
| Engineering skills (router/dimension/evidence) | `skills.py`, `skill_router.py`, `skill_dimension.py`, `skill_evidence.py` | (a) for a new authorized `heild` run; (b) unit-tested |
| Reporting (PDF/JSON) | `report_pdf.py` (GUI), `findings_report.py`/`visual_reporting.py` (CLI) | `report_pdf` (a); CLI reporting (b) |
| **V2 specialist/orchestrator + localized evidence** (`orchestrator.py`, `specialist_planning.py`, `v2_durable.py`, `v2_question_coverage.py`, `v2_*`) | off the production path; reachable only via the DEV-gated, synthetic-only runtime | **(c) not connected to the product workflow** |

**The single most important architectural finding.** The accepted source-grounded
grid-span reconciliation lives in the **V2 localized layer**, which the shipped
product workflow (`start_analysis`) does not call: `jobs.rs` only ever runs
`extract|index|detect|visual`, and no production module imports the V2 layer. V2
is reachable solely through the DEV runtime (`v2_dev_run` / bridge `v2-dev-*`),
which fails closed unless `BIM_V2_DEV=1` and an explicitly authorized synthetic
root is set. Enabling V2 in production is out of scope for this task; the
consequence is recorded in §O.

**Second gap (product usability).** Before this task the desktop UI could show a
project's *count* of PDFs and aggregate coverage, but **not the document
inventory, nor which drawings were examined**. A reviewer of 116 drawings could not
confirm what was registered or see an unread/unprocessed sheet. This is corrected
in §C/§J.

---

## B. Runaway-risk root-cause findings

The historical suspended SLN21 run is protected and was **not** inspected. The
following is reconstructed **from source and non-sensitive diagnostics only**;
where the original trigger cannot be established without that protected state it
is stated as an uncertainty, not guessed.

**PROVEN (bounded by design).**

- **Planning is finite and deduplicated.** `visual_planning.py` produces a finite,
  content-deduplicated plan; `PlannedTask.compute_dedupe_key` makes a task
  identity stable, and `VisualStore.enqueue_tasks` is idempotent.
- **Follow-up amplification is controlled (policy v2 + V3).** After one 116-sheet
  DEMO21 follow-up round added 5,184 tasks (2.4×), the planner now applies
  eligibility policy v2: a paid crop is scheduled only for a *concrete* unresolved
  reason; a `(page, 64 pt cell)` already targeted in the run is never re-scheduled;
  at most `DEFAULT_FOLLOWUP_PER_PAGE_CAP` (25) crops per drawing per round; rounds
  are capped (`DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`). `stats["skipped_by_reason"]` is
  recorded and `visual_followup_approval_required` is emitted when a proposed
  round would exceed an operator ceiling.
- **Durable reuse prevents duplicate billable work.** A provider request is keyed
  on source-content + region + prompt/schema/contract versions; a committed result
  is reused (`OUTCOME_REUSED_DURABLE`) instead of re-transmitted.
- **Retries are bounded.** Content attempts are capped (`MAX_CONTENT_ATTEMPTS`),
  per-request-fingerprint reservation prevents duplicate calls, and a shared 429
  brake throttles dispatch.

**The mechanism that can still turn a finite drawing set into unbounded work**
(recorded as a bounded residual risk, not a live defect): a *genuinely
unreadable* region can be re-attempted up to the content attempt ceiling; beyond
that a **new strategy/contract identity is required to retry**, so a permanently
unreadable region cannot loop indefinitely. This is exercised in §G.

**UNCERTAINTY (historical evidence unavailable).** The exact trigger of the
suspended SLN21 run cannot be confirmed without reading that protected project
state; the pre-policy-v2 planner (which could enqueue an unbounded follow-up
round) is the documented, code-grounded candidate, but the specific run is not
reinterpreted here.

---

## C. Implemented corrections

**IMPLEMENTED — a 116-document offline integration rehearsal.**
`bim_review_engine/tools/phase116_rehearsal.py` + `tests/test_phase116_rehearsal.py`.
It generates **116 distinct synthetic engineering PDFs** (real PyMuPDF geometry:
grid lines, axis bubbles, dimension lines, title blocks; scanned raster sheets with
no text layer) and drives them through the *real* components:

- ingestion: `ProcessingController` + `IndexingController` (the same path the
  bridge calls);
- deterministic detection: `DetectionController`;
- the shipped engineering-skills stage: `v2_qualification.run_v1_engineering_analysis`
  (the real `VisualController._run_engineering_skills`);
- the V2 specialist/orchestrator layer through the sanctioned synthetic-only DEV
  runtime (`run_v2_dev_analysis`) with a deterministic instrumented mock;
- the shipped report builder: `report_pdf.build_review_report_pdf`.

Only the **provider is substituted** (a deterministic mock; no network); every
other stage is integrated production code. Raster reads are answered with the live
**mis-declaration** shape (`GRID 1 - B`) so the engine's geometry-based span
*reconstruction* — not a declared binding — is the code path exercised.

Ground truth is defined before analysis and never enters the validator, the
adapter or the finding matcher; it only scores the outcome. The harness applies its
own fail-closed guard and refuses to write inside any known installed/portable
production data root before it creates a single file.

**IMPLEMENTED — a complete document inventory in the review contract and UI.**
`review_contract._inventory` projects `run_files`/`run_pages`/`drawing_identities`
into a read-only inventory (per-file status, native drawing identifier, per-page
states, processed vs incomplete counts, and a `needs_alternative` flag for a sheet
with no native text). `CONTRACT_VERSION` → **1.2.0**. The desktop results view
renders it (`nidurstodur.ts` `inventorySection`), so a reviewer can see every
registered drawing and its state. No Rust change was needed: the whole contract is
already piped through `read_review_contract` unchanged.

---

## D. Evidence that 116 distinct synthetic PDFs entered the pipeline

**PROVEN** (artifact `snapshots/phase11-116/phase11-116-rehearsal.json`):

- `inventory.documents = 116`, `inventory.pages = 116`,
  `inventory.all_source_distinct = true`, `inventory.distinct_source_sha256 = 116`.
- `ingest.run_files = 116`, `ingest.file_states = {"extracted": 116}`,
  `ingest.drawing_identities = 116`, `ingest.text_spans = 1803`.
- Composition: 20 native conflict pairs (40), 12 matching pairs (24), 20 unrelated
  singles, 8 raster-only conflict pairs (16), 4 raster matching pairs (8), 3
  unreadable sheets, 2 ambiguous, 2 equivalent-unit, 1 rotated = **116**.
- 45 explicit relationship edges; identity agreement 101 title-block,
  12 filename-only (scanned), 3 none (blank).

---

## E. Work-count, completion, failure and unresolved statistics

**PROVEN** (artifact):

| Signal | Value |
|---|---|
| Documents / pages / files extracted | 116 / 116 / 116 |
| V1 native findings | 20 (recall 20/28 = 0.714, false positives 0) |
| V2 findings | 28 (recall 28/28 = 1.000, false positives 0) |
| V2 raster-only recovery | 8/8, all via span **reconstruction** (`binding_reconstructed = 8`) |
| Providers requests, live | 12 dispatched + 3 unusable (unreadable) per localized pass; **live = 0** |
| Durable provider reads committed | 24 (12 overview + 12 localized); `attempts_reconciled = true` |
| Unresolved mandatory questions | 13; `engineering_complete = false` (honest partial) |
| Durable task ledger | completed 307, failed 3, deferred 3, pending/running/cancelled 0 |

---

## F. Measured duration and resource use

**PROVEN:** wall-clock ≈ **16 s** for the whole rehearsal (ingest ≈ 4.7 s; V1
skills ≈ 0.13 s; report ≈ 3 s incl. render). Data directory ≈ **8.6 MB**; SQLite
≈ **4.4 MB** for 116 pages. CPU/RSS were not sampled in-process (recorded as a
limitation); wall time and on-disk growth are the resource signals.

---

## G. Cancellation, interruption, restart and replay results

**VERIFIED** (artifact `termination`, and the existing crash/lifecycle suites):

- **Replay:** a further localized pass dispatches **0** provider calls and
  re-derives findings identical to the localized pass.
- **Cancel (pre-set):** renders and dispatches **nothing** (telemetry calls 0).
- **Cancel (mid-flight):** on a fresh probe project, the stop event set inside the
  responder's first call stops dispatch after exactly **one** region
  (`stopped_after_first_call = true`).
- **Bounded rounds:** `run_v2_dev_rounds(max_rounds=5)` terminates after 2 rounds
  (once no new necessary region is authorized) with 0 provider calls per round.
- **Unsupported/unreadable input:** the 3 blank sheets reach a terminal extraction
  state, are honestly answered with no observation, and remain open
  (`native_evidence_incomplete`); they are never declared complete.
- **Restart/interruption/recovery** on synthetic data is covered by
  `tests/test_v2_phase6_durable.py`, `test_v2_phase7_lifecycle_restart.py` and
  `test_phase7_crash_recovery.py` (all green in §L); the rehearsal's durable ledger
  reconciles with no stuck non-terminal task.

---

## H. Provider budget and amplification controls

**PROVEN.** The live-pilot ceiling (`LivePilotAuthorization.max_requests`) is
experiment-wide and enforced *before* an external request; content-level reuse is
checked *before* budget/attempts; per-content attempts are capped; a reused result
never consumes budget. In the rehearsal every pass reports `live_requests = 0` and
`provider_live = false`; the unusable reads consume attempts but no duplicate
dispatch occurs, and the durable ledger reconciles exactly. Live dispatch remains
disabled in this task by construction.

---

## I. Positive, matching, negative and unresolved engineering findings

**VERIFIED (offline).** Each finding retains source drawing/page, evidence
acquisition identity, localized source position, measured value and unit, the
element relationship (a grid span, bound by located labels), the comparison that
caused it, native-verified vs AI-interpreted authority, and a human-verification
reason.

- **Positive:** 20 native discrepancies + 8 raster-only discrepancies surfaced.
- **Matching controls (no finding):** 12 native pairs with equal readings, 4 raster
  pairs with equal readings, 2 equivalent-unit sheets (`7200` ≡ `7200 mm`).
- **Negative controls (no finding):** 20 unrelated singles, 2 ambiguous
  (`7200/7500`, quarantined).
- **Unresolved:** the 3 unreadable sheets stay open.
- **Authority:** native findings remain `verified`; model-localized findings remain
  `interpreted` (AI-supported), **never** a verified fact.
- A redundant re-run reproduces the identical findings and dispatches nothing.

**LIMITATIONS.** The provider is a deterministic mock; mock accuracy does not
predict DeepSeek accuracy. A conflict visible only in an unreadable scan stays an
honest open question, never a false completeness.

---

## J. Frontend and report-readiness evidence

**IMPLEMENTED + VERIFIED (static/integration).**

- The review contract now carries the **document inventory**; the results view
  renders every registered drawing with its status, identifier, page count and a
  distinct "needs image analysis" marker for a no-native-text sheet, plus a
  processed-vs-incomplete summary. `npm run typecheck` is clean and the layout
  contract passes **32/32** (4 new checks).
- The shipped report builder produces a real multi-page PDF at 116 scale (15 pages,
  20 findings included, non-zero size, SHA-256 recorded) from the same run.
- Existing workspace features (evidence navigation, exact/approximate location
  badge, accept/reject with append-only history, report export) are unchanged.

**NOT VERIFIED.** The rendered geometry and interactive behaviour of the inventory
can only be confirmed by launching the actual Windows GUI; that gate is left open
(§N/Gate C). Coverage/unresolved is available in the contract but only the
inventory is newly rendered here.

---

## K. Independent review results and correction history

**IMPLEMENTED + VERIFIED.** Two independent, fresh-context adversarial reviews were
run (rehearsal integrity; inventory connection). Confirmed findings and
dispositions:

| id | finding (severity) | disposition |
|---|---|---|
| R1 | The harness wrote to `--work` before any authorization; a bad path could write inside a production root (High) | **Fixed.** `_forbid_production_root` refuses any path inside/containing a known production data root before the first write |
| R2 | Docstring overclaimed "ground truth never enters a provider request" (Med) | **Fixed.** Docstring states the mock is scripted with the expected readings and that this proves the pipeline, not perception |
| R3 | The "grid-span reconciliation" claimed was not the code path exercised (Med) | **Fixed.** Raster conflicts now use the live `GRID 1 - B` mis-declaration; `binding_reconstructed = 8` is asserted |
| R4 | Cancel/bounded-round assertions used a usable-only counter and the trivial pre-set cancel (Med) | **Fixed.** Telemetry-call assertions added; a fresh mid-flight cancel probe proves stop-after-first-call |
| R5 | Durable reconciliation was near-tautological (Low) | **Fixed.** Reconciles against total provider attempts including unusable reads (`attempts_reconciled`) |
| R6 | Source distinctness asserted only by count (Low) | **Fixed.** SHA-256 uniqueness of all 116 source PDFs asserted |
| I1 | Documentation/version gate not updated for the contract bump (Med) | **Fixed.** CHANGELOG + stale `1.1.0` references updated |
| I2 | A blank/text-less file showed a green "extracted" (Med) | **Fixed.** `needs_alternative` flag + distinct rendering |
| I3 | Layout checks could match a doc comment; identity pick non-deterministic; failed pages conflated (Low) | **Fixed.** Regexes tightened to code; `ORDER BY` added; failed/alternative counts reported separately |

**This is an engineer's report; it is not independent certification.**

---

## L. Regression results

| Suite | Command | Result |
|---|---|---|
| Python engine | `python -m pytest tests -q` | **1518 passed, 6 skipped** (12 new) |
| Rust shell | `cargo test --manifest-path desktop/src-tauri/Cargo.toml` | **125 passed, 0 failed, 1 ignored** |
| TypeScript | `npm run typecheck` | clean |
| Layout contract | `npm run test:layout` | **32/32 passed** |
| Packaging | `workspace_paths / release_publish / qualification / toolchain .tests.ps1` | all passed |

Environment note: `cargo test` could not link under the accented canonical path
(MinGW `ld` cannot resolve non-ASCII object paths); it was run with
`CARGO_TARGET_DIR` redirected to an ASCII directory. **No Rust code was changed in
this task.** This is an environment accommodation, not a source clone.

---

## M. Git commit, push and clean working tree

Recorded at delivery (see the final message): the commit SHA, the `origin/master`
synchronisation state and a clean tree. Only synthetic fixtures, sanitized code,
tests, documentation and a synthetic (non-confidential) rehearsal artifact are
committed. No client drawings, credentials, runtime databases or installed data.

---

## N. Status of Gates A–E

| Gate | Status |
|---|---|
| **A — Offline 116-document rehearsal** | **VERIFIED (offline).** Finite work, credible evidence/report, safe cancel/replay, no regressions. |
| **B — Limited live synthetic DeepSeek requalification** | **UNEXECUTED.** Manifest prepared; requires a separate content-bound authorization (no call made). |
| **C — Workstation DEV application test** | **UNEXECUTED.** Plan in §P; requires explicit install/launch authorization. |
| **D — Small real-document acceptance** | **UNEXECUTED.** Requires document-access + provider permissions. |
| **E — Full 116-PDF acceptance** | **UNEXECUTED.** New run, not a resume; requires operator approval of scope/data/budgets/limits. |

---

## O. Remaining blockers to analysing the real 116 PDFs

1. **No live provider verification of the corrected contract.** The localized
   coordinate contract, reuse/fan-out controls and the grid-span reconstruction are
   proven offline only.
2. **The V2 engineering layer is off the production path.** A shipped release run
   would use the V1 visual/skill pipeline; the grid-span reconciliation applies only
   under the (currently DEV-gated, synthetic-only) V2 path. Enabling it is a
   deliberate, separately-authorized decision.
3. **Vision-only discrepancies on unreadable scans** remain honest open questions
   for the deterministic native comparison.
4. **GUI rendering of the inventory/coverage** is unverified until the actual
   Windows app is launched.

None of these blocks the offline workflow; each is a live/real-document gate.

---

## P. The exact next task requiring operator authorization

**Gate B — bounded live synthetic DeepSeek requalification of the GRID A-B
correction.** The already-proposed content-bound relationship manifest
(`snapshots/phase9-corrective/deepseek-requalification-manifest.json`) names the
exact synthetic content identities, the attempt ceiling and the spend bound. The
operator must, in a separate authorization: (1) confirm the exact content
identities and fingerprints; (2) set the maximum external requests and spending
ceiling; (3) permit V2 for that single synthetic run; (4) confirm no reuse of any
prior authorization. **No call is made in this task.**

After Gate B, the shortest safe progression is Gate C (launch the installed DEV
identity against a synthetic project only, with its own data root), then Gate D
(a small real-document selection in a NEW project), then Gate E (the full 116 in a
NEW run).

---

## FINAL VERDICT

**116-PDF ENGINEERING WORKFLOW READY FOR CONTROLLED LIVE ACCEPTANCE**

The offline 116-document rehearsal is finite, terminates, cancels and replays
safely, produces defensible candidate findings with preserved evidence authority
(20/20 native, 8/8 raster-only recovered by source-grounded reconstruction, 0 false
positives), keeps genuine uncertainty visible, and reports honestly. The only work
between this state and the real drawings is the explicitly-authorized live gates
B–E, above.
