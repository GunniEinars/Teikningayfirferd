# RELEASE-P4 — Final Installed-App Acceptance and Technical-Drafter Handoff

Record date: 2026-11-03 (local; Europe/Reykjavik).
Scope: the existing deterministic Windows application, not a new feature
release. This record preserves P0–P3 and all earlier CORE evidence.

> **Historical record.** This P4 acceptance and its `releasep5` installer are
> preserved as evidence and are **superseded** for the pilot handoff by
> `FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md` and the `finalpilot1` candidate.
> The P4 findings remain valid evidence; the P4 installer must not be used for
> the handoff.

## 1. Exact source and installer identity

| Item | Value |
|---|---|
| Authoritative repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `93f0ca3293784e633d3913ae21febb1a56beab95` (`93f0ca3`) |
| Working tree | dirty (P4 corrections + intentionally untracked CORE-AI-2/AI-3 evidence) |
| Commit created | **no** — this task did not authorize a commit |
| Candidate channel/mode | qualification / installed |
| Qualification id | `releasep5` |
| Product | `Teikningayfirferð DEV` (`is.bimreview.teikningar.dev`) |
| Version | 0.5.3 |
| Installer | `dist/qualification/releasep5/Teikningayfirferd-Setup-0.5.3-qual-releasep5-x64.exe` |
| Installer bytes | 49,619,207 |
| **Installer SHA-256** | **`32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`** |
| Main executable SHA-256 | `9E7DA733B02191E9D0F2B285204B9B868A1EFF98C829A68240401F2F6CB8AC72` |
| Engine `bim_bridge.exe` SHA-256 | `EA3588087B1995BD9FDC4FCC24D882358E1E4CAE595EBEE3C9984F88C453A944` |
| Engine tree SHA-256 | `2360e25775a8e400970313cdf1a8c2ac0d67f0354b89667e4791ff51ad74e6c6` |
| Engine files | 78 (native-only; no OCR runtime/models) |
| Signature | unsigned (`NotSigned`) |
| Build manifest | `dist/qualification/releasep5/build-manifest-qual-releasep5.json` |

The manifest records `source_commit=93f0ca3`, `source_dirty=true`,
`source_canonical=true`, `source_override=false`. Every changed source file at
build time is individually hashed in
`snapshots/release_p4/installer-identity.json` and
`snapshots/release_p4/source-provenance.md`. The untracked CORE-AI-2/AI-3
evidence is not a PyInstaller/Tauri build input; it affects the clean-source
policy, not the packaged bytes. No release-channel clean-source build, push,
tag or publication was performed.

**Provenance limitation.** Because no commit was authorized, the installer is
traceable to `93f0ca3` plus the recorded working-tree file hashes rather than to
a single commit. This must be resolved before a general release.

## 2. Installed-app acceptance matrix

Target: installed/frozen DEV application on isolated roots; verified WebView2
target `http://tauri.localhost/`; exactly one DEV instance per journey. Reports
opened in a dedicated isolated viewer, never the user's browser profile.

| Journey | Result | Evidence summary |
|---|---|---|
| Native Save As — management PDF | **PASS** | 8 pages, 221,782 bytes, saved to the chosen folder, UI success, opens in isolated viewer |
| Native Save As — detailed PDF | **PASS** | 30 pages, 528,851 bytes, saved, UI success, opens in isolated viewer |
| Native Save As — cancel | **PASS** | truthful “Skýrslugerð var hætt; engin skrá var búin til.”, no file, idle button |
| Native Save As — invalid/overwrite path | **PASS with normal OS behaviour** | stacked “Confirm Save As” dialogs were the observed blocker; after confirmation/clearing the destination, save completed. No application hang was demonstrated. |
| App “Opna skýrslu” button | **NOT EXERCISED** | OS default handler is the user's Edge profile; the browser-safety rule forbids reusing it. Artifacts were opened in an isolated viewer instead. |
| PDF import wizard | **PASS** | native folder picker → 32 synthetic PDFs → deterministic title-block draft → project created → analysis started |
| Project/run scope and identities | **PASS** | 32/32 identities resolved, 0 ambiguous/unresolved; 16 comparisons (8 equal, 8 different); 8 findings |
| Start analysis | **PASS** | 4/4 stages: extract → index → detect → visual |
| Stop while in progress | **PASS** | caught during `extract`; phase `Stöðvað`; completed steps `[extract]`; resumable |
| Resume | **PASS** | completed 4/4; 8 findings before/after; no duplicate identities; accepted review preserved |
| Restart / reopen | **PASS** | project, run, 8 findings, accepted review and notes persisted |
| Assistant contextual question | **PASS** | finding #1 answer grounded in #1 drawings and accepted review |
| Assistant finding isolation | **PASS** | finding #2 answer used #2 drawings; previous answer cleared on selection change |
| Assistant cross-project isolation | **NOT RE-RUN** | P3 two-project installed evidence remains; P4 did not create a second project |
| PDF.js first-finding readiness | **PASS (readiness delay)** | 1.56 s to page inputs/markers with visible loader; final page 1, 2 markers, correct panes |
| PDF.js finding switch | **PASS (with loader)** | ~1.5 s previous drawing visible under loader, then correct #3 panes |
| Multi-page page selection | **NOT VERIFIED** | all fixture PDFs are one page |
| Offline full review | **PASS** | no API key, 8 findings, 0 external requests, 0 tokens, 0 model-response rows |
| Reinstall/upgrade mechanism | **PASS** | p3 → p4 → p5 over DEV identity; project/run/findings/review preserved |
| Genuine previous-version upgrade | **NOT VERIFIED** | no lower-version DEV candidate; MAIN 0.8.x is the real profile and was not used |
| Uninstall data retention | **PASS** | DEV install/registry removed; isolated project data and DEV user data preserved; MAIN untouched (131 files, same exe hash) |

## 3. Native Save As / open / cancel

**Management report.** Generated through Results with the management kind; the
native Save dialog was navigated to a known-writable folder and confirmed with a
real mouse click on the `Save` pane. The app returned `saved:true`, an 8-page PDF
(221,782 bytes), and the UI showed the saved path. The PDF was opened in a
dedicated isolated Edge session: `contentType=application/pdf`, embedded viewer
present.

**Detailed report.** Same flow with the detailed kind; 30 pages (528,851 bytes),
UI success toast, opened in the isolated viewer.

**Cancel.** The native Cancel action closed the dialog without writing a file.
The UI showed the truthful cancellation message and re-enabled the generate
button.

**Overwrite behaviour.** When an identical filename already existed, Windows
opened one or more “Confirm Save As” dialogs and disabled the parent Save dialog
until they were answered. This is normal shell modality. An early automation
pass treated this as an application hang; the defect was in the test harness
(stale second app instance plus unanswered confirmations), not in the
application. After the destination was cleared, Save As completed normally.

**Open.** The app's “Opna skýrslu” button is present and wired to
`open_last_report`. It was deliberately not invoked because the default PDF
handler is the user's Edge profile and the browser-automation safety rule
forbids driving or reusing that session. The artifacts themselves were verified
to open and render in a dedicated isolated viewer.

## 4. PDF import wizard

A synthetic 32-PDF corpus (16 production-path pairs, 32 pages, no client
content) was placed in a visible test folder. The installed new-project wizard:

1. opened the native folder picker and was navigated with COM/MSAA to the
   synthetic folder;
2. discovered 32 PDFs and displayed the preview;
3. produced a deterministic title-block draft (`project 77031`, `issue A`);
4. left the project name to the operator (required field);
5. created the project and started the full local review.

Persisted result: 32 files/pages, 32/32 identities resolved, 0 ambiguous, 0
unresolved, 16 deterministic V1 comparisons (8 equal, 8 different), 8 findings,
1 accepted review. OCR was unavailable in the native-only frozen build and the
UI said so explicitly; 32 pages require OCR and 0 were OCR-completed. V2
engineering coverage is incomplete with 32 unresolved mandatory questions; V1
deterministic findings are complete. Coverage is truthfully
`partially_analyzed`.

## 5. Stop/resume and restart

**Stop.** Analysis was started from Verkefni and stopped while the job was
genuinely active in `extract`. The durable job state recorded
`phase=Stöðvað`, `completed_steps=[extract]`, `active=false`, and the message
“Greiningu var stöðvað. Hægt er að halda áfram.” The UI showed the stop toasts.
Previously persisted findings and the accepted review were not removed.

**Resume.** The resume control completed `extract → index → detect → visual`.
The final phase was `Lokið með takmörkunum`. The contract still contained the
same 8 finding identities; 0 were added or removed.

**Restart.** The app was closed gracefully and reopened on the same isolated
roots with a fresh WebView2 profile. The project and run identity, 8 findings,
the accepted finding #1 decision (revision 1, note, reviewer) and the saved
report files were all present.

## 6. PDF.js readiness verification

The first finding opened in a fresh session showed both pane canvases early but
empty page inputs and no evidence markers for ~1.56 s; both loaders were
visible. At 1.56 s the page inputs became `1`/`1` and the two evidence markers
appeared. When switching to finding #3, the previous drawing remained visible
under the loader for ~1.5 s, then both panes changed to the selected finding’s
`C50.963`/`C50.913` pages with two markers.

Classification: **harmless readiness delay with a visible loader**, not a
wrong-page or missing-evidence defect. The viewer deliberately preserves the
previous drawing while a new document loads. No correction was made. The
fixture PDFs are one page each, so page-selection beyond page 1 remains
unverified.

## 7. Upgrade and data preservation

The candidate was installed over the existing DEV identity in sequence
(releasep3 → releasep4 → releasep5). Installed bytes matched each manifest; the
isolated project, run, findings and accepted review remained readable and
current after each install. The DEV user-data root was never overwritten by the
installer.

A **genuine previous-version upgrade** (a lower-version installer of the same
identity upgraded to this candidate) was **not verified**. There is no lower
DEV qualification version in this identity line; the only genuine older
installers are the MAIN 0.8.x production identity, and installing one would
target the real user profile, which is forbidden here. This is a real release
limitation, not a fabricated pass.

Uninstall was tested separately: `uninstall.exe /S` removed the DEV program
directory and its uninstall registry entry, left the DEV user-data root and the
isolated project database intact, and left MAIN untouched (131 files before and
after; main exe SHA-256 `B8CCCA9D…` unchanged).

## 8. Offline behavior

The app was relaunched with no provider key in the environment. `get_ai_settings`
reported `source=none`, `has_env_key=false`. A full review completed all four
stages with 8 findings and preserved the accepted review. The contract’s
provider accounting was zero for external requests, confirmed responses, images,
input/output tokens and live requests; `provider_live=false`. The database had
0 rows in `visual_model_responses`. A 35-second bridge-network monitor observed
no non-loopback bridge connections. The deterministic assistant answered a
grounded contextual question without a key.

No silent inference fallback was observed. The optional provider infrastructure
remains present but inactive unless explicitly selected and content-authorized.

**Key-present control.** Earlier in the same acceptance, `DEEPSEEK_API_KEY` was
present in the environment. `get_ai_settings` reported `source=env` and
`has_env_key=true`; the UI stated that an API key was configured but the
required authorization was missing. That run still recorded zero external
requests, zero confirmed responses and zero tokens. A key alone did not activate
inference.

## 9. Packaging and security status

- Unsigned qualification installer; no code-signing certificate available.
- Microsoft Defender remained enabled; no exclusion, allowlist or bypass was
  used. No new detection was recorded for this candidate during build, install,
  execution or uninstall.
- Historical WP9 quarantined a **different** engine hash (`87ACC4D…`); that
  history is preserved. A clean scan of this hash is not a vendor certification
  or a general malware-clearance claim.
- The candidate is a controlled, policy-permitted local pilot artifact. It is
  **not** an unrestricted, signed public release and may still be blocked by
  SmartScreen, Defender or enterprise policy.
- No push, tag, publication or distribution was performed.

## 10. Minimal release corrections

All corrections are presentation/truthfulness changes; no comparator,
extraction, admission, schema, provider, OCR-model, scheduler or installer
structure was changed.

### Exact wording audit

| Original user-visible string (source key) | Meaning / risk | Correction |
|---|---|---|
| “Myndrænar athugasemdir eru vélrænar ályktanir, ekki staðfesting sérfræðings…” (`results.trustNote`) | Describes deterministic geometry findings with “visual/mechanical inference” language that can be read as AI vision. | “Athugasemdir eru reiknaðar úr staðbundnum málsetningargögnum; þær eru ekki staðfesting sérfræðings og ekkert er merkt sem staðfest villa.” |
| “…Gervigreindarlestur getur ekki einn og sér lokað þeim.” (`results.mode.v2.nativeGap`) | Implies AI reading is part of the closure path, although the run used no AI. | “Þessi atriði stafa af staðbundinni bindingu prentaðra málsetninga, ekki vinnsluvillu; þau þurfa skýrari málsetningargögn eða mannlega yfirferð.” |
| “V2 verkfræðigreining …” (`results.mode.v2.*`) | Internal pipeline version shown to a drafter. | “Verkfræðileg samanburðargreining …” |
| “Myndrænar” (`results.sum.visual`) | Ambiguous unit name for dimension findings. | “Málsetningaratriði” |
| “Niðurstöður greiningarvélarinnar — vélrænar reglur og gervigreindar tillögur…” (`report_pdf.py`, `GROUP_NOTE_IS`) | Names AI proposals even in a deterministic-only report. | “Niðurstöður greiningarvélarinnar — vélrænar reglur…”, with origin disclosed separately. |
| “Gervigreindarniðurstöður eru tillögur byggðar á sjónrænni greiningu…” (`report_pdf.py`, limitations) | Unconditional AI limitation that does not apply when no model ran. | “Niðurstöður greiningarvélarinnar eru tillögur byggðar á staðbundnum málsetningargögnum og skráðum samböndum…” |
| “Gervigreind og uppruni niðurstaðna” (`report_pdf.py`, origin heading) | Makes AI the headline of result provenance. | “Uppruni niðurstaðna”; the section still discloses external AI when it actually occurred. |
| “Óyfirfarnar niðurstöður (gervigreind eða vélræn)” (`report.include.unreviewed`) | Parenthetical implies the bucket is AI-shaped even in a deterministic run. | “Óyfirfarnar niðurstöður”, with per-finding origin available. |

| File | Correction |
|---|---|
| `desktop/src/i18n.ts` | Trust note now says findings are computed from local dimension evidence, not “visual/mechanical AI-like inferences”; open-question note no longer says “AI reading cannot close them”; user-facing comparison status uses “Verkfræðileg samanburðargreining” instead of internal `V2`; summary label “Myndrænar” → “Málsetningaratriði”; report scope label no longer says “AI or mechanical” |
| `desktop/src/views/nidurstodur.ts` | Trust note is an informational note, not a warning; the native-gap explanation is a secondary hint instead of a second error banner; coverage rows are behind a “Sundurliðun þekju” disclosure while the status and limitations stay visible |
| `bim_review_engine/bim_engine/report_pdf.py` | Unreviewed group note and limitations no longer call deterministic findings “AI proposals”; origin heading is neutral (“Uppruni niðurstaðna”); external-AI disclosure remains when a provider actually processed data |
| Tests | New 7-check deterministic-terminology contract in `layout_contract_test.mjs`; new `test_report_terminology.py`; updated report-honesty expectation |
| `AGENTS.md`, `TESTING.md` | Mandatory browser/UI automation safety rule |

The correction set was rebuilt as `releasep5` and re-verified in the installed
app. The report text on the two exported PDFs confirms the no-AI-inference
wording and the neutral origin section.

## 11. Regression outcomes

| Gate | Result |
|---|---|
| Desktop TypeScript typecheck | PASS |
| Desktop layout + deterministic-terminology contract | 138/138 PASS |
| Python report suites (`test_phase5d_report`, `test_reporting`, `test_report_export_honesty`, `test_core_reports_1_consistency`) | 27 passed |
| New terminology test | 2 passed |
| Report honesty suite after update | 11 passed |
| Release build (PyInstaller freeze, Tauri compile, NSIS) | PASS |
| Full Python suite | **NOT RUN** in P4 (focused gate only) |
| Rust test suite | **NOT RE-RUN** (no Rust source change); release build compiled |
| Provider/network requests in acceptance | 0 |

Known unrelated/stale issues are not reclassified as passes. The full
single-process Python suite and the Rust suite remain part of a future
independent release gate.

## 12. Canonical documentation maintenance

- `AGENTS.md`: added the non-negotiable browser/UI automation safety rule;
  added the P4 status note and deterministic-first direction.
- `TESTING.md`: added the browser/UI automation safety rule and the
  deterministic-terminology contract to the test guidance.
- `CHANGELOG.md`: added the P4 entry (corrections, candidate, verdict).
- `README.md`: release-document map and current-status wording updated; links
  to this report and the Icelandic handoff.
- This record and `snapshots/release_p4/` are the authoritative P4 evidence.
- `TECHNICAL_DRAFTER_HANDOFF_IS.md` is the Icelandic drafter-facing guide.

No blanket rewrite was performed. Historical phase reports were preserved.

## 13. Remaining known limitations

1. The installer is unsigned; no general distribution or public-release claim
   is made.
2. OCR is not packaged in this native-only build. Scanned/image-only drawings
   are not converted into engineering comparisons; 32/32 fixture pages required
   OCR and 0 were OCR-completed.
3. V2 engineering coverage is incomplete (32 unresolved mandatory questions).
   V1 deterministic comparisons and findings are complete and truthful about
   the limitation.
4. The app's shell-open button was not exercised because the default handler is
   the user's browser profile; the artifacts were verified in an isolated
   viewer.
5. Multi-page evidence navigation and page selection beyond page 1 were not
   exercised.
6. A genuine previous-version upgrade was not verified; only same-identity
   reinstall/upgrade and uninstall retention were verified.
7. Cross-project assistant isolation was not re-run in P4; P3’s two-project
   installed evidence remains the cross-project proof.
8. No real 44-sheet re-run was performed in P4 because the corrections do not
   touch engineering logic. The preserved P1/CORE reference results remain the
   engineering baseline; P4’s 32-sheet synthetic run demonstrates the new
   presentation path.
9. No time-saving or universal-coverage claim is made.
10. The source is uncommitted; the installer is traceable to HEAD plus the
    recorded file hashes, not to a single release commit.

**Verification incident (disclosed).** On the first native folder-picker use,
Windows opened at a client MRU folder and the wizard preview showed three client
PDF filenames/sizes. The selection was cancelled immediately; no file content
was read, no project was created and no client data was written or committed.
The actual import used the synthetic fixture. No client path or identifier is
included in this evidence.

## 14. Final handoff recommendation

**CLASSIFICATION: READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT.**

This classification is limited to a policy-permitted, isolated local pilot of
the unsigned qualification candidate, with the limitations above stated to the
drafter. It is **NOT READY FOR GENERAL SIGNED DISTRIBUTION**.

Reasons for the pilot verdict:

- the installed/frozen application completed import, deterministic analysis,
  findings, review decisions, contextual assistant use, report export,
  stop/resume, restart and offline operation;
- the exported management and detailed PDFs are valid, open, and use truthful
  deterministic terminology;
- project/run/review data survived reinstall and restart, and uninstall left
  the production MAIN installation untouched;
- no provider request, API key or network dependency was required.

Before general distribution, the following must still be closed: signed
binaries and endpoint-security approval; a genuine previous-version upgrade on a
disposable profile; the app’s native open button under a safe handler; genuine
multi-page evidence navigation; and a clean, committed release-channel build.

## Artifact preservation

The exact installer is preserved at:

`dist/qualification/releasep5/Teikningayfirferd-Setup-0.5.3-qual-releasep5-x64.exe`

SHA-256:

`32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`

Do not distribute, install over MAIN, push, tag or publish it without a separate
authorization and the remaining gates above.
