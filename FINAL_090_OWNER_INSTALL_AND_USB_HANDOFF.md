# FINAL — Teikningayfirferð 0.9.0 owner install and USB handoff (2026-11-03)

> **SUPERSEDED FOR THE CONTROLLED PILOT.** The owner-authorized follow-up
> `FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md` corrects the status display,
> stop/resume communication and the detailed native Save As evidence, and
> replaces the pilot candidate with **0.9.2** (installer
> `7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B`). This
> 0.9.0 record is preserved as historical evidence.

## 1. Result

**The owner's MAIN installation was upgraded from 0.8.3 to 0.9.0, the existing
user data was preserved byte-for-byte, the installed application was exercised
on the isolated test copy and on one disposable canonical-root project, and the
verified installer plus Icelandic handoff documents were copied to the connected
USB and ejected.**

This is a **completed, owner-authorized local development/pilot handoff**. It is
not a general signed distribution and does not change the earlier release-gate
classification for public distribution.

| Item | Result |
|---|---|
| Original installed version | **0.8.3** |
| New installed version | **0.9.0** (registry and executable version resource) |
| Installer used | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` |
| Installer SHA-256 | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` |
| Installer size | 341,966,782 bytes |
| Signature | `NotSigned` |
| Backup | `C:\Users\goe\Teikningayfirferd-backups\0.8.3-pre-0.9.0-20261103-192742` |
| MAIN data integrity after upgrade and tests | 2,855 files, **0 hash mismatches**, 18 SQLite databases, all `integrity_check`/`quick_check` `ok`, no foreign-key violations |
| USB destination | `D:\Teikningayferd-0.9.0` |
| USB copy verification | all files byte-identical, all SHA-256 values re-computed on the USB |
| Ejection | successful; `D:` was no longer mounted after the flush/eject |

## 2. Authorization and relation to the earlier NO-GO gate

`TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md` recorded **NO-GO** for a general
release because no disposable VM/profile existed, the binaries are unsigned and
no external review had been obtained. The project owner has now explicitly
authorized local development, testing, installation, upgrade and preparation of
the connected USB for a controlled technical-drafter pilot on the owner's own
workstation.

This report records the owner-authorized local action. It does **not** claim
that the earlier release gate's B-1/B-2/B-3 items are closed, that the build is
signed, independently reviewed or suitable for general distribution. The
organization-managed Windows constraints were respected: every operation used
the existing standard-user session; no elevation, UAC bypass, security-policy
change, Sandbox/Hyper-V enablement or security-software suppression was used.

## 3. Original state (before upgrade)

- Installed product: `Teikningayfirferð` 0.8.3, per-user NSIS installation.
- Install directory: `%LOCALAPPDATA%\Teikningayfirferð`.
- Application data root: `%LOCALAPPDATA%\Teikningayfirferd`.
- Application identifier: `is.bimreview.teikningar`.
- 16 registered projects; 18 engine project directories and 18 SQLite databases.
- SQLite schema versions present: 9 and 18.
- 2,855 data files, 664,622,826 bytes; 131 installed-application files,
  322,245,188 bytes.
- Baseline top-level hashes, registry export and per-database schema/count
  metadata were written to the backup directory.
- No Teikningayfirferd or bim_bridge process was running when the backup was
  taken.

The 0.8.3 installer used as the rollback authority is
`dist/phase6c/release/Teikningayfirferd-Setup-0.8.3-x64.exe`
(SHA-256 `EB3B10D0942E0ABEE3F99C48E79DFBCE09D29F8096AC4CD49B63A718ED1B935A`).

## 4. Backup and rollback

Backup directory (unique; not overwritten):

```text
C:\Users\goe\Teikningayfirferd-backups\0.8.3-pre-0.9.0-20261103-192742
```

Contents:

- `data\` — complete copy of `%LOCALAPPDATA%\Teikningayfirferd`
  (2,855 files, including the 18 SQLite databases and their WAL/SHM files).
- `install\` — complete copy of the 0.8.3 install directory (131 files).
- `registry-uninstall.reg` — exported HKCU uninstall entry.
- `baseline-0.8.3.json` — versions, paths, counts, schema versions and hashes.
- `backup-verify.json` — initial byte comparison and integrity report.
- `post-upgrade-verify.json`, `post-ui-verify.json`, `post-test-verify.json` —
  later full-data comparisons.
- `robocopy-*.log` — copy logs.

Verification: all 2,855 data files and all 131 install files matched the
pre-upgrade source byte-for-byte; all 18 SQLite databases passed `integrity_check`
and `quick_check`; no foreign-key violations were found. The same comparison was
repeated after the upgrade, after UI reads and after all disposable-project
testing; the result was **0 mismatches, 0 extra files, 0 missing files** each
time.

Rollback procedure (not executed, because the upgrade succeeded and data was
preserved):

1. Close the application and confirm no `Teikningayfirferd.exe`/`bim_bridge.exe`
   process remains.
2. Run the genuine 0.8.3 installer above through the same per-user upgrade path.
3. Restore `data\` over `%LOCALAPPDATA%\Teikningayfirferd` only after verifying
   the target and after closing the application; do not restore while a process
   or SQLite connection is open.
4. Restart and verify the 16 projects, the accepted review and the 44-sheet
   project state against `baseline-0.8.3.json`/`post-test-verify.json`.

## 5. Upgrade execution

- The installer was re-hashed immediately before execution and matched the
  manifest (`64F57D…`).
- The application was closed; no active process was present.
- The installer was run silently through its supported per-user path:
  exit code `0`, elapsed 79.2 s.
- The HKCU uninstall entry changed from 0.8.3 to **0.9.0**.
- The 0.8.3 installation was **not** manually uninstalled.
- The installer's pre-install hook removed only `$INSTDIR\engine`; the separate
  data root was not part of the install directory.
- Immediately after the upgrade, `projects.json`, `settings.json`,
  `pending-deletions.json` and `v2_live_authorizations.json` still matched the
  pre-upgrade hashes; the 16 projects and 18 databases were still present.

Installed payload verification against `build-manifest-0.9.0.json`:

| Component | Actual | Manifest | Match |
|---|---|---|---|
| Main executable SHA-256 | `4FAE7B4C329AE80DAF9709D1B089C5B5D366D1DBEBF055FDED9F55CCC57CBBEB` | same | yes |
| Engine executable SHA-256 | `3E9986A67C35CD9E172981F84F9DD69001577FEA88A2005D9D5A37B68A254041` | same | yes |
| Engine tree SHA-256 | `ac93064c71fdd4c2985093e8daf26447e2d48a8fe801f0c1804412468fa87d42` | same | yes |
| Engine file count | 128 | 128 | yes |
| OCR models | cls/det/rec sizes and SHA-256 verified | same | yes |
| OCR qualification marker | `C46AA7A869C94C968494B99EB72CDC8750406C79909C1B4BDA3EF7C193CC5934` | same | yes |
| ONNX Runtime binaries | all four hashes verified | same | yes |

Installed-engine checks:

- `bim_bridge doctor`: frozen build, Python 3.12.10, PyMuPDF 1.27.2.3,
  Shapely 2.2.0/GEOS 3.14.1.
- `ocr-status --offline-full-review --offline-ocr`: `state=available`,
  `qualification_authorized=true`, `models_verified=true`,
  `provider_required=false`, RapidOCR 3.10.0, ONNX Runtime 1.31.0,
  `CPUExecutionProvider`.

## 6. Installed-app testing

### 6.1 Data/UI isolation used

The first UI run used a byte-for-byte copy of the MAIN data root at
`C:\Users\goe\Teikningayfirferd-test-0.9.0-20261103-193356`, with
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER` and a
dedicated CDP port. Because the copied registry retains absolute engine paths,
the UI read the existing MAIN databases read-only; the MAIN data was re-hashed
and remained byte-identical. New projects created in that run used the isolated
engine root.

The release build correctly refuses V2 analysis outside its canonical MAIN data
root. One disposable project was therefore created in the canonical MAIN root
for the integrated OCR/V2 run, and was deleted afterwards through the app's own
`delete_project_data` command. No existing project was re-run, reset or
modified.

### 6.2 Existing project and review persistence

- The installed 0.9.0 app opened with all **16** existing projects.
- The 44-sheet project loaded 44/44 pages, 2,983 dimension annotations and its
  previously **accepted** review with the reviewer note and review history
  intact.
- Its 9 older comparisons were correctly shown as preserved history/stale, not
  as current results; this is the intended source/index-version behavior, not
  data loss.
- The 116-sheet project loaded 116/116 pages and its accepted/rejected review
  decisions were visible in the review contract.
- After the final normal restart, the app again showed 16 projects, no test
  projects, and the accepted 44-sheet review.

### 6.3 Fresh integrated 44-sheet disposable run

A disposable project named `PILOT 0.9.0 44-sheet disposable` was created in the
canonical root, pointing at the existing 44-sheet source folder. It was created
through the installed app's own `create_project` Tauri command; the native
folder-picker dialog itself was not automated. No source PDF was modified. A
fresh offline V2 review completed in **73 s**:

| Result | Value |
|---|---|
| Run mode | `v2_engineering`, offline full review, local OCR |
| Pages | 44/44 |
| Drawing identities | 44/44 resolved, 0 ambiguous, 0 filename-only |
| Native dimension annotations | 2,983 |
| OCR-required pages | 4 / 4 completed |
| Current comparisons | **13**, all `equal_comparable` |
| Stale comparisons | 0 |
| Findings | 1 (deterministic phase-3 finding) |
| V2 execution | completed (88 tasks), but `engineering_complete=false` because 43 mandatory questions remain |
| Coverage | `engineering_rules=complete`; overall `analyzed_with_findings` |
| External provider requests | **0** (`provider_live=false`, `live_requests=0`, all provider-usage counters zero) |

The UI displayed the 13 current comparisons, both sides of a comparison with
PDF panes and recorded point markers, the 1 finding, and 4/4 OCR completion.
The comparison detail showed the printed subject/profile, both raw and
standardized values, units, direction, evidence text and the advisory wording.
This is a performed comparison, not a design certification.

### 6.4 Mixed native/OCR synthetic project

A second disposable canonical project used the 4-PDF mixed fixture
(`mixed-native-titleblock`, `native-a`, `rotated-native`, `scan-b`):

- 4/4 files registered and processed; 4/4 identities resolved.
- 3 pages required OCR; 2 completed; 1 page was recorded as an OCR limitation.
- The run completed with explicit limitations and **0 comparisons**.
- No external provider was used.

This confirms the installed release reports scan-only/mixed limitations
honestly instead of inventing comparisons.

### 6.5 Assistant

On the isolated copy, the installed Results assistant answered:

- Icelandic: `Hvað fannst í yfirferðinni?`
- English: `What was found in the review?`

Both returned the same accurate Icelandic answer: 1 recorded finding (1
current, 0 stale), 1 accepted, 0 unreviewed, no current comparisons, partial
engineering coverage, and an explicit warning that absence of comparisons is not
a clean-drawing confirmation. The answer used the selected finding context
(`athugasemd #1`). No model, API key, network request or provider was used.

### 6.6 Reviewer decision

The fresh 44-sheet finding was accepted through the installed UI with the note
`0.9.0 installed pilot: samþykkt eftir skoðun.` The UI showed the decision,
reviewer identity, timestamp, revision and append-only review history. This
disposable project was later deleted; the older 44-sheet project's existing
accepted review remained intact, and the final restart re-displayed it.

### 6.7 PDF reports and native Save As

Using the installed engine on the fresh 44-sheet result:

- Management report: 7 pages, 326,541 bytes, SHA-256
  `82e7b34b5856f4443ca8d3f700e4417810290385ec6645735f931fc15dfb57b0`.
- Detailed report: 46 pages, 1,782,386 bytes, SHA-256
  `9d3569f8816303ca7cec35df7db4818bcc074a3e605f222a1e398f7c7e9c0103`.
- Both included the accepted review, the 13 comparisons and evidence images;
  text inspection confirmed the management/detailed titles, local-analysis
  wording and page counts.

Native Save As was exercised for the **management** report through the app's
real Windows Save As dialog: the app wrote a valid 8-page PDF
(335,539 bytes, SHA-256
`9DE326AF1052A9BD408695381E9B08FB9AC45B5F1AE6520B9B25CFA711EB1402`). The
automation left it in the drawing folder's default dialog location; it was
immediately relocated to the isolated report folder. No drawing was modified and
no file was left in the client folder.

The detailed report's native-dialog save was not completed by the automation;
the detailed PDF itself was generated and verified by the installed engine. This
is recorded as **NOT VERIFIED** for the exact UI dialog path.

### 6.8 Stop/resume

- A stop during the earliest extraction phase succeeded: the job reported
  `Stöðvað`, preserved extraction, and marked the run recoverable.
- Resuming that early-stopped run with V2 selected was refused by the engine's
  safety guard: a run that was not created as a V2 run cannot be re-selected as
  V2 on resume. No data was lost.
- A fresh V2 start (not a resume) re-used the completed extraction and completed
  the run with limitations.
- Stop/resume **during the V2 visual phase on a large run** was not tested in
  this pass. The early-stop refusal is a real workflow limitation, not a crash.

### 6.9 Observed UI truthfulness discrepancies

In the fresh 44-sheet run, the underlying contract showed V2 execution
`completed` and 13 current equal comparisons, but the Results V2 card displayed
`Greining hefur ekki verið keyrð` ("analysis has not been run"), and the project
page showed `Staðbundin OCR: staða ekki þekkt` despite 4/4 OCR completion. The
stored data and exported reports were correct; the UI labels were inconsistent.
Both are recorded for a follow-up correction and are not hidden by this report.

## 7. Offline and provider behavior

- The release run's V2 provider usage is all zero: `provider_live=false`,
  `live_requests=0`, `external_requests=0`, `confirmed_response_attempts=0`,
  `cumulative_external_attempts=0`.
- The 44-sheet run notes state that native type-level comparisons were performed
  deterministically over already-indexed native evidence with no provider, OCR
  or visual job.
- The mixed run likewise completed locally.
- No API key was configured or required; no network/provider request was made in
  these tests.

## 8. USB delivery

USB identity (discovered by actual device information, not by assuming `D:`):

- Model: `General UDisk USB Device`
- Serial: `2510221753106700621811`
- PNP: `USBSTOR\DISK&VEN_GENERAL&PROD_UDISK&REV_5.00\2510221753106700621811&0`
- Size: 15,726,735,360 bytes, FAT32, removable media
- Delivery directory: `D:\Teikningayferd-0.9.0`

Files copied:

| File | SHA-256 | Size |
|---|---|---|
| `Teikningayfirferd-Setup-0.9.0-x64.exe` | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` | 341,966,782 |
| `LEIDBEININGAR_IS.md` | `61F929A0692193826D7EF739880D0219E0AD31B9574D9A972F813D56555DD29C` | 2,611 |
| `THAKMARKANIR_IS.md` | `B3EA0CCFC06C65CA653569D1C7B1671F571DF9595B3D35235A06DA17AA03CEC8` | 4,226 |
| `SHA256SUMS.txt` | manifest of the three files | — |

The installer on the USB was byte-identical to the accepted local installer;
all hashes were recomputed from the USB and matched `SHA256SUMS.txt`. The volume
write cache was flushed with `Write-VolumeCache`, the drive was ejected through
the shell, and `D:` was confirmed absent afterwards. No unrelated USB content was
formatted, removed or modified.

## 9. Remaining engineering and security limitations

1. **Unsigned build.** No code-signing step was applied; the installer and the
   installed main/engine executables are `NotSigned`. No vendor allowlist or
   exclusion was used.
2. **No independent external review** of this release identity was performed in
   this pass. The earlier independent-review package remains the only external
   review route.
3. **General distribution remains NO-GO.** This handoff is limited to the
   owner-authorized local installation and the controlled technical-drafter
   pilot. It is not a supported 0.8.3 replacement for general users.
4. **V2/UI truthfulness.** The V2 `not run` label and OCR `unknown` label were
   observed despite correct stored results (section 6.9).
5. **Stop/resume edge.** Early stop followed by a V2 resume is refused by design;
   a fresh start is required. Mid-visual V2 stop/resume was not tested.
6. **Detailed native Save As** was not completed through the UI dialog; the
   detailed PDF was generated and verified by the engine. Management native Save
   As was verified.
7. **116-sheet and other large corpora** were not re-run under 0.9.0 in this
   pass; their older results remain preserved but may be marked historical/stale.
8. **OCR engineering value.** OCR ran 4/4 on the 44-sheet corpus, but the
   contract reported 0 OCR-derived engineering annotations/comparisons there;
   OCR text recognition is not the same as an admitted engineering comparison.
9. **Defender.** Real-time protection was on. `MpCmdRun.exe` file scan returned
   `0x80508023` in this environment; `Start-MpScan` completed and no new threat
   history entry was created. A prior different-hash 0.8.3 engine had a Defender
   false-positive history. No exclusion was added.
10. **Virtualization/isolation.** No disposable VM/Sandbox/WSL environment was
    available without elevation. The release-identity upgrade was therefore
    performed on MAIN after a verified backup, not in a separate VM. The actual
    upgrade and data-preservation checks passed; an *isolated* pre-upgrade
    rehearsal remains unperformed.

## 10. Final state

- MAIN installed version: **0.9.0**.
- MAIN data: original 16 projects, 18 databases, accepted reviews preserved;
  byte-identical to the pre-upgrade backup.
- Disposable test projects: deleted; registry back to 16.
- USB: prepared, verified and ejected.
- Documentation: this report; `CHANGELOG.md` and
  `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` addenda.

**Verdict: the owner-authorized local 0.9.0 installation and the controlled
technical-drafter USB handoff are complete and verified. The build remains
unsigned and is NOT READY FOR GENERAL SIGNED DISTRIBUTION.**
