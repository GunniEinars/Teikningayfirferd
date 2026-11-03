# FINAL TECHNICAL DRAFTER PILOT DECISION

**Decision date:** 2026-11-03  
**Product:** Teikningayfirferð (Teikningayfirferð DEV qualification identity)  
**Scope:** one controlled technical-drafter pilot, delivered by removable USB  
**Final verdict:** **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT** (unsigned; policy-permitted local use only)  
**Not ready for:** general signed distribution, OCR-enabled scanning production, or distribution outside the authorized pilot.

---

## 1. Exact source state and version

| Item | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Source commit | `91dabe1eea562c6c68a54c7bd1a13b6baf81b265` |
| Source tree | `504c0b1704fcbc4902eed05eceb795e8efa51be7` |
| Version | `0.5.3` |
| Build id | `qual-finalpilot1` |
| Source dirty at build | `false` |
| Source override | `false` |
| Canonical source | `true` |
| Documentation/evidence successors | post-`91dabe1` commits (no build input changed) |

The source checkpoint contains only intended application, test and documentation changes. Confidential
`CORE_AI_2`/`CORE_AI_3` evaluation evidence remains preserved locally and is intentionally excluded from source control
and from the build. It is not a build input; `.gitignore` records the exclusion.

Accepted marker versions: `ASSISTANT_VERSION 1.3.0`, `REPORT_VERSION 1.5.9`, `CONTRACT_VERSION 1.32.1`,
`INDEX_RULE_VERSION 2.7.4`, schema v18.

## 2. Status of the PDF / engineering coverage improvement

**Implemented and preserved, but not extended in this final slice.**

The earlier engineering work is present in the accepted source and is described in the CORE-Q1–Q12 records:

- deterministic termination-geometry measurement and view-extent property separation (CORE-Q1);
- fail-closed competing-mark refusal (CORE-Q2);
- contextual view-label classification (CORE-Q3);
- footprint-side recovery (CORE-Q4);
- printed view-reference subject binding (CORE-Q5);
- value-independent view-reference projection (CORE-Q6);
- comparison relationship truth (CORE-Q7);
- canonical grid-axis classification (CORE-Q10);
- grid review readiness (CORE-Q11, read-only);
- cross-page grid-system correspondence (CORE-Q12, read-only).

No source-grounded subject-association change was made after the P1 extraction analysis. The 44-sheet reference outcome
therefore remains:

| Metric | Baseline |
|---|---|
| Detected dimension annotations | 2,983 |
| Supported annotations | 1,602 |
| Engineering subject observations | 55 |
| Admitted equal comparisons | 13 |
| Admitted different comparisons | 0 |
| Engineering findings | 1 |

The installed synthetic acceptance reproduced 8 V1 advisory findings over 32 sheets, but that is a synthetic fixture,
not a new real-project coverage claim. No authority, admission or comparison rule was relaxed, and no increase in
observation count is presented as success.

**Highest-value safe next step (not implemented, not authorized in this pilot):** a deterministic raster
line/termination detector with independent scale evidence and a verified subject binding. Without those, image-only
sheets cannot become comparison-eligible. Implementing it would be a new engineering capability, not a bounded
correction, and was deliberately not started.

## 3. Status of the deterministic conversational improvement

The existing assistant already had selected-record context, ambiguity clarification, project/run invalidation, grounded
answers, existing Results navigation and fast local retrieval. This final slice added only:

- English question variants for all 17 published intents (answers remain in Icelandic);
- a closed set of short selected-record follow-ups: `Af hverju?` / `Why?`, `Hvaða gögn?` / `What evidence?`,
  `Opnaðu` / `Open`, and status;
- tests that each English variant maps to its own intent and that short follow-ups never override an explicit question
  and never fall back to a project-wide answer without a validated selected record.

A real five-turn test was executed in the installed candidate against a persisted run:

1. select finding #1, ask **“What does this finding say?”** → finding #1 explanation;
2. ask **“Why?”** → same finding, deterministic explanation;
3. ask **“What evidence?”** → source/target evidence for finding #1;
4. ask **“How many findings were found?”** → 8 current findings, 1 accepted, 7 unreviewed;
5. select finding #2, ask **“Af hverju?”** → finding #2 explanation.

The installed bridge answered in 1.26–1.84 s per call (process start included). No model, provider, network or API key
was used.

**Known assistant limits:** a short follow-up is record-relative only when a finding/comparison is explicitly selected;
the assistant does not keep a hidden last-topic memory and never guesses which record was meant. Compound questions are
not split into multiple answers. Answers are Icelandic even when the question is English.

## 4. Adversarial review findings

Read-only review of the P4 change set and the final bounded correction found these **proven** truth/regression defects,
which were corrected before the checkpoint:

| Finding | Severity | Correction |
|---|---|---|
| PDF limitation text flattened every finding into “local dimension evidence”, even for a provider-origin run | release-blocking truth defect | provider-aware limitation line; origin section remains authoritative |
| Results trust note had the same overgeneralisation for provider-origin visual findings | release-blocking truth defect | provider-conditioned trust note and summary label |
| Unreviewed PDF group note called all findings “mechanical rules” | truth defect | neutral origin wording; no AI attribution |
| P4 changed the V2 native-gap copy but left the copy-contract test expecting `{n}` | regression | test updated to the truthful copy |
| Results summary label “Málsetningaratriði” could mislabel provider visual findings | truth defect | “Sjónræn atriði” when provider-origin findings exist |

Validated as **not** defects in this candidate: the report evidence images are available; Save As cancellation is normal
OS behavior; the observed ~1.5 s PDF.js loader delay is a harmless loading state; the historical P4 incident remains
disclosed. Optional improvements not implemented: multi-page evidence navigation, genuine upgrade from an older
release, and the unresolved long-lived CPython access violation (contained, not fixed).

## 5. Final installed-app acceptance

Installed from the accepted artifact into an isolated directory with isolated app/engine/WebView2 roots. The verified
CDP target was `http://tauri.localhost/`; the MAIN installation was not modified.

| Journey | Result |
|---|---|
| Launch and project load | passed |
| PDF import folder discovery | passed: 32 PDFs, 139 kB, no subfolders |
| New project + full review | passed: 32 pages, 8 findings, run completed with limitations |
| Results identity and status | passed |
| Finding evidence (two-page PDF, anchors, accepted review) | passed |
| Contextual multi-turn assistant | passed (five turns) |
| Stop | passed: phase `Stöðvað`, completed `extract`, resumable |
| Resume | passed: all four steps completed; 8 finding identities unchanged; 0 added/removed |
| Restart and reopen | passed: 8 current findings, 1 accepted review, run status `completed`, coverage `partially_analyzed` |
| Management PDF | passed: 8 pages, report 1.5.9, 8 included, 0 stale |
| Detailed PDF | passed: 27 pages, report 1.5.9, 8 included, 0 stale |
| Native Save As | passed: one report saved through the installed native dialog; the OS default filename was retained |
| Provider/AI inference | **zero** model responses; zero provider names; no cloud authorization |
| Uninstall | not repeated on this candidate; P4 verified uninstall data retention and the path is unchanged |

The two PDFs were inspected: no mojibake, no “vélrænar reglur”, no misattribution of deterministic findings to AI, and
the local limitation wording is correct for a provider-free run.

## 6. Performance and correctness results

- Installed assistant bridge: 1.26–1.84 s per call (frozen engine, process startup included).
- Full synthetic 32-sheet V2 review: completed in ~8 s (fixture only; not a real-project performance claim).
- Stop/resume: durable stop at `extract`; resume reused completed work and did not duplicate findings.
- Provider accounting: `visual_model_responses = 0` in both accepted engine databases.
- Report generation: management 8 pages / detailed 27 pages, 0 stale, 0 evidence-unavailable images.
- Per-file isolated Python suite: **2,886 passed, 9 skipped, 1 failed, 0 errors**, no crashed or timed-out files.
  The single failure is the known pre-existing package audit
  `test_detection.py::test_package_has_no_network_or_ai_imports` (`run_liveness.py: socket`), documented in
  CORE-Q4; it is not caused by this slice and no safety guard was weakened. The single-process full suite was not run.

## 7. Current engineering coverage limitations

- Native OCR is **not packaged** in this candidate; the frozen engine explicitly reports
  `frozen_build_ocr_not_qualified`. Image-only/scanned sheets remain limited, not fully analyzed.
- Engineering subject association is the binding coverage constraint: 1,602 supported annotations still yield 55
  subjects and 13 equal comparisons on the real 44-sheet reference.
- CORE-Q10–Q12 grid classifications/correspondence are read-only; they do not create comparisons, findings, subject
  identities or sign-off.
- No revision chronology is invented; cross-revision results remain type-level advisory changes.
- Absence of findings is not evidence of a clean drawing; the UI and reports say so.

## 8. Documentation maintenance

Updated only directly affected canonical documents: `README.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` (final pilot
status), `TECHNICAL_DRAFTER_HANDOFF_IS.md`, `RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md` (historical P4 evidence retained),
and this decision record plus `snapshots/final_pilot/`. The P4 document is not rewritten; the new decision supersedes it
for the pilot handoff.

## 9. Installer filename and SHA-256

| Item | Value |
|---|---|
| File | `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe` |
| Size | `49,568,551` bytes |
| SHA-256 | `FD96C978E15669C9D7B641A0547570EB828ACE84A34F9B5745EEF249B654B702` |
| Main exe SHA-256 | `86EDD17CBC7518B14BEE58AA4FE9101DF1296454DD73FF32E2271DE9BB254D56` |
| Engine exe SHA-256 | `B9C4A913ACAB5AED9DD7EBA6362096AD865E397DF3A24D7F33F2E4E3224370EC` |
| Engine tree SHA-256 | `6f9355b795ed61d9aea77ffb0dcb02d41b3044aa9fc3fdb8887881ee0a021bb8` |

Installed bytes were recomputed and match the build manifest.

## 10. Security and signing status

- Authenticode: **NotSigned**. No signing certificate is configured; signing was not attempted.
- Microsoft Defender (real-time protection enabled, signatures 1.463.107.0): the installer, installed main executable
  and installed frozen engine each scanned **no threats**.
- The historical WP9-R detection applies to a different engine hash (`87ACC4D…`), not this candidate.
- No exclusion, allowlist, repack, rename or endpoint-security bypass was used.
- Distribution permission: the task explicitly authorizes the controlled USB handoff to one technical drafter.
  Organizational approval remains the operator's responsibility. If local policy forbids an unsigned qualification
  installer, the handoff must stop at that policy gate.

## 11. USB handoff and final readiness

The USB handoff was performed only after this accepted artifact was final. Exactly one removable drive was present:
`D:` (no volume label, FAT32, 15,713,239,040 bytes). The other volumes on the host are fixed/local or an M-Files provider,
not removable. The copy target was a new folder, `D:\Teikningayfirferd-Pilot-2026-11-03`; no unrelated USB content was
modified.

Copied and verified:

| File | SHA-256 |
|---|---|
| `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe` | `FD96C978E15669C9D7B641A0547570EB828ACE84A34F9B5745EEF249B654B702` |
| `SHA256SUMS.txt` | `076D5EA8046DC7797B003AE88BD9FE6B24BB7A721EACC3A562F0801CA6768E46` |
| `TECHNICAL_DRAFTER_HANDOFF_IS.md` | `716DE83DD92DBDA07D6EEDE9FD9D19A2D7B37F025B20C304D34BB5803F4FC4D0` |
| `FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md` | `C69AE6B0398152B1FA6CECE1C791C9D0FF48F9D2AC60C9C78ED951F8B9067E0F` |
| `build-manifest-qual-finalpilot1.json` | `99F925DFF973AEF7F9C54791E06CEFBC11F9D1BD3B420776E2D70313D7219C08` |

The installer SHA-256 and byte count recomputed from the USB copy are identical to the accepted local artifact
(`49,568,551` bytes). The USB was flushed with `Write-VolumeCache` and ejected with the supported Windows shell verb; it is
no longer accessible. The detailed record is `snapshots/final_pilot/usb-handoff.json`.

**Verdict: READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT.**

The pilot is limited to the tested deterministic/native workflow and the isolated synthetic acceptance evidence. It is
not a signed general release, does not add OCR coverage, and does not claim new real-project engineering coverage beyond
the recorded baseline.
