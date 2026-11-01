# WP9-R — Defender detection investigation and trusted Windows packaging

Record date: 2026-11-01. Repository:
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
Evidence directory: `snapshots/wp9r/`.

This is a security and release-qualification investigation. **No production
source was changed**, no engineering feature was added, no schema, comparator,
provider, OCR-model, installer-policy or desktop file was touched, and no
release candidate was built or distributed. No Defender setting was changed, no
exclusion or allowlist was added, no quarantined file was restored, no blocked
binary was executed and nothing was uploaded to any external service.

## Executive finding

The WP9 block is real and reproducible, and it is **an antivirus malware
classification on the frozen engine executable only** — not a SmartScreen
reputation warning, not Smart App Control, not a WDAC policy. Microsoft Defender
classified `engine/bim_bridge.exe` (SHA-256 `87ACC4D…`) as
`Trojan:Win32/Bearfoos.A!ml` and quarantined it four times, following the exact
bytes through a reinstall, a hash read and an out-of-`%TEMP%` extraction.

The static supply-chain review found **no unexplained payload, no persistence,
no unexpected executable, no unexpected network path and no contaminated
dependency**: the frozen engine's executable code is byte-identical to the stock
PyInstaller 6.22.3 bootloader, all 67 native binaries belong to CPython, Microsoft
or declared PyPI packages, the three OCR models hash-match their pinned manifest,
and the build is traceable to a clean commit and a self-consistent manifest.

Under the **current** security intelligence, the stock bundler, the unsigned
shell, and four earlier engines of the same product (including OCR-bundled
builds with the same package set) all scan clean. The verdict is therefore
specific to this build's content, not to the product family and not to
"unsigned binaries" in general.

That evidence makes an **incorrect classification the leading hypothesis, but it
does not establish one.** The exact generated archive cannot be inspected on this
host (Defender blocks reading it), no Microsoft determination exists, and a clean
scan of other builds cannot clear this build. The detection is unresolved and the
release remains blocked.

## Verdict

**B — INVESTIGATION COMPLETE; VENDOR OR SECURITY APPROVAL PENDING**

## 1. Exact source and candidate baseline

| Item | Value |
|---|---|
| Git HEAD | `109927fcc59b7334fb3cd1e0918063184dd813e5` (`WP8-R: use the exact final verdict wording`) |
| WP8-R source checkpoint | `ad8ead8fda19a23121d175c001a19c3afc1388df` |
| Worktree at start | `AGENTS.md` and `CHANGELOG.md` modified (uncommitted WP9 documentation only); `snapshots/wp9/` untracked |
| Versions | application 0.5.3, engine 0.4.0, contract 1.30.0, report 1.5.7, schema 18, `INDEX_RULE_VERSION` 2.6.0 |

Every artifact hash below was **recomputed in this session**, not copied from a
report. All four match the build manifest and `SHA256SUMS.txt`:

| Artifact | Bytes | SHA-256 | Now |
|---|---|---|---|
| Installer `…-0.5.3-qual-wp8r-2026-10-31-x64.exe` | 122,094,056 | `F8040E29902039C3CB342F7E70DB399E770ED4E381476FBF002EBA2E3946DD02` | present, `NotSigned` |
| Shell `TeikningayfirferdDEV.exe` | 19,675,648 | `CAE63DD37EA816F7726E691EBA55E241BF7C6FC10BD3093BDBC965377ABC03CB` | present, `NotSigned` |
| Engine `engine/bim_bridge.exe` | 11,449,977 | `87ACC4D2C4AA8E878D49DAA205898D99800917B215E383DC3F0213E5F26C017A` | **absent — quarantined** |
| Engine tree (128 files) | — | `7d2fd7c6a7fbc38409b0fac8274b1a7b5a279ddd1d6f18813538f7a6d8f03e12` | 127 files / 292,241,773 bytes present |
| OCR marker `QUALIFICATION_AUTHORIZED` | 1,954 | `39F0A397AAFDF6831ADE5F799E40F2373708275E6F6626EC714E75B048890098` | present, matches manifest |

The build manifest records `source_commit ad8ead8…`, `source_dirty false`,
`built_at 2026-10-31T21:07:47Z`, PyInstaller 6.22.3, hooks-contrib 2026.9, Python
3.12.10, PyMuPDF 1.27.2.3, shapely 2.2.0/GEOS 3.14.1, numpy 2.5.4, OCR models and
runtime hashes, and the compiled OCR approval digest.

**The incident concerns this exact artifact.** Defender event 2050 records the
same SHA-256 for the sample it uploaded, so the quarantined bytes and this build
identity are tied. It is not a different rebuilt executable.

## 2. Defender detection and event details

Captured read-only with `Get-MpComputerStatus`, `Get-MpThreat`,
`Get-MpThreatDetection` and `Get-WinEvent` on
`Microsoft-Windows-Windows Defender/Operational`.

| Field | Value |
|---|---|
| Host | Windows 11 Enterprise 10.0.26200, `STOFA\goe` |
| Product / engine | 4.18.26090.9 / 1.1.26100.4 |
| Intelligence at detection | AV/AS/NIS **1.463.63.0** |
| Intelligence now | 1.463.66.0 |
| Threat | `Trojan:Win32/Bearfoos.A!ml`, ID **2147731250** |
| Category / severity | Trojan (8) / Severe (5) |
| Type | concrete (0) |
| `DidThreatExecute` | **false** |
| Detection source | Real-Time Protection, origin "Local machine" |
| Detection type | **Concrete** on the first event, **FastPath** on the next three |
| Actions | Quarantine, all `0x00000000`, "No additional actions required" |
| Other threats on host | none |

Four detections, one resource hash, four trigger paths:

1. `22:39:54Z` — `%TEMP%\kilo\wp8r\install\engine\bim_bridge.exe`, launched by the
   installed shell. First verdict, type *Concrete*. Quarantined `22:40:33Z`.
2. `22:41:54Z` — `%TEMP%\kilo\wp9\install\engine\bim_bridge.exe`, written by a
   **clean reinstall from the exact installer**. Type *FastPath*.
3. `22:42:02Z` — the same re-installed engine, while `powershell.exe` tried to
   hash it; the read itself was blocked.
4. `22:58:30Z` — `C:\Users\goe\wp9-extract\engine\bim_bridge.exe`, created by
   7-Zip **outside `%TEMP%` in a normal profile directory**.

The verdict therefore follows the bytes, not the path, the installer or the
launching process. There are four detection records and four quarantine actions;
six `1116` events reference them because one detection was re-reported three times
during repeated remediation attempts for the same re-installed file. No scan
start/complete event (`1000`/`1001`) coincides with any of them, and every `1116`
names `Detection Source: Real-Time Protection` with `Detection Origin: Local
machine`: the detections were real-time, on access, not scheduled-scan findings.

Timeline: the engine was built at `21:07:47Z`, executed repeatedly from
`21:09Z–21:29Z` with no verdict, and intelligence `1.463.63.0` was updated
repeatedly at `22:31–22:40Z`; the first detection landed at `22:39:54Z`, between
those updates.

**Sample disclosure (recorded, not performed here).** At `22:40:36Z` Defender
event 2050 shows the endpoint uploaded the file for analysis with the matching
SHA-256. This happened under the device's own cloud-protection policy
(`SubmitSamplesConsent=3`). It is antivirus telemetry, not a dispute submission,
and it produced no determination.

**Correction to prior evidence.** `snapshots/wp9/defender-quarantine.json`
describes event 2010 as "Defender used cloud protection to obtain additional
security intelligence". Event 2010 is *security intelligence updated to version
1.463.63.0* (message text and the `RtSigs` path confirm it). That interpretation
is withdrawn; the cloud-delivered character of the verdict rests on the ML-named
threat, the Concrete/FastPath detection types and the cloud configuration, not on
event 2010.

Limitations: the quarantined bytes cannot be read, copied, hashed or executed;
the quarantine store and the exclusion list require elevation and were not
inspected; there is no vendor determination; and whether intelligence
`1.463.66.0` still classifies the same bytes cannot be tested without them.

## 3. Mechanism separation

| Mechanism | State | Is it the cause? |
|---|---|---|
| **A. Defender Antivirus classification** | active; malware detection + quarantine | **Yes.** This removed the engine, silently. |
| **B. SmartScreen reputation** | app-reputation evaluation on (`AppHost\EnableWebContentEvaluation=1`) | **No.** SmartScreen shows an interactive "Windows protected your PC" prompt and does not delete files; the engine carries no mark-of-the-web; the SmartScreen channel is disabled and has no event. |
| **C. Smart App Control** | **Off** (`SmartAppControlState=Off`, `VerifiedAndReputablePolicyState=0`) | **No.** |
| **D. Enterprise endpoint policy** | Intune-managed, tamper protection from Intune, VBS security services running (1–4), no user-mode WDAC policy (`UsermodeCodeIntegrityPolicyEnforcementStatus=0`), Controlled Folder Access in audit | **Not the cause**, but it matters for deployment (below). |

The enterprise policy adds a second, independent constraint. Defender event
`1122` shows ASR rule `01443614-CD74-433A-B99E-2ECDC07BFC25` — *"Block executable
files from running unless they meet a prevalence, age, or trusted list
criterion"* — **auditing** the unsigned shell, the unsigned engine, the installers
and every locally produced cargo build-script executable on this host. If that
rule is ever enforced in block mode, every unsigned build of this application is
refused at launch regardless of the antivirus verdict.

Signing and antivirus classification are separate qualifications. A signature
would give the publisher an identity that SmartScreen reputation, the ASR
trusted-list criterion and an enterprise allowlist can use, and it would make
post-signing tampering detectable — but it **would not by itself remove an
existing malware verdict**.

## 4. Static binary and dependency provenance

From the surviving installed payload (`snapshots/wp9r/dependency-sbom.json`,
`engine-payload-inventory.json`): 127 files, 292,241,773 bytes, 67 native binaries
(33 Authenticode `Valid`, 34 unsigned, 0 indeterminate), 35 packages installed in
the freeze environment, 3 OCR models.

* **Valid signatures are all attributable**: CPython 3.12.10 files (PSF), the MSVC
  runtime (Microsoft), `onnxruntime*` (Microsoft Corporation) and the bundled
  `vcruntime`/`mspdb`-class DLLs.
* **Unsigned binaries are ordinary PyPI wheel extensions**: numpy and OpenBLAS,
  PyMuPDF/MuPDF, OpenCV, Pillow, shapely/GEOS, pyclipper, PyYAML,
  charset_normalizer.
* **OCR payload**: three ONNX models hash-match the engine's pinned manifest
  exactly; licence and notice files and the hash-matching qualification marker are
  present.
* **Exactly one executable exists** in the payload (`bim_bridge.exe`). No `.bat`,
  `.cmd`, `.ps1`, `.vbs` or `.scr` payload. No other PE executable.
* `requests`/`urllib3`/`certifi`/`idna` are bundled as transitive OCR-package
  dependencies; the engine prohibits runtime model downloads and makes no such
  call on the review path.

Three observations are recorded without action, because changing frozen content
is out of scope for a security investigation:

1. `_internal/cv2/opencv_videoio_ffmpeg500_64.dll` (30,876,160 bytes) — the
   OpenCV video/ffmpeg backend. The OCR path processes still images; **no
   functional need was identified**.
2. `_internal/rapidocr/inference_engine/pytorch/networks/arch_config.yaml` — a
   configuration file only; the PyTorch engine itself is not bundled.
3. `_internal/setuptools/_vendor/jaraco/text/Lorem ipsum.txt` — vendored test data.

## 5. Bundler and build-process review

`desktop/packaging/bim_bridge.spec` freezes a **onedir** bundle with
`upx=False`, `strip=False`, `runtime_hooks=[]`, `hookspath=[]`, `debug=False` and
no signing identity. No packer, no obfuscation, no compressed loader, no startup
script.

The bundler bootloader is genuine:

* vendor `run.exe` (PyInstaller 6.22.3) is 311,808 bytes,
  SHA-256 `581EA23EB35CEE8F9DF8835C892E91416DF95CA629B1A6050289AEA19390E08D`,
  and matches the wheel's own `RECORD` digest;
* a PE section comparison against a same-spec frozen engine shows `.text`,
  `.data`, `.pdata` and `.fptable` **byte-identical** to the vendor bootloader;
  only `.rdata` (PyInstaller's rewritten resources/manifest) and `.reloc` (the
  appended archive) differ.

`build_release.ps1` contains **no Authenticode signing step**; it only verifies
the signature of the bundled Microsoft WebView2 bootstrapper in the optional
offline-WebView2 mode, which this candidate does not use. It does pin
`SOURCE_DATE_EPOCH` to the source-commit time and `PYTHONHASHSEED=0` for a
reproducible freeze, and it verifies that the staged tree equals the freshly
frozen tree before recording the tree hash.

The earlier Phase 1-R/1-S qualification evidence recorded two independent freezes
of the same source producing a **byte-identical** engine tree and `bim_bridge.exe`
(`4FC39ED0…`, and `89B2A02F…` for Phase 1-S with tree
`32e5f52f…` twice). This matters for the remedy: **re-freezing the same source
with the same toolchain reproduces the same bytes**, so a rebuild is not a way to
obtain a clean artifact.

## 6. Differential investigation (read-only, approved method)

Read-only static inspection was done first. Six targeted scans were then run with
the vendor utility and **remediation disabled only for the scan**:

```
MpCmdRun.exe -Scan -ScanType 3 -File <target> -DisableRemediation -ReturnHR
```

Real-time protection, cloud protection, PUA protection and tamper protection were
left unchanged; no exclusion, allowlist or restore was configured; no new
detection was created (the detection count remained exactly four). Results under
intelligence **1.463.66.0**:

| Target | SHA-256 | Result |
|---|---|---|
| Stock PyInstaller `run.exe` bootloader | `581EA23E…` | **no threats** |
| Unsigned shell `TeikningayfirferdDEV.exe` | `CAE63DD3…` | **no threats** |
| Engine, 0.8.3 release lineage (same OCR package set) | `ECA05D8B…` | **no threats** |
| Engine, Phase 1-R OCR-qualified | `4FC39ED0…` | **no threats** |
| Engine, Phase 1-S OCR-qualified | `89B2A02F…` | **no threats** |
| Engine, Phase 1 OCR-qualified | `AB4F4281…` | **no threats** |

So the verdict is not about the bundler, not about the shell, and not about the
OCR package set. It is specific to this build's content — or to a vendor-side
entry for this exact hash.

A rebuild was deliberately **not** performed. The documented reproducible freeze
means the same source and toolchain reproduce the same engine hash; the rebuild
would reproduce the flagged bytes, be re-quarantined during the build, and add a
new detection to the host while dirtying the build tree, without adding evidence.
Any rebuild-based remedy would require a deliberate content change, and changing
content to alter a detection is explicitly out of bounds.

Limitations: a targeted `MpCmdRun` scan is not identical to real-time protection
with cloud lookup, so a negative result does not prove a file would never be
flagged on access; and the decisive control — rescanning the exact flagged bytes
under current intelligence — is impossible on this host.

## 7. Malware versus false-positive: evidence assessment

**Evidence consistent with an incorrect classification**

* The threat name carries the `!ml` machine-learning suffix; the detection types
  are Concrete/FastPath, i.e. a named verdict rather than a behavioural chain.
* `DidThreatExecute` is false; the engine was quarantined on access, not caught
  behaving maliciously.
* The engine executed legitimately for roughly ninety minutes and produced correct
  engineering output before the verdict, which arrived amid intelligence updates.
* The executable code of the frozen engine is the stock vendor bootloader, the
  payload is fully accounted for, and no persistence, script, unexpected
  executable or unexplained network path exists.
* The same shell, the stock bundler and four earlier engines — including
  OCR-bundled builds with the same package set — scan clean under current
  intelligence, so the verdict is not a family-wide bundler signature.
* The build is traceable to a clean commit, the manifest is self-consistent, and
  the OCR payload is hash-verified.

**Evidence that prevents calling it a false positive**

* The generated archive of the exact flagged build cannot be inspected on this
  host; the static review covers the payload tree, not the flagged executable's
  own internal archive.
* Machine-learning verdicts are sometimes correct about a property that a static
  inventory review does not model.
* A clean scan of *other* builds says nothing definitive about *this* build.
* No Microsoft determination exists, and no internal security disposition has been
  made.

**Conclusion:** an incorrect classification is the **leading hypothesis supported
by the available evidence**, but it is **not established**, and the product must
be treated as blocked until the organization's security function and/or Microsoft
dispose of it.

## 8. Official Microsoft submission status

**Prepared, not submitted.** `snapshots/wp9r/microsoft-submission-package.json`
contains the complete submission package: exact threat name and ID, first
detection time and detection types, engine SHA-256 and size, engine tree hash,
installer hash and size, Defender product/engine/intelligence versions, host OS,
the full build toolchain, bootloader hash, reproducible-build statement, source
commit, application purpose, the analysis findings above, and the explicit
distinction between the installer, the shell and the frozen engine.

Portal: <https://www.microsoft.com/en-us/wdsi/filesubmission> — software-developer
/ ISV dispute path.

It was **not** submitted because:

1. no authorization is recorded in this task to transmit a first-party binary
   containing proprietary application logic to an external party;
2. the exact bytes cannot be re-materialised on this host, so supplying the file
   needs either a controlled export or an authorized reproducible rebuild on a
   build host where Defender does not block it.

No submission ID and no determination exist, and none is recorded.

## 9. Signing readiness and required organizational approval

**Current state:** installer, shell and engine are `NotSigned`; **no certificate with
a code-signing EKU exists** in `Cert:\CurrentUser\My` or `Cert:\LocalMachine\My`
(the only certificates present are a localhost development identity and
device/client/server authentication identities); none of the four Tauri
configurations defines a certificate, `signCommand`, thumbprint, digest algorithm
or timestamp URL (`bundle.windows` contains only `webviewInstallMode`,
`allowDowngrades` and `nsis`); and `build_release.ps1` has no signing step — its
only signature call is `Get-AuthenticodeSignature` on the bundled Microsoft
WebView2 bootstrapper. `BUILD.md` already documents that the setup is unsigned
unless the operator signs it and that a SmartScreen warning must not be
suppressed.

**What must be signed:** `engine/bim_bridge.exe` (the quarantined artifact), the
shell executable, and the NSIS installer.

**Where:** engine immediately after the freeze and *before* staging, so the tree
hash describes the signed bytes; shell after the Tauri build and before NSIS
packages it; installer after NSIS and before `SHA256SUMS.txt` and the manifest are
finalized.

**Verification:** `signtool verify /pa /all` and `Get-AuthenticodeSignature`
`Valid` on each artifact, RFC3161 timestamping, signature status/signer/thumbprint/
timestamp authority recorded in the build manifest, a build gate that fails when
signing was requested but an artifact is unsigned or invalid, and a pre-install
check that refuses a tampered or unsigned engine.

**Blocked on:** an organization-approved code-signing certificate or signing
service that this product is permitted to use, an approved key-custody process,
and approval to record the signer in release records. None is available here, so
production signing is **not implemented**. No self-signed certificate was created
or used, nothing was purchased, and no signing was used to influence detection.

## 10. Release safety, integrity status and outstanding WP9 items

`snapshots/wp9r/acceptance-gates.json` records all twelve security acceptance
gates: **7 passed, 3 partial, 2 blocked on external approval, 0 failed**.

Partial: gate 4 (event classification understood, vendor reason unavailable),
gate 5 (current scanning without bypasses, but the flagged file itself cannot be
rescanned), gate 11 (install/uninstall isolation verified in an isolated root;
upgrade/rollback over 0.8.3 not executed).

Blocked: gate 6 (vendor review or internal security disposition) and gate 7
(signing or an approved controlled-pilot exception).

Outstanding WP9 acceptance items remain open and **must not be re-attempted on a
blocked binary**:

1. native Save As to an approved disposable destination (WP9 wrote to an
   unapproved default folder once; that artifact was removed);
2. full stop/resume requalification on a trusted final candidate (WP9 could not
   re-verify; WP8-R evidence is reused, not re-proven);
3. upgrade from 0.8.3, uninstall and rollback on a disposable VM/profile;
4. the historical `0xc0000005` / `python312.dll` root cause — unknown, contained
   only;
5. the single-process full Python suite has not been completed.

The candidate is a **qualification** build at version 0.5.3, below the installed
0.8.3. It must not be promoted, redistributed or installed over 0.8.3.

## 11. Engineering functionality preservation

No engineering algorithm was changed, and no production source file was modified
in WP9 or WP9-R. The established reference figures remain the acceptance basis and
are preserved as prior evidence, not re-derived here: **44/44** drawing identities,
**2,983** native annotations, **13** equal comparisons (0 different), **1**
deterministic finding, **43** honestly disclosed open conditional items, 4/4 OCR
pages, zero provider requests, zero VLM responses, plus durable run recovery,
reviewer decisions, evidence navigation, the grounded Icelandic assistant and both
PDF reports.

Those figures were measured on this exact build before the quarantine. They are
**not** a qualification of any future build: a trusted rebuild must repeat the
source and frozen-engine regressions before it can claim them.

## 12. Minimal next step

Two approvals gate everything else, and they can proceed in parallel:

1. **Authorization to submit** the engine to Microsoft's false-positive dispute
   process (or an internal security disposition accepting the risk under an
   approved compensating control). Supply the exact engine bytes from a controlled
   export or an authorized reproducible rebuild on a host where they are not
   blocked; do not upload drawings, project data or the review database.
2. **A signing decision** from the organization: which approved certificate or
   signing service may sign this product, who holds the key, and whether the
   enterprise will adopt a publisher-trust/allowlist path for the pilot hosts.

Then, and only then: build the release channel at a new immutable version greater
than 0.8.3 with the signed engine, signed shell and signed installer, record the
signatures and hashes in the manifest, and repeat the installed acceptance —
including Defender leaving the engine in place across install, analysis and
restart, native Save As, stop/resume, and upgrade/rollback from 0.8.3.

Note that a new build is a new hash: even after Microsoft corrects this file, the
next build may be evaluated again. Signing plus an approved enterprise trust path
is the durable answer; a cleared hash is not.

Do not: install the blocked build, add an antivirus exclusion, tell users to click
through warnings, repack or rename the engine, swap the bootloader, or treat a
different hash that scans clean as proof of safety.

## Release decision

The incident is fully characterised as far as the available evidence permits: a
real-time, machine-learning antivirus classification of the frozen engine, applied
to the exact bytes of this build, on a host whose enterprise policy also audits
unsigned executables. The supply chain is clean as far as static review can
establish. But no vendor determination exists, no approved signing path exists,
and the flagged bytes cannot be examined here, so there is no evidence that would
make this candidate acceptable under the applicable endpoint-security policy.

**B — INVESTIGATION COMPLETE; VENDOR OR SECURITY APPROVAL PENDING**
