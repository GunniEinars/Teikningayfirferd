# CORE-RESULTS-9 — Existing Finding Evidence: Full Native UI Acceptance

**Status:** verification and acceptance only. No production source, schema,
comparator, evidence store, viewer, navigation mechanism, assistant contract,
provider, OCR, VLM, installer or installed data was changed. Unreleased, not
pushed and **not independently reviewed**.

**Date:** 2026-11-02
**Repository:** authoritative root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Starting/ending HEAD:** `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472`
**Starting/ending tree:** `b8b0dd90e8b37ae667f472a9f799f1996a96db0a`
**Evidence:** `snapshots/core_results_9/`

---

## 0. Verdict

The already implemented finding-evidence experience is present and works in the
actual Tauri/WebView2 source application on an isolated synthetic
production-pipeline fixture:

- Results shows the authoritative findings and their review status.
- Selecting a finding opens the existing three-column review workspace.
- Both source and target PDFs render side by side.
- The finding's recorded native point anchors are drawn as evidence markers in
  the correct panes, with the correct drawing, relative path, page and
  identifying drawing labels.
- The accepted review decision, reviewer, revision, note and evidence origin
  are displayed.
- The contextual assistant uses the selected finding, answers from the
  persisted evidence only, and its existing link opens the same finding in the
  existing review workspace.
- Switching findings, switching projects, and a permitted contract refresh do
  not display another finding's or run's evidence.
- No console error, page error or failed request occurred.

No production defect related to this acceptance was found, so no correction was
made. This is a builder acceptance record, not an independent review or a
release acceptance.

---

## 1. Repository preservation

The worktree already contained 21 tracked modifications and 177 pre-existing
untracked entries from earlier CORE-AI/CORE-Q work before this task. They were
preserved. This task added 13 untracked report/snapshot entries and edited four
already-modified documentation files. It did not reset, clean, stash, checkout,
commit, amend, tag or push.

Task scope added only:

| Path | Kind |
|---|---|
| `CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md` | this record |
| `snapshots/core_results_9/` | sanitized evidence, fixture tools and screenshots |
| `README.md`, `TESTING.md`, `AGENTS.md`, `CHANGELOG.md` | documentation gate |

The isolated native fixture lives under `%TEMP%\kilo\core_results_9\` and is
disposable. The production tree `%LOCALAPPDATA%\Teikningayfirferd` was not used;
its last write time remained `2026-10-29 01:14:39`, matching the prior record.
No provider, model, network, OCR or VLM path was used. The debug app logged the
same environment-only Win32 job-object assignment refusal (`Access is denied`,
os error 5) recorded in earlier slices; the bridge children ran normally.

See `snapshots/core_results_9/git-state.txt`.

---

## 2. Existing presentation functions and contracts reused

No new viewer, markup generator, route, evidence store or navigation mechanism
was added. The exact existing path was traced and exercised:

```
Results findings table
  desktop/src/views/nidurstodur.ts::findingsTable
  tr[data-finding-key="visual_finding:<id>"] click
→ desktop/src/state.ts::openFindingInReview
→ selectFinding + setView("teikningayfirferd")
→ desktop/src/views/teikningayfirferd.ts::mountTeikningayfirferd
→ updatePanes
   finding.evidence.source_locations / target_locations
   sourcePane.setEvidence(...); targetPane.setEvidence(...)
   sourcePane.load(project.id, pdf.rel_path)
   sourcePane.focusActive()
   renderEvidenceNav(...)
→ renderDetailsPanel
   title, summary, detail, provenance origin, page uid, review status,
   reviewer, revision, note, review history
→ desktop/src/pdf/viewer.ts::PdfPane
   load → readSourcePdf → pdf.js render
   drawOverlay: location.rect → .evidence-box, location.point → .evidence-marker
```

Contextual assistant reuse:

```
Results assistant card
→ api.askReview(projectId, question, context)
→ desktop/src-tauri/src/commands.rs::ask_review (project/run revalidated)
→ desktop/bridge/bim_bridge.py review-assistant --project-id ... --context-json ...
→ bim_engine.review_assistant.answer_question(context=...)
→ _finding_context_answer mode "evidence" → _finding_evidence_text
   (source/target drawing, page uid, location status, recorded metadata only)
→ answer.evidence_links
→ desktop/src/assistant_context.ts::resolveFindingTarget
→ existing openFindingInReview(kind, id)
```

The contract evidence itself is built by
`review_contract.build_review_contract` →
`drawing_evidence.build_visual_finding_evidence` →
`drawing_evidence._comparison_anchor_side`. For these V1 native findings the
authoritative location is a recorded point (`pdf_x`/`pdf_y`) with status
`approximate`, not a verified bounding box; the UI therefore draws the existing
`.evidence-marker`, not `.evidence-box`.

Relevant existing tests reused or run unchanged:

- `bim_review_engine/tests/test_wp6_review_assistant.py`
- `bim_review_engine/tests/test_core_ai_6_context_assistant.py`
- `bim_review_engine/tests/test_phase5c_review.py`
- `bim_review_engine/tests/test_phase5c_bridge_review.py`
- `bim_review_engine/tests/test_v2_native_pdf_evidence.py`
- `desktop/scripts/assistant_contract_test.mjs`
- `desktop/scripts/assistant_context_test.mjs`
- `desktop/scripts/assistant_state_test.mjs`
- `desktop/scripts/layout_contract_test.mjs`

---

## 3. Fixture provenance

No existing fixture combined a persisted finding with valid source drawing
references, source/target page geometry, existing evidence markers, a review
decision and two-sided evidence. The preserved 44-sheet fixture from CORE-AI-6R
has one current finding with no source drawing, so finding-level marked evidence
was explicitly **not applicable** there. A new isolated synthetic fixture was
therefore built; it is not hand-seeded database content.

`snapshots/core_results_9/tools/build_fixture.py`:

1. writes real synthetic PDFs with PyMuPDF through the established
   `tests._core_q5_fixture` builders (printed title block, view headings, local
   scale, dimension line with extension lines, closed footprint and printed
   element mark);
2. runs them through the production path:
   `ProcessingController.start_run` → `IndexingController.index_run` →
   `DetectionController.detect` with
   `Config.native_dimension_comparison_enabled = true`;
3. requires every resulting finding to have an available source and target PDF,
   a source and target point/rectangle, a non-stale current state, and two
   target locations (the comparison anchor plus the printed reference);
4. writes one validated human review decision through
   `bim_engine.review_mutation.apply_review` (`visual_finding`, `accepted`,
   revision 1, reviewer and note) in project A only;
5. writes an isolated `projects.json` and `fixture.json` beside disposable
   `app/`, `engine/` and `webview2/` roots.

Fixture shape:

| Project | Findings | Review state | Purpose |
|---|---:|---|---|
| A | 2 | finding 1 accepted (revision 1); finding 2 unreviewed | marked evidence, review UI, finding switch |
| B | 1 | unreviewed | cross-project / cross-run isolation |

All findings expose native point anchors with two PDF sides. No finding was
manufactured in real project data and no production database was read or
written. Sanitized provenance and counts are in
`snapshots/core_results_9/fixture-summary.json`.

---

## 4. Native Tauri/WebView2 journey

Environment: actual Tauri/WebView2 **debug** source application
(`npm run tauri dev`), isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`,
`WEBVIEW2_USER_DATA_FOLDER`, CDP on `127.0.0.1:9334`, driven by
`snapshots/core_results_9/tools/native_evidence_probe.mjs`.

The application was compiled and launched from this worktree
(`bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`). No frozen or
installed artifact was executed.

### 4.1 Journeys (8/8 pass)

| # | Journey | Observed |
|---|---|---|
| 1 | Results initialization | 2 findings, 2 comparison rows, active nav `Niðurstöður`, run pill matched project A's authoritative run |
| 2 | Open accepted finding | Review layout; row `#1`, `Samþykkt`; detail title/status/reviewer/revision/note/provenance; both canvases painted; one `.evidence-marker` per pane inside the stage; `loc-approximate`; source and target drawing labels, relative paths and page 1 matched the contract; source page uid shown in provenance |
| 3 | Contextual evidence question | Context chip `Samhengi: athugasemd #1`; fresh bridge answer in **1.451 s**; 1628 chars; mentions the recorded source and target drawing, both page uids, recorded evidence notice and `staðsetning: approximate`; does not mention the other finding's drawing; `Opna athugasemd` link present |
| 4 | Assistant finding navigation | Existing link clicked; review layout opened for the same finding `#1`; detail title matched the Results row exactly |
| 5 | Switch finding | Finding 2 opened; `Óyfirfarið`, no reviewer/note; both panes and both markers present; correct drawing labels/paths/page; finding 1's drawings absent |
| 6 | Switch project | Project B loaded with run pill B; finding B1 opened; correct panes, markers, status and labels; all project-A drawings absent |
| 7 | Contextual question on project B | Chip `Samhengi: athugasemd #1` (B's own id); fresh bridge answer in **1.337 s**; correct B drawings and page uids; no project-A drawing |
| 8 | Contract refresh and return | Project A reselected; the Results content mutated (real reload, not a cached view); accepted status/reviewer/note and both-sided evidence restored; all project-B drawings absent |

Sanitized machine-readable output:
`snapshots/core_results_9/native-acceptance.json`.

### 4.2 Source / marker / navigation correctness

For every selected finding, the following were compared against the fixture's
own persisted contract projection:

- finding key and `#id` in the Results row and the review list;
- Results detail title equal to the selected row's title;
- source and target drawing identifiers in the evidence navigation;
- source and target PDF relative paths loaded into the two panes;
- page input `1` (contract page index 0);
- one evidence marker per pane, inside the PDF stage;
- evidence location badge `loc-approximate` (the honest point-only status);
- source page uid prefix in the detail provenance;
- reviewer status badge in the current-decision row, reviewer, revision and
  note only for the accepted finding;
- assistant context chip, answer drawing/page evidence and the answer's
  existing navigation link.

The marker is produced from the finding's own `location.point` by the existing
`PdfPane.drawOverlay`; no coordinate, rectangle or label is synthesized by the
acceptance driver. Markers were present only in the selected finding's two
panes, and no stale marker survived a finding, project or refresh change.

### 4.3 Console, rendering and bridge errors

- Console warnings/errors: **0**
- Page errors: **0**
- Failed requests: **0**
- A fresh assistant request spawned a real child:
  `python3.12.exe … bim_bridge.py review-assistant … --project-id <project A>
  --context-json {kind:"finding",finding_kind:"visual_finding",finding_id:1,…}`,
  parent `bim-teikningar.exe`. See `snapshots/core_results_9/bridge-timeline.txt`.
- The host could not assign the bridge child to the crash-cleanup job object
  (`Access is denied`, os error 5). This is the same environment limitation
  recorded by CORE-AI-6R/7/8; the child ran and the answer was produced.

### 4.4 Screenshots

Three synthetic-only screenshots are stored:

- `snapshots/core_results_9/screenshots/01-results-findings.png`
- `snapshots/core_results_9/screenshots/02-finding-two-sided-evidence.png`
- `snapshots/core_results_9/screenshots/03-contextual-evidence-answer.png`

They contain synthetic drawings and no client material. Concrete drawing
identifiers, project/run identities and finding titles are redacted from the
JSON evidence; the screenshots show synthetic fixture content only.

### 4.5 Documented capability vs observed behavior

| Documented capability | Observed in this run |
|---|---|
| Results lists findings with source, target, category, confidence, severity and review status | Matches |
| Selecting a finding opens the existing review workspace | Matches |
| Source and target PDFs render side by side | Matches, both painted |
| Existing evidence rectangles or points are marked | One point marker per side; the contract supplied `approximate` point anchors, not verified rectangles |
| Reviewer decision, reviewer, revision and note are shown | Matches for the accepted finding; absent for the unreviewed finding |
| Evidence provenance shows drawing, page and origin | Matches; source page uid prefix and `v1_general_annotation_anchor` shown |
| Assistant reuses the existing finding navigation | Matches at finding-item level |
| Assistant can open one specific evidence region | Not implemented (consistent with CORE-AI-4); it opens the finding at its first evidence location |

---

## 5. Minimal justified correction

**None.** The acceptance found no proven defect in the existing finding-evidence
path. No production file was changed. The only new files are the fixture tools,
acceptance driver, sanitizer, evidence and this report.

The UI correctly reported the evidence precision as approximate and used a
point marker; it did not overstate a point as a verified rectangle. The
assistant reproduced only persisted drawing/page/status facts and did not invent
a location. The cross-run checks showed no leakage.

---

## 6. Regression and performance

### 6.1 Regression results

| Suite | Result |
|---|---|
| Focused Python (assistant, review contract/write/bridge, inventory, native PDF evidence, evidence identity) | **139 passed** |
| `npm run typecheck` | PASS |
| `npm run test:layout` | **131/131** |
| `test:assistant` | PASS (17 question families) |
| `test:assistant-context` | PASS |
| `test:assistant-state` | PASS |
| `test:analysis` | PASS |
| `test:review-status` | PASS (13 scenarios) |
| `test:review-list` | PASS |
| `test:localization` | PASS |
| Rust `cargo test` | **170 unit + 3 integration passed, 1 ignored** |
| CORE-AI-8 cache safety probe (real built frontend, fake blocking IPC) | **9/9 cases**; `mixedRunDisplayed=false`, `runChangedNotice=true`, 0 console/page/request errors |
| Native acceptance driver | **8/8 journeys**; 0 console/page/request errors |

The CORE-AI-8 protections are retained: one view-reference projection per
materialized contract, no DEV dimension auto-load, projection reuse across
late/resettle renders, and a changed run is refused with an explicit notice.
This task did not modify the frontend source those protections live in.

Known unrelated conditions preserved, not claimed as passes:

- the 3 pre-existing `test:layout:browser` `verkefni` closed-`<details>` audit
  failures documented by CORE-AI-6R/7/8;
- the pre-existing `run_liveness.py: socket` offline-security audit check;
- the environment-only job-object assignment refusal.

The browser layout check was not rerun in this slice because no frontend source
changed; the deterministic CORE-AI-8 cache probe was run instead and passed.

### 6.2 Performance

- Fresh contextual evidence answer: **1.451 s** (project A) and **1.337 s**
  (project B), consistent with the CORE-AI-8 native median (~2.98 s for a
  cold-open first ask and ~0.75–1.10 s bridge child; these asks were warm-open).
- A repeated identical question can still be served from the existing in-memory
  answer cache; that is not reported as a bridge measurement.
- Both PDF panes painted and both markers were present within the driver's
  readiness window; this slice did not add a separate PDF paint benchmark.
- The CORE-AI-8 cache probe reproduced its expected projection counts and the
  run-change refusal; no projection work was added.

---

## 7. Documentation maintenance

Updated in this change:

| File | Update |
|---|---|
| `README.md` | Grounded-assistant capability row now includes CORE-RESULTS-9 native finding-evidence acceptance; report list entry added |
| `TESTING.md` | CORE-RESULTS-9 command row and §1.0t evidence section |
| `AGENTS.md` | Current-state note and the no-new-source-change boundary |
| `CHANGELOG.md` | CORE-RESULTS-9 entry (verification-only) |
| `CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md` | this record |
| `snapshots/core_results_9/README.md` | evidence inventory, isolation, reproduction and sanitization |

Inspected and correctly unchanged: `ARCHITECTURE.md` (no architecture, contract
or data-flow change), `BUILD.md` (no build, packaging or release change),
`SECURITY.md` (no credential, network or authorization change), `OPERATIONS.md`
(no recovery/operation change), `DEMO.md`, `RELEASING.md`, `GIT_WORKFLOW.md`
(no release, tag or push). Historical reports were not rewritten.

---

## 8. Remaining limitations

- **Installed/frozen GUI is NOT VERIFIED.** The proof is the source development
  application. No installer, packaged engine or native Save As was exercised.
- The fixture is synthetic. It proves the existing presentation, navigation,
  contract and assistant reuse, not real-world engineering accuracy.
- The supported marker for these V1 native findings is a point anchor with
  `approximate` status. Verified bounding boxes are not available from this
  finding producer, so the acceptance does not claim rectangle rendering for
  them.
- A finding with multiple evidence locations exposes the existing evidence
  navigator; this fixture has one point per side plus a printed target
  reference, so multi-location index switching was not separately exercised.
- The assistant's existing finding link opens the finding at its first recorded
  evidence location. Opening one specific evidence region from an answer is not
  implemented, matching the CORE-AI-4 baseline.
- The browser layout check was not rerun; its three known `verkefni` failures
  and the two existing limitations remain.
- The full single-process Python suite was not run in this slice. The focused
  Results/assistant/contract/evidence set and Rust/desktop suites were run.
- No provider, OCR, VLM, model, network or production-data path was used.
- This record is not an independent adversarial review, certification or
  release approval.

---

## 9. One next bounded recommendation

**Add one focused native acceptance for a finding with more than one supported
evidence location per side, using the existing `renderEvidenceNav` /
`PdfPane.setEvidence` index controls.**

The current fixture proves the first recorded point on each side and the
existing cross-side navigation. A multi-location synthetic finding would prove
that switching the evidence index changes the page/marker in both panes without
losing the selected finding, review decision or contextual assistant scope. It
should reuse the existing evidence navigation and should add no new viewer,
markup generator, route or evidence writer.

Do not begin that slice automatically.

---

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

with the explicit boundaries above: this slice made no production source change;
installed/frozen GUI, native Save As, packaging and release remain NOT VERIFIED.
