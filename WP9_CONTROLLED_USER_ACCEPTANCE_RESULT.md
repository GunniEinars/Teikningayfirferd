# WP9 — Controlled user acceptance and release decision

Record date: 2026-10-31. Repository:
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
Evidence directory: `snapshots/wp9/`.

This is a bounded acceptance task. No production source was changed, no
engineering feature was added, no VLM experiment was run, and no schema,
comparator, provider, OCR-model or installer policy was modified. All test data
lived in disposable `%TEMP%` roots. The installed 0.8.3 application, its data
root, `DEMO21` and the project registry were not modified.

## Executive finding

The WP8-R candidate was verified again against its exact hashes, and it
completed a fresh 44-sheet installed review with the established engineering
figures. During acceptance, **Microsoft Defender quarantined the installed
engine** (`bim_bridge.exe`, SHA-256 `87ACC4D…`) as
`Trojan:Win32/Bearfoos.A!ml` and then blocked a freshly reinstalled copy from
being read or executed. The same engine bytes extracted outside `%TEMP%` into a
normal user-profile directory were also blocked, so this is a content/hash
verdict, not a temporary-path heuristic. The binaries are unsigned and the build
pipeline has no code-signing step.

The application did not fabricate success: the interrupted report generation
created no file and the UI kept the previous report path; a later review start
briefly showed a running state but returned to the persisted completed state and
created no run. The failure is nevertheless an installation/integrity blocker:
on this managed Windows 11/Defender configuration the product cannot execute its
engine, and reinstalling is immediately blocked again.

Full detail: `snapshots/wp9/defender-quarantine.json`.

## 1. Exact source and candidate identity

| Item | Value |
|---|---|
| Git HEAD at acceptance | `109927fcc59b7334fb3cd1e0918063184dd813e5` |
| HEAD subject | `WP8-R: use the exact final verdict wording` |
| WP8-R source checkpoint | `ad8ead8fda19a23121d175c001a19c3afc1388df` |
| Worktree at start | clean; no WP9 source change |
| Engine version | 0.4.0 |
| Contract version | 1.30.0 |
| Schema | v18 |
| `INDEX_RULE_VERSION` | 2.6.0 |

WP8-R installer and installed files were re-hashed, not trusted from the report:

| Artifact | Bytes | SHA-256 | Match |
|---|---|---|---|
| Installer `…-0.5.3-qual-wp8r-2026-10-31-x64.exe` | 122,094,056 | `F8040E29902039C3CB342F7E70DB399E770ED4E381476FBF002EBA2E3946DD02` | exact |
| Shell `TeikningayfirferdDEV.exe` | 19,675,648 | `CAE63DD37EA816F7726E691EBA55E241BF7C6FC10BD3093BDBC965377ABC03CB` | exact |
| Engine `engine/bim_bridge.exe` | 11,449,977 | `87ACC4D2C4AA8E878D49DAA205898D99800917B215E383DC3F0213E5F26C017A` | exact (before quarantine) |
| Engine tree (128 files) | — | `7d2fd7c6a7fbc38409b0fac8274b1a7b5a279ddd1d6f18813538f7a6d8f03e12` | recomputed exact |

The engine tree hash was recomputed with the build script's own
relative-path/size/file-hash algorithm. The Defender event 2050 additionally
records the same engine SHA-256, tying the quarantined bytes to this build.
Signature check: installer and shell are **NotSigned**; the build script contains
no Authenticode signing step.

Evidence: `snapshots/wp9/source-baseline.json`,
`snapshots/wp9/candidate-identity.json`.

## 2. Native Save As

**Result: NOT VERIFIED for an approved disposable destination.**

What happened:

1. The first native Save As was opened from a completed review. The dialog
   opened in the operating system's default save folder (a OneDrive path; the
   client folder name is omitted from this repository artifact). The Save button
   completed and the installed engine produced a 283,015-byte, 6-page
   management PDF. This proves the native dialog → Tauri command → installed
   engine → PDF write path works on this candidate.
2. That destination was not approved. Ownership of the test file was established
   by its creation time, name and the save action, and it was removed; the
   folder was rechecked and no test PDF remains.
3. A second attempt placed the full disposable destination path in the native
   file-name field (the field displayed the exact path). The dialog closed, but
   no file was created. By then the engine had been quarantined at 22:40:33, so
   the report builder could not run.
4. The PDF was not opened before the first artifact was removed, so its page
   content was not verified.

The Save As guard test still passes (inside accepted, outside/traversal/root/
existing file refused, hash mismatch fails closed, cleanup refuses outside
paths). A source-engine builder check produced a 46-page report with the
limitations, OCR and V2-partial text, no "full coverage" claim, no invented
difference, 12 evidence images and one included finding; that is a builder check
and is **not** native-dialog acceptance.

Evidence: `snapshots/wp9/save-as-result.json`.

## 3. Installed technician-workflow matrix

All of the following was exercised on the actual installed candidate before the
Defender quarantine, in an isolated root, with the 44-sheet reference collection
(copied to a disposable folder; source hash
`0907fde979d5c5a6919001ee6377c8afd9ff734a5f372f6aba1b6850de05d345`).

| Workflow | Result |
|---|---|
| Create project, native folder picker, 44 PDFs / 7.7 MB, manual metadata | **VERIFIED** |
| Local Full Review, V2 local mode, no API key/cloud consent | **VERIFIED** |
| Truthful completed-with-limitations status | **VERIFIED** — 43 open conditional items disclosed |
| Results and persisted counts | **VERIFIED** |
| Comparison table and finding row rendered | **VERIFIED** |
| Equal comparisons shown as "Samanburði lokið — gildi samsvara" | **VERIFIED** |
| Open two-sided comparison viewer / finding workspace | **NOT EXERCISED THIS SESSION** (WP8-R evidence) |
| Reviewer accept/reject/restore | **VERIFIED at the engine contract level** (3 append-only events); UI not exercised this session |
| Grounded assistant | **VERIFIED at the engine level** (10 questions); UI section present |
| Stop/resume/restart recovery | **NOT RE-VERIFIED THIS SESSION** (blocked by the quarantine; WP8-R evidence) |
| External provider activity | **0**, no VLM, no external request |

The engine-level review test performed `unreviewed → accepted → rejected →
accepted` with the same finding fingerprint, revision counter 1/2/3 and an
append-only three-event history. The UI-level accept was verified by WP8-R on
this same candidate build.

Evidence: `snapshots/wp9/installed-workflow.json`,
`snapshots/wp9/ui-observed.txt`, `snapshots/wp9/assistant-checks.json`.

## 4. Stop/resume and crash-recovery proof

Not re-executed on this candidate in WP9 because the engine was already blocked.

What is proven from this session:

* the installed shell launches one short-lived `bim_bridge.exe` child per
  pipeline step and hosts no Python;
* a review start with the blocked engine showed a transient "Í gangi" state for
  under ~30 s with no worker process, then returned to the previously persisted
  completed-with-limits state;
* no new run row was created and no false completed run was written;
* the relaunched UI reported local OCR unavailable instead of pretending the
  capability existed.

What remains from WP8-R (same candidate identity, reused as prior evidence, not
re-proven here): a live worker is never stolen; a killed worker becomes
`interrupted` with `completed_at: null`; restart/showing the project reconciles
the abandoned run; retry is idempotent and preserves pages, findings,
comparisons and accepted review.

The historical `0xc0000005`/`python312.dll` root cause remains unknown and
unfixed. It was not reproduced in WP9.

Evidence: `snapshots/wp9/process-architecture.json`,
`snapshots/wp9/incidents.json`, `snapshots/wp8r/`.

## 5. OCR budget and coverage

`Config.ocr_page_time_budget_s = 300.0` is unchanged. The installed run needed
OCR on 4 native pages; each plan had one title-block region, all four completed
in 1.9–4.3 s (total 63 lines). The budget boundary was therefore not reached on
this corpus — these are not the large raster A1 pages that cost 151–197 s in
WP8-R.

Verified in this run: completed regions persisted, no partial page, no OCR-only
comparison, and Results reported 4/4 OCR pages and 0 OCR dimension annotations.
The budget expiry path and cancellation are covered by the existing tests, but a
real 300 s expiry on the installed candidate is **NOT VERIFIED**.

The user-facing expectation remains truthful: large scanned sheets may take
minutes; a page is capped at 300 s and the remainder is recorded as a limitation,
never as a full read. OCR text is not presented as engineering dimension
validation.

Evidence: `snapshots/wp9/ocr-coverage.json`, `snapshots/wp9/engineering-regression.json`.

## 6. Engineering regression

A fresh installed review of the 44-sheet reference collection produced exactly
the established reference figures:

| Invariant | Result |
|---|---|
| Drawing identities | **44 / 44** |
| Pages | 44 / 44 |
| Native annotations | **2,983** |
| Saved comparisons | **13**, all `equal_comparable` |
| Different / incompatible | 0 / 0 |
| Visual findings | 0 |
| Deterministic findings | **1** |
| VLM-admitted comparisons | **0** |
| Visual model responses | **0** |
| Open conditional items | **43** (honestly disclosed) |
| OCR pages | 4 required, 4 completed |

The source-root hash matches the WP8-R reference corpus. The WP5 "55 subject
associations" diagnostic was not re-derived; the persisted outputs are the
authoritative regression.

Evidence: `snapshots/wp9/engineering-regression.json`.

## 7. Assistant and evidence navigation

The Results view exposed the **Spyrja um yfirferðina** section, quick questions
and the report section. The production assistant engine was exercised on this
run with ten questions:

| Question family | Result |
|---|---|
| Finding count | 1 |
| Comparison count | 13, all equal |
| OCR use | 4 of 4 pages, 4 of 4 regions, no OCR dimension text |
| Pending review | 1, with an evidence link |
| Drawings with unresolved items | 1 drawing plus 43 open questions (explicitly distinguished from findings) |
| What could not be reviewed | partial V2 coverage, OCR counts, no VLM, honesty that zero findings is not a clean bill |
| Specific drawing `C10.031` | scoped answer, 1 finding, 0 comparisons, no leakage of project-wide facts |
| Specific mark `U2` | scoped answer, 6 equal comparisons |
| Unknown mark `U9` | explicitly refused as not found |
| Rejected findings | 0, with the append-only semantics explained |

The UI interaction itself was not repeated after the quarantine. Evidence
navigation in the UI (comparison viewer and drawing workspace) was verified by
WP8-R on the same build, not in this session.

Evidence: `snapshots/wp9/assistant-checks.json`.

## 8. Installer, version and upgrade safety

* The candidate is a separate side-by-side product: `Teikningayfirferð DEV`,
  identifier `is.bimreview.teikningar.dev`, data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV`. The installed 0.8.3 release uses
  `is.bimreview.teikningar` and its own data root.
* `allowDowngrades=false`; the NSIS pre-install hook removes only
  `$INSTDIR\engine`, so no stale engine module survives an in-place upgrade and
  user data under `%LOCALAPPDATA%` is not touched. The installer-hook gate
  passes.
* A silent install of the exact installer into an isolated `%TEMP%` directory
  succeeded (exit 0, main executable hash exact, 128 engine files written). The
  engine was then blocked by Defender.
* The source version is 0.5.3, below the installed 0.8.3. A qualification build
  is not a release and must not be promoted. A pilot release must be built on
  the release channel with a new immutable version greater than 0.8.3.
* An actual upgrade over 0.8.3, uninstall and rollback were deliberately not
  performed because production must not be touched. They remain unverified.

Evidence: `snapshots/wp9/installer-version-safety.json`.

## 9. Test coverage and unresolved risks

| Suite | Result |
|---|---|
| Focused Python (16 files: liveness, assistant, reports, Core 3B/3B-P, bridge, OCR, V2 status) | **251 passed**, 224.08 s |
| Rust (`cargo test`) | **173 passed**, 1 ignored |
| Desktop typecheck | **PASSED** |
| Desktop contracts (layout 128/128, analysis, analysis-copy, assistant, review-status) | **PASSED** |
| Packaging guards (installer hooks, release publish, qualification, toolchain) | **PASSED** |
| Save As guard | **PASSED** |
| Single-process full Python suite | **NOT RUN**; no full-suite pass is claimed |
| Installed native Save As / stop-resume / restart after quarantine | **NOT VERIFIED** |

Unresolved risks:

1. **Windows Defender removes the engine (new, blocker).** Unsigned binaries,
   cloud-delivered ML verdict, reproducible on reinstall and on the same bytes
   extracted outside `%TEMP%`.
2. Native Save As to an approved destination remains unverified.
3. Mid-pass V2 UI Stop remains unverified on this candidate (from WP8-R).
4. Historical `0xc0000005` root cause unknown; containment only.
5. Large raster OCR remains inference-bound (151–197 s/page measured earlier).
6. OCR-only and mixed corpora remain comparison-free without raster geometry,
   scale and subject evidence.
7. The full 227-file Python suite has not been completed in one process.

Evidence: `snapshots/wp9/tests.json`, `snapshots/wp9/python-focused.txt`,
`snapshots/wp9/cargo-test.txt`.

## 10. Pilot feature and limitation statement

Confirmed for a pilot (subject to the Defender remedy):

* fully local native PDF analysis;
* local OCR metadata and available text observations;
* rotated native PDF handling;
* verified deterministic comparisons;
* engineering evidence navigation;
* reviewer decisions with append-only history;
* grounded Icelandic review assistant;
* durable run recovery;
* PDF report generation.

Known limitations:

* OCR-only drawings do not currently support authoritative dimension
  comparisons without verified raster geometry and scale.
* Some structural subjects cannot be bound reliably.
* Some comparison classes remain unresolved or advisory.
* Large raster pages can require substantial processing time.
* The experimental VLM is not enabled by default.
* The historical Python native crash root cause remains unknown.
* Zero findings does not establish that drawings are free from engineering
  errors.
* **The unsigned engine can be quarantined by Windows Defender; until this is
  remediated the installed product is not usable on the tested managed host.**

This is not general engineering certification and not complete review coverage.

## 11. Recommended pilot scope

A pilot is appropriate only after the Defender blocker is closed:

* a signed, false-positive-cleared build, installed side by side as the DEV
  identity or as a new release version greater than 0.8.3;
* a small number of technicians on managed Windows 11 hosts with the same
  Defender policy;
* offline-only V1/native review plus local OCR; no live provider and no VLM;
* the 44-sheet reference collection, one image-only collection and one mixed
  collection, with explicit limitation reading;
* one supervised native Save As, one stop/resume, one restart and one upgrade/
  rollback rehearsal on a disposable VM/profile;
* no production database, no `DEMO21`, no distribution outside the pilot group.

## 12. Exact next release action

1. Authenticode-sign the engine, shell and installer; submit engine SHA-256
   `87ACC4D2C4AA8E878D49DAA205898D99800917B215E383DC3F0213E5F26C017A`
   to Microsoft Defender false-positive review; obtain an approved enterprise
   allowlist if the pilot host requires one.
2. Rebuild on the release channel with a documented immutable version greater
   than 0.8.3 and a new build identity; do not promote or redistribute the 0.5.3
   qualification artifact.
3. Re-run the full installed acceptance on the new candidate: native Save As to
   an approved disposable directory (open and verify the PDF, record the hash,
   remove the artifact), 44-sheet and image-only/mixed reviews, stop/resume,
   restart/recovery, assistant and evidence navigation, and confirmation that
   Defender leaves the engine in place across install, analysis and restart.
4. Verify upgrade from 0.8.3, uninstall and rollback on a disposable
   VM/profile; verify no stale engine module remains.
5. Complete an independent adversarial review of the accepted slice before any
   pilot distribution.

## Release decision

The candidate's runtime corrections and engineering outputs are real and were
re-verified. Native Save As and stop/resume remain acceptance gaps. More
importantly, Microsoft Defender removed the engine during normal use and blocked
a clean reinstall on the tested managed host, and the binaries are unsigned.
That is a material installation/integrity blocker for a controlled technician
pilot. It is not a reason to weaken the application's safety guards or to add a
user-side exclusion as a substitute for signing.

**C — NO-GO: MATERIAL RELIABILITY, INTEGRITY OR INSTALLATION BLOCKER**
