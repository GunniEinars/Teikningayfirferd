# RELEASE 0.9.0 — INDEPENDENT ADVERSARIAL REVIEW PACKAGE

**Prepared:** 2026-11-03  
**Candidate:** `Teikningayfirferd-Setup-0.9.0-x64.exe`  
**Version / identity:** `0.9.0` / `is.bimreview.teikningar`  
**Installer SHA-256:** `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203`  
**Installer bytes:** `341,966,782`  
**Build source commit:** `7663f9201c8b5cb0f23e045eb0229fe364b89596`  
**Documentation successor at package time:** `12d9aca` (documentation and sanitized evidence only; no production source difference from the build commit)  
**Review status:** package prepared — **no external independent reviewer has been engaged yet**. The earlier fresh-context internal review recorded in `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` is not independent certification.

---

## 1. Purpose and independence requirements

This package lets a reviewer who did not implement or accept the 0.9.0 changes
assess the release candidate and its claims. The reviewer must be independent of
the implementation and of the earlier self-review. A fresh-context review by the
same organization is useful but is not external independent certification.

The reviewer is asked to classify each finding in a separate
`REVIEW_FINDINGS.md` as:

- **BLOCKER** — a confirmed safety, correctness, data-integrity, authority,
  identity or release-integrity defect that must be fixed before any controlled
  upgrade.
- **NON-BLOCKING** — a confirmed defect or documentation gap that does not by
  itself prevent a controlled pilot, with its residual risk stated.
- **INFORMATIONAL** — an observation, question or improvement that does not assert
  a defect.

The reviewer must not rely on the builder's conclusions. The production code,
the installer identity and the evidence files are the review objects.

---

## 2. Exact artifact identity

| Field | Value |
|---|---|
| Release installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.0-x64.exe` |
| Installer SHA-256 | `64F57DF4670ED7A5ACB4EFFAF245B2D0221A5AF43D8F75169874764B8BB0A203` |
| Installer bytes | `341,966,782` |
| Version resource | `ProductVersion 0.9.0`, `FileVersion 0.9.0` |
| Authenticode | **NotSigned** |
| Application identifier | `is.bimreview.teikningar` |
| Build record | `dist/phase6c/release/build-manifest-0.9.0.json` |
| Build source commit | `7663f9201c8b5cb0f23e045eb0229fe364b89596` |
| Source tree at build | clean (`source_dirty=false`, `source_override=false`, canonical root) |
| Frozen engine | `engine/bim_bridge.exe`, SHA-256 `3E9986A67C35CD9E172981F84F9DD69001577FEA88A2005D9D5A37B68A254041`, 128 files |
| Engine tree SHA-256 | `ac93064c71fdd4c2985093e8daf26447e2d48a8fe801f0c1804412468fa87d42` |
| Offline WebView2 | `1.3.307.15`, SHA-256 `62863F0F0611A16CCF124B4F15650C3B66624504EBA74D7CDE1E2AE5D951249B`, Microsoft-signed |
| OCR models | three ONNX models; exact hashes in `artifact-identity.json` and the build manifest |
| Installed 0.8.3 baseline engine | SHA-256 `ECA05D8B1F36094E81A486A82DC8F79567021EDF85A9DD037E02608897B60311` |

The installer binary is **not** inside this package because of its size. Obtain it
only through the authorized release channel and verify the SHA-256 above before
review.

---

## 3. Package contents

| Path in package | Content |
|---|---|
| `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` | Builder acceptance record with the capability matrix, corpus results, installed DEV acceptance, upgrade evidence and recorded blockers |
| `TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md` | Final release-gate decision and exact outstanding blockers |
| `RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md` | This index |
| `REVIEW_PACKAGE_FINDINGS_TEMPLATE.md` | Finding-record template with the required classification |
| `release/build-manifest-0.9.0.json` | Build record: source commit, hashes, toolchain, OCR authority, WebView2 provenance |
| `release/tauri.conf.json` | Base application/version configuration |
| `release/tauri.installer.conf.json` | Release NSIS configuration: identity, `currentUser`, `allowDowngrades=false`, offline WebView2, engine resource |
| `release/tauri.webview2-offline.conf.json` | Offline WebView2 overlay |
| `release/engine_upgrade_hooks.nsh` | Pre-install hook: removes only the application-owned `$INSTDIR\engine` |
| `release/installer_hooks.tests.ps1` | Static contract gate for the hook and both installed channels |
| `release/qualification.ps1` | Release/qualification layout and identity-isolation authority |
| `release/requirements-ocr.txt` | Pinned OCR environment |
| `contracts/` | OCR policy, qualification/authority, evidence, fusion, integration and storage modules; native comparison, subject, dimension-annotation and view-reference modules |
| `tests/` | Representative engineering regression tests for cross-view, cross-revision, PDF truth, offline full review and frozen artifacts |
| `evidence/full_integration/` | Sanitized case summaries, coverage, assistant verification, artifact identity, installed acceptance, upgrade evidence, security scan and isolated-suite result |
| `evidence/release_090_gate/` | Isolation assessment, artifact verification, focused-regression result and Defender rescan |
| `SHA256SUMS.txt` | SHA-256 of every other included file (generated at package creation) |

No drawing text, filename, coordinate, measurement value, credential, review
ledger, client folder path, production database or installer binary is included.

---

## 4. What the reviewer must assess

1. **Artifact-to-source integrity.** Does the installer/manifest identity match
   the claimed build commit, and is the traceability claim (one commit → installer
   hash → engine hash) sound?
2. **Upgrade and identity honesty.** Is the distinction between the release
   identity and the DEV qualification proxy correctly stated? Is the
   release-identity 0.8.3 → 0.9.0 upgrade honestly marked as not executed?
3. **Upgrade safety.** Do the NSIS hook, `currentUser` install mode,
   `allowDowngrades=false`, schema/additive migration policy and data-root
   separation actually protect user data and refuse unsafe transitions?
4. **OCR authority and provenance.** Can OCR text alone create a comparison or a
   finding? Are the qualification marker, approved model directory, model hashes,
   runtime and compiled approval record checked before inference? Are failures
   fail-closed and truthfully reported?
5. **Engineering comparison/refusal behaviour.** Are the recorded 44-sheet,
   image-only, mixed, cross-view, cross-revision and refusal results consistent
   with the code and the claimed authority classes? Are stale comparisons excluded
   from current counts and PDFs?
6. **Installed-acceptance truthfulness.** Does the evidence distinguish installed
   DEV proxy results from release-identity results, and installed-engine results
   from installed-GUI results?
7. **Data integrity and recovery.** Are run/page/finding/review identities,
   accepted human review, schema compatibility, stop/recover/resume, restart and
   uninstall data retention adequately evidenced?
8. **Security and distribution policy.** Is unsigned internal use separated from
   distribution, is the historical Defender classification disclosed, and is a
   clean static scan correctly not treated as authorization?
9. **Reported limitations.** Are the limitations complete and are any of them
   incorrectly downgraded to non-blocking?

---

## 5. Reproduction and verification

```powershell
# 1. Verify the installer identity.
Get-FileHash -Algorithm SHA256 `
  dist\phase6c\release\Teikningayfirferd-Setup-0.9.0-x64.exe
Get-AuthenticodeSignature `
  dist\phase6c\release\Teikningayfirferd-Setup-0.9.0-x64.exe

# 2. Compare the installer with its build record.
Get-Content dist\phase6c\release\build-manifest-0.9.0.json

# 3. Re-run the release-path packaging gates.
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\installer_hooks.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\offline_installer.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\ocr_packaging.tests.ps1

# 4. Verify the package itself.
Get-Content SHA256SUMS.txt
```

The known pre-existing `offline_installer.tests.ps1` stale assertion and the
`workspace_paths.tests.ps1` stale-sibling failures are recorded in
`evidence/release_090_gate/focused-regression.json`; they are not presented as
passes.

---

## 6. Package status and unresolved gates

Package artifact:
`dist/review/0.9.0/teikningayfirferd-0.9.0-independent-review-package.zip`; the
package-side `SHA256SUMS.txt` covers every included file and the sidecar
`dist/review/0.9.0/REVIEW_PACKAGE_SHA256.txt` records the package hash.

- **External independent review:** NOT OBTAINED. This package is ready to be
  given to an authorized independent reviewer; preparing it is not certification.
- **Release-identity install and 0.8.3 → 0.9.0 upgrade:** NOT EXECUTED. No safe
  disposable Windows environment exists on this host; see
  `evidence/release_090_gate/environment-isolation-assessment.json`.
- **Security/signing:** installer unsigned; no code-signing authority or vendor
  determination; Defender scan of this candidate clean. Distribution remains
  blocked unless policy explicitly authorizes it.

The current final decision is **NO-GO — CONTROLLED 0.8.3 → 0.9.0 UPGRADE NOT
ESTABLISHED**. Do not distribute, publish, tag, push or install over MAIN while
these gates remain open.
