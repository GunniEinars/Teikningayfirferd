# CONSTRUCTION REVIEW-34-R1 — Frozen candidate closeout and isolated Windows handoff

Date: 2026-11-11
Status: internal qualification closeout. **Uncommitted, unreleased, not pushed and
not independently reviewed.** No production source, schema, comparator, provider,
OCR/VLM model, scheduler, installer or installed data was changed.

This record closes the technical verification gaps that could be closed without
installation. The CR34 DEV candidate remains **not installed** because no
genuinely isolated disposable Windows environment exists on this host.

## 1. Scope and source protection

- Work was performed only in the canonical repository
  `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
- The accumulated uncommitted CR1–CR34 working tree was preserved. No reset,
  stash, discard, stage, commit, push, tag, publish or distribution was
  performed.
- MAIN (`%LOCALAPPDATA%\Teikningayfirferd`), PILOT
  (`%LOCALAPPDATA%\Teikningayfirferd-PILOT`) and the legacy DEV root were not
  opened for mutation.
- All new engine/OCR runs used disposable `%TEMP%\kilo\cr34r1-*` data roots.
- No company drawing content was sent to a cloud provider. The OCR runs used
  local synthetic fixtures and the approved local model bundle.
- New files are evidence tooling and documentation only, under
  `snapshots/construction_review_34_r1/` and this record's successors. They do
  not alter the built candidate.

## 2. Source/checkpoint reconciliation — PASS

Exact reconciliation (reproducible with
`snapshots/construction_review_34_r1/tools/reconcile_checkpoints.py`):

| Record | Files | Bytes | Meaning |
|---|---:|---:|---|
| CR33 `manifest.json` payload | 3,239 | 461,127,866 | the CR33 report's figure |
| CR33 directory now | 3,242 | 462,961,411 | payload + `manifest.json` (610,999) + `manifest-verify.json` (611,178) + CR34 recheck (611,368) |
| CR34 re-read before the recheck file | 3,241 | 462,350,043 | payload + two manifests (the CR34 report's figure) |
| CR34 final `manifest.json` payload | 3,120 | 156,913,552 | the CR34 snapshot |
| CR34 final directory | 3,122 | 157,500,471 | payload + `manifest.json` (586,520) + `verification.json` (399) |

The CR33/CR34 difference is fully explained:

- 134 files exist only in CR33: **129 staged frozen-engine files**
  (`desktop/src-tauri/engine/**`, 304,356,654 bytes including the model bundle)
  and **5 `bim_review_engine/.pytest_cache/**` files**. Neither is source.
- 15 files exist only in CR34: 5 CR34 records plus 10 CR34 snapshot/evidence
  files.
- Arithmetic: 3,239 − 134 + 15 = **3,120**; 461,127,866 − 304,356,654 +
  142,340 = **156,913,552**.

**Correction to CR34:** the CR34 statement that "nothing was written into the
checkpoint" is not exact. CR34 wrote `manifest-recheck-cr34.json` into the CR33
checkpoint at 19:54:33Z. That file is additive recheck evidence; it did not
modify or reinterpret any CR33 payload file. The historical checkpoint was not
altered to force agreement.

**Completeness:** the CR34 snapshot contains the production `bim_engine` modules,
330 tests, the desktop frontend and Rust source, the bridge, packaging scripts,
all channel Tauri configs, both requirements files and the approved OCR model
resources. The only excluded production-adjacent tree is the regenerable staged
engine. No required production module, resource, test dependency or packaged
asset is missing from the candidate source/build.

## 3. Candidate provenance and integrity — PASS

- Artifact:
  `dist/qualification/cr34-qual-01/Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe`
- Bytes: **344,967,239**
- SHA-256: **`925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C`**
- Manifest SHA-256:
  `FCE606C8027E9335B4BE9B8B60E9D50846FEC3027D8E34BF2F018FE9E73CDF34`
- Checksums SHA-256:
  `634A53EE6C3451E485DD638ED536C1140A9A72CAA6B031C868FA375D71358547`
- Built `2026-11-11T21:05:32Z` from source `dab60c9` (dirty qualification tree,
  canonical source).
- Engine `bim_bridge.exe`:
  `FDCC3E8CC3DCA0C20A5F9F1780876B584C0410384C1CBBF65048CC16381BA270`,
  129 files; the manifest's engine hash and count match the staged engine.
- Identity: `Teikningayfirferð DEV`, `is.bimreview.teikningar.dev`,
  `TeikningayfirferdDEV.exe`, `%LOCALAPPDATA%\Teikningayfirferd-DEV`,
  per-user install, `allowDowngrades=false`.
- Authenticode: **NotSigned**.

The artifact, manifest and `SHA256SUMS.txt` agree. The candidate is not
superseded by any CR34-R1 production change (none was made).

## 4. Product branding verification — PASS (production identity), release NOT READY

- Production `desktop/src-tauri/tauri.conf.json`:
  - `productName` = **`Teikningayfirferð`**; the final code point is U+00F0
    (`ð`), and the file is valid UTF-8.
  - identifier `is.bimreview.teikningar`, executable `Teikningayfirferd`,
    window title `Teikningayfirferð — Yfirferð teikninga`.
- Production `desktop/src-tauri/tauri.installer.conf.json` sets professional
  publisher/copyright/Icelandic descriptions, start-menu folder
  `Teikningayfirferð`, `currentUser`, `allowDowngrades=false`, and the engine
  upgrade hook. It contains no BETA/PILOT/DEV/RC/Qualification user-facing label
  (the `RC` substring occurs only inside the JSON key `resources`).
- About/version information is the compiled `CARGO_PKG_VERSION` (currently
  `0.5.3`), not a testing label.
- `Teikningayfirferð DEV` and `Teikningayfirferð PILOT` are isolated testing
  identities with distinct identifiers, executables, start-menu folders and data
  roots.

**Suspicious spelling:** the literal `Teikningayfirð` is **not** present in any
production metadata, installer configuration or CR34 record. The only in-repo
occurrence is `PHASE13_OFFLINE_V2_FIXTURE_REPORT.md`, which explicitly records
it as a typo that must not be used. The CR34-report suspicion is not reproduced;
no production fix is required.

**Version gap:** the source production version is `0.5.3`, while the installed
production release is `0.9.5`. A production release must be a clean
release-channel build with a new immutable version greater than 0.9.5; the DEV
candidate must never be promoted by renaming.

## 5. Frozen OCR Job ownership and termination — PASS (self-verified)

The existing frozen `bim_bridge.exe` was exercised against the approved bundled
models in disposable roots. Evidence:
`snapshots/construction_review_34_r1/evidence/frozen-job-containment.json`,
`.../frozen-parent-job-observation.json` and `.../containment-verdict.json`.

### 5.1 Frozen-parent independent observation

A real frozen `bim_bridge.exe pipeline --step index --offline-full-review
--offline-ocr` run on an A1 multi-region raster page was observed read-only:

- The frozen parent owns a Windows **Job** handle (object type `Job`, object type
  index 7, granted access 2,031,679, `active_processes=2`).
- The Job contains PID **2904**, image
  `desktop/src-tauri/engine/bim_bridge.exe`, command line
  `--ocr-inference-worker --parent-pid <bridge> --launcher-pid 0 --timeout-s 90
  --deadline-grace-s 15 --model-dir <bundled> --manifest-path
  <bundled>\manifest.json --verify-assets 1`, creation time
  `134389075720517129`.
- The Job also contains PID 12212, `conhost.exe`: the worker's console host, part
  of the worker tree. It is not an unrelated application process.
- `IsProcessInJob(worker, parent-owned Job)` = **true**;
  `IsProcessInJob(parent, parent-owned Job)` = **false**. This is the specific
  engine-owned Job, not merely the session job.
- OCR executed (14 regions, 2 completed, 11 truthful `content_no_text`), the page
  is `partially_analyzed`, and no worker remained after the run.

### 5.2 Production-boundary harness against the frozen worker

The production `IsolatedOcrEngine` was driven against the frozen worker
executable (test harness only):

| Requirement | Result |
|---|---|
| Exact worker executable/image | PASS — `bim_bridge.exe`, image match |
| Actual PID and creation identity | PASS — PID and creation FILETIME recorded |
| Engine-created Job | PASS — `job_object=true`, engine-owned Job handle present |
| Membership in that Job | PASS — `engine_job_contains_child=true`; `interpreter_in_job=true` |
| Explicit Job termination | PASS — timeout raised `inference_timeout`; `worker_terminated=true`; `termination_authority=job_object`; `worker_child_alive=false` |
| Job handle close | PASS — `KILL_ON_JOB_CLOSE` ended the worker without `TerminateJobObject` |
| GIL-holding native stall | PASS — real 4200×3000 OCR request given a 0.1 s budget; worker killed |
| Parent-process death | PASS — hard-killed helper; worker and launcher dead |
| No surviving worker/interpreter | PASS in every scenario |
| No unrelated-process termination | PASS — a separate sentinel survived; the Job held only the worker and conhost |
| Accurate reporting | PASS — truthful timeout fields and partial coverage |

**Verdict:** the frozen OCR worker is inside the OCR engine's own Windows Job,
and that Job has real termination authority on timeout, handle close and parent
death. CR29 containment is not weakened and no bare-PID shortcut was introduced.

Limitations: no naturally occurring ONNX hang was reproduced; the stall is a
real inference deliberately given an insufficient budget. The A1 run's low OCR
completion is a truthful coverage limit, not evidence of scanned-drawing
generalization.

## 6. Tauri/NSIS build failure diagnosis — PARTIAL

- **Stage:** the two failed authoritative attempts failed in the
  **Tauri/NSIS bundling step after a successful Rust release compile**. The third
  attempt succeeded.
- **Precise error:** not recoverable. The failed attempts' stdout/stderr were not
  retained in the authoritative log; there is no Event 1000 application crash
  for Tauri/NSIS in the window. The only WER event is the unrelated PILOT
  `AppHangTransient` at 19:54:57Z.
- **Partial outputs:** none remain. The bundle directory is removed before each
  attempt; the final bundle directory contains exactly one setup; the final
  artifact directory contains only the artifact, manifest and checksums; there is
  no publish journal. Publication is staged, hash-verified, journaled and rolled
  back on failure. The script refuses to overwrite an existing final artifact.
- **Likely, unproven contributors:** the bundler acquires/caches the offline
  WebView2 installer (the successful payload is the 20:42:19 cache entry,
  214,990,032 bytes, SHA-256 `1BE9D29…`, signature valid); a transient
  acquisition/extraction failure or a locked previous output is plausible but not
  proven. The `__TAURI_BUNDLE_TYPE` warning in the success log is not the
  failure.
- **Determinism:** **not demonstrated.** Packaging repeatability is PARTIAL. Any
  additional build requires explicit owner authorization, the same toolchain and
  a new qualification id; two clean builds should be compared by engine, main
  executable and installer SHA-256. Do not disable guards or use
  `-ValidateOnly` as a build.

## 7. OCR and regression limitations — PARTIAL (bounded, fail-closed)

- **Stage 3 real OCR:** 23 tests; the A1/A0 large raster pages are a long but
  bounded workload. Production bounds remain: 300 s page budget, 90 s
  per-inference deadline, 120 s startup deadline, owned-Job termination. The
  600 s CR34 cap is a test-runner per-file limit (runner default 900 s). The
  faulthandler capture showed the parent in the bounded `read_response` path, not
  a lock. No natural ONNX hang was reproduced.
- **Verkís:** 9 passed, 2 deterministic identity-authority refusals
  (`labelled_field`, `single_admitted_candidate`, `field_context`). They are
  synthetic parser fixtures, not real OCR images. The policy was not weakened and
  no test was removed.
- The full isolated Python suite was not re-run in CR34-R1 because no production
  source changed; CR34's focused evidence remains valid. The long-lived native
  CPython access-violation risk remains a release-hardening limitation.

## 8. Isolated Windows testing requirements — BLOCKED (external dependency)

No usable disposable environment exists on this host (the CR34 probes remain
valid: no Windows Sandbox executable, no managed Hyper-V VM, no
VirtualBox/VMware/QEMU, no WSL/Docker, and MAIN/PILOT are live). A second Windows
user profile on the ordinary host is **not** sufficient isolation. See
`CONSTRUCTION_REVIEW_34_R1_ISOLATED_WINDOWS_ACCEPTANCE_HANDOFF.md` for Options A
and B, prerequisites, transfer, hash validation, snapshot/restore, isolation,
diagnostics and the full 20-step acceptance sequence.

## 9. Installed-application acceptance — NOT VERIFIED

Clean installation, installed full review, existing engineering checks,
missing-drawing identification, adding a missing PDF via the native picker,
re-analysis, review persistence, Results/source evidence, both PDFs through
native Save As, cancelled Save As, assistant truthfulness, restart, normal and
forced termination, OCR timeout cleanup, multi-page runtime/memory, database
isolation, uninstallation and a genuine upgrade are all **NOT VERIFIED**. They
must be executed only in an isolated environment.

## 10. Source changes that invalidate the candidate

**None.** CR34-R1 added only evidence tooling and documentation. The production
source, tests, packaging scripts and frozen engine used by the candidate are
unchanged. If a later production change is made, the candidate is superseded and
requires a separately authorized rebuild before installed acceptance.

## 11. Documentation reconciliation

Updated: `AGENTS.md`, `README.md`, `BUILD.md`, `RELEASING.md`, `TESTING.md`,
`CHANGELOG.md` and `ARCHITECTURE.md`. `ARCHITECTURE_V2.md` is a research
proposal and does not describe the OCR containment path; no change was needed.
CR34 records are preserved; a short successor note points here. Icelandic UTF-8
and the correct `Teikningayfirferð` spelling were verified.

## 12. Is the existing installer safe to test in an isolated environment?

**Yes, conditionally.** The exact artifact is internally consistent (artifact,
manifest, checksums, engine and identity). It is unsigned and the WP9-R Defender
classification of a different engine hash remains unresolved, so:
- test only in a disposable VM or a restorable non-production test computer;
- take a snapshot before installation;
- keep the host off production file shares/cloud;
- use synthetic or explicitly authorized disposable drawings;
- expect a possible Defender quarantine of the engine; do not add exclusions or
  allowlists without owner/security approval;
- never install it over MAIN/PILOT or on the working host;
- verify the artifact SHA-256 before execution.

## 13. Single next owner decision

**Authorize one installed acceptance of the exact CR34 artifact in a genuinely
isolated disposable Windows VM or restorable non-production test computer, and
provide that environment.** This is the only blocker that prevents the
installed gates from proceeding. No further installer build is required for this
decision. A separate decision is required later for a production
release-channel rebuild, signing and general distribution.

## 14. Production release readiness

**NO-GO.** This is an unsigned internal DEV qualification candidate, not a
production release. Production still requires: a clean release-channel build
under the real `Teikningayfirferð` identity with a new immutable version greater
than 0.9.5; a signing/vendor decision; the isolated installed acceptance; and
independent review. Do not distribute, install over MAIN/PILOT, push, tag or
promote this candidate.

## Acceptance matrix

| Gate | Verdict | Evidence |
|---|---|---|
| Source/checkpoint reconciliation | **PASS** | exact manifest/byte reconciliation above |
| Candidate integrity | **PASS** | artifact/manifest/checksums/engine hashes match |
| Production branding | **PASS** | correct UTF-8 product name; no testing label in production metadata |
| Frozen OCR Job ownership | **PASS** | parent-owned Job handle, worker membership, conhost only |
| Frozen Job termination (timeout/close/parent death) | **PASS** | harness evidence; no orphan; sentinel survived |
| Tauri/NSIS failure diagnosis | **PARTIAL** | stage known; precise error not retained; no partial outputs |
| Packaging determinism | **PARTIAL / NOT PROVEN** | one success after two failures; no rebuild authorized |
| OCR identity/runtime limitations | **PARTIAL** | deterministic fail-closed refusals; bounded test-runner cap |
| Isolated Windows environment | **BLOCKED** | none available on this host |
| Installed acceptance | **NOT VERIFIED** | requires the isolated environment |
| Production release | **NO-GO** | unsigned DEV candidate; no clean release build/signing/independent review |

## Limitations and honesty

- This is a self-verification by the implementing session. It is not an
  independent review, a certification or an installed acceptance.
- No real archived scanned chain or naturally occurring ONNX hang was
  reproduced.
- The frozen A1 OCR run recognized only 2 of 14 regions; the coverage is
  truthfully partial.
- The packaging nondeterminism is not explained to a root cause.

## Verdict

The technical closeout that can be done without installation is complete:
source/checkpoint provenance is reconciled, the candidate is intact, production
branding is correct, and frozen OCR Job ownership/termination is verified. The
remaining gate is external: a genuinely isolated Windows environment for the
installed acceptance.

**IMPLEMENTATION BLOCKED** — no isolated disposable Windows environment is
available on this host. Do not install on the owner's working computer, do not
distribute the candidate, and do not promote it to production. The next action is
the single owner decision in §13.
