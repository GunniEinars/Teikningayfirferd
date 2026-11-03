# FINAL UI TRUTH AND PILOT POLISH — 2026-11-03

**Class:** owner-authorized final UI truthfulness correction and controlled-pilot
polish. This is not a new architecture, OCR, engineering-comparison or installer
research slice and it does not change persisted analysis.

## 1. Scope and starting point

The owner-authorized MAIN upgrade to 0.9.0 and the USB transfer had succeeded.
The accepted 0.9.0 artifact and the USB delivery were preserved throughout this
work:

| Item | Value |
|---|---|
| Installed version before this work | **0.9.0** |
| Installed main executable SHA-256 | `4FAE7B4C329AE80DAF9709D1B089C5B5D366D1DBEBF055FDED9F55CCC57CBBEB` |
| Installed engine SHA-256 | `3E9986A67C35CD9E172981F84F9DD69001577FEA88A2005D9D5A37B68A254041` |
| Original installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` |
| Original installer SHA-256 | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` |
| USB delivery | `D:\Teikningayferd-0.9.0` (three files plus `SHA256SUMS.txt`) |
| USB verification | all four files byte-identical and re-hashed; installer and documents matched the recorded values |

## 2. Results status truthfulness

### 2.1 Root cause (proven)

The stored analysis was correct. The discrepancy was a **loading/placeholder
projection**, not stale or incorrect persisted analysis and not a different run:

- The project page's **Framvinda greiningar** card rendered the empty state
  `Greining hefur ekki verið keyrð.` while the five project-scoped reads
  (contract, run-status, visual-status, OCR-status, job) were still in flight.
- Its OCR callout rendered `Staðbundin OCR: staða ekki þekkt.` for the same
  reason: `state.ocrStatus` was still `null`.
- The card's V2 row also had a projection inconsistency: the core `run-status`
  reconciliation is occurrence accountability only and carries **no V2
  projection**, but the UI's fallback order preferred it over the merged review
  contract. Any moment in which `visualStatus` was unavailable could therefore
  show `V2 verkfræði — Greining hefur ekki verið keyrð.` even though the contract
  contained the completed V2 result.
- OCR status was refreshed only on project selection. It was neither subscribed
  by the project view nor re-read when a run finished, so a failed or slow first
  probe could leave `unknown` on screen.

Installed-0.9.0 reproduction on an isolated byte copy of the preserved 44-sheet
V2 run (the source PDFs and the MAIN data root were not modified):

- `run-status` reconciliation contained no `v2` key.
- `visual-status` contained `v2.status=insufficient`, `v2_complete=false`,
  `unresolved_mandatory=43`; the review contract contained 13 current
  comparisons.
- Sampling the rendered card every ~200 ms while selecting the project:
  **23 of 100 samples** (about 4.5 s) showed both `Greining hefur ekki verið
  keyrð.` and `Staðbundin OCR: staða ekki þekkt.` before the correct state
  (`V2 = Að hluta`, OCR available) appeared.

Evidence: `snapshots/final_ui_truth/status-display-baseline.json`.

### 2.2 Correction

Smallest proven production correction, presentation/read-only only:

- `desktop/src/state.ts` adds an explicit `statusLoading` flag for the
  project-scoped status reads. A rapid A → B project switch cannot let the older
  selection clear the newer loading state.
- `desktop/src/views/verkefni.ts` uses the new pure projections in
  `desktop/src/analysis_view_state.ts`:
  - loading placeholder (`Sæki stöðu greiningar…`) while the reads are in flight;
  - explicit unavailable message when a contract exists but the run-status
    projection could not be read;
  - `not run` only when no persisted contract/status exists at all;
  - OCR `loading` is distinct from `unknown`;
  - the reconciliation source order is visual/V2 poll → merged review contract →
    core run-status fallback, so a V2-less fallback can never shadow the merged
    V2 projection.
- OCR status is now subscribed by the project view and re-read when a run
  finishes (`pollOnce`), and it is included in the persisted-selection startup
  path.
- No persisted analysis, comparison admission, finding, contract value or PDF
  content was changed.

Regression tests:

- `desktop/scripts/analysis_view_state_test.mjs` (`npm run test:analysis-view`)
  covers source priority, loading/unavailable/not-started, OCR
  loading/unknown/ready, historical-V1 resume guidance and the structured
  V2-refusal predicate.
- `layout_contract_test.mjs` adds wiring checks for the loading placeholders,
  the merged-contract fallback and the fresh-review guidance.

### 2.3 Real UI verification

Source Tauri/WebView2 dev app against the isolated 44-sheet copy, selecting the
project while sampling the card every ~200 ms:

- **0 of 100 samples** showed the false `not run`/`OCR unknown` pair.
- All 100 in-flight samples showed the truthful loading placeholder.
- When the slow source-dev status reads failed, the card settled from the merged
  contract on `V2 = Að hluta` / 13 comparisons / 43 mandatory questions, and the
  OCR callout settled on the real local capability state instead of `unknown`.

Evidence: `snapshots/final_ui_truth/status-display-after-source.json`.

## 3. Stop/resume communication

The engine guard was **not** weakened. A resume of a run that was not created as
a V2 run is still refused by `select_analysis_mode(..., is_resume=True)`.

UI correction:

- When the installed review mode is active and the contract describes a
  historical/non-V2 run, the progress card now shows
  `analysis.resume.v2FreshRequired` — start a new full review — instead of the
  contradictory `Hægt er að halda greiningu áfram`. The existing Resume control
  remains disabled with the explanatory tooltip.
- The bridge now carries the engine's machine-readable `error_kind` into
  `JobState.failure_kind`. If a refusal still reaches the UI, the card renders
  the same fresh-review guidance instead of the raw engine sentence.
- A resume request no longer shows the premature toast
  `Greiningu haldið áfram.`; it shows the truthful
  `Beiðni um að halda greiningu áfram send.` and the card reports the actual
  outcome.
- The stopped/interrupted/partial status badges no longer append
  `— hægt að halda áfram`; they state the status only. The progress card still
  says explicitly when a resume is available, and the fresh-review guidance is
  shown when it is not.
- A fresh full review is the next action and reuses completed extraction work;
  the engine's recovery/resume semantics and full-review admission are unchanged.

## 4. Detailed PDF native Save As

Completed against the installed 0.9.0 application on the isolated 44-sheet copy:

- Detailed report selected in the Results report card; native Windows Save As
  dialog opened and accepted Save.
- The dialog's own default location was the registered drawing folder. The app
  wrote a valid 47-page detailed report there; the automation then immediately
  relocated it to the isolated evidence folder and removed it from the drawing
  folder. No source PDF was modified.
- Verified file: 1,763,055 bytes, 47 pages, SHA-256
  `587D29AF589159C2416D5103263C83802570669D2F20AA321CBF0CD2EBBDC207`;
  the text contains the detailed report title and the expected coverage/
  comparison/finding sections.

No reproducible application defect was found in the detailed report save path.
The remaining automation limitation is that the Windows dialog's default folder
is the registered drawing folder; the report is relocated after saving.

Evidence: `snapshots/final_ui_truth/detailed-save-as.json`.

## 5. Candidate handling

Production source changed, so the accepted 0.9.0 installer and USB delivery are
**not** treated as the final candidate. This section is completed after the
rebuilt release-channel installer is verified; the accepted 0.9.0 artifact,
MAIN data and the existing backup are preserved until then.

(To be completed: source checkpoint, installer identity, OCR packaging
verification, installed regression journeys, MAIN update and USB replacement.)

## 6. Limitations

- The source-dev status probe deliberately used the slower development bridge;
  its long loading window is a development-environment timing, not an installed
  release measurement.
- The detailed Save As automation accepted the dialog's default folder and
  relocated the artifact; the Windows dialog itself was not made to select an
  arbitrary destination by automation.
- This work does not change the unsigned/general-distribution classification.
  MAIN and USB handling is limited to the owner-authorized controlled
  technical-drafter pilot.
