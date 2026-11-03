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

Completed against the installed applications on the isolated 44-sheet copy:

- Detailed report selected in the Results report card; native Windows Save As
  dialog opened and accepted Save.
- The dialog's own default location was the registered drawing folder. The app
  wrote a valid detailed report there; the automation then immediately relocated
  it to the isolated evidence folder and removed it from the drawing folder. No
  source PDF was modified.
- 0.9.0 evidence: 47 pages, 1,763,055 bytes, SHA-256
  `587D29AF589159C2416D5103263C83802570669D2F20AA321CBF0CD2EBBDC207`.
- Final 0.9.2 evidence: 47 pages, 1,763,047 bytes, SHA-256
  `25FCE9A28AFA3DFD2673EFCD3FB1BC90FFAB63964D2341319EC32344FC47AF06`.
- Both texts contain the detailed report title and the expected coverage/
  comparison/finding sections.

No reproducible application defect was found in the detailed report save path.
The remaining automation limitation is that the Windows dialog's default folder
is the registered drawing folder; the report is relocated after saving.

Evidence: `snapshots/final_ui_truth/detailed-save-as.json`.

## 5. Candidate handling

Production source changed, so the accepted 0.9.0 installer and USB delivery were
not treated as the final candidate.

### 5.1 Source checkpoints

| Commit | Contents |
|---|---|
| `66a44c8` | prior 0.9.0 gate/owner-install/USB documentation checkpoint |
| `b972ceb` | status loading/merged-contract correction, resume guidance, structured failure kind, OCR refresh, tests and first evidence |
| `a01ddcf` | stopped/interrupted/partial badge truthfulness; **built as 0.9.2** |

The release build recorded `source_commit=a01ddcfc443f56b5532cc7a17cc5ba519409e4cb`,
`source_dirty=false`, `source_override=false`. The documentation successor
`3a4681b` records the accepted candidate, installed evidence and USB hashes; it
changes no production source.

### 5.2 Intermediate 0.9.1 (not delivered)

`Teikningayfird-Setup-0.9.1-x64.exe` (SHA-256
`52FAB21C021ABB247007AA91CA86D709EB4B5D9E1BEF058656EF93864361BCD5`,
342,158,689 bytes) was built from `b972ceb` and installed/tested. It corrected
the status display and resume guidance, but the stopped/interrupted badges still
said "hægt að halda áfram". It was superseded by 0.9.2 and is preserved only in
`dist/phase6c/release/`; it was not delivered to the USB and is not the pilot
candidate.

### 5.3 Final candidate 0.9.2

| Item | Value |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.2-x64.exe` |
| Package version | **0.9.2** |
| Installer bytes | 342,339,279 |
| Installer SHA-256 | `7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B` |
| Main executable SHA-256 | `C540DA470E724B9106EE6C0A45758CBCCD80BAA453CF02385CD40008897A85B2` |
| Engine executable SHA-256 | `788475A6EAD2A4A43B1D70DF4550D0836836B67A114F79714CA456A52562BBCF` |
| Engine tree SHA-256 | `949984560d892a9a35c0ba229e03b9ebd98909808cd382b021c5a15a387b5e28` |
| Engine files | 128 |
| OCR marker SHA-256 | `0D54A7636E9B77BE809AD6203650A8F657D2CC0EC6FD5A254B3ED3BF897F5E39` |
| OCR models | 3 verified (`cls`, `det`, `rec`) |
| Offline WebView2 | 1.3.307.15 |
| Signature | NotSigned |

OCR packaging was verified twice: the builder's staged-marker validation and the
installed engine's `ocr-status --offline-full-review` (`state=available`,
`models_verified=true`, `qualification.authorized=true`, composite
`8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`).

### 5.4 Installed acceptance on MAIN

- 0.9.1 → 0.9.2 installed over MAIN with current-user permissions. The 0.9.0,
  0.9.1 and 0.9.2 artifacts are each preserved in `dist/phase6c/release/`.
- Pre-upgrade backups were created and verified:
  - `C:\Users\goe\Teikningayfirferd-backups\0.9.0-pre-0.9.1-20261103-221328`
  - `C:\Users\goe\Teikningayfirferd-backups\0.9.1-pre-0.9.2-20261103-223255`
  - each: 2,819 data files, 18 SQLite databases, 0 integrity failures.
- After install: 2,851 files in the live data root, 18 SQLite databases, 0
  integrity failures; all project and review data preserved.
- Installed app hashes match the 0.9.2 manifest exactly.
- Defender custom scans of the installer and the installed application directory
  found no threats; no exclusion was added.
- Installed UI journeys on 0.9.2:
  - 44-sheet V2 run: 0/100 samples showed the false `not run`/`OCR unknown`
    pair; 43/100 in-flight samples showed the loading placeholder; the settled
    state was `V2 = Að hluta`, 13 current comparisons, OCR available
    (`snapshots/final_ui_truth/status-display-installed-092.json`).
  - synthetic V1 early-stop fixture: status badge `Rofið`, the fresh-full-review
    guidance, a disabled Resume button and an enabled fresh-review button; the
    engine guard was unchanged (`snapshots/final_ui_truth/resume-guidance-092.json`).
  - detailed native Save As: 47 pages, 1,763,047 bytes, SHA-256
    `25FCE9A28AFA3DFD2673EFCD3FB1BC90FFAB63964D2341319EC32344FC47AF06`,
    verified detailed content, relocated from the dialog's default folder
    (`snapshots/final_ui_truth/detailed-save-as-092.json`).

### 5.5 USB delivery

The superseded `D:\Teikningayferd-0.9.0` delivery folder was archived to
`C:\Users\goe\Teikningayfirferd-usb-archive\Teikningayferd-0.9.0-20261103-223936`
and replaced on the removable USB by `D:\Teikningayferd-0.9.2`:

| USB file | SHA-256 |
|---|---|
| `Teikningayfirferd-Setup-0.9.2-x64.exe` | `7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B` |
| `LEIDBEININGAR_IS.md` | `BD28867CE5DB8B4EBEAA558AC84116A852C2E67B3AC79922CF4AD66D65F2C44E` |
| `THAKMARKANIR_IS.md` | `B81FFC429C0E20D19DA97362E981284D1B09B7FE5C5D80839B236799B73A7F71` |
| `SHA256SUMS.txt` | recorded on the USB |

All three file hashes were recomputed from the USB and matched `SHA256SUMS.txt`;
the USB installer hash also matches the dist artifact and the build manifest. The
unrelated `D:\Forritun` folder was not touched.

## 6. Limitations

- The source-dev status probe deliberately used the slower development bridge;
  its long loading window is a development-environment timing, not an installed
  release measurement.
- Installed 0.9.2 still shows the truthful loading placeholder for a few seconds
  while its status processes start (43/100 samples at ~200 ms, about 8.6 s in
  this cold-start run). The important correction is that those samples say
  `Sæki stöðu greiningar…`, never `not run`/`OCR unknown`.
- The detailed Save As automation accepted the dialog's default folder and
  relocated the artifact; the Windows dialog itself was not made to select an
  arbitrary destination by automation.
- The intermediate 0.9.1 build corrected the status and resume copy but still
  had the old stopped/interrupted badge; it is preserved in `dist` and was not
  delivered. 0.9.2 is the final pilot candidate.
- This work does not change the unsigned/general-distribution classification.
  MAIN and USB handling is limited to the owner-authorized controlled
  technical-drafter pilot.
