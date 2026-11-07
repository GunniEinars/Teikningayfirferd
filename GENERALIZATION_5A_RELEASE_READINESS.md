# GENERALIZATION-5A — Release Readiness and Qualified Pilot Build Decision

**Date:** 2026-11-07  
**Decision:** **READY FOR A SEPARATE QUALIFIED DEV/USER-LOCAL PILOT BUILD;
NOT READY FOR GENERAL SIGNED DISTRIBUTION.**  
**No installer was produced, installed, released, tagged, pushed or added to
the USB in this task.**

---

## 1. Current source versus installed 0.9.5

| Item | Installed 0.9.5 | Current source (G5A) |
|---|---|---|
| Source checkpoint | `541caf1` (per the project handoff record) | base `12dc0e8…` + local G5A checkpoint |
| G4A–G4H duplicate-submission, view/subject/pointer and navigation authority | No | Yes (unreleased) |
| G5 reviewer package | No | Yes (unreleased) |
| G5A in-app qualification workflow | No | Yes (unreleased) |
| Installed MAIN data | Existing production data | Not read or written by G5A acceptance |
| Release status | Supported installed release | Unreleased source only |

The installed 0.9.5 application does **not** contain the current G5A workflow.
Current-source figures are not 0.9.5 figures. A drafter cannot complete the
pilot in installed 0.9.5.

---

## 2. Migration, compatibility and backup

- **Schema:** no change. Schema v18 is unchanged; no table, column, index or
  migration was added.
- **Review data:** the qualification commands open the review database
  read-only. They never write a comparison, annotation, finding, review event
  or review status.
- **New persistent state:** an append-only JSONL sidecar under the application
  data root: `<app_data_dir>/qualification/<project-id>.jsonl`. It is a new
  app-owned file, not a second review database.
- **Backward compatibility:** existing projects, runs, comparisons, findings,
  accepted reviews, reports and the deterministic assistant are unchanged.
  The workflow reads the existing contract projections and adds no engineering
  facts.
- **Forward compatibility:** a build without the qualification asset or command
  cannot open the view; the nav item is gated by
  `qualification_capability` and the installed release distribution reports
  unavailable.
- **Backup:** the sidecar is append-only and self-contained. Archive
  `qualification/<project-id>.jsonl` together with the exported summary. The
  review database does not need a new backup strategy for this slice; the
  existing backup/restore policy still applies.

---

## 3. Runtime, OCR and installer dependencies

- No new Python, Rust, Node, OCR, ONNX, OpenCV, model or provider dependency.
- The qualification task package is a small JSON asset included in the frozen
  engine by `desktop/packaging/bim_bridge.spec` and checked as a required
  resource.
- The bridge runs one short-lived process per qualification command, using the
  existing bridge/runtime boundary.
- No OCR or VLM inference is performed by the pilot workflow.
- No provider request, cloud call, API key or network connection is made.
- The existing installer identity and upgrade hooks are unchanged. The release
  config still applies `nsis/engine_upgrade_hooks.nsh` and
  `allowDowngrades=false`.

---

## 4. Data-directory isolation

The application already distinguishes:

- **portable/development** — `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` override
  (used for the isolated G5A acceptance);
- **installed release** — `%LOCALAPPDATA%\Teikningayfirferd` (production state,
  untouched);
- **installed-dev qualification** — the separate DEV identity
  `is.bimreview.teikningar.dev` and DEV data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV`, with a distinct product name,
  executable and start-menu folder.

The pilot sidecar follows the application data root. A portable/isolated run
writes under that root; a future DEV install writes under its DEV data root. It
never writes into the release MAIN data root. The native acceptance used a fresh
copy under `%TEMP%\kilo\generalization_5a\gui` and did not touch MAIN, the
installed 0.9.5 data, the G5 evidence root or the USB.

---

## 5. Can the pilot be delivered in a separate user-local installation/profile?

**Yes, with the existing DEV qualification identity.** The project already has
a bounded DEV side-by-side installation path:

- distinct identifier `is.bimreview.teikningar.dev`;
- distinct product name `Teikningayfirferð DEV`;
- distinct executable `TeikningayfirferdDEV`;
- distinct data root `%LOCALAPPDATA%\Teikningayfirferd-DEV`;
- distinct start-menu folder;
- `allowDowngrades=false`;
- the release and DEV identities are covered by
  `desktop/packaging/qualification.tests.ps1`.

A separate user-local **portable** root is also safe: copy the project registry
and engine data under a new `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`, launch the
source or portable build, and do not point it at MAIN. This is the pattern used
for the native acceptance.

The pilot workflow is available only when `qualification_capability` reports
available. The release installed distribution reports unavailable, so a normal
release build cannot accidentally expose the untrialled pilot.

---

## 6. Qualified build plan (not executed)

If the project owner authorizes a pilot build:

1. **Freeze the source.** Commit the G5A implementation and tests locally.
   Record the exact source commit and tree.
2. **Choose the vehicle.** Prefer the existing DEV qualification identity
   (`-Channel qualification`) or a separate portable root. Do not build over
   the release identity.
3. **Validate the plan.** Run
   `build_release.ps1 -ValidateOnly` for the chosen channel and confirm:
   - the qualification output is under `dist\qualification\<id>`;
   - the DEV identity/data root/executable/start-menu values are distinct;
   - the qualification asset is present in the frozen engine resource list;
   - no release namespace, MAIN data or USB target is touched.
4. **Build.** Run the explicit qualification build. It must keep the existing
   OCR packaging policy: native-only unless the separate OCR qualification
   authority is explicitly selected. G5A does not change OCR packaging.
5. **Verify the frozen engine.** Confirm
   `bim_engine/assets/generalization_5_qualification.json` is present and
   readable, the qualification commands are listed, and a normal release build
   reports the pilot as unavailable.
6. **Install only into the DEV identity.** Verify the installed DEV product
   name, identifier, data root, start-menu folder and executable; confirm the
   release MAIN installation is untouched.
7. **Repeat a bounded pilot readiness check** on the DEV build: the six cases,
   the evidence PDFs, a draft, a correction, a trial, restart persistence, the
   export, project isolation and the existing review/Results surfaces. Use
   synthetic records only; mark the session with
   `BIM_QUALIFICATION_SYNTHETIC=1`.
8. **Hand off to a real drafter.** The real pilot omits the synthetic marker and
   follows `GENERALIZATION_5A_PILOT_EXECUTION_GUIDE.md`.

This plan is a recommendation. It is **not** authorized or executed by this
slice.

---

## 7. Rollback

Because nothing was installed in this task, current rollback is:

- keep the existing 0.9.5 MAIN installation and data unchanged;
- discard or archive the isolated `%TEMP%` pilot root;
- archive the qualification JSONL/summary if it is evidence, then remove the
  isolated root.

If a future DEV pilot build is installed:

1. Export/archive the qualification sidecar and summary.
2. Uninstall the DEV application (or remove the portable root).
3. Do not uninstall or alter the 0.9.5 MAIN installation.
4. The DEV data root and the release data root are separate; no release review
   database migration needs reversing.
5. Reinstall/rollback the previous DEV build only if the owner authorizes it;
   DEV `allowDowngrades=false` remains in force.

No review data is migrated by G5A, so there is no new irreversible migration.

---

## 8. Release blockers and open items

1. **No human pilot result.** The workflow is ready; the pilot is not done.
2. **No independent review** of G5A. The implementation is self-verified only.
3. **No installer built or installed** for G5A. Installation, installed-GUI
   operation and the native Save As dialog remain unverified for this slice.
4. **Installed 0.9.5 lacks the workflow.**
5. **Full isolated Python suite** was recorded per file: 3062 passed, 9 skipped,
   10 failed. The 7 G5A failures were a mid-run module-rename artifact and
   pass 7/7 on the final tree; the other 3 are the known `run_liveness.py:
   socket` audit and the two known OCR title-block identity cases. See
   `snapshots/generalization_5a/data/python-suite-isolated.json` and
   `python-suite-accounting.json`. The single long-lived process suite was not
   run.
6. **Bulk review** was not re-exercised end-to-end in this slice; its commands
   and UI are present and the Rust suite passes.
7. **Attribution is self-declared**, not authenticated.
8. **Real drawing content and real reviewer text must not be committed.**
   The committed evidence contains only sheet labels, hashes and counts.

None of these is a reason to weaken the evidence, invent a human decision or
declare the pilot complete.

---

## 9. Decision required from the project owner

The next decision is **not** another engineering-inference slice. It is:

- authorize (or decline) a **separate qualified DEV/user-local pilot build**;
- authorize a genuine technical-drafter pilot under the execution guide;
- define the confidentiality/retention rules for the sidecar and summary;
- review the acceptance evidence before any release, push, tag, installer
  distribution, MAIN upgrade or USB change.

**Do not distribute, install over MAIN, push, tag or alter the USB on the basis
of this document alone.**

---

## Verdict

**READY FOR A SEPARATE QUALIFIED DEV/USER-LOCAL PILOT BUILD AND A GENUINE
TECHNICAL-DRAFTER PILOT.**  
**NOT READY FOR GENERAL SIGNED DISTRIBUTION.**
