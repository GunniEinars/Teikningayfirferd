# PILOT-6 — Frozen application acceptance

**Date:** 2026-11-08
**Application:** installed `TeikningayfirferdPILOT.exe` 0.5.3, distribution
`installed-pilot`
**Method:** the real installed executable was launched through its Windows
identity with an isolated `WEBVIEW2_USER_DATA_FOLDER` and an explicit
`tauri.localhost` CDP target. The source-development Tauri launcher was not used.
Only the identified application target was driven; no personal browser tab was
touched.

## 1. Application identity

- Window title: `Teikningayfirferð PILOT — Þátttökumat`
- `qualification_capability`: available, `distribution=installed-pilot`,
  `pilot=true`, `synthetic_test=false`, `attribution=self_declared`
- App data: `%LOCALAPPDATA%\Teikningayfirferd-PILOT`
- Engine data: `%LOCALAPPDATA%\Teikningayfirferd-PILOT\engine`
- Engine importable and startup OK.

## 2. Core review (preserved 44-sheet run)

The preserved run in the pilot's copied engine database reports:

- 44 registered pages; 2,983 native dimension annotations
  (1,485 supported / 1,113 ambiguous / 217 observed / 163 refused / 5 partial);
- 13 current equal type-level comparisons and **0** visual finding rows
  (re-queried from the installed pilot database);
- 1 stored deterministic drawing-set identifier inquiry (R-H1), not produced by
  the dimension comparator;
- the preserved G4H evidence records 5 distinct value claims represented by the
  13 comparison records (not re-counted in this session);
- coverage model 1.8.0; V1 complete; V2 not applicable for this preserved run;
- the Results page explicitly says that zero findings is not a clean engineering
  review, and that type-level equality does not establish the same physical
  instance.

Verified interactions:

- Results opened and the comparison list loaded.
- Comparison detail #1 opened with both PDF panes and evidence overlays; the
  marker step control worked.
- Comparison detail #2 opened with `C50.131` / `C50.134`, both PDF panes and
  overlays.
- Project switch to the empty control project and back worked.
- Single finding review: accepted, revision 1, note recorded.
- Bulk review: confirmation showed the exact 1 affected finding; cancel changed
  nothing; applying “Frekari rannsókn” (deferred) wrote revision 2 with a
  per-finding note and preserved the earlier accepted decision in history.
- Restart: the review contract still reported `deferred`, revision 2, the note
  and the recorded reviewer. Accepted review was preserved, not duplicated.

## 3. Fresh analysis on a small real source set

A fresh project (`PILOT-6 small review`) was created through the installed app's
own `create_project` command with three real PDFs, then a full offline review was
started from the installed UI.

- Extraction/index: 3 of 3 pages.
- V2 offline engineering: 6 planned tasks, 6 completed.
- V1: complete; V2: partial; 83 open conditional questions; completed with
  limitations.
- Provider requests: 0.
- Processing errors: 0; analysis job error: null.
- Stop was captured during an earlier run: the UI showed `Stöðvað` and preserved
  the partial state.
- Resume after that stop was **not** offered as an enabled action. The UI
  explained that the run is recorded as a legacy V1 run and that automatic resume
  in the current full review is not supported; it directs the operator to start a
  new full review. This is a truthful, fail-closed refusal, not a silent
  fallback. A successful stop→resume cycle on this legacy run is therefore
  **NOT VERIFIED** and remains refused.
- **PILOT-6H fresh-V2 proof:** a deliberately fresh 44-sheet V2 review was stopped
  after the durable ledger had planned 88 tasks, the application was restarted,
  and the same run resumed to 88/88 completed tasks (0 failed, 0 uncertain, one
  attempt per task, one run identity). Results then reported the run as
  `Lokið með takmörkunum` with 43 open conditional questions, 13 equal type-level
  comparisons, one stored R-H1 inquiry and zero visual findings. The fresh V2
  stop/resume claim is separate from the preserved legacy-V1 refusal.

## 3b. Local OCR runtime

One image-only scanned drawing (no native text layer) was imported and analysed
through the installed pilot with local OCR enabled by the full-review action.

- 1 page required OCR; 1 page completed OCR; 0 incomplete.
- 14 OCR regions inspected; 14 completed; 0 unread.
- 11 printed dimension annotations were recovered by local OCR and remained
  **observed/advisory**; 0 were geometry-corroborated, 0 comparisons were
  admitted, and 0 findings were created.
- Coverage is truthfully `partially_analyzed`; the page has no native text layer
  and no authoritative subject binding. One V2 terminal task failure and one
  open conditional question were recorded, consistent with the limitation.
- Provider requests: 0.

This proves the approved OCR/ONNX payload runs in the frozen pilot, not merely
that it is present in the package.

## 4. Qualification workflow

The pilot capability is present in the installed build. The G5A package loaded
against the preserved 44-sheet run (`source_set_sha256` prefix `6e553d311163`,
task asset 1.0.0).

- All six neutral question cards were opened.
- Each evidence modal opened two PDF panes (2 canvases per case).
- **PILOT-6H recheck:** all six source panes carry an evidence box. Q4 (the
  uncertain/withheld relationship case) shows a box around the printed callout on
  SHEET-014; its target pane is sheet-only because the case has no target-view
  bbox. Q6 is the same shape. The original PILOT-6 "Q4 had no overlay marker"
  reading was a timing/measurement artifact in the automation, not a product
  state. The corrected per-case observation is in
  `snapshots/pilot_6h/evidence/q4-evidence.json`.
- The neutral question and the “Sýna túlkun kerfisins” reveal were separate; the
  engine interpretation warning was absent before the explicit reveal and present
  after it.
- The real session left all human decision/trial fields empty and created no
  genuine sidecar.
- The authorized 44-PDF source folder was hashed independently: its combined
  sorted content digest is exactly `6e553d31…248a45`, matching the package's
  `source_set.combined_source_sha256`. A fresh import of the authorized folder is
  therefore content-bound to the package. A full fresh 44-sheet analysis in the
  pilot was **not** run end-to-end in this acceptance (the preserved run was used
  for the case evidence); the drafter must perform that import/analysis first,
  and the app will refuse any mismatch.

A separate synthetic session was run with isolated `%TEMP%` app/engine roots and
`BIM_QUALIFICATION_SYNTHETIC=1`:

- a draft, a decision, a correction with an explicit supersession link, another
  draft and a timed trial were recorded;
- all records carried `record_class=synthetic_test` and `counts_as_human=false`;
- the draft, correction and trial survived an application restart;
- the sanitized export reported 0 completed human decisions, 0 human trials,
  2 drafts, 1 synthetic decision excluded, 1 synthetic trial excluded, 0/3
  completed trial pairs, no time-saving claim, no free text and no file paths;
- the synthetic sidecar was isolated from the genuine pilot root and removed
  after acceptance.

## 5. Reports

Both report kinds were generated from the installed UI and saved through the
real Windows Save As dialog, addressed by the dialog's own process/control ids.
No file was written to the default Documents folder.

| Report | Pages | Bytes | SHA-256 |
|---|---|---|---|
| Management (`Stjórnendayfirlit`) | 8 | 334,588 | `8AB8DDE2F91573639477A813BA6F4D04BB66B55695EDB6B3A3392C8527BED49B` |
| Detailed (`Verkfræðileg greinargerð`) | 34 | 1,361,396 | `C3A3C137E68F4ECAFAE013F9EB8EAEA676E74E6871E6CC1F833175BE29F3E070` |

The detailed report contains the deferred finding, 0 confirmed items, the
type-level scope statement and the coverage limitations. The management report
contains the type-level and coverage disclaimers. Cancelling the Save As dialog
produced no file.

## 6. Assistant

The assistant is the existing deterministic offline projection over the review
contract. No model, provider, API key or network connection is used.

- Comparison question: 1 stored finding; 13 equal comparisons; 44/44 pages
  assessed; the answer explicitly limits equal values to the compared
  measurements.
- Open-items question: 1 drawing with 1 open/unreviewed item.
- Unresolved view-reference question: the deterministic intent classifier treated
  it as an open-items question and answered as above. The assistant has **no
  dedicated unresolved-view-reference intent**; the authoritative view-reference
  projection reports 744 references: 289 admitted navigation links, 408
  unresolved, 45 refused and **2 self-references** (289 + 408 + 45 + 2 = 744),
  plus 244 distinct view pairs, 10 target drawings, 104 target views, and 0 native
  subject bindings/comparisons. Navigation is not correspondence. The separate
  drawing-set review reports **191** review occurrences in 26 groups (158
  target-view-not-located + 33 source-view-unresolved); that is a narrower
  evidence layer, not a second total. See
  `snapshots/pilot_6h/evidence/reference-reconciliation.json`.

Provider accounting was available and showed: configured false,
attempted_external false, used_external false, 0 total provider responses.
At the process level, the pilot had only a loopback CDP listener and **0**
non-loopback established connections.

## 7. Engineering integrity

The installed pilot did not turn any of the following into a confirmed finding:

- printed view navigation (289 links remain navigation evidence);
- stage-D geometric spans (2,983 annotations, 1,485 supported);
- stage-E semantic labels (not promoted to comparisons without the same-subject
  property pair);
- stage-F region/assembly links (0 subject bindings admitted);
- type-level equality (13 equal records are type-level, not same-instance);
- OCR advisory readings (not comparison-eligible from OCR text alone);
- unresolved revision relationships (navigation only, `comparison_admitted=false`).

The G4A 1445 mm equality remains preserved in source/tests; the archive pair is
not part of the 44-sheet pilot fixture and was not re-indexed in the installed
pilot. G4B–G4H and G5A behaviour is carried by the frozen engine and was
exercised where the fixture contains the relevant evidence.

## 8. Errors and logs

- No JavaScript errors or unhandled rejections were observed while navigating
  Results, Review, Qualification and back to Results.
- Native stdout and stderr were empty on a clean launch.
- No Windows Application error events for the pilot process were found in the
  two-hour window.
- The fresh analysis job reported `error: null` and 0 processing errors.

## 8b. Clean first-run state

After the acceptance evidence was captured, the pilot's own data root was cleared
of the copied acceptance projects and engine data. The installed pilot was then
launched again: it showed `Engin verkefni ennþá`, the PILOT badge/banner and
`installed-pilot`, and it created its own empty data root. MAIN remained
untouched. This leaves the installed pilot in a clean first-run state for the
owner to inspect; the installer itself never contains acceptance data.

## 9. Limitations

- Q4's source pane carries an evidence box; its target pane is sheet-only by
  design. The earlier "no overlay marker" reading was an automation timing
  artifact, corrected by the PILOT-6H recheck.
- The assistant has no dedicated unresolved-view-reference intent.
- Resume is refused for the legacy V1 preserved run; that fail-closed refusal is
  preserved. A fresh V2 run's stop/restart/resume was verified separately in
  PILOT-6H (88/88 tasks, one run identity, no duplicate work).
- The G4A archive pair is not in the pilot fixture.
- No real human reviewer decision exists; all automated records are synthetic.
- The installer is unsigned.
