# CONSTRUCTION REVIEW-34-R1 — Isolated Windows acceptance handoff

Date: 2026-11-11
Status: controlled handoff. The CR34 DEV candidate is **not installed** on the
working host and must not be. This document defines how to perform the installed
acceptance in a genuinely isolated environment and how to record it.

## 1. Environment options

### Option A — clean, independently provisioned Windows virtual machine

Preferred. A VM with a snapshot taken before the candidate is copied in.

- Windows 11 x64 (23H2/24H2 or later), 4+ vCPU, **8 GB+ RAM**, **25 GB+ free**
  disk, 1920×1080 display, UEFI/secure boot optional.
- A hypervisor must be provisioned by the owner (Hyper-V, VMware, VirtualBox or
  an approved cloud VM). This host cannot create one; do not enable Windows
  features or install a hypervisor without owner permission.
- The VM must have no access to the production drawing folders, `%LOCALAPPDATA%`
  of the owner's host, production file shares or cloud storage during the test.
- Take a clean snapshot/checkpoint **before** copying the candidate.

### Option B — dedicated non-production Windows test computer

Acceptable only if the machine can be restored to a known clean image.

- Same Windows/RAM/disk requirements.
- The machine must not have MAIN/PILOT installed and must not be joined to a
  production data share during the test.
- Capture a full system image (or a documented restore point) before testing.
- After testing, restore the image; do not leave the DEV candidate installed.

A second Windows user account on the owner's ordinary host is **not**
isolation. It does not isolate machine-wide installer effects, services, the
WebView2 runtime or process state.

## 2. Required privileges and safety

- Local administrator on the isolated VM/test computer for installation,
  uninstallation and snapshot/restore.
- Ability to create and restore a VM snapshot or a full system image.
- No production credentials, no production VPN/file-share access, no cloud
  provider key, and no company drawing content unless the owner has explicitly
  authorized that disposable use.
- Do not enable Defender exclusions, allowlists or signature exceptions as part
  of acceptance. If Defender quarantines the engine, record it and stop; the
  WP9-R classification remains unresolved.

## 3. Candidate transfer and hash validation

Copy these three files together:

```
Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe
build-manifest-qual-cr34-qual-01.json
SHA256SUMS.txt
```

Expected values (also in
`snapshots/construction_review_34_r1/evidence/candidate-integrity.json`):

| File | SHA-256 |
|---|---|
| Installer | `925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C` |
| Manifest | `FCE606C8027E9335B4BE9B8B60E9D50846FEC3027D8E34BF2F018FE9E73CDF34` |
| SHA256SUMS.txt | `634A53EE6C3451E485DD638ED536C1140A9A72CAA6B031C868FA375D71358547` |

On the isolated machine, before running anything:

```powershell
Get-FileHash .\Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe -Algorithm SHA256
Get-FileHash .\build-manifest-qual-cr34-qual-01.json -Algorithm SHA256
Get-FileHash .\SHA256SUMS.txt -Algorithm SHA256
Get-AuthenticodeSignature .\Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe | Format-List
```

PASS only if all three hashes match and the signature status is `NotSigned`
(expected for this candidate). Stop if any hash differs.

## 4. Snapshot and restore

Before installation:

1. Record the VM/machine name, Windows build, disk free space and the exact
   candidate hashes in a new evidence directory.
2. Take a named snapshot/image (`cr34-r1-pre-install`).
3. Record the pre-install state of the DEV data root (it should be absent):
   `Test-Path "$env:LOCALAPPDATA\Teikningayfirferd-DEV"`.
4. Record that MAIN/PILOT roots are absent or untouched:
   `Get-ChildItem "$env:LOCALAPPDATA" | Where-Object Name -like 'Teikningayfirferd*'`.

After testing, restore the snapshot/image. If a restore is impossible, the
environment is not acceptable for installed acceptance.

## 5. Isolation and collision prevention

The DEV candidate has an intentionally isolated identity:

| Item | DEV candidate |
|---|---|
| Product | `Teikningayfirferð DEV` |
| Identifier | `is.bimreview.teikningar.dev` |
| Executable | `TeikningayfirferdDEV.exe` |
| Data root | `%LOCALAPPDATA%\Teikningayfirferd-DEV` |
| Start menu | `Teikningayfirferð DEV` |
| Install mode | current user |
| Downgrades | refused |

Before and after installation, confirm:

```powershell
Get-ChildItem "$env:LOCALAPPDATA" | Where-Object Name -like 'Teikningayfirferd*'
Get-ChildItem "$env:APPDATA\Microsoft\Windows\Start Menu\Programs" | Where-Object Name -like '*Teikningayfirferd*'
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' |
  Where-Object DisplayName -like '*Teikningayfirferd*' |
  Select-Object DisplayName, DisplayVersion, InstallLocation
```

PASS only if the DEV identity is the only new Teikningayfirferð application and
no production `Teikningayfirferd`/`Teikningayfirferd-PILOT` data was created or
modified. The installer identity guards refuse a collision; do not bypass them.

## 6. Logs and diagnostics to capture

Record all of the following in an isolated evidence directory (do not commit
drawings or private data):

- Installer exit code and the NSIS log if the installer offers one.
- `Get-AuthenticodeSignature` and the three candidate hashes.
- A Defender scan result of the installer and the installed
  `engine\bim_bridge.exe`; record any detection verbatim. Do not add an
  exclusion.
- Installed product/version/About values and the DEV data root path.
- Project/run ids, source-set digest, page counts, `analysis_coverage`, and the
  review contract counts before/after each action.
- For the OCR containment observation, run
  `snapshots\construction_review_34_r1\tools\frozen_job_containment.py probe`
  (or the equivalent process probe) while an OCR page is running, and record the
  worker PID, image path, command line, creation time, Job handle, `worker_in_job`
  and `parent_in_job`.
- Windows Event Log entries for the app/engine (Event 1000/1001/1002) and WER.
- Process tree after normal close and after a forced kill:
  `Get-CimInstance Win32_Process | Where-Object { $_.Name -like '*Teikningayfirferd*' -or $_.Name -eq 'bim_bridge.exe' }`.
- Timing and peak working set for the multi-page run.
- Both produced PDFs and the cancelled Save As result.
- Assistant questions/answers and the coverage counts they cite.

## 7. Installed acceptance sequence (20 steps)

Execute in order on the isolated environment. Each step has an explicit PASS
criterion; do not mark PASS from appearance alone.

| # | Step | Action | PASS criterion | FAIL / stop condition |
|---:|---|---|---|---|
| 1 | Clean installation | Run the verified installer; accept the DEV identity and per-user location. | Installer exit code 0; app launches; `%LOCALAPPDATA%\Teikningayfirferd-DEV` exists; the uninstall entry and DEV Start-menu folder exist; MAIN/PILOT roots untouched. | Any hash mismatch, collision warning, install failure, or production-root write. |
| 2 | Frozen engine and OCR startup | Open Settings/diagnostics; confirm frozen engine, version, data root; run the OCR status/diagnostic available in the installed app. | Frozen engine reported; approved models verified; OCR is local, no provider required; no cloud request. | Engine not frozen, model verification failure, provider requirement, or network call. |
| 3 | Full engineering review | Register an authorized/synthetic drawing set and run the normal full review. | All selected pages accounted for; review completes; coverage status is truthful (including partial if applicable); no unhandled error. | Stuck job, crash, false `complete`, or missing pages. |
| 4 | Existing engineering checks | Record comparisons/findings/coverage for the known fixture. | Counts and claims match the expected fixture baseline; equal/different/advisory status is truthful; no fabricated finding. | Unexpected claims or a comparator error. |
| 5 | Missing-drawing identification | Open **Teikningar sem vantar í safnið**. | Each missing target, its source drawings, occurrence count and reviewer state are shown; counts reconcile with the findings. | Missing card, wrong target, or unreconciled count. |
| 6 | Add a missing PDF | Use **Bæta við teikningum…** and the native picker; confirm the copy into the collection. | Original file is unchanged; the copy appears once; a duplicate name is skipped/refused, never overwritten; no partial file remains. | Original modified, overwrite, duplicate, or temp file left behind. |
| 7 | Re-analysis and reference resolution | Run the offered ordinary re-analysis. | The added target resolves (or truthfully remains unresolved with a reason); counts change consistently; the previous run and review are preserved. | Lost history, duplicate finding/comparison, or false resolution. |
| 8 | Review decision persistence | Accept/reject/defer a finding; restart the app; revisit it. | The decision, revision and audit event persist; the finding state is correct after restart. | Decision lost or silently changed. |
| 9 | Results and source PDF evidence | Open a finding/comparison; inspect both PDF panes and the markers. | Correct drawing/page/rectangle or recorded point; both sides visible; no cross-finding/project leakage. | Wrong page/location or leaked evidence. |
| 10 | Management PDF via native Save As | Export the management report through the native dialog to a disposable path. | File exists; page count is sensible; Icelandic text is correct; no confirmed/stale confusion. | No file, wrong content, or garbled text. |
| 11 | Detailed PDF via native Save As | Export the detailed report to a disposable path. | File exists; full occurrence index/evidence sections are present; both sides and stale/current labels are truthful. | Missing/incorrect sections or garbled text. |
| 12 | Cancelled Save As | Start an export and cancel the native dialog. | No file is created; no partial file remains; the app remains usable. | A file is created or the app errors. |
| 13 | Assistant truthfulness | Ask about counts, scope, a selected finding/comparison, and an unknown mark. | Answers match persisted facts; scope is stated; unknown/ambiguous references are clarified; no cross-project/run leakage; no model/provider request. | Invented count, wrong scope, or provider call. |
| 14 | App restart | Close normally and reopen; reopen the project/run. | Projects, run, findings, reviews and evidence projections persist; no re-analysis is triggered by reopening. | Lost state or unintended re-analysis. |
| 15 | Normal and forced termination | Close the app normally; then, during a review, force-kill the app process. | Normal close leaves no `bim_bridge.exe`/OCR worker; forced kill leaves no orphan worker; the next start reconciles the interrupted run truthfully. | Orphan process, corrupted run, or silent success. |
| 16 | OCR timeout and cleanup | Exercise a large OCR page (or the documented controlled stall) and observe the worker. | If the 90 s inference deadline expires, the region is withheld, the page is partial, and the worker is terminated through the owned Job; no orphan remains. | Worker survives, page is called complete, or no limitation is recorded. |
| 17 | Multi-page runtime and memory | Run the full authorized set; record wall time and peak working set. | Completes without crash; timings/memory are recorded; no unbounded growth. | Crash, hang, or unbounded memory. |
| 18 | Database isolation | Compare MAIN/PILOT roots and the DEV root before/after. | MAIN/PILOT files are byte/timestamp unchanged; all new data is under the DEV root. | Any production-root write. |
| 19 | Uninstallation | Uninstall through Windows; check app, engine, Start menu and entry. | App/engine/Start-menu entry/uninstall entry are removed; MAIN/PILOT untouched; user-data policy is applied as documented. | Leftover engine/app or production-root change. |
| 20 | Genuine upgrade | Only if a separately authorized compatible baseline exists: install the baseline, then upgrade to the candidate. | Engine is replaced; DEV user data and review history are preserved; `allowDowngrades=false` is respected. A reinstall is not an upgrade. | Data loss, downgrade acceptance, or engine leftovers. |

Stop and record FAIL at the first failed step. Do not continue to later steps to
make a result look green.

## 8. Restore the environment

1. Uninstall the DEV candidate (or restore the snapshot, which is authoritative).
2. Restore the pre-install snapshot/image.
3. Verify the restored machine has no DEV app, no DEV data root and no
   `bim_bridge.exe` process.
4. Keep the isolated evidence directory; do not copy company drawings back.
5. Report the result with the candidate hashes and the environment identity.

## 9. What is still NOT VERIFIED after a successful run

- Production release identity, signing and distribution.
- General scanned-drawing or cross-discipline engineering generalization.
- A naturally occurring ONNX hang.
- Any production data migration beyond the disposable test database.

A successful isolated acceptance authorizes only the tested DEV candidate in the
tested environment. It is not a production release and does not authorize
distribution.
