# CONSTRUCTION REVIEW-34 — Acceptance

Date: 2026-11-11
Status: internal qualification exercise. One unsigned `Teikningayfirferð DEV`
candidate was constructed; it was **not installed**. The candidate is
unreleased, not pushed and not independently reviewed.

> **CR34-R1 successor (2026-11-11).** Gate E (CR29 Job containment in the frozen
> executable) is now **PASS**: the frozen parent's own Job was identified, the
> `bim_bridge.exe --ocr-inference-worker` process (and its conhost) were inside
> it and the parent was not, and the worker terminated on the 90 s deadline, on
> Job handle close and on parent death with no orphan (a sentinel survived).
> Gate C packaging determinism remains **PARTIAL**; the precise Tauri/NSIS
> failure was not retained. Installed gates F–L remain **BLOCKED**. See
> `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`.

## Scope

CR34 is a controlled frozen-Windows-candidate qualification of the accumulated
CR1–CR33 working tree, not a new engineering feature. It covers:

- an immutable candidate-source snapshot and build provenance;
- a bounded file-import safety preflight for `choose_pdf_files` /
  `add_source_drawings`;
- packaging-guard validation and an isolated qualification build;
- frozen-engine and OCR acceptance;
- the isolation gate for installation.

No schema, comparator, provider, OCR/VLM model, scheduler or installed-data
change was made. `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.14.0,
`CONTRACT_VERSION` 1.60.0 and schema v18 are unchanged. The permanent
product/channel policy is recorded in `AGENTS.md`, `README.md`, `RELEASING.md`
and `BUILD.md`.

## A–N acceptance decision

| Gate | Verdict | Evidence |
|---|---|---|
| **A. Candidate-source integrity** | **PASS** | Preflight snapshot `cr34-source-preflight-20261111T195123Z`: 3,106 files / 156,778,420 bytes, 0 SHA-256 mismatches. CR33 checkpoint re-verified read-only: 3,241 files, 0 mismatches. Final post-change snapshot recorded in `snapshots/construction_review_34/final-checkpoint.json`. |
| **B. Safe new file-import behavior** | **PASS (bounded)** | Real copy function exercised: valid copy, original untouched, injected mid-call failure rolls back earlier files, case-insensitive/directory collisions are never overwritten, duplicate selection and same-name different content are refused/skipped, interrupted `.tmp` is not counted or reused, uppercase PDF accepted, zero-byte/fake PDFs refused, junction source/cycle resolved without recursion. The command-level job guard and registry refresh are code-inspected; the exact UI picker journey was CR33-verified, not re-run in CR34. |
| **C. Packaging guard correctness** | **PASS / determinism PARTIAL** | `workspace_paths` (all scenarios), `qualification`, `release_publish`, `toolchain`, `installer_hooks`, `save_as_guard`, `ocr_packaging` pass. The real `…sn` sibling was added to the stale deny list; no source folder was moved or deleted. `-ValidateOnly` confirms the isolated DEV identity. The full installer build failed twice in the Tauri/NSIS bundling step without a diagnostic and succeeded on the third run; packaging determinism is not proven. |
| **D. Frozen Python and OCR runtime** | **PASS** | 129-file frozen engine; `bim_bridge.exe` `FDCC3E8C…`; `doctor` frozen=true, PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS 3.14.1; `ocr-status` verifies the marker and all three approved models; real local OCR ran through the packaged worker. Frozen OCR suites: 20 passed / 2 expected native-only skips. |
| **E. CR29 Job containment in the frozen executable** | **PARTIAL** | The frozen engine spawned a child `bim_bridge.exe` observed with `IsProcessInJob=true`, and the CR29 source containment suite is 22/22. The probe can only report "in any job", not the engine-owned Job, and the worker had already exited when probed; a controlled frozen timeout and parent-death termination were not captured. |
| **F. Clean isolated installation** | **BLOCKED** | No genuinely isolated disposable Windows environment is available on this host. The candidate was deliberately not installed. |
| **G. Full installed drawing-review workflow** | **BLOCKED** | Requires installation; not attempted outside an isolated environment. |
| **H. Native Save As and both reports** | **BLOCKED (installed)** | Frozen/installed report export not exercised. Source-app native Save As was verified in CR33, not in the installed CR34 candidate. |
| **I. Stop/restart/recovery** | **BLOCKED (installed)** | Installed pause/stop/resume/restart not exercised; no claim is made. |
| **J. Database protection and review history** | **PARTIAL** | MAIN/PILOT data roots were not modified (timestamps predate the session); all CR34 runs used disposable `%TEMP%` data. Installed database protection and review-history persistence were not exercised. |
| **K. Multi-page runtime and resource safety** | **PARTIAL / NOT VERIFIED** | A six-file synthetic frozen run deduplicated to one unique page (14 OCR regions); no installed 44/116-sheet run, process-tree memory measurement or full multi-page timing was performed. |
| **L. Genuine upgrade and uninstall boundaries** | **BLOCKED** | Requires two compatible qualification baselines and installation; not attempted. Restarting the same installation is not counted as an upgrade. |
| **M. Regression integrity and known OCR limitations** | **PARTIAL** | Rust 191+3 pass; packaging guards pass; CR29 22/22; frozen OCR 20 passed / 2 skips. Focused packages pass, but the full isolated Python suite was not re-run. Two Verkís OCR identity cases and the Stage 3 large-raster runtime remain known limitations (not CR34 regressions). |
| **N. Engineering BETA capability truth** | **PASS (unchanged)** | No comparison rule, comparator, subject identity, provider, OCR model or report claim was changed to produce results. The frozen synthetic run produced no new engineering comparison. Broad physical-instance or cross-discipline verification is still **not** claimed. |

## Candidate

- Artifact:
  `dist/qualification/cr34-qual-01/Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe`
- SHA-256:
  `925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C`
- Bytes: 344,967,239
- Built: `2026-11-11T21:05:32Z`
- Source: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`, dirty qualification tree
- Identity: product `Teikningayfirferð DEV`, identifier
  `is.bimreview.teikningar.dev`, executable `TeikningayfirferdDEV.exe`
- Signature: **unsigned** (Authenticode `NotSigned`)
- Installation: **not performed**

## Blockers preventing distribution to a professional tester

1. **No isolated Windows environment.** There is no Windows Sandbox, managed
   Hyper-V VM, VirtualBox, VMware, QEMU, WSL distribution or Docker on this host.
   The live MAIN and PILOT installations share the machine. Installation is
   therefore forbidden by the owner authorization.
2. **No installed acceptance.** Clean install, installed full review, native Save
   As, restart/recovery, database upgrade, genuine upgrade and uninstall are all
   unverified for this candidate.
3. **Frozen owned-Job termination not directly proven.** The source containment
   tests and frozen startup/refusal suites pass, but a controlled frozen
   inference stall and parent-death termination were not captured in the frozen
   runtime.
4. **Packaging determinism.** Two authoritative build attempts failed in the
   Tauri/NSIS bundling step without a diagnostic; the third succeeded. A
   distribution gate needs a reproducible build result.
5. **Known OCR identity limitations.** Two Verkís tests and the Stage 3 real-OCR
   identity cases are deterministic OCR identity-authority refusals. They fail
   closed and are not regressions; they still limit OCR-only identity recovery.
6. **Unsigned artifact.** Signing/vendor determination is outstanding; a clean
   Defender scan of a different hash is not safety evidence.

## What remains trustworthy

- The candidate was built from the verified working tree and the approved
  three-model OCR payload; the marker is bound to the build id, source commit,
  manifest and engine hash.
- The production application identity is unchanged and no production data was
  read or written.
- No engineering evidence rule was weakened to increase findings or
  comparisons.

See `CONSTRUCTION_REVIEW_34_SOURCE_AND_BUILD_PROVENANCE.md`,
`CONSTRUCTION_REVIEW_34_FILE_IMPORT_PREFLIGHT.md`,
`CONSTRUCTION_REVIEW_34_FROZEN_ENGINE_AND_OCR.md`,
`CONSTRUCTION_REVIEW_34_ISOLATION_AND_INSTALLED_BOUNDARIES.md` and
`snapshots/construction_review_34/`.
