# Phase 24 — Release completeness audit, review-navigation correction and patch readiness

Date: 2026-10-19
Authoritative repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
Baseline: MAIN `0.7.2`, tag `v0.7.2` → `0a50218`, documentation HEAD `0818397`
Development branch: `fix/main-navigation-restore`

This phase is an audit and a narrow UX correction. It did not change the
analysis engine, comparison admission, report content, schema, provider
architecture or the accepted demonstration data.

---

## 1. Phase 23 task audit

### 1.1 Recovery method and evidence limit

The original 13 tasks were recovered from the local Kilo session database
(`C:\Users\goe\.local\share\kilo\kilo.db`, table `todo`, session
`ses_eac7c2ffeffeVvtHLEq006y8u7`). They are the exact entries created by the
session's single `todowrite` call; they are not reconstructed from the prompt.

Recovered statuses:

- 2 `completed`;
- 1 `in_progress`;
- 10 `pending`.

Every row has the same `time_created` and `time_updated` value
(`1792402786841`). Only one `todowrite` part exists in the session transcript.
The tracker was created once after the backup and merge and was never updated
while the remaining work continued. The visible **2/13** counter is therefore a
**tracker-maintenance defect in the coding session**, not evidence that eleven
tasks were abandoned.

### 1.2 13-task audit matrix

| # | Original task | Recorded | Actual status | Evidence | Release impact |
|---:|---|---|---|---|---|
| 1 | Create and verify durable production backup and restore proof | completed | **COMPLETED** | `PHASE23_MAIN_RELEASE_HANDOVER_2026-10-19.md` §4: 2,866 files / 660,099,181 bytes, per-file SHA-256, `integrity_check=ok`, 0 FK violations, manifest SHA-256 `b0fc68e3…512785`, disposable restore read `run_files=116`, `findings=38`. | Gate satisfied. |
| 2 | Integrate accepted DEV branch into master | completed | **COMPLETED** | Merge commit `28d095c` (`--no-ff`, no conflicts); release source `0a50218`; tag `v0.7.2`. | Gate satisfied. |
| 3 | Implement two PDF report kinds with Phase 22 reference review integration | in_progress | **COMPLETED, NOT CHECKED OFF** | Commit `19500bf`; `report_pdf.py` +955/−…; `tests/test_phase23_release_integration.py`; management 6 pages / detailed 260 pages, validated in §16–17 of the handover. | Delivered. |
| 4 | Expose read-only drawing-set/view reference review in installed MAIN (Rust, bridge, UI) | pending | **COMPLETED, NOT CHECKED OFF** | `19500bf` changes `desktop/bridge/bim_bridge.py`, `desktop/src-tauri/src/commands.rs`, `desktop/src/views/nidurstodur.ts`; `referenceInspectionAvailable()` admits the installed MAIN shell; command remains read-only; layout contract pins it. | Delivered. |
| 5 | Correct DeepSeek live output-token sizing and truncation handling | pending | **COMPLETED, NOT CHECKED OFF** | `19500bf` changes `v2_live_consent.py`; task budgets (`page_overview` 12288, localized ≥ 4096); truncated output remains incomplete; tests in `test_phase23_release_integration.py`. | Delivered; live behaviour still unverified without consent. |
| 6 | Add regression tests for reports, production review, and token sizing | pending | **COMPLETED, NOT CHECKED OFF** | `test_phase23_release_integration.py` (156 lines) plus updated `test_pdf_template.py`, `test_phase5d_report.py`, `test_phase22_bridge.py`, `layout_contract_test.mjs`. | Delivered. |
| 7 | Run full Python, TypeScript, Rust, layout and packaging test suites | pending | **COMPLETED, NOT CHECKED OFF** | Handover §20: Python 1843 passed / 6 skipped; Rust 146 passed / 0 failed / 1 ignored; typecheck clean; layout 78/78; four packaging scripts passed. | Delivered. |
| 8 | Run fresh 116-PDF full local analysis and reconcile 330 baseline | pending | **COMPLETED, NOT CHECKED OFF** | Project `prj-d69dfa2c00464a72`, run `run-20261019-095222-4aa71031`: 116/116 files, 330 comparisons (324 baseline + 6 S2/section), 38 findings, 151 open questions. | Delivered. |
| 9 | Generate and validate both PDF reports from pre-build integrated source | pending | **COMPLETED, NOT CHECKED OFF** | Session generated pre-build reports; installed 0.7.2 reports re-exported and validated (handover §16–17). | Delivered. |
| 10 | Set release version and obtain independent adversarial review | pending | **COMPLETED, NOT CHECKED OFF** | Version 0.7.2; annotated tag `v0.7.2` → `0a50218`; independent read-only subagent review session `ses_eac5d38efffeRLPojdGACFOkTi`; corrections in `0a50218`. | Delivered. |
| 11 | Build MAIN release installer and verify packaged dependencies | pending | **COMPLETED, NOT CHECKED OFF** | Installer `Teikningayfirferd-Setup-0.7.2-x64.exe`, 42,433,074 bytes, SHA-256 `021b4cd9…014748`; manifest `source_dirty=false`; PyMuPDF 1.27.2.3 and Shapely 2.2.0/GEOS 3.14.1 reported by installed diagnostics. | Delivered. |
| 12 | Install MAIN release, verify hashes, GUI, reports and persistence | pending | **COMPLETED, NOT CHECKED OFF** | Installed exe SHA-256 `83da4a32…a2ab86`, engine `c5517dee…c2777e`; GUI launch, both reports, close/relaunch and persistence recorded in handover §6–9, §18–19. | Delivered. |
| 13 | Create clean demonstration project/profile and final handover evidence | pending | **PARTIALLY COMPLETE** | New project `prj-d69dfa2c00464a72` and full handover delivered. No separate presentation profile or project-hiding mechanism was built; handover §21 explicitly records that historical projects remain visible because no safe profile mechanism exists. | Not a data/report/install blocker. The presentation-cleanup part is a known, disclosed limitation. |

### 1.3 Release implications

- No critical data-integrity, evidence-integrity, report-correctness or
  production-installation defect was found in the Phase 23 deliverables.
- Eleven tasks were completed without being checked off. Two tasks were recorded
  completed. The thirteenth is partially complete only in its optional
  "clean profile/presentation" aspect.
- The 2/13 display therefore does **not** undermine the local release claims, but
  it did make the session report look inconsistent. Future sessions must update
  the tracker when work completes, not only at creation.

---

## 2. Post-release DeepSeek 6/6 audit

The six tasks in session `ses_eac0048a3ffe2a0hmhJ9HenyIZ` were all genuinely
completed, but they verified the **offline/configuration** contract, not live AI.

| Task | What it actually verified |
|---|---|
| Confirm installed identity, tag/commit, MAIN freeze | Installer, installed exe and engine hashes match the 0.7.2 manifest; tag `v0.7.2` → `0a50218`; accepted project DB hashes unchanged. |
| Offline DeepSeek adapter/payload/schema/ledger/retry/cancel/consent/failure/no-key | 175 targeted provider/V2 tests and the full 1843-test backend suite passed; production functions exercised with synthetic/recorded fixtures; no network call. |
| Assess consent | No project-bound authorization for `prj-d69dfa2c00464a72`; historical authorization for another project is not reusable; no request made. |
| Verify demonstration project unchanged | SQLite main/WAL/SHM hashes identical before/after; 116 files, 330 comparisons, 38 unreviewed findings, 151 questions, zero provider rows. |
| Publication status/confidentiality | 35 local commits ahead of `origin/master`; remote has no `v0.7.2`; unpushed history contains project-identifying metadata and production acceptance results. No push, rewrite or force-push. |
| Final handover | Verdict `MAIN LOCAL ACCEPTED — LIVE AI AWAITING AUTHORIZATION`. |

**Verified:** offline provider plumbing, payload shape, schema validation,
truncation handling, ledger/accounting code, consent refusal, no-key local path.
**Not verified:** a live request, the served model checkpoint, live latency/tokens/
cost, incremental engineering value, live provider provenance in the installed
Results UI, the live-AI report section.
**Verdict remains:** **MAIN LOCAL ACCEPTED — LIVE AI AWAITING AUTHORIZATION.**

The five reported provider limitations were reviewed:

1. **No provider-internal retry inside the live V2 run** — deliberate, for exact
   external-request accounting; durable attempts (`MAX_CONTENT_ATTEMPTS=2`) still
   bound the work. It is a latency/robustness trade-off, not a data-safety defect.
2. **Cancellation is cooperative between regions** — an already-running HTTP
   request can finish. Results remain durable and no partial write is treated as
   complete. Not a release-safety defect.
3. **Low-level body construction does not hard-reject request limits** — the
   planner bounds images/pixels far below the documented provider limits; a
   hypothetical direct low-level caller could exceed them. No production caller
   does. This is a defence-in-depth gap, not a current product defect.
4. **Live Results provenance not exercised** — blocked by missing authorization;
   an unperformed live test is not a failed test.
5. **Exact served checkpoint not independently proven** — the API does not expose
   independent checkpoint proof in the tested offline path.

No provider code was changed in Phase 24. Adding speculative request validation
would not improve the accepted local product and was not justified as a release
fix.

---

## 3. User-reported navigation defect

### 3.1 Reproduction and root cause

1. Results (`Niðurstöður`) has a long `.content` scroll container.
2. Opening a finding calls `openFindingInReview` → `setView("teikningayfirferd")`.
3. `applyRoute` in `desktop/src/main.ts` iterated every view and, for the active
   one, executed `el.scrollTop = 0`.
4. Clicking `Til baka í niðurstöður` returned to Results, but the same
   `applyRoute` reset `.content.scrollTop` to zero.

The window is not the scroll container; `.content` is. The old comment in
`applyRoute` encoded the wrong assumption that every entry into a view should
start at the top. `state.returningFromReview` existed in the model but was never
read or written, so no return context was available.

### 3.2 Change

- New `desktop/src/navigation.ts`: project-scoped snapshot store
  (`view + project id → scrollTop + finding key`).
- `applyRoute` captures the outgoing `.content` position before hiding it.
- Entering Results from a Drawing Review that was opened from Results **for the
  same project** restores the snapshot after two animation frames. A
  `ResizeObserver` keeps the target valid while delayed data changes page height;
  a `MutationObserver` keeps it valid while the selected row itself is inserted
  later. Both disconnect when the target is reached and the anchor is visible, or
  when the operator scrolls. There is no `setTimeout`, polling loop or fixed
  sleep.
- The saved offset is authoritative. The finding anchor is used only if the
  restored offset was clamped/reflowed, and then only to keep the same row
  visible (`scrollIntoView({block:"nearest"})`). It never jumps to another item.
  After an anchor correction the settled position is recorded so the next resize
  is not mistaken for a user scroll.
- Results rows carry `data-finding-key` and a `selected` class. Selection changes
  toggle the class in place; the page is not rebuilt, so filters, search,
  comparison paging, expanded sections and the selected finding survive.
- A Review opened from Verkefni, a direct detail entry, an ordinary sidebar
  visit, a project switch while Review is open, and any entry under a different
  project start Results at the top.
- Contract/run-status refreshes of the visible Results page now retain the
  reader's `.content` position on the same project; a project change resets it.
- Affected routes: `nidurstodur` ↔ `teikningayfirferd` via the explicit back
  control and the sidebar; the same mechanism covers repeated finding
  navigation because the Results view is not remounted.

### 3.3 Why this is reliable

- No browser-history dependency: the Tauri shell has no router.
- No timing assumption: layout is observed, not slept on, and a late-inserted
  anchor keeps the restore pending instead of falsely declaring success.
- No cross-project leak: snapshots are keyed by project id, and the Review
  return context carries the origin project id.
- No unrelated jump: the scroll offset is authoritative and the anchor is a
  visibility correction only.
- No page rebuild on navigation: filters, sort/paging state, expanded details and
  review selection are preserved by construction; background refreshes retain
  the scroll position separately.

### 3.4 Independent adversarial review corrections

The first implementation was reviewed read-only by an independent subagent. It
found and this phase corrected:

- late contract/anchor insertion could stop restoration early (now a
  `MutationObserver` plus a non-vacuous anchor `settled()` test);
- a project switch while in Review could reuse the newly selected project's old
  snapshot (now the Review carries an origin project id and a switch clears the
  return context);
- anchor correction was recorded as a user scroll on the next resize (now the
  settled position is recorded after correction);
- a cancelled restore could leave an observer attached (now `stop()` always
  disconnects and late frames return early);
- the rendered test could pass vacuously (now it seeds a prior snapshot before
  direct entry, uses a 32-row `?longdemo=1` fixture with three distinct deep
  offsets, requires the filter/rows to exist, and is run with `--require`);
- Results refreshes could reset the visible scroll position (now retained on the
  same project, with the programmatic clamp-to-zero scroll event suppressed).

A second adversarial review (after the first fixes) found one remaining blocker
and several edge cases, all corrected before the final build:

- a page rebuild cleared the page before its animation-frame restore and the
  scroll listener recorded the transient zero (now a generation-guarded
  `restoringRender` flag suppresses that event);
- the anchor correction could pull a row the operator had already scrolled past
  back into view (the snapshot now records whether the row was visible at
  capture, and correction runs once only in that case);
- a missing/deleted anchor or a short error page could keep observers attached
  forever (restoration now settles once the saved offset is reachable, or once
  the contract is no longer loading; `isPending` is supplied by the shell);
- an in-flight restore was not cancelled on a project switch (now cancelled, and
  snapshots are captured under the project that was actually applied);
- the rendered filter check used a term that matched every row (now a unique
  long-list id reduces 32 rows to 1);
- the rendered check did not exercise a contract/run-status rebuild (now a
  same-value project selection triggers the same full-render path and asserts
  the position is retained);
- the rendered check did not exercise an off-screen selected row (now a sidebar
  Review round trip at offset 100 asserts the row is not pulled back).

---

## 4. Global navigation audit

| Flow | Result | Evidence |
|---|---|---|
| Results → finding → Drawing Review → `Til baka` | **PASS** | Rendered check, 4 viewport sizes, 3 distinct deep offsets per size; exact scroll restored, row visible and selected. |
| Results → finding → Drawing Review → sidebar `Niðurstöður` | **PASS** | Third cycle per size uses the sidebar path. |
| Results → finding → Review → next finding → back | **PASS** | Installed DEV: finding 11 at offset 4,220 → next to finding 12 → back to 4,220. The Results snapshot is not changed by in-Review selection. |
| Verkefni → Results | **PASS** | Fresh entry starts at top; no return flag. |
| Verkefni → Drawing Review → back with an existing Results snapshot | **PASS** | Direct-entry check seeds a prior snapshot, then opens Review from Verkefni; Results opens at top. |
| Project switch while in Drawing Review → back, with a saved snapshot for the new project | **PASS** | Origin project id differs; Results opens at top for the new project. |
| Results contract/run-status refresh on the same project | **PASS** | Same-value project selection exercises the full render path; 32 rows before/after, scroll unchanged (e.g. 2192 to 2192). |
| Selected row already scrolled out of view when leaving via sidebar | **PASS** | Returns to offset 100, not to the row; exact position is authoritative. |
| Active search filter survives the round trip | **PASS** | Unique long-list id reduces 32 rows to 1; value and selected row are preserved. |
| Results comparison detail, package-review group/occurrence, view-reference detail | **PASS / unchanged** | These are modals; no route change. Existing modal tests and layout checks pass. |
| Verkefni project selection and panel re-render | **PASS / unchanged** | Existing scroll/focus preservation test passes. |
| Drawing Review details panel status change and note typing | **PASS / unchanged** | Existing `.details-scroll`/focus tests pass. |
| Browser Back/Forward | **N/A** | No browser router/history; the application's own back control is tested. |
| Deleted/missing original item | **Best effort, implemented** | Snapshot remains, absent anchor is ignored, offset is clamped; no jump to an unrelated item. |

---

## 5. Outstanding release defects

No critical blocker was found in the Phase 23 audit or the DeepSeek offline
audit. The only verified product defect in scope was the navigation restoration
defect, now fixed and regression-tested.

Known limitations that are **not** release blockers for the local product:

- If the operator moves to a different finding inside Drawing Review, returning
  restores the original Results viewport (the launch context) and highlights the
  new live selection. If the new selection is far away, the highlight may be
  outside the restored viewport; the original position is deliberately not
  abandoned. Moving within Review and then back is therefore best treated as
  "return to where I left Results".
- If the contract is already loading when Results is left, the shell preserves
  the previous good snapshot instead of capturing the short loading card. A
  route change at that exact moment before any snapshot exists still starts at
  the top.
- Findings table rows are mouse-activated; keyboard activation is not part of
  this fix.
- The pre-existing asynchronous contract/status assignment race on very fast
  project switching was not redesigned. Project switching was exercised in the
  rendered check and the installed GUI without a wrong-project display.
- Report scope/include/last-report module state is not reset on a project switch;
  it is unrelated to the navigation defect and was not changed.

- No clean presentation profile; historical projects remain visible (Phase 23
  §21). A new project is clearly named and first in the list.
- Live DeepSeek remains unauthorized and unverified.
- Git publication remains blocked by confidential metadata in unpushed history.
- Provider-internal retry/cancellation/low-level limit behaviours are as
  documented in §2; they are not data-integrity defects.

---

## 6. Engineering and report regressions

No file under `bim_review_engine/bim_engine/` or `desktop/bridge/` was changed by
Phase 24. The installed 0.7.2 reports were re-hashed and remain byte-identical:

| Report | Pages | Bytes | SHA-256 |
|---|---:|---:|---|
| Management `installed072-Yfirlit-greiningar-SLN21-116.pdf` | 6 | 495,850 | `b6a9046516bf32ca61acbdf6c800289af2f4a11485ecfa53b6db362124d09352` |
| Detailed `installed072-Itarleg-greinargerd-SLN21-116.pdf` | 260 | 10,165,070 | `c8e98684470c67b9aac222a7e8998b7637233aebd1fb1e1a4cc0c7b203184e0e` |
| Management no-key | 6 | 495,850 | `4b5eb01d2d103440cf74656cb8b771a3c719e9d21669df0ea0180bfd8a33c9f3` |
| Detailed no-key | 260 | 10,165,070 | `2a19eeabf458286aa3690078a9b926233ee3567879d3602f21da0a481a6cd427` |

The accepted project remains logically unchanged: 116 files, 330 comparisons,
38 unreviewed findings, 151 open questions, zero provider rows, SQLite
`integrity_check=ok`, 0 FK violations. Phase 22 data remains included in the
report source and the installed reports. no-key export remains supported.

---

## 7. Installed DEV GUI acceptance

The final qualification build (`qual-phase24-20261019-255796d`) was installed
side-by-side as **Teikningayfirferð DEV** (identifier
`is.bimreview.teikningar.dev`, data root
`%LOCALAPPDATA%\Teikningayfirferd-DEV`). The installed WebView2 GUI was driven
read-only through its explicit local remote-debugging test port against the
DEV 116-drawing project `prj-18df52389f284df4` (38 findings, completed local run).
No review decision was saved, no analysis was started and no provider call was
made. Evidence and screenshots:
`C:\Users\goe\TeikningayfirferdAcceptance\phase24-dev-2026-10-19\`.

| Check | Result |
|---|---|
| Results `.content` height | 8,595 px; viewport 922 px; 38 finding rows |
| Deep-scroll cycle 1 (finding 6) | `.content.scrollTop` 3,453 → 3,453; row selected and visible; Review rendered 2 PDF canvases |
| Deep-scroll cycle 2 (finding 14) | 4,757 → 4,757; row selected and visible; Review rendered 2 PDF canvases |
| Deep-scroll cycle 3 (finding 24) | 6,138 → 6,138; row selected and visible; Review rendered 2 PDF canvases |
| Next-finding round trip | opened finding 11 at offset 4,220, moved to finding 12 in Review, returned to offset 4,220 |
| Same-project contract refresh (real full-render path) | 4,450 → 4,450; 38 → 38 rows |
| Selected row already off-screen when leaving via sidebar | 100 → 100 (row not pulled back) |
| Active search filter | 23 matching rows; value and selected row preserved; offset 3,001 → 3,001 (a separate browser fixture proves a 1/32 reduction) |
| Drawing-set review (`Teikningapakkinn`) | loaded read-only: 116 drawings, 98 target identifiers, 79 review groups, 354 review references, 14 absent target identifiers; opened a variant group and read its source/target state |
| Comparison detail (3-drawing DEV project) | opened comparison #1; 2 PDF canvases; `+41.10_TS.10` / 41100 mm, native-text authority and source location rendered correctly |
| Report builder | management/detailed kind selector present; Generate opened the native Save As dialog; canceled without writing. No 0.7.3 PDF was exported in this phase |
| Restart | closed and relaunched; app opened, full 116 project reopened, 38 findings, run “Lokið”, 116/116 pages |
| Page errors | none |
| Provider dispatch | none; DEV project SQLite main/WAL/SHM hashes unchanged before/after (`FCE6AD5B…EABFE8`, empty WAL) |

Source/target PDF display is therefore exercised (2 canvases in every finding
review and in the comparison detail). The first package group in the absent-
target category intentionally has no target PDF; a variant group with a supplied
target was opened separately to verify its source/target evidence text.

---

## 8. Source and package integrity

- Branch: `fix/main-navigation-restore`
- Source commit: `255796d92bee5ca03f1021d7bf0aeb124f03ba81`
- Working tree at build: clean (`source_dirty=false` in the qualification
  manifest)
- Qualification id: `qual-phase24-20261019-255796d`
- Qualification installer:
  `Teikningayfirferd-Setup-0.5.3-qual-qual-phase24-20261019-255796d-x64.exe`,
  43,302,738 bytes, SHA-256
  `CD775FFA1AE3DDE0C1ADE4FF7EDD2840EDE0227D0E7F070466A704E919045B4B`
- Built main exe SHA-256
  `FD06E132639E1B31C2FA61CD9EC17330AE71386D81A4BAB31CF60AE37470A4DA`
- Built engine SHA-256
  `65E391BFBB5CC155FCED1DF35D31BAD0F1A5A41638F5B380DB03A5571F1B4DEF`
  (79 files, tree SHA-256
  `8572fe4aee840fbb8a155a4f5b9b0ca85c943713b0aa05ba1b2a295b2afc7348`)
- Installed DEV exe/engine hashes match the built values above.
- Qualification version reports the committed `0.5.3`, not the patch version:
  the qualification channel deliberately uses the committed version and a
  separate build identity. The MAIN patch candidate is built with
  `-Channel release -Version 0.7.3`; its installer hash is recorded separately.

Test evidence for this commit:

| Suite | Result |
|---|---|
| Python | 1,843 passed, 6 skipped, 0 failed (574.88 s) |
| Rust default | 146 passed (143 lib/shell + 3 integration), 0 failed, 1 ignored |
| Rust `--features dev-qualification` | same 146 passed, 1 ignored |
| TypeScript `tsc --noEmit` | clean |
| Layout contract | 97/97 passed |
| Rendered browser check (`--require`) | passed at 1920x1080, 1600x900, 1366x768, 1180x720 |
| Packaging guards | workspace, release-publication, qualification-channel, toolchain all passed |

The browser check used a 32-row `?longdemo=1` fixture and restored three
distinct deep offsets per viewport (`1944/2475/2899` at 1920x1080;
`4630/5893/6904` at 1366x768), with the third return via the sidebar.

---

## 9. MAIN protection

- MAIN 0.7.2 installation directory: `C:\Users\goe\AppData\Local\Teikningayfirferð`.
- Data root: `%LOCALAPPDATA%\Teikningayfirferd`.
- Installed exe SHA-256 `83DA4A32…A2AB86`; engine `C5517DEE…C2777E`; uninstall
  registry `DisplayVersion=0.7.2`.
- Accepted project DB before Phase 24:
  `501b337e1168cde4250c64f5d04d5c382a24993da234edaa8aaa45c9232143bf`,
  WAL empty, SHM `fd4c9fda…89eb`.
- Phase 24 builds and installs only the isolated qualification identity
  (`Teikningayfirferð DEV`, identifier `is.bimreview.teikningar.dev`, data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV`). MAIN is not reinstalled, overwritten or
  migrated by this phase.

---

## 10. DeepSeek readiness

- Adapter: `deepseek` / `https://api.deepseek.com` / `deepseek-flash`; unchanged.
- Offline acceptance: 175 targeted tests + full backend suite; no live call.
- Project `prj-d69dfa2c00464a72`: `cloud_authorized=false`, no live-V2
  authorization entry. A stored key remains configuration, not consent.
- Remaining live requirements: explicit project/source-bound authorization, one
  bounded synthetic or authorized real-source smoke task, provider-reported model
  identity, live Results provenance, live report AI section, measured tokens/cost
  and incremental value.
- Status: **AWAITING EXPLICIT PROJECT-BOUND AUTHORIZATION**. No request was made
  and no status indicator was forced.

---

## 11. Git publication

At the start of Phase 24, `master` was 35 commits ahead of `origin/master` at
`7b78f38`. The Phase 24 branch adds its own commits on top (more than 40 ahead
at the time of this report). `v0.7.2` remains local only. The unpushed history contains project-identifying metadata and production
acceptance results (project number, drawing identifiers, run IDs, result counts),
which `GIT_WORKFLOW.md` §5 and `AGENTS.md` prohibit publishing even to a private
origin. No push, force-push or history rewrite was performed.

Safest path: operator decision between (a) an explicit documented private-history
exception, or (b) sanitize identifiers/results from unpushed reports/tests, create
a new sanitized lineage/version, rebuild and tag. Option (b) preserves the current
installed 0.7.2 artifact but breaks installer-to-source traceability for that
artifact unless the exception is documented.

---

## 12. MAIN patch-release gate

**Status: READY FOR EXPLICIT OPERATOR APPROVAL. Not installed, not tagged.**

Candidate version: **0.7.3** (next patch above installed 0.7.2).

| Item | Value |
|---|---|
| Release source commit | `f839b5a793a9e976af73b5ec528450cbedadcdb5` |
| Source state | clean (`source_dirty=false`); release version files restored to 0.5.3 after build |
| Installer | `dist\phase6c\release\Teikningayfirferd-Setup-0.7.3-x64.exe` |
| Installer bytes / SHA-256 | 43,296,885 / `7092FB80713DC4B89CA03B765CBD82F67D111DD79E308B4E9FA4737C36A945DF` |
| Built main exe SHA-256 | `FB789C4DA6F0E89F682E2EB84BF3A9C642A3D37016EB67F2024AAB33BCE3D9D2` |
| Built engine SHA-256 / tree | `968F31A901868876116CE344E5F6F25EFCED6A7727CD7737D8E02090BC61873D` / `a896a210005048feef2c8da9052a69d7fbb8c1344b23fc2d6e6b83f57461863d` |
| Built manifest | `build-manifest-0.7.3.json` |
| Installed DEV acceptance source | `255796d92bee5ca03f1021d7bf0aeb124f03ba81` (code-identical; the release commit adds only the recorded qualification hashes) |

**Exact change list since 0.7.2**

- `desktop/src/navigation.ts` (new): project-scoped viewport snapshot and
  restoration.
- `desktop/src/main.ts`: capture before hide, restore on return, project-origin
  cancellation, loading-card snapshot protection.
- `desktop/src/state.ts`: Review origin project and return flag.
- `desktop/src/views/nidurstodur.ts`: finding row identity/highlight, retained
  position across contract/run-status rebuilds, clamp-event suppression.
- `desktop/src/demo.ts`: browser-check-only long-list fixture (`?longdemo=1`).
- `desktop/scripts/layout_browser_check.mjs`,
  `desktop/scripts/layout_contract_test.mjs`: regression checks.
- Documentation: `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `README.md`,
  `DEMO.md`, this report.

No change to the Python analysis engine, bridge protocol, Rust commands,
comparison admission, report generator, schema/migrations or provider code.

**Test evidence:** Python 1,843 passed / 6 skipped; Rust 146 passed / 1 ignored
(default and `dev-qualification`); TypeScript clean; layout 97/97; rendered
browser check passed at four sizes with three distinct deep offsets, refresh,
1/32 filter, off-screen anchor and project-switch cases; all four packaging
guard suites passed. Independent adversarial review found the refresh blocker on
the first cut; after correction and a third pass, **no blocker** remained. The
installed DEV GUI was exercised through WebView2 with the evidence in section 7.

**Backup / rollback:** the Phase 23 production backup and its restore proof
remain valid; the 0.7.2 installer remains at
`dist\phase6c\release\Teikningayfirferd-Setup-0.7.2-x64.exe` (SHA-256
`021b4cd9...014748`). If the patch fails after installation, uninstall 0.7.3 and
reinstall the 0.7.2 installer; no schema migration or data rewrite is involved.

**Data compatibility:** no schema change; the accepted project remains
`integrity_check=ok`, 116 files, 330 comparisons, 38 unreviewed findings, 151
questions, zero provider rows, with its pre-phase DB hash
`501b337e...2143bf` unchanged. The DEV acceptance project DB hash
`fce6ad5b...eabfe8` is also unchanged.

**Reports:** the report generator and bridge are unchanged from 0.7.2. The
accepted 0.7.2 management (6 pp) and detailed (260 pp) PDF hashes remain
`b6a90465...3c9f3` and `c8e98684...84e0e` (with-key exports; no-key variants
recorded in section 6). The uninstalled 0.7.3 candidate was not used to
re-export; the operator should repeat the two report exports after approval and
before final acceptance.

**DeepSeek:** no consent for `prj-d69dfa2c00464a72`; no live request; status
remains **AWAITING EXPLICIT PROJECT-BOUND AUTHORIZATION**.

**Stop point:** installing 0.7.3 on the MAIN identity, tagging `v0.7.3`, and
publishing anything require explicit operator approval. None has been done.

---

## 13. Second-computer readiness

Remaining prerequisites before a self-contained other-computer installer:

- verified 0.7.3 MAIN patch (or a later qualified release) as the source;
- bundle Python runtime, frozen engine, PyMuPDF and Shapely/GEOS (already in the
  qualification packaging), SQLite and engine resources;
- include the full PDF viewer, both report experiences and the optional DeepSeek
  adapter;
- no developer key or stored authorization; first-run clean data root;
- clean-project wizard, local analysis without a key, and report export tested
  on a machine without the repository or Python;
- separate installer identity and no customer drawings/project data.

Not started in this phase.

---

## Final verdict

**RELEASE AUDIT CLEAR — UX FIX VERIFIED — MAIN PATCH READY FOR APPROVAL**
