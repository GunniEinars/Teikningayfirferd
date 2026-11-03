# TEIKNINGAYFIRFERÐ — 0.9.0 FINAL RELEASE GATE

> **SUPERSEDED FOR THE CONTROLLED PILOT.** The later
> `FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md` candidate **0.9.2** is the
> current controlled-pilot build. This 0.9.0 gate remains historical evidence;
> its independent-review/signing blockers still apply to general distribution.

**Date:** 2026-11-03  
**Gate class:** release-identity, upgrade, independent-review and security gate  
**Candidate:** `Teikningayfirferd-Setup-0.9.0-x64.exe` (unsigned)  
**Version / identity:** `0.9.0` / `is.bimreview.teikningar`  
**Build source commit:** `7663f9201c8b5cb0f23e045eb0229fe364b89596`  
**Documentation successor at gate time:** `12d9aca` (documentation and sanitized evidence only; no production source difference from the build commit)  
**Review class:** builder gate plus a prepared external-review package. This is not an external independent certification and not a supported replacement release.

> **2026-11-03 owner-authorized local action.** After this gate was recorded, the
> project owner explicitly authorized and completed a local MAIN 0.8.3 -> 0.9.0
> installation and a controlled technical-drafter USB handoff. See
> `FINAL_090_OWNER_INSTALL_AND_USB_HANDOFF.md`. This does not change the NO-GO
> decision for general/signed distribution: B-1 (isolated release-identity
> rehearsal), B-2 (independent review) and B-3 (signing/vendor determination)
> remain open.

---

## 1. Decision

**NO-GO — CONTROLLED 0.8.3 → 0.9.0 UPGRADE NOT ESTABLISHED.**

The combined native/OCR product is integrated, its artifact identity is verified,
its build-commit acceptance evidence is preserved, and its release-path packaging
gates pass apart from two pre-existing test-environment defects. The two mandatory
release-identity gates could not be executed safely on this host:

- no disposable Windows VM, Windows Sandbox, authorized second Windows machine or
  disposable profile exists, so the genuine 0.8.3 → 0.9.0 release-identity
  installation/upgrade was **not executed**;
- no external independent adversarial review has been obtained.

The candidate is also unsigned with no vendor determination for the historical
Defender classification, so distribution remains blocked independently of the
upgrade test.

The earlier **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT** decision applies to a
separate DEV qualification artifact, not to this release identity. It is not a
substitute for the release-identity upgrade and does not authorize replacing
MAIN.

---

## 2. Exact source and installer identities

| Field | Value |
|---|---|
| Release installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` |
| Installer bytes | `341,966,782` |
| Installer SHA-256 (recomputed) | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` |
| SHA-256 in build manifest | same value |
| Version resource | `ProductName Teikningayfirferð`, `ProductVersion 0.9.0`, `FileVersion 0.9.0` |
| Authenticode | **NotSigned** |
| Application identifier | `is.bimreview.teikningar` |
| Main executable | `Teikningayfirferd.exe`, SHA-256 `4FAE7B4C329AE80DAF9709D1B089C5B5D366D1DBEBF055FDED9F55CCC57CBBEB` |
| Frozen engine | `engine/bim_bridge.exe`, SHA-256 `3E9986A67C35CD9E172981F84F9DD69001577FEA88A2005D9D5A37B68A254041`, 128 files |
| Engine tree SHA-256 | `ac93064c71fdd4c2985093e8daf26447e2d48a8fe801f0c1804412468fa87d42` |
| Build record | `dist/phase6c/release/build-manifest-0.9.0.json` (SHA-256 `0395E3BB422E14B23B02AAAD679029CE3268DE49FE84EEBD1F871559EB381F1C`) |
| Build state | `channel=release`, `mode=installed`, `source_dirty=false`, `source_override=false`, `source_canonical=true` |
| Build configuration | `tauri.installer.conf.json` + `tauri.webview2-offline.conf.json`, `-ReleaseOcr`, `offlineInstaller` |
| OCR payload | three pinned ONNX models (`cls` 585,532 B, `det` 9,929,594 B, `rec` 21,234,383 B); exact hashes in the manifest and `snapshots/full_integration/artifact-identity.json` |
| Offline WebView2 | `1.3.307.15`, 215,017,168 B, SHA-256 `62863F0F0611A16CCF124B4F15650C3B66624504EBA74D7CDE1E2AE5D951249B`, Microsoft-signed |
| Installed 0.8.3 baseline engine | SHA-256 `ECA05D8B1F36094E81A486A82DC8F79567021EDF85A9DD037E02608897B60311` |

The installer hash, byte count, version resource and signature state were
recomputed during this gate. The engine, main-executable, OCR-model and WebView2
values are taken from the build manifest and the recorded installed-payload
parity; the installer payload itself was not re-extracted.

The build ran from a clean tree. The committed documentation successor changed
documentation and sanitized evidence only, and this gate adds uncommitted
documentation and evidence only; no production source, build configuration or
packaging file changed. The installer remains traceable to `7663f920…`.

**Limitation:** the installer payload was not independently re-extracted during
this gate (no NSIS-compatible extraction tool was available and the installer was
not executed). The manifest, the recomputed installer hash, the version resource
and the build-commit payload parity with the installed DEV engine are the identity
evidence.

---

## 3. Safe isolated Windows upgrade environment

### 3.1 Methods inspected

| Method | Finding |
|---|---|
| Windows Sandbox | `Containers-DisposableClientVM` is **Disabled** (`Win32_OptionalFeature` InstallState 2); `C:\Windows\System32\WindowsSandbox.exe` is absent |
| Windows VM (Hyper-V) | `Microsoft-Hyper-V-All`, `Microsoft-Hyper-V`, management and PowerShell components are **Disabled**; `vmms` service absent; `Get-VM` absent; no Hyper-V VM directories |
| Windows VM (third-party) | No VirtualBox, VMware or Docker installation found |
| WSL / Linux container | WSL is not installed; `VirtualMachinePlatform` is enabled but does not provide a disposable Windows desktop |
| Separate authorized Windows machine | None available or authorized |
| Separate local Windows profile | Only the built-in `Administrator` (privileged, not disposable, no authorization/credentials) and disabled system accounts exist; creating a user or profile is a privileged host change and is not authorized |
| Existing MAIN | Genuine 0.8.3 is installed at `%LOCALAPPDATA%\Teikningayfirferð` with live production data at `%LOCALAPPDATA%\Teikningayfirferd`; installing the release identity would upgrade MAIN |

The host has virtualization-based security running, but that does not provide VM
management, Windows Sandbox or a disposable desktop.

### 3.2 Result

**No safe isolation method exists on or from this host.** The upgrade test was
stopped without executing the installer, without enabling Windows features, without
creating a user/profile, and without touching MAIN. Evidence:
`snapshots/release_090_gate/environment-isolation-assessment.json`.

**Exact requirement to close B-1:**

1. An authorized disposable Windows 11 VM, a separate authorized Windows test
   machine, or an authorized disposable Windows profile/OS image with independent
   installation and data roots.
2. Authorization to install the verified genuine 0.8.3 release there and then run
   the exact 0.9.0 release installer through the supported upgrade path.
3. Permission to populate disposable test projects and exercise native/OCR
   review, Results, grounded assistant, both PDF reports, Save As/cancel/open,
   stop/resume, restart, upgrade and uninstall retention.

MAIN must not be used as the test environment.

---

## 4. Release-identity install and upgrade results

**Status: NOT EXECUTED / NOT VERIFIED.**

The following connected evidence is preserved, but none of it is a release-identity
installer upgrade:

| Evidence | Result |
|---|---|
| 0.8.3 database on a disposable copy, upgraded by the 0.9.0 engine | `integrity: ok`, schema `18`, `upgraded: true`, same run id, 44 pages, finding and accepted review (revision 1) preserved, **13 current equal comparisons**, 3 stale historical rows excluded from current counts, no duplicate finding |
| 0.8.3 app root (`projects.json` v1, 16 projects, `settings.json`, 116-sheet database) read by the 0.9.0 app | 16 projects listed, 116 pages, 38 findings, 330 comparison records; without re-analysis old comparisons correctly fail closed as stale (current 0) |
| DEV qualification installer installed over a previous DEV installation | old engine `B9C4A913…` → new `3E9986A6…`; `projects.json` SHA-256 unchanged; OCR available with three models; uninstall removed install/engine and retained data |
| Release installer over genuine 0.8.3 | **NOT EXECUTED** |

The NSIS contract is statically gated: both installed channels include the
pre-install hook that removes only the application-owned `$INSTDIR\engine`, keep
user data outside the install directory, and set `allowDowngrades=false`. That
contract is not proof that the actual release installer upgrades 0.8.3 correctly.

---

## 5. Installed acceptance (DEV identity proxy)

The installed acceptance used the same-source DEV qualification candidate, whose
frozen engine executable and payload files are byte-identical to the release
candidate. The full engine trees differ only by the qualification marker/build
identity. This is the installed integration evidence, **not** a release-identity
claim.

| Gate | Result |
|---|---|
| Clean DEV installation, first startup, offline operation | PASS |
| Native 44-sheet installed-engine review | PASS — 44/44 pages, 2,983 annotations, 55 subjects, 13 equal comparisons, 1 finding |
| Installed UI OCR-required review | PASS — 2 pages, 1/1 OCR page, one OCR-corroborated comparison, one native-only comparison, 2 findings, truthful partial coverage |
| Image-only and mixed corpora | PASS (limited) — OCR annotations produced, **0** comparison-admitted OCR dimensions, limitations stated |
| Results, marked PDF evidence, accepted review | PASS — accepted finding revision 1 persisted with reviewer, timestamp, note and history |
| Grounded assistant | PASS — four installed-UI turns (overview, OCR, limitations, status), grounded in persisted facts, no AI inference claim |
| PDF reports | PARTIAL — native management Save As 8 pages / 334,639 bytes and Cancel PASS; detailed report 46 pages verified through the installed engine; native Open NOT VERIFIED |
| Stop/resume | PARTIAL — installed engine killed at 7/44 pages, `run-recover` then resume completed 44/44; a UI Stop click was not repeated |
| Restart and persistence | PASS — projects, run, findings and accepted review survived a process restart |
| Uninstall and data retention | PASS — DEV install/engine removed, DEV data retained, MAIN untouched |

Full matrix: `snapshots/full_integration/installed-acceptance.json` and
`FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` §6.

---

## 6. Independent adversarial review package

Prepared: `RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md`, with a compact sanitized
copy at
`dist/review/0.9.0/teikningayfirferd-0.9.0-independent-review-package.zip`, a
per-file `SHA256SUMS.txt` inside the package, and a sidecar
`dist/review/0.9.0/REVIEW_PACKAGE_SHA256.txt` recording the package hash.

The package contains the acceptance record, exact artifact identity, build
manifest, release/identity configuration, engine-upgrade hook, OCR authority and
provenance contracts, comparison/refusal regression evidence, installed
acceptance matrix, upgrade evidence, security/Defender evidence and unresolved
limitations. It includes a `REVIEW_PACKAGE_FINDINGS_TEMPLATE.md` requiring each
finding to be classified as BLOCKER, NON-BLOCKING or INFORMATIONAL.

**Status: EXTERNAL INDEPENDENT REVIEW NOT OBTAINED.** The earlier fresh-context
internal review is recorded honestly as internal; it is not external independent
certification. Preparing the package does not close B-2.

---

## 7. Security and signing decision

| Item | Status |
|---|---|
| Installer Authenticode | NotSigned |
| Main executable / engine signer | No signing step and no code-signing certificate are configured in the build (consistent with the preserved WP9-R investigation) |
| Defender scan of this installer on 2026-11-03 | exit 0, no threats |
| Defender scan evidence at build acceptance | installer, DEV installer, installed executable and installed frozen engine: no threats |
| Exclusions / allowlists / endpoint-policy changes | None; none may be added to bypass a control |
| Historical classification | `Trojan:Win32/Bearfoos.A!ml` against a **different** historical engine hash (`87ACC4D…`); no vendor determination was obtained |
| Distribution policy | Unsigned private/controlled use is acknowledged in `BUILD.md`; SmartScreen must not be suppressed. Publication/distribution requires explicit authorization and, for a signed general release, signing plus vendor/security clearance |

A clean static scan of this candidate does not authorize distribution, does not
establish signing and does not prove safety under future intelligence updates.
For general distribution, **B-3 remains a blocker**. For a controlled internal
pilot, explicit policy authorization for this exact unsigned artifact is still
required and has not been recorded.

---

## 8. Focused regression results

Only release-path gates were re-run; no production source changed after the build
commit.

| Gate | Result |
|---|---|
| `installer_hooks.tests.ps1` | PASS |
| `release_publish.tests.ps1` | PASS (one symlink scenario skipped; symlink creation not permitted here) |
| `qualification.tests.ps1` | PASS |
| `toolchain.tests.ps1` | PASS |
| `ocr_packaging.tests.ps1` | PASS |
| `save_as_guard.tests.ps1` | PASS |
| `offline_installer.tests.ps1` | **1 pre-existing assertion FAILED** — expects workflow version `1.3.0` but the manifest correctly records `1.4.0` (current `qualification.ps1` value since `813be4f`); test-data defect present at the build commit, not a candidate behaviour defect |
| `workspace_paths.tests.ps1` | **3 pre-existing environment assertions FAILED** — stale accented sibling directories on this host; refusal behaviour itself passes |
| `tests/test_phase5i_frozen_artifacts.py` | PASS (4 passed) |
| Defender rescan of the installer | PASS (no threats, no exclusions) |

Build-commit evidence remains: focused Python suite 224 passed; desktop
typecheck/contracts 140/140 plus analysis/copy/assistant-context; Rust 170 unit +
3 integration (1 ignored); full isolated Python suite 2,923 passed / 4 skipped /
1 known failure (`run_liveness.py` imports `socket`, pre-existing audit failure).
The single-process Python suite was not run because of the documented long-lived
CPython access-violation risk; isolated per-file coverage is not a claim that a
long-lived process is safe.

Evidence: `snapshots/release_090_gate/focused-regression.json`.

---

## 9. Data integrity and recovery

| Requirement | Evidence |
|---|---|
| Additive schema compatibility | 0.8.3 database schema 18 read/upgraded by 0.9.0; no destructive migration observed |
| Run/page/finding identity | Same run id, 44 pages, finding preserved across upgrade |
| Human review preservation | Accepted review revision 1 with reviewer, note and history preserved; no duplicate finding |
| Current vs stale comparisons | 13 current equal comparisons; stale historical rows excluded from current counts |
| App registry/settings | 0.8.3 `projects.json` and `settings.json` loaded by 0.9.0; 16 projects listed |
| Stop/recover/resume | Engine killed after 7/44 pages; `run-recover` → resume completed 44/44; 2,983 annotations, 13 comparisons, 1 finding |
| Restart | Projects, run, findings and accepted review survived a process restart |
| Uninstall retention | DEV uninstall removed install/engine and retained the DEV data root; MAIN untouched |

The installer-level upgrade is still not verified; the above is database/app-root
and same-source DEV-installer evidence.

---

## 10. Exact unresolved limitations

1. **Release-identity clean installation** was not executed.
2. **Genuine installed 0.8.3 → 0.9.0 in-place upgrade** was not executed, so NSIS
   upgrade behaviour, installed identity, startup, native/OCR review, Results,
   assistant, PDFs, Save As/cancel/open, stop/resume, restart and uninstall
   retention were not verified on the release identity.
3. **External independent adversarial review** was not obtained.
4. **Signing/vendor determination** is absent; the candidate is unsigned and the
   historical Defender classification of a different engine hash is unresolved.
5. Native report **Open** was not exercised (to avoid launching a user-owned
   default PDF viewer); management Save As and Cancel were exercised.
6. A mid-analysis **UI Stop** click was not repeated; engine-level stop/recover/
   resume was verified.
7. The detailed report was verified through the installed engine, not through a
   native Save As dialog.
8. `offline_installer.tests.ps1` has a stale workflow-version assertion; the
   product manifest is correct and the failure pre-dates this candidate.
9. `workspace_paths.tests.ps1` retains three pre-existing stale-sibling environment
   failures; the refusal behaviour passes.
10. Coverage naming requires care: `engineering_rules=complete` means all
    applicable V1 rules ran, not that image-only pages produced a comparison;
    every corpus has `analysis_mode.v2.partial_coverage=true`. Image-only and
    mixed corpora produced zero comparison-admitted OCR dimensions, which is a
    documented capability limitation, not a regression.
11. The installer payload was not independently re-extracted in this gate; identity
    rests on the build manifest, recomputed installer hash, version resource and
    build-commit payload parity.

---

## 11. Final classification

**NO-GO — EXACT OUTSTANDING BLOCKERS**

- **B-1 — Release-identity upgrade not established.** No safe disposable Windows
  environment exists on this host; the genuine 0.8.3 → 0.9.0 release-identity
  installation/upgrade and its installed journeys were not executed. Exact
  requirement in §3.2. MAIN must not be used.
- **B-2 — External independent adversarial review not obtained.** A compact review
  package is prepared, but no independent reviewer has assessed it. An internal
  fresh-context review is not external certification.
- **B-3 — Security/distribution determination open.** The artifact is unsigned and
  the historical Defender classification has no vendor determination. A clean scan
  is not authorization. General distribution remains blocked; any controlled
  unsigned use requires explicit policy authorization that is not recorded here.

**GO conditions (all must be met):**

1. Execute the release installer in an authorized disposable Windows environment:
   install genuine 0.8.3, populate disposable projects/reviews, record identities,
   run the exact 0.9.0 installer, then verify startup, native/OCR review, Results,
   marked evidence, review persistence, both PDFs, Save As/cancel/open,
   stop/resume, restart, schema/data preservation and uninstall retention.
2. Obtain an external independent adversarial review of this package; correct all
   confirmed blockers and record residual findings.
3. Resolve the signing/vendor-distribution question under explicit organizational
   policy. A clean scan alone is not sufficient.
4. Re-verify the installer hash against this record and update the canonical
   documentation/evidence.

Until then: do not install on MAIN, do not alter the USB, do not distribute,
publish, tag or push.

---

## 12. Evidence index

- `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` — combined capability/installed/upgrade
  acceptance and build-commit test evidence.
- `snapshots/full_integration/` — sanitized case, coverage, assistant, artifact,
  installed, upgrade, security and isolated-suite evidence.
- `snapshots/release_090_gate/` — isolation assessment, artifact verification,
  focused regression and Defender rescan for this gate.
- `RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md` — review package index.
- `dist/phase6c/release/build-manifest-0.9.0.json` — build record.
- `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` — the exact
  candidate, preserved unchanged.
