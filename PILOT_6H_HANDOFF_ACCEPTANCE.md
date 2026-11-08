# PILOT-6H — Final pilot reconciliation and controlled drafter handoff

**Date:** 2026-11-08
**Artifact:** `dist/pilot/20261108-01/Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe`
**Installer SHA-256:** `A77086FFACF7555DBD09AF5D2FFBDD39A7752E48D3A5F8FF17E7A1CF429860B5`
**Installer bytes:** 343,512,214
**Source commit:** `bf9407b1e192f6cd34c44dd44121d0ed7ab23185` (clean canonical tree)
**Signature:** **NotSigned**
**Rebuild:** **None.** The original qualified installer and hash are retained.
**Independent review:** none in this slice; this is an implementation/acceptance
record, not independent certification.

## 1. Verdict

**READY FOR OWNER-AUTHORIZED HANDOFF.**

The owner receives one unchanged, internally qualified pilot installer and a
local handoff directory. The artifact is unsigned and is suitable for a
controlled, policy-permitted technical-drafter pilot only. No push, tag, MAIN
upgrade, USB modification or distribution was performed.

## 2. Reference count reconciliation

The 44-sheet preserved run has **744** view-reference records. The status
population is:

| Status | Count |
|---|---:|
| Admitted navigation links | 289 |
| Unresolved | 408 |
| Refused | 45 |
| Self-references | 2 |
| Ambiguous | 0 |
| **Total** | **744** |

289 + 408 + 45 + 2 = 744. The earlier 742 sum omitted the two
`view_links_self` records. There is no lost or double-counted reference.

The 408 unresolved links break down as:

- 158 printed callouts whose target drawing is present but whose unique printed
  target view was not located (`no_printed_view_label_match`);
- 250 records that are not a printed callout (`not_a_printed_callout`): 44
  title-block identities, 154 body/standalone references and 52 note references.

The 45 refused links are all `source_view_unresolved`.

The separate drawing-set review reports **191** review occurrences in **26**
groups:

- 158 target-view-not-located occurrences;
- 33 source-view-unresolved occurrences.

That is a narrower evidence layer, not a second total. Of the 408 unresolved
links, 158 are in the review layer and 250 are not; of the 45 refused links, 33
are in the review layer and 12 are resolved at document level or self. The
drawing-set reconciliation accounts for all 744 records: 44 title block + 121
self references + 288 view-resolved + 100 document-resolved + 191 review = 744.

**Classification:** distinct evidence layers, correct contract counts, and one
presentation omission (the status badges do not show the 2 self-links). The
authoritative package block already reconciles 744/744. The corrections are
documentation/evidence only; no production code change or rebuild was required.
See `snapshots/pilot_6h/evidence/reference-reconciliation.json`.

## 3. Q4 evidence classification

The PILOT-6 acceptance recorded Q4 as having no overlay marker. A PILOT-6H
recheck with the unchanged installed pilot opened all six evidence modals and
counted the `.evidence-box` children per pane:

| Case | Source pane boxes | Target pane boxes |
|---|---:|---:|
| G5-Q1 | 1 | 0 |
| G5-Q2 | 1 | 1 |
| G5-Q3 | 1 | 1 |
| G5-Q4 | 1 | 0 |
| G5-Q5 | 1 | 1 |
| G5-Q6 | 1 | 0 |

Q4's source pane shows the printed-callout evidence box on SHEET-014. Its target
pane is sheet-only because the case has no target-view bbox; the modal still
shows both PDFs. Q6 has the same shape. The original "Q4 no marker" reading was a
timing/measurement artifact in the automation, not a product state.

**Classification:** available evidence present; the original absence was a
measurement artifact. No marker was fabricated and no UI change is required.
The qualification guide now states plainly that a one-pane marker is correct
evidence. See `snapshots/pilot_6h/evidence/q4-evidence.json`.

## 4. Fresh V2 stop/restart/resume

A disposable fresh 44-sheet project was created under the installed pilot's own
data root, with isolated app and WebView2 roots. The full local V2 review was
started and observed through the persisted ledger:

- Stop was invoked while the visual step had planned **88** tasks, with **0**
  completed and **88** pending. The durable status became `stopped` and
  `resumable=true`.
- The application was stopped and restarted. The project and the same run
  (`run-20261108-075227-1827c6a7`) were restored; the V2 status was still
  `stopped` with 88 pending tasks.
- The same run was resumed. It completed **88/88** tasks with 0 failed, 0
  uncertain and **one attempt per task**. The run id did not change; there were
  88 requirement rows and 88 distinct requirement ids (no duplicate work).
- The V2 outcome is `insufficient` (honest: 43 mandatory questions remain open),
  execution status `completed`, 0 live provider requests, 13 equal type-level
  comparisons, one stored R-H1 inquiry and zero visual findings.
- Results, after a UI reload, showed the same run id and
  `Lokið með takmörkunum` with 43 open conditional items, 13 comparisons and one
  finding. The persisted state was coherent; the first post-command render still
  showed the previous stopped client state because the resume was invoked through
  the shell command, not the UI button.

The preserved legacy-V1 run continues to refuse automatic resume truthfully.

**Not claimed:** a scripted click on the UI's `Halda greiningu áfram` button was
not performed. The same shell stop/resume path was exercised, the app was
restarted, and Results was refreshed from the authoritative contract. See
`snapshots/pilot_6h/evidence/v2-stop-resume.json`.

## 5. Installer and source provenance

- The installer hash was recomputed from the qualified path and matches
  `A77086FF…9860B5`.
- The manifest records `source_commit=bf9407b…`, `source_dirty=false`,
  `source_override=false`, `source_canonical=true`.
- The commit exists; the difference from current HEAD is documentation, snapshot,
  tooling and README/changelog commits only. No production source changed after
  the build.
- The installed pilot executable is `8907002F…6580C89`; the frozen engine is
  `A299EED5…2B2E7` with 129 files, the G5 qualification asset and the OCR
  qualification marker.
- The installer is unsigned; no signing was performed or claimed.

## 6. MAIN isolation

MAIN 0.9.5 remained installed and unchanged. Its install tree, data tree,
WebView2 profile and key files were byte-identical before and after the pilot
install/run/cleanup:

| Tree | Before/after |
|---|---|
| MAIN install (131 files, 326,948,826 bytes) | identical |
| MAIN data (2,855 files, 664,631,018 bytes) | identical |
| MAIN WebView2 (815 files, 150,948,892 bytes) | identical |
| `projects.json` / `settings.json` / `pending-deletions.json` | identical |
| `Teikningayfirferd.exe` | `1DE2196A…DF43F4` unchanged |

The pilot has a distinct product name, identifier, executable, install directory,
data root, WebView2 profile and uninstall registration. PILOT-6 installed and
uninstalled it side by side without touching MAIN; PILOT-6H reinstalled the same
artifact, re-verified the isolation and first-run state, and left it installed
clean. No production MAIN data was launched against or migrated.

## 7. Pilot data cleanliness

- The disposable `engine-v2test` project data was removed after acceptance.
- The installed pilot was launched once against its real root: it showed
  `Engin verkefni ennþá`, the PILOT badge/banner and `installed-pilot`.
- No genuine qualification sidecar exists under
  `%LOCALAPPDATA%\Teikningayfirferd-PILOT\qualification`.
- Synthetic test records remain `record_class=synthetic_test` /
  `counts_as_human=false` and are excluded from human totals. No human decision
  or measurement exists.
- The installed pilot is left in a clean first-run state; the handoff package is
  the installer, not preloaded project data.

## 8. Handoff directory

Local directory: `dist/pilot/20261108-01/handoff/`

Contents:

- `Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe` (the unchanged
  qualified installer);
- `build-manifest-pilot-20261108-01.json` (source/build provenance);
- `SHA256SUMS.txt` (payload hashes);
- `MANIFEST.json` (identity, provenance, isolation, limitations and file hashes);
- `00_LESTU_FYRST_IS.md` (orientation and hash);
- `01_UPPSETNING_IS.md` (installation, first run, 44-PDF import, stop/resume);
- `02_SEX_VERKEFNI_IS.md` (six-case review guide, decisions and corrections);
- `03_MAELINGAR_IS.md` (manual/assisted measurements);
- `04_UTFLUTNINGUR_OG_VILLUR_IS.md` (sanitized export and defect reporting);
- `05_TAKMARKANIR_IS.md` (known limitations and interpretation);
- `06_FJARLAEGING_IS.md` (safe uninstall).

The package contains no PDF drawings. It works without Python, Git, an IDE, an
API key, a network connection or administrator rights. The existing 0.9.5 USB
package was not copied over, modified or touched. The separately supplied
authorized 44-PDF collection has combined source-set digest
`6e553d311163cfb1edb41211289fe543bd05a4794e400a4fb3c8aca65c248a45`, matching
the G5A qualification package binding.

## 9. Remaining limitations

- The installer is **unsigned**; it is not a general signed distribution.
- No human reviewer has completed the six decisions or six measurements; all
  automated records are synthetic and excluded from human totals.
- The V2 fresh run completed with 43 open mandatory questions and is reported as
  `Lokið með takmörkunum`, not as a clean engineering review.
- The UI resume button path was not separately scripted; the shell resume path
  and a full app restart were exercised, and Results was refreshed afterwards.
- The in-product view-reference status badges omit the 2 self-references; the
  package block reconciles 744/744 and this record states the missing 2.
- Q4/Q6 target panes are sheet-only by design; the source pane carries the
  evidence box.
- The G4A 1,445 mm archive pair is outside the 44-sheet pilot fixture.
- The native Save As dialog was previously exercised; it was not re-automated in
  this slice.

## 10. Evidence index

- `snapshots/pilot_6h/evidence/reference-reconciliation.json`
- `snapshots/pilot_6h/evidence/q4-evidence.json`
- `snapshots/pilot_6h/evidence/v2-stop-resume.json`
- `snapshots/pilot_6h/evidence/isolation.json`
- `snapshots/pilot_6h/tools/all_cases_probe.js`
- `snapshots/pilot_6h/tools/start_stop_v2_mid.js`
- `snapshots/pilot_6h/tools/resume_v2.js`
- `snapshots/pilot_6h/tools/firstrun_probe.js`

**Final classification: READY FOR OWNER-AUTHORIZED HANDOFF.**
