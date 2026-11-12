# CONSTRUCTION REVIEW-34 — Isolation gate and installed boundaries

Date: 2026-11-11

## Isolation gate: FAILED before installation

CR34 was authorized only for installation and testing inside a genuinely
isolated, disposable Windows VM or equivalent independently protected test
environment. No such environment exists on this host.

Executed read-only probes:

| Check | Result |
|---|---|
| OS | Windows 11, build 26200 (HP EliteBook 6 G1i) |
| Windows Sandbox | `C:\windows\System32\WindowsSandbox.exe` absent |
| Hyper-V VM management | `Get-VM` unavailable; `vmms` service absent |
| Hyper-V VM disks | none found under `ProgramData\Microsoft\Windows\Hyper-V` or `%USERPROFILE%\Hyper-V` |
| VirtualBox | `VBoxManage.exe` absent |
| VMware | `vmrun.exe` absent |
| QEMU | `qemu-system-x86_64.exe` absent |
| WSL | “not installed”; no distributions |
| Docker | `docker` absent |
| HypervisorPresent | `true` (platform/VBS state only; not a usable managed VM) |
| Elevation | session is not elevated; no feature changes were attempted |
| Live production data | `%LOCALAPPDATA%\Teikningayfirferd` present, last modified 2026-11-03 |
| Live PILOT data | `%LOCALAPPDATA%\Teikningayfirferd-PILOT` present, last modified 2026-11-08 |

`HypervisorPresent=true` is not evidence of a disposable VM. No VM, sandbox,
container or separate protected Windows installation was available, and the
owner’s MAIN and PILOT application data are on this machine.

**Decision: STOP before installation.** A separate Windows user profile on the
ordinary host would not isolate machine-wide installer effects and was not used.

## What was performed instead

- Source checkpointing and read-only verification.
- File-import safety preflight and regression tests.
- Packaging-guard validation and an isolated qualification **build** (no
  install).
- Frozen-engine and OCR acceptance in disposable `%TEMP%` data directories.
- No installer execution, no service/registry write, no production database
  open.

## Installed gates that remain BLOCKED / NOT VERIFIED

| Gate | Status | Reason |
|---|---|---|
| Clean isolated installation | **BLOCKED** | No disposable environment |
| Application registration/startup/file dialogs | **BLOCKED** | Requires installation |
| Fresh project creation and folder registration in the installed app | **BLOCKED** | Requires installation |
| Full installed drawing review | **BLOCKED** | Requires installation |
| Installed marked evidence and review persistence | **BLOCKED** | Requires installation |
| Native Save As (management + detailed) | **BLOCKED** | Requires installation; CR33 source-app evidence does not transfer automatically |
| Cancel Save As creates no file | **BLOCKED** | Requires installation |
| Installed restart and review-history persistence | **BLOCKED** | Requires installation |
| Stop/resume/recovery after process interruption | **BLOCKED** | Requires installation |
| Database upgrade / genuine upgrade | **BLOCKED / UPGRADE NOT VERIFIED** | No compatible baseline and no isolated environment; restarting the same installation is not an upgrade |
| Uninstall boundaries | **BLOCKED** | Requires installation |
| Multi-page installed runtime/memory | **NOT VERIFIED** | No installed run; the six-file frozen synthetic run deduplicated to one unique page |
| Installed provider/network isolation | **NOT VERIFIED** | No installed run; frozen OCR runs used no provider |

## Database and source protection

- MAIN data root (`%LOCALAPPDATA%\Teikningayfirferd`) was last modified
  2026-11-03; its four files predate this session.
- PILOT data root was last modified 2026-11-08; the DEV data root last modified
  2026-10-19. None was written.
- No production/installed SQLite database was opened for mutation.
- All CR34 engine data, OCR scratch, fixture PDFs and test databases live under
  `%TEMP%\kilo\cr34`.
- The candidate artifact and staged engine are workspace build outputs; the
  staged engine is regenerable and excluded from the source checkpoint.
- No reset, stash, discard, stage, commit, push, tag or publication.

## Environment observations (not CR34 defects)

- An installed `TeikningayfirferdPILOT.exe` produced one Windows Error Reporting
  `AppHangTransient` information event (`19:54:57Z`). There was no application
  crash (no Event 1000) and no crash dump for the source or CR34 candidate. It is
  not attributed to CR34 and no PILOT process was touched.
- An unrelated `tauri build` process from `C:\Users\goe\Build\GunnarsNotebook`
  was observed during the session. It is a separate workspace and was not
  modified or stopped. It may have affected host timing; it is not part of the
  candidate.
- The authoritative installer build failed twice in the Tauri/NSIS bundling
  step without a diagnostic and succeeded on the third run. A verbose Tauri
  invocation produced a valid raw NSIS bundle. This is recorded as a packaging
  determinism risk in `CONSTRUCTION_REVIEW_34_SOURCE_AND_BUILD_PROVENANCE.md`.

## Documentation path-normalization incident (corrected)

During documentation, five files (two CR34 records and three evidence JSONs)
were initially created under the **stale accented sibling** directory
`Yfirferð teikninga númera sníða` instead of the canonical repository
`Yfirferð teikninga númera sniða`. The two names differ only by `i` (U+0069) vs
`í` (U+00ED). The files were copied byte-for-byte into the canonical repository,
verified, and the five stray files were removed from the sibling; no other
sibling content was touched. The empty accidental CR34 directory in the sibling
was removed. This was a documentation path slip only: all builds, tests and
engine runs executed in the canonical working directory, and the source
checkpoint is unaffected.

## Security scan

The unsigned candidate was **not** submitted to a signature check beyond
`Get-AuthenticodeSignature` (`NotSigned`) and was **not** scanned with a
quarantine-capable on-access scanner in this slice, so the artifact is preserved
for a future isolated test. The WP9-R Defender history (a previous engine hash
classified by Defender) remains relevant and unresolved; a clean scan of a
different hash would not be safety evidence.

## Required next controlled step

A separate owner decision must provide an isolated disposable Windows
environment and authorize installation of this exact artifact. Only then can the
installed gates F–L be executed. A production distribution still requires a
clean release-channel build under the permanent production identity described in
`RELEASING.md`, not this `Teikningayfirferð DEV` candidate.
