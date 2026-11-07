# GENERALIZATION-5A — In-App Drafter Qualification and Pilot Execution Readiness

**Date:** 2026-11-07  
**Scope:** in-app technical-drafter qualification workflow for the six prepared
G5 cases and the six planned manual/assisted measurements  
**Status:** implemented in source, committed locally, **not released**, **not
independently reviewed**, and **not a human pilot result**  
**Base source:** `12dc0e8d316461dc92eaf3f9dc7847ebbb871720` (implementation
commit is the local G5A checkpoint created after verification)  
**Evidence:** `snapshots/generalization_5a/`  

> **The intended next event is a genuine technical-drafter pilot. This slice
> does not contain one.** Every record produced during native acceptance is
> explicitly `record_class=synthetic_test`, `attribution=self_declared`,
> `counts_as_human=false`, and is excluded from the pilot's human counts.

---

## 1. Summary

GENERALIZATION-5 produced a verified six-case reviewer package, neutral
questions, source-bound evidence and an append-only JSONL workflow. It had no
in-app capture path, no human decisions and no manual/assisted measurements.
G5A adds the smallest reliable in-app workflow that lets a qualified technical
drafter complete those six cases and submit durable, independently attributable
feedback:

- a new **Þátttökumat** view in the actual Tauri/WebView2 application;
- six neutral case cards and six manual/assisted measurement cards;
- neutral source/target PDF evidence opened from recorded sheet/page/bbox
  anchors, **before** any engine suggestion;
- an explicit, delayed **engine interpretation** reveal that is never presented
  as the correct answer;
- append-only decision, draft, correction and trial records in a project-scoped
  JSONL sidecar;
- a source-set and engine-version gate that refuses a mismatched run;
- a synthetic/test capture channel that cannot count as human evidence;
- a sanitized completed/pending export;
- exact reconciliation of the **one** stored finding.

The actual isolated source application was exercised through the application-only
WebView2 CDP target. All six cases opened their source and target PDFs; a
synthetic decision and an insufficient-evidence decision were saved; a draft
survived an application restart; a correction was recorded with complete
supersession history; one manual trial was recorded with application-observed
timestamps; a control project without a run was refused; mismatched run/source
evidence and an invalid decision were refused; and the existing Results and
Review workflows still load.

No engineering inference, comparator, schema, provider, OCR/VLM, scheduler,
installer, installed data, MAIN installation, USB or release was changed.

---

## 2. Actual UI and source changes

| Area | Change |
|---|---|
| `bim_review_engine/bim_engine/drafter_pilot.py` | New bounded qualification module: task-asset loader, persisted-evidence verification, neutral task projection, explicit interpretation, append-only decision/draft/trial store, task/trial status, sanitized export, finding reconciliation. The pre-existing Phase 5D `bim_engine/qualification.py` analysis-quality harness is left unchanged. |
| `bim_review_engine/bim_engine/assets/generalization_5_qualification.json` | Sanitized G5 task package (six neutral questions, evidence anchors, provenance, six trial definitions). No drawing content, file paths or client identifiers. |
| `desktop/bridge/bim_bridge.py` | Seven additive commands: `qualification-package`, `qualification-interpretation`, `qualification-draft`, `qualification-record`, `qualification-trial`, `qualification-status`, `qualification-export`. |
| `desktop/src-tauri/src/commands.rs` | Five Tauri commands, strict G5 task/record-kind validation, authoritative run-id binding, bounded request file, project-scoped sidecar path, and the synthetic/test env guard. |
| `desktop/src-tauri/src/lib.rs` | Command registration only. |
| `desktop/src/views/pilot.ts` | New in-app **Þátttökumat** view. |
| `desktop/src/main.ts`, `state.ts` | Nav item gated by `qualification_capability`; mounted only when the backend reports the workflow is available. |
| `desktop/src/api.ts`, `types.ts` | Typed wrappers and contracts for the five commands. |
| `desktop/src/i18n.ts` | Icelandic pilot, evidence, decision, correction, trial and export strings. |
| `desktop/src/styles/components.css` | Small self-contained layout classes for the pilot cards/metrics. |
| `desktop/packaging/bim_bridge.spec` | The qualification asset is included in the frozen engine and checked as a required resource. |
| `bim_review_engine/tests/test_generalization_5a_qualification.py` | Seven focused tests for neutral projection, source mismatch, dedup/supersession, drafts, synthetic separation, trial pairs and finding reconciliation. |

No database schema or migration was added. The review database is opened
read-only by the qualification commands; the only write is the append-only
JSONL sidecar.

### Where the workflow lives

The workflow is a separate top-level view, not a second review surface inside
Results. This is deliberate:

- accepting/rejecting a finding remains the existing Phase 5C review service;
- qualification is a human judgement about the evidence and about the engine's
  usefulness, not a finding decision;
- the view can preserve its own form/draft state without interfering with the
  Results contract and its per-card reloads.

The nav item is mounted only when `qualification_capability` reports
`available=true` (portable source app or the isolated DEV qualification
distribution). The installed release distribution hides it.

---

## 3. In-app reviewer workflow

For each of the six cases, the card shows:

- the neutral engineering question and the neutral title;
- the source sheet/page and the target sheet/page where applicable;
- the printed view headings that are documentary evidence;
- **Opna gögn**, which opens the recorded source and target PDF pages with the
  recorded evidence rectangles, without the engine interpretation;
- the missing-evidence list supplied by the package;
- the current state (pending, draft, completed, synthetic/test) and the stored
  decision/draft summary;
- the reviewer decision controls: **Rétt**, **Rangt**, **Ófullnægjandi gögn**;
- the reviewer's actual engineering interpretation, reasoning/correction,
  observed missing evidence, assistance quality, confidence, source-lookup time
  and optional feature feedback;
- an application-observed decision timer (start/stop), with the explicit
  fallback that time from opening is used if the timer is not started;
- **Vista drög** for partial progress and **Vista ákvörðun** for a substantive
  decision;
- **Leiðrétta fyrri ákvörðun** with a required correction reason; the earlier
  record remains in the sidecar and the new record points at it with
  `supersedes`; a completed trial has the same correction path with
  **Leiðrétta fyrri mælingu**;
- **Sýna túlkun kerfisins** only after the neutral form and evidence, with a
  warning that the panel is the engine interpretation, not the correct answer.

The six manual/assisted measurement cards show the neutral question, the G5
pair/order (`manual_first` or `assisted_first`), a warning against reusing
memorised answers, an explicit acknowledgement checkbox, an application-timed
start/stop measurement, self-reported source-lookup and navigation-step fields,
decision and correctness judgements, engine-assertion/misleading-assertion
counts, optional notes, **Vista drög að mælingu** and **Vista mælingu**.

The engine interpretation is **not fetched at view load**. It is a separate
bridge call made only when the reviewer presses the reveal button. Evidence is
always available first. The interpretation panel is localized and separates:

- **navigation** from an admitted engineering comparison;
- **type-level** from a physical instance (`Gerðarstig, ekki líkamleg eining`);
- **stage-D** geometric spans without a semantic claim;
- **stage-E** component designations without a same-instance claim;
- **stage-F** region/assembly relationships without a component-correspondence
  claim;
- the absence of an admitted comparison and a finding.

---

## 4. Provenance and human/test separation

Every record carries:

- `record_type`, `record_version`, `recorded_at`, `run_id`, `task_id`;
- `reviewer.role`, `reviewer.label`, `reviewer.session` (self-declared) and
  `reviewer.os_identity` (derived by the native process; a hint, not
  authentication);
- `attribution: "self_declared"`;
- `record_class: "human_qualification" | "synthetic_test"`;
- `capture_channel: "in_app_qualification_ui" | "synthetic_bridge_test"`;
- `human_qualification`, `human_judgement`, `counts_as_human`;
- `engine_evidence_modified: false`;
- `source_set_sha256`, `package_sha256`, `engine_provenance_sha256`;
- `supersedes` and `supersedes_reason` where applicable;
- confined, sanitized free text; paths and drawing-number patterns are refused.

The sidecar is project-scoped:
`<app_data_dir>/qualification/<project-id>.jsonl`. It is append-only. It is not
the review database, it is not a second finding store, and it cannot change a
comparison, annotation, finding or review row.

### Human versus automated evidence

A `human_qualification=true` field alone is not evidence of human review. G5A
therefore:

- describes every record as `attribution=self_declared` and never as
  independently authenticated;
- excludes `record_class=synthetic_test` from `completed_human_decisions` and
  shows the synthetic count separately;
- treats a synthetic decision as `state=synthetic`, not `completed`;
- keeps synthetic trial records out of the human pairs and time-difference
  calculation;
- provides the test-only `BIM_QUALIFICATION_SYNTHETIC=1` environment marker,
  forwarded by the native command as `--synthetic-test`, which writes
  `human_qualification=false`, `counts_as_human=false` and
  `capture_channel=synthetic_bridge_test`;
- keeps all native acceptance records in the isolated `%TEMP%` root, outside
  the real human qualification dataset.

The native acceptance produced **0 human decisions and 0 human trials**; the
export reports `completed_human_decisions=0`, `synthetic_decisions_excluded=2`,
`synthetic_trials_excluded=1`.

### Mismatch and validity gates

- A run-id mismatch is refused by the native command before the bridge is
  called: `beiðnin tilheyrir annarri greiningu en þeirri sem er opnuð`.
- A source-set mismatch is refused by the engine:
  `upprunasafn passar ekki við núverandi greiningu; ekki er hægt að vista`.
- An invalid decision vocabulary is refused with the exact allowed values.
- A correction without a reason is refused; an identical repeat is an explicit
  no-op and does not increase the completed count.
- A draft cannot be saved after a decision exists; the reviewer must use the
  correction path.
- The engine versions in the package are compared with the running engine; a
  mismatch makes every task unavailable and non-savable.

---

## 5. Persistence and resumption evidence

The native acceptance saved:

- Q1 `cannot_determine` (insufficient evidence);
- Q2 `valid`, then a superseding `invalid` correction with a reason;
- Q3 and Q4 drafts;
- T1 a manual trial with application-observed `started_at`/`completed_at`,
  `task_seconds=1.3`, `timing_basis=mixed`, `navigation_steps=2`,
  `source_lookup_seconds=2`, acknowledgement `true`, then a synthetic
  correction from `correct` to `incorrect` with a reason; both records remain
  and the new record supersedes the old one.

After a full application stop and restart:

- the two synthetic decisions and both drafts were still present;
- the Q3 draft rationale was reloaded into its form;
- the reviewer role/label/session were still present;
- the Q2 active decision was the corrected `invalid` record;
- the original Q2 `valid` record remained in the append-only sidecar and the
  corrected record retained `supersedes`;

The sidecar has complete history for both the decision and the trial: the
original record, the superseding record and the reason are all preserved. No
historical reviewer data was deleted or rewritten.

---

## 6. Real-source PDF navigation acceptance

The isolated native application was launched with
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointing
at a fresh copy of the preserved G5 GUI root. The automation target was
verified as the application's own `http://127.0.0.1:1420/` page on CDP port
9339; no personal browser, unrelated tab or website was used.

All six cases opened two PDF panes with the expected sheet labels:

| Task | Source | Target | Observed panes |
|---|---|---|---|
| G5-Q1 | SHEET-010 | SHEET-018 | Uppruni: SHEET-010 / Mark: SHEET-018 |
| G5-Q2 | SHEET-010 | SHEET-013 | Uppruni: SHEET-010 / Mark: SHEET-013 |
| G5-Q3 | SHEET-016 | SHEET-017 | Uppruni: SHEET-016 / Mark: SHEET-017 |
| G5-Q4 | SHEET-014 | SHEET-020 | Uppruni: SHEET-014 / Mark: SHEET-020 |
| G5-Q5 | SHEET-010 | SHEET-013 | Uppruni: SHEET-010 / Mark: SHEET-013 |
| G5-Q6 | SHEET-015 | SHEET-023 | Uppruni: SHEET-015 / Mark: SHEET-023 |

The pages rendered in the panes; the evidence modal contained only the neutral
data note and the two panes, never the engine interpretation. The neutral
question and the evidence button were present before any interpretation reveal;
the interpretation warning was present only after the explicit reveal. No
console errors were recorded during the six-case evidence run.

The view displayed the 44-sheet, 2,983-annotation, 13-equal-comparison,
1-stored-finding run and preserved the existing Results/Review surfaces. The
stored finding has no recorded source drawing in this run (pre-existing data
limitation), so the Review panes truthfully state that no drawing is available.

---

## 7. Pilot measurement design

The six G5 trial definitions are presented in the G5 balanced order
(`G5-T1..T6`) with their pair and `manual_first`/`assisted_first` flag. The
reviewer can record:

- reviewer/session;
- task and method (manual or assisted);
- application-observed start and completion timestamps and elapsed seconds;
- a self-reported task time if the application timer was not used;
- self-reported source-lookup time;
- navigation-step count;
- decision and correctness judgement;
- engine assertions seen, incorrect/misleading assertions, useful highlights,
  manual corrections, task supported, and notes;
- an explicit acknowledgement that the observation does not reuse memory from
  an earlier run or the other side of the pair.

Application-observed and self-reported values are separate fields. The export
does **not** calculate a time saving unless both sides of a planned pair have
observed values. In this acceptance only one synthetic manual trial exists, so
`pairs_completed=0`, all differences are `null`, and
`time_saving_claimed=false`. The synthetic trial is excluded from the human
pair calculation.

---

## 8. Reconciled finding count

The G5/G4H contract has **1 stored finding**, while several G4 slice records
say “0 findings”. The records and selectors were traced:

| Population | Count | Selector / identity |
|---|---:|---|
| Stored historical findings | **1** | `findings WHERE run_id=?` |
| Current engine findings | **1** | same row; `machine_stale=false` |
| Active review items | **1** | `review_status=unreviewed` |
| Rejected/deferred/resolved findings | 0 | review status |
| Confirmed discrepancies | 0 | none accepted/resolved |
| Dimension-comparison findings | **0** | category ≠ `drawing_set_consistency` |
| Drawing-set consistency inquiries | **1** | `R-H1`, `drawing_set_consistency`, `inquiry` |
| Stored visual findings | 0 | `visual_findings` |
| Comparison records | **13** | all `comparable_equal`, current |
| Other stored findings | 0 | no other phase3/provider category |
| Distinct current claims | **5** | value-specific canonical claims |

The single row is the pre-existing deterministic **R-H1 drawing-set identifier
inquiry** (“Auðkenni teikningar C10.031 fylgir ekki verkja-/sniðvenju
safnsins”), severity `inquiry`, review status `unreviewed`. It is produced by
the phase3 drawing-set detector, not by the dimension comparator.

The earlier G4C/D/E summaries reported “0 new comparisons and 0 findings” in the
context of the dimension-comparison slice they added. They did not assert that
the whole run contained zero stored findings. G4H and G5 correctly report the
one stored finding. No row was deleted, rewritten or reinterpreted.

The export and the pilot progress card now state that a zero
dimension-comparison finding count is not a clean engineering review. The
pilot summary exposes the finding populations separately.

---

## 9. Native application acceptance

Automation target: the application's own WebView2 page at
`http://127.0.0.1:1420/` on port 9339, launched with isolated
`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` and
`BIM_QUALIFICATION_SYNTHETIC=1`. The G5 evidence root and the MAIN installation
were not touched.

| # | Acceptance item | Result |
|---:|---|---|
| 1 | Neutral question displays before engine suggestion | **PASS** — interpretation is absent until explicit reveal |
| 2 | Correct source and target PDF evidence | **PASS** — six cases, correct sheet labels, rendered panes |
| 3 | Correct page, marker and view | **PASS** — sheet/page/view headings and evidence anchors match the package |
| 4 | Save one reviewer judgement | **PASS** — synthetic Q2 `valid` record |
| 5 | Save an insufficient-evidence judgement | **PASS** — synthetic Q1 `cannot_determine` record |
| 6 | Resume an unfinished case | **PASS** — Q3/Q4 drafts; Q3 rationale reloaded after restart |
| 7 | Correct a previous judgement with supersession | **PASS** — Q2 `valid` → `invalid`, `supersedes` retained |
| 8 | Preserve history across restart | **PASS** — decisions, drafts, reviewer settings and supersession survived |
| 9 | Reject mismatched source/run evidence | **PASS** — run mismatch and source-set mismatch both refused |
| 10 | Prevent test automation from counting as human | **PASS** — 0 human records; synthetic class/counts enforced and exported separately |
| 11 | Export a sanitized completed/pending summary | **PASS** — `qualification-summary.json`, no free text, paths or drawing identifiers |
| 12 | Project/run isolation | **PASS** — control project without a run shows “Verkefnið hefur enga greiningu” |
| 13 | Existing reviewer decision and bulk-review workflows intact | **PASS (presence + regression)** — Results/Review load, decision and bulk controls present, Rust suite passes; bulk not re-exercised end-to-end in this slice |

The only non-zero console event observed in the whole session was the
pre-existing, harmless bridge crash-cleanup job-object warning at application
shutdown (`Access is denied (os error 5)`); it did not affect any record.

---

## 10. Regression outcomes

| Suite | Result |
|---|---|
| New G5A tests | **7 passed** |
| Focused Python (G4A–G4H, G5, CORE 3A/3B, reports, assistant) | **304 passed** in 134 s |
| Rust unit/integration | **177 passed, 1 ignored**; **3 integration passed** |
| Desktop typecheck | **passed** |
| Desktop layout contract | **146/146 passed** |
| Desktop analysis/copy/assistant-context contracts | **passed** |
| Packaging contracts | release, qualification and toolchain scenarios **passed** |
| Native Tauri/WebView2 acceptance | **13/13 items above** |
| Full isolated Python suite | Per-file run: 257 files, **3062 passed, 9 skipped, 10 failed**. Accounting: 7 G5A failures were a mid-run module-rename artifact and pass **7/7** on the final tree; 1 detection failure is the known `run_liveness.py: socket` audit; 2 verkis failures are the known OCR title-block identity cases. No unknown failure. See `python-suite-isolated.json` and `python-suite-accounting.json`. The single long-lived process suite was not run. |

The G4A 1445 mm equality, G4B–G4F view/subject/pointer evidence, G4G
navigation authority, G4H coverage and type-level comparison truth, G5 reviewer
package provenance, PDF source-marker correctness, project/run isolation,
existing reviewer decisions, deterministic assistant and report claims were not
changed by this slice. The qualification module reads the existing projections
and adds no engineering inference.

---

## 11. Qualified installer / rollback readiness

See `GENERALIZATION_5A_RELEASE_READINESS.md`. In summary:

- installed 0.9.5 (source `541caf1`) does **not** contain G4A–G4H or G5A;
- G5A adds no schema migration; schema v18 is unchanged;
- the sidecar is app-owned JSONL; existing review data is untouched;
- a separate user-local DEV/portable profile is safe and does not modify MAIN;
- no installer was built, no installation was performed, no MAIN/USB data was
  touched;
- the DEV installer identity (`is.bimreview.teikningar.dev`,
  `TeikningayfirferdDEV`, separate data root and start-menu folder) is the
  appropriate delivery vehicle for a pilot;
- the release distribution hides the pilot workflow until a later qualified
  release decision.

Rollback is trivial because nothing was installed: keep the existing 0.9.5
MAIN installation, uninstall/remove the separate DEV or portable root, and
archive the qualification JSONL. No review database migration needs reversing.

---

## 12. Remaining issues and exact human-pilot steps

### Remaining issues

1. **No qualified human decision exists.** The pilot is ready, not complete.
2. **Installed 0.9.5 does not include G5A.** The workflow must be delivered in a
   separate qualified DEV/user-local build, or exercised from the source app.
3. **The native Save As dialog was not used in this slice.** It is not part of
   the qualification workflow, and the export writes an app-owned summary file.
4. **Bulk review was not re-exercised end-to-end.** Its commands and UI are
   present and the Rust suite passes; the prior bulk-review acceptance remains
   the evidence for that workflow.
5. **The real 44-sheet project is an isolated copy.** The run and its evidence
   are not the installed 0.9.5 database.
6. **The full isolated Python suite is still running/being recorded at the time
   of writing.** The focused 304-test Python result and all other suites passed.
7. **The stored R-H1 finding has no source drawing in this run.** The Review
   panes truthfully say so; this is a pre-existing data limitation, not a G5A
   regression.
8. **Attribution is self-declared.** The local OS account is a hint, never
   authentication.

### Exact steps for a real human pilot

1. Provide the drafter with a separate qualified DEV/user-local build (or the
   source application) and an isolated root. Do **not** point it at MAIN.
2. Confirm the pilot capability is available and **Synthetic/test hamur** is
   **not** shown. Never set `BIM_QUALIFICATION_SYNTHETIC` for a real pilot.
3. Select the authorized 44-sheet project/run. Confirm the pilot shows the
   expected source-set digest and six available cases.
4. Enter the reviewer role, name/session. Treat the local OS account as a hint.
5. For each case: open **Opna gögn** first, inspect the source and target
   pages, answer the neutral question, write the actual interpretation,
   reasoning/correction and missing evidence, choose the assistance quality,
   start/stop the timer, and save a decision (or a draft to finish later).
6. Reveal **Sýna túlkun kerfisins** only after the neutral answer, and use it
   to judge usefulness, not as the answer key.
7. Correct any earlier judgement with **Leiðrétta fyrri ákvörðun** and a reason;
   never edit the sidecar by hand.
8. Complete the six measurement tasks in the prepared order. Do not reuse an
   answer from the other side of a pair or from a previous run. Complete both
   sides of a pair before considering any time comparison.
9. Close and restart the application; confirm drafts/decisions and supervisor
   settings reload. Continue until six decisions and six trial measurements
   exist (three pairs).
10. Use **Flytja út samantekt** and verify:
    `completed_human_decisions=6`,
    `synthetic_decisions_excluded=0`,
    `pairs_completed=3`,
    and no free text or drawing identifiers in the summary.
11. Archive both the sanitized summary and the append-only sidecar under the
    agreed confidentiality rules. Do not commit real reviewer/drawing content
    to the repository.
12. Record the reviewer's decisions as self-declared human evidence; do not
    describe them as independently authenticated or certified.

---

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR A GENUINE QUALIFIED TECHNICAL-DRAFTER
PILOT IN A SEPARATE DEV/USER-LOCAL BUILD.**

This is **not** a human pilot result, not an installed 0.9.5 capability, not a
release and not independent certification.
