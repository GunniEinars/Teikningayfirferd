# CONSTRUCTION REVIEW-33 — Acceptance

Date: 2026-11-11
Status: implemented in source, uncommitted, unreleased, not pushed, not
independently reviewed, no installer built or installed.

CR33 is an integration and acceptance slice. It does not add an engineering
detector, comparator, provider, OCR model, schema or scheduler. It completes the
user-assisted drawing-addition workflow, corrects one misleading process
diagnostic, and establishes the source-application evidence needed to decide
whether a disposable frozen BETA candidate acceptance may be authorized.

## 1. Source and checkpoint integrity

- Repository root: `C:/Users/goe/Build/Formatting/Yfirferð teikninga númera sniða`.
- HEAD `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`, branch
  `review/stage3-source-freeze-2026-10-23`.
- The CR30 source checkpoint
  `C:/Users/goe/Build/_archive/teikningayfirferd/cr30-source-final-20261111T1315Z`
  verifies read-only against its own manifest: **2,866 / 2,866 files, 0 missing,
  0 SHA-256 mismatches**. Nothing was written into the checkpoint.
- A new CR33 checkpoint
  `C:/Users/goe/Build/_archive/teikningayfirferd/cr33-source-final-20261111T1915Z`
  contains **3,239 files / 461,127,866 bytes** with **0 SHA-256 mismatches**;
  the second manifest pass added only `manifest.json` itself. The copy excludes
  `.git`, `.venv-ocr`, `node_modules`, generated `dist`, engine data caches and
  Python bytecode.
- No reset, stash, discard, stage, commit, push, tag, package, install or
  publish. MAIN, PILOT, USB, installed databases and the authorized original
  drawing folder were not modified.
- Working tree remains intentionally dirty (accumulated CR1–CR32 work plus
  CR33); see `snapshots/construction_review_33/source-verification.json`.

## 2. Reused versus added

Reused: project registry, source-folder discovery, ordinary review job,
reference reconciliation, finding lifecycle, review service and events, source
freshness, Results/Review/coverage, reports, assistant, native dialogs.

Added: `choose_pdf_files` and `add_source_drawings` Tauri commands, their API
and result types, one Results card action with explicit confirmation and
re-analysis offer, and three Rust unit tests. The bridge crash-cleanup
diagnostic now distinguishes an exited child from a live assignment failure.
Full detail: `CONSTRUCTION_REVIEW_33_USER_DRAWING_WORKFLOW.md` and
`CONSTRUCTION_REVIEW_33_JOB_LIFECYCLE.md`.

## 3. Fresh 115 → 116 UI add-back

Real Tauri/WebView2 debug application against an isolated disposable project.

| Step | Result |
|---|---|
| New Project wizard, 115 PDFs | 115/115 registered; ordinary local review completed |
| Before add | 19 findings; 24 equal comparisons; **14 missing targets / 89 occurrences** |
| Omitted sheet | `21031-TC-902-20100-3-00-001`, 21 occurrences on A41/A42/A44 |
| Source evidence | row opened Review with the source PDF and recorded location; target pane empty |
| Reviewer action | `Þarfnast frekari rannsóknar` saved (finding 1, revision 1, event 1) |
| In-app supply | `Bæta við teikningum…` → native picker → confirmation "1 valin PDF" → copy |
| After add | 116 drawings; new run `run-20261111-172936-4255a0f1` |
| After re-analysis | **13 missing targets / 68 occurrences**, 18 findings, 24 equal comparisons |
| Resolved target | no longer an active completeness item |
| New engineering comparisons | **0**; the added sheet had no admissible shared subject |

The added file hash equals the authorized original
(`0743BD562605B6B0F76A57978F3C2F4FB4E2D9BCD6B34C78D3B10E0BBEC673B6`); the
original was not modified and no file was overwritten.

## 4. Correct missing-target and occurrence counts

The counts are different units and are presented as such:

- 67 absent `callout_target` + 2 absent `body_standalone` = 69 absent references.
- 1 absent reference is a foreign-project identifier
  (`31031-TC-902-20100-3-00-005`) and is reported as reference quality, not as a
  missing drawing.
- Therefore 68 document-completeness occurrences across 13 unique missing
  targets, in 13 findings.
- 12 ambiguous callout occurrences are grouped into 4 reference-quality
  findings; with the foreign one, 5 reference-quality findings. Total 18.
- 450 `note_reference` tokens are steel/product designations, not drawing
  references, and are not promoted to missing drawings.

A target referenced 21 times remains one missing target with 21 navigable source
occurrences. No evidence is hidden to reduce the headline count.

## 5. Review-event history after resolution

- Old run: 19 findings, one deferred review (finding 1, revision 1, event 1,
  origin `human_reviewer_local`, timestamp recorded).
- New run: 18 findings, none reviewed. The resolved item is absent, so no
  obsolete acknowledgement remains active.
- The earlier human acceptance was not transferred to any changed claim.
- No duplicate finding or comparison row was created.

## 6. Bridge Job warning

Root cause: `AssignProcessToJobObject` on an **already-exited** child returns
Win32 **5 (`ERROR_ACCESS_DENIED`)**. The old warning described that as a live
containment failure. Reproduced by a Win32 probe and the new Rust test. Nested
assignment itself succeeded in the controlled probe and in the live app.

Correction: `assign_child` checks `try_wait()` on failure and reports an exited
child truthfully; a genuine live failure still reports the Win32 code plus the
parent-job/enclosing-job diagnostic. No suppression, bare-PID kill or blanket
breakaway flag. CR29 OCR containment is untouched.

## 7. Process cleanup and crash tests

- Clean close: app exited, 0 bridge children, 0 real `bim_bridge.py` processes.
- Forced crash during a live `review-report` bridge call: app PID 21064 killed;
  live child PID 28688 dead within 8 s; no orphan; no partial report.
- Restart after the forced kill: both projects and all runs intact; no partial
  artifact.
- Multiple review starts: no orphan accumulated.
- OCR containment: `tests/test_construction_review_29_ocr_timeout.py` **22/22
  passed** in the isolated suite (Job termination, GIL-holding stall, suspended
  creation, environment isolation).

Residual limitation: the frozen/installed runtime was not exercised, and a
naturally occurring long OCR stall was not reproduced.

## 8. Windows Results, source PDFs and assistant

- Results: 116 pages, model 1.25.0, full reading coverage, V1 complete, V2 not
  applicable (V1 run), 0 OCR pages, truthful partial engineering coverage.
- Review: source PDF and recorded location, target pane empty before the add.
- Missing card: 14 → 13 targets and 89 → 68 occurrences, with source drawings,
  occurrence count and reviewer state; add/open/re-analysis actions visible.
- Assistant: `24 samanburðir skráðir ... 22 ólíkum gildisviðföngum`, consistent
  with the contract; no model, provider or network.
- Reports: both kinds generated from the same persisted run.

## 9. Native Save As

- Management: Windows native Save As, 9 pages, 359,482 bytes.
- Detailed: Windows native Save As, 113 pages, 4,035,844 bytes.
- Cancel: Escape, no file created.
- A direct bridge call independently produced a 9-page management report.

## 10. Regression and historical OCR status

See `CONSTRUCTION_REVIEW_33_REGRESSION.md`. Frontend contracts and the rendered
browser card passed (with the 3 pre-existing `verkefni` audit failures), Rust
passed 183 unit + 3 integration, and the isolated Python suite ran 290 files
with **3,498 passed / 37 skipped / 7 failed / 0 errors** in 2,315.9 s. Five of
the seven failures were stale pre-CR31 marker-kind fixtures in three files; they
were corrected test/fixture-only and now pass 3/3 and 13/13. The remaining two
are the known Verkís OCR identity baselines, and the known Stage 3 real-OCR file
timed out/crashed at the 600 s cap. None is a CR33 regression. The single-process
suite was not run, so long-lived native-process safety is not claimed.

## 11. Full source-app acceptance decision

**PASS for the bounded CR33 source-application scope**: the missing-drawing user
journey is complete end to end, the review history is truthful, both reports
save through the native dialog, restart and idempotence hold, and a live bridge
child is cleaned up on forced termination.

This is a self-acceptance. It is not independently reviewed and it is not
installed/frozen acceptance.

## 12. Frozen candidate readiness — not released

The frozen engine/installer pipeline was inspected read-only and a candidate
acceptance plan is recorded in `CONSTRUCTION_REVIEW_33_FROZEN_CANDIDATE_PLAN.md`.
No installer was built, installed or published. The source change does not
require a schema, index-rule or packaging change, but a frozen build must be
produced from this exact source and verified (private OCR worker sentinel, Job
containment, bundled models, clean install, native Save As, stop/resume/restart,
database safety, genuine upgrade, uninstall boundaries).

## 13. Engineering coverage truth

- Native structural checks, opening/schedule checks, GK coordination, raster
  R-J1 and drawing/reference navigation: unchanged from CR32.
- Same-subject cross-drawing comparisons: **not improved**; still no admissible
  value-independent pair in this collection.
- Genuine cross-discipline comparisons: **not established**.
- Missing-drawing user workflow: **now complete in source** (this slice).
- Reviewer/reporting lifecycle: **verified** for this source app.
- Windows source-app stability: **verified** for the tested journeys; the
  dev-wrapper exit observation is recorded and not explained.
- Frozen/installed behaviour: **not verified**.

## 14. Single owner decision required

The remaining decision is a delivery decision, not an engineering-detection
decision:

> Authorize a separately scoped, disposable frozen Engineering BETA candidate
> acceptance: build one unsigned PILOT/qualification-channel installer from this
> exact source, install it only into an isolated disposable Windows profile/VM,
> and repeat the CR33 journey (fresh review, add-back, native Save As, stop/
> resume/restart, database safety, uninstall/upgrade boundaries). Do not
> distribute, install over MAIN, push or tag.

Until that authorization, CR33 remains unreleased source work.
