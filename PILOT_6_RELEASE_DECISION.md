# PILOT-6 — Release decision

**Date:** 2026-11-08
**Artifact:** `Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe`
**Installer SHA-256:** `A77086FFACF7555DBD09AF5D2FFBDD39A7752E48D3A5F8FF17E7A1CF429860B5`
**Engine SHA-256:** `A299EED572E1505327B4EECE3F69E4665195D4D6F165533FECAD7726FE4AB2E7`
**Source commit:** `bf9407b1e192f6cd34c44dd44121d0ed7ab23185` (clean)
**Signature:** **NotSigned**
**Status:** uncontrolled internal artifact; not a general signed distribution

## Decision

**READY FOR CONTROLLED PILOT HANDOFF**

The pilot is ready to be handed to an authorized technical drafter for the six
G5A qualification cases, provided the project owner supplies the authorized
44-PDF source collection separately and the drafter can import and index it in
the pilot. This is a controlled, policy-permitted, unsigned pilot — **not** a
general signed distribution release, and **not** a claim of independent human
review.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| Separate pilot identity | PASS | `tauri.pilot.conf.json`; product, identifier, executable, install/data/WebView2/uninstall identities all distinct |
| Packaging collision refusal | PASS | `Assert-PilotInstallationIsolation`; negative packaging tests |
| Clean source build | PASS | clean commit `bf9407`; manifest `source_dirty=false` |
| Frozen engine + OCR + offline WebView2 | PASS | 129 engine files, 3 OCR models, WebView2 1.3.315.17 embedded |
| Installer integrity | PASS | 343,512,214 bytes; SHA-256 recorded; manifest/checksums |
| MAIN non-modification | PASS | install/data/WebView2 tree hashes identical before, after install and after uninstall |
| MAIN still usable | PASS | unchanged binary launched with isolated roots; production data deliberately untouched |
| Side-by-side uninstall/reinstall | PASS | pilot install removed, data preserved, MAIN registration retained |
| Frozen-app core review | PASS with limitation | 44/44 pages, 13 equal type-level comparisons, 1 stored R-H1 inquiry; comparison detail, project switch, single/bulk review, restart |
| Fresh analysis | PASS with limitation | 3-page V2 offline full review completed with limits; 0 provider requests; stop captured; legacy-V1 resume refused truthfully |
| Fresh 44-sheet V2 lifecycle | PASS | fresh 44-sheet V2 run stopped at 88 planned tasks, app restarted, same run resumed to 88/88 completed (one attempt each, one run id), Results `Lokið með takmörkunum` with 43 open questions, 13 comparisons, 1 R-H1 inquiry, 0 visual findings |
| Local OCR in frozen app | PASS | 1 image-only page, 14 OCR regions, 11 advisory annotations, 0 comparisons, 0 findings |
| Qualification workflow | PASS with limitations | six cases opened; two PDF panes each; all six source panes carry an evidence box; Q4/Q6 target panes sheet-only by design; explicit interpretation reveal; drafts/decision/correction/trial |
| Synthetic/human separation | PASS | `synthetic_test` excluded from human totals; genuine sidecar empty |
| Qualification export | PASS | sanitized; no free text/paths; 0 human decisions/trials; no time-saving claim |
| Source-set binding | PASS | authorized folder digest `6e553d31…248a45` matches the package |
| Reports | PASS | management 8 pages and detailed 34 pages via real native Save As; cancel writes nothing |
| Assistant | PASS with limitation | deterministic offline answers; 0 provider responses; 0 non-loopback connections |
| Engineering integrity | PASS | navigation, stage-D/E/F, type-level equality, OCR advisory and revision relationships do not become confirmed findings |
| Regression | PASS | Python 3,069 passed / 9 skipped / 3 known failures; Rust 177+3; desktop and packaging all pass |
| No external provider / cloud | PASS | provider accounting 0; no external connection observed |
| Signing / general distribution | NOT CLAIMED | artifact is unsigned |

## Evidence index

- `snapshots/pilot_6/evidence/build.json`
- `snapshots/pilot_6/evidence/isolation.json`
- `snapshots/pilot_6/evidence/frozen-app-acceptance.json`
- `snapshots/pilot_6/evidence/qualification-integrity.json`
- `snapshots/pilot_6/evidence/regression.json`
- `snapshots/pilot_6/evidence/python-suite-isolated.json`
- `snapshots/pilot_6/evidence/main-before.json`
- `snapshots/pilot_6/evidence/main-after-install.json`
- `snapshots/pilot_6/evidence/main-after-uninstall.json`

The Python suite's three failures are the known baseline: the
`run_liveness.py: socket` audit and the two OCR title-block identity tests. No
new failure was observed. The long single-process suite was not run; the isolated
per-file runner is the accepted containment and is not reported as a
single-process green suite.

## Handoff prerequisites

1. The project owner supplies the **authorized** 44-PDF collection separately;
   the installer does not embed or redistribute source PDFs.
2. The drafter imports that collection into the pilot and runs the local offline
   full review before opening **Þátttökumat**. The package binding recomputes the
   source-set digest and refuses any mismatch.
3. A fresh V2 review can be stopped and resumed after an application restart; the
   engine reuses completed tasks and does not duplicate work. The preserved
   legacy-V1 run still truthfully refuses automatic resume.
4. The drafter accepts that the artifact is unsigned and must be handled under
   the owner's local policy. No administrator rights are required.
5. A real qualified reviewer completes the six decisions and six measurements.
   Until then all human totals are zero and no independent human review exists.

## Known limitations (not hidden)

- **Unsigned artifact.** Not signed, not generally release-ready.
- **No human reviewer yet.** No human decision or time-saving result exists.
- **Legacy-V1 resume.** The preserved run is recorded as V1; the installed UI
  truthfully refuses automatic resume and directs the operator to a new full
  review. That refusal is preserved. A fresh V2 run's stop/restart/resume was
  verified separately (88/88 tasks, one run id, no duplicate work).
- **Q4/Q6 evidence.** The source pane carries an evidence box; the target pane is
  sheet-only by design. The earlier "Q4 no overlay marker" reading was an
  automation timing artifact, not a product defect. No marker was fabricated.
- **Reference counts.** The view-reference projection reports 744 = 289 admitted
  + 408 unresolved + 45 refused + 2 self-references. The drawing-set review's 191
  review occurrences are a narrower layer (158 target-view-not-located + 33
  source-view-unresolved). The in-product package block reconciles 744/744.
- **Assistant intent coverage.** The deterministic assistant has no dedicated
  unresolved-view-reference intent; the authoritative view-reference projection
  carries that evidence.
- **G4A archive pair.** The 1,445 mm duplicate-submission equality is preserved
  in source/tests but was not re-indexed in the installed pilot because that
  archive pair is outside the 44-sheet fixture.
- **Fresh 44-sheet analysis.** A fresh 44-sheet V2 full review was run end-to-end
  in the installed pilot during PILOT-6H: 44/44 pages, 2,983 native annotations,
  4 OCR pages, 13 equal type-level comparisons, one R-H1 inquiry, zero visual
  findings and zero provider requests. The drafter still imports the authorized
  folder independently; the installer does not contain it.
- **UI resume button.** The fresh V2 stop/restart/resume was exercised through the
  same shell commands the UI uses, not by a scripted click on the UI resume
  button. Results was coherent after a UI reload; the persisted run identity,
  V2 ledger and counts were authoritative.
- **Native Save As automation.** The real Windows dialog was used, but it was
  driven by its own process/window/control ids rather than a human click.
- **MAIN live launch.** MAIN was not launched against its production data root;
  the byte-identical tree hashes are the non-modification proof, and an isolated
  launch verified the binary still runs.

## What is not claimed

- Not signed, certified, independently reviewed or generally distribution-ready.
- Not a replacement for the accepted 0.9.5 MAIN release.
- Not a completed human qualification study.
- Not a claim that navigation, type-level equality, stage-D/E/F evidence or OCR
  advisory values are confirmed engineering findings.
- Not a claim that the pilot data root or installer contains authorized client
  drawings; the source collection must be supplied separately under permission.

## Final verdict

**READY FOR CONTROLLED PILOT HANDOFF** — subject to the authorized source
collection being supplied separately and a real drafter completing the
qualification. **NOT READY FOR GENERAL SIGNED DISTRIBUTION.**
