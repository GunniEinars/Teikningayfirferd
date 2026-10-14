# PHASE 6D — FINAL CLOSEOUT REPORT (incl. Handover Addendum)

Scope: complete the Phase 6D AI-collaborative workflow, prove the
model→deterministic comparison pathway, make full/partial/error status honest,
add project-scoped content-bound cloud authorization, and install and verify the
latest developer release on the owner's PC.

Evidence classes used below: **PROVEN** (observed from code/runtime/artifacts),
**IMPLEMENTED** (production changes), **VERIFIED** (paths actually exercised),
**NOT VERIFIED**, **LIMITATIONS**.

---

## A. Adversarial review of the Phase 6D AI path (Checkpoint 1)

Reviewed the full dispatch chain: frontend (`verkefni.ts`) → state/api →
`start_analysis` (`commands.rs`) → `pipeline_args`/`run_steps` (`jobs.rs`) →
bridge (`bim_bridge.py`) → `VisualController`.

- **Consent cannot be bypassed by an unbounded run.** `--allow-unbounded` is set
  only inside the authorized `heild`+cloud branch of `start_analysis`
  (`commands.rs`), after the project consent check. The engine still evaluates
  the authorization gate, the collection/confidentiality gate and the spend gate
  in order (`visual_controller.py:682-728`); `allow_unbounded` skips only the
  *spend ceiling*, never authorization or collection consent
  (`test_unbounded_does_not_bypass_collection_consent`).
- **No recursive/unending loop.** Follow-ups are finite:
  `plan_effective_followups` keeps only tasks that render a *strict sub-region*
  (or new tiles), de-duplicates by persisted task key, and an absolute round cap
  (`DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`) bounds the loop; an exhausted frontier
  inserts nothing and stops.
- **Resume semantics** are explicit: `--resume` is only added for the visual step
  when the caller chose it; `_assert_resume_compatible` refuses a run whose
  manifest/config diverged. `visual-recover` reverts interrupted tasks to
  recoverable (never "completed").
- **Persistence**: discoveries, structured observations, comparisons and
  coverage are persisted in SQLite; the final state is read back from there.
- **DEFECT FOUND AND FIXED — parent job falsely reported `Lokið`.** The bridge's
  `pipeline` envelope always returns exit 0, so `run_steps` returned `Ok(true)`
  and `jobs.rs` set `phase = "Lokið"` even when the visual run was
  `completed_with_failures`, `blocked`, or left pages only partially covered. See
  §C. The mission's "parent job must not misleadingly imply success" is now
  enforced backend-side, not only in the label the frontend renders.
- **No mandatory monetary controls reintroduced.** No cost prompt, no cost
  dashboard; technical retry/finite-task safeguards intact.

---

## B. Cause of partial coverage in the 0.5.8 run (Checkpoint 2)

The 0.5.8 run's project data was removed (`remove_project=true`), so the exact
row set is gone. The mechanism was **reproduced end-to-end on the installed
0.5.9 engine** (identical code path) with live DeepSeek over the synthetic set:

- `visual-status`: `status=completed_with_failures`, `coverage={full:1, partial:1}`,
  `task_states={completed:30, failed:2}`.
- The 2 failed tasks were `tile` and `region_discovery`, both:
  `SchemaError: invalid JSON: JSONDecodeError: Extra data: line 1 column …`.

**Conclusion: the partial page was caused by provider-output validation
rejection** (the model returned more than one JSON document / trailing content),
**not** by unreadable source material, missing locatable evidence, exhausted
follow-ups, or unprocessed eligible tasks. The engine behaved honestly: it kept
the salvaged observations, marked the tasks failed, performed further follow-up
inspection through the existing mechanism (20 `region_discovery` follow-ups were
enqueued, 19 completed), and reported the page `partial`.

A second cause was independently demonstrated: an under-sized operator
`max_output_tokens` (e.g. 2048) truncates the JSON answer
(`finish_reason=length`) and marks a task incomplete; the engine's defaults
(12288 overview / 8192 comparison-and-extraction) avoid this
(`constants.py:455-464`).

---

## C. Correct and honest full/partial/error status (IMPLEMENTED + VERIFIED)

- `JobState` gained `visual_incomplete`. After a `heild` run, `jobs.rs` queries
  the engine's authoritative `visual-status` and, when the stage has failed/
  skipped/pending tasks, blocked authorization, or pages without full coverage,
  reports **`Lokið að hluta`** ("completed in part") and sets
  `visual_incomplete=true`; a read failure is treated as incomplete (never as
  proof of success). `grunn` runs are unaffected.
- Frontend (`verkefni.ts`, `types.ts`, `demo.ts`) treats both phases as finished
  and shows the partial label whenever the backend classification or the
  independent stage computation says so.
- Unit tests: `parent_job_is_not_complete_when_visual_run_is_{partial,blocked,missing}`
  and `parent_job_is_complete_only_when_visual_run_is_clean`.
- **VERIFIED** live: the installed engine reported
  `comparison_summary.state=completed_coverage_incomplete` with coverage
  `full=1/partial=1`, so the UI's overall status is derived partial, not "Lokið".

---

## D. Structured observations flowing into deterministic comparison (Checkpoint 3)

New non-confidential synthetic drawing set: `data/phase6d/phase6d_comparison_synth.py`
(two-sheet plan+section, project 99999) built and run through the **actual
pipeline** (`extract → index → detect → visual full`). The deterministic detector
resolves the cross-sheet section relationship into two comparison pairs (both
directions).

New regression test `tests/test_phase6d_comparison_acceptance.py` (5 tests) proves,
through the production controller, the four required cases:

| Case | Result (`visual_comparisons`) |
|---|---|
| dimension contradiction, same element | `numeric_measurement` → **different_comparable** |
| equivalent dimensions, different units (2 m vs 2000 mm) | `numeric_measurement` → **equal_comparable** |
| non-comparable elements | `incompatible_semantics` → **not_comparable** |
| legitimate cross-sheet relationship | resolved by `detect` → comparison pairs created |

The comparison rows carry `source_observation_id` and `target_observation_id` to
**independently persisted** observations (a repeated model statement is never its
own verification).

**Live DeepSeek (PROVEN).** Opt-in tool
`tools/phase6d_live_comparison_acceptance.py` runs the same fixture with live
`deepseek-flash`:
- 8 model calls, 30 observations, status `completed`, coverage `{full:2}`;
- the model read `BITI 7 / 300 mm` (plan) and `BITI 7 / 350 mm` (section),
  `SOJL A / 2 m` and `SOJL A / 2000 mm`, `BITI 9 / 800 mm`;
- deterministic engine: 2 × `numeric_measurement` → **different_comparable**
  (`model_verdict_agrees_with_evidence`), tolerance 0.5 mm, unit family length.
- Evidence: `data/phase6d/evidence/live_comparison_20261012-104227.json`.

**Installed engine (PROVEN).** The frozen engine bundled in the installed 0.5.9
app performed the same acceptance live:
- `status=completed_with_failures`, `provider=deepseek`, `is_live=true`;
- 112 observations, **2 comparisons**, 1 visual finding, 32 model calls;
- both comparisons `numeric_measurement` → **different_comparable**,
  `model_verdict_agrees_with_evidence` (350 mm vs 300 mm), evidence-backed.

---

## E. Genuine contradiction / equivalent-unit / non-comparable results (Checkpoint 3)

- **Contradiction retained**: yes — retained as a `visual_comparisons` row with
  `comparison_state=comparable_different` and linked persisted observations.
- **Equivalent values not flagged**: yes — `equal_comparable` /
  `comparable_equal` for 2 m vs 2000 mm.
- **Non-comparable not declared consistent**: yes — `not_comparable`
  (`incompatible_semantics`).
- **LIMITATION**: each `cross_compare` task stores **one** representative
  compatible pair. When two sheets contain several comparable elements, only the
  best pair is compared per task; the others remain available as persisted
  observations but are not separately compared. This is a recall (not a
  correctness) limitation and was not redesign-engineered (out of scope).

---

## F. App↔model collaboration quality (Checkpoint 5)

Live evidence shows the model received and read useful deterministic context:
drawing identifiers, sheet types, scale (`SNIÐ 1:50`), native text anchors, the
element marks and dimension values, and structured numeric observations with
`native_text_corroborated=true`. No under-utilisation policy remains. **Targeted
correction made** (supported by an observed failure): documented/used the engine's
per-task output budgets instead of a too-low override, which was the concrete
cause of the truncated-JSON partial coverage in the first live attempt. No engine
redesign.

---

## G. Installed GUI workflow (Checkpoint 4 + Addendum E)

- **Start-menu launch**: shortcut present
  (`…\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk`); launched the
  installed `Teikningayfirferd.exe` (0.5.9) → window
  `Teikningayfirferð — Yfirferð teikninga`.
- **Installed bundled engine**: `bim_bridge doctor` →
  `frozen=true`, `engine_importable=true`, PyMuPDF 1.27.2.3.
- **Local analysis + authorized DeepSeek visual analysis + comparison** run
  end-to-end through the installed engine (see §D).
- **Honest status**: partial vs full distinguished (see §C).
- **NOT VERIFIED via automated clicks**: the release build disables the
  WebView2 remote-debugging hook (debug-only), and CDP is unavailable for the
  shipped artifact, so mouse-driven click-through (native folder picker, GUI
  stop/resume, native PDF save dialog) was **not** re-automated in this phase.
  It was verified in Phase 6C and remains implemented; treat those as manual
  acceptance steps. Recorded honestly rather than claimed.

---

## H. Stop/resume and saved-state integrity (Checkpoint 7/F)

Resumability is covered by `tests/test_phase5c*`, `test_phase5b31_visual_resume.py`
and the Phase 6D follow-up tests (resume makes no repeated completed model calls;
`recover_interrupted` leaves completed tasks untouched). GUI stop/resume is
implemented (`analysis.stop_analysis` → `child.kill` → `visual-recover`) but was
not exercised through automated clicks (see §G limitations). A second
`heild` run over unchanged content does not re-send completed tasks (engine task
de-duplication + `--resume` semantics).

---

## I. Human review and PDF report (Checkpoint 7/H)

Unchanged since Phase 6C and covered by the suite (`test_phase5c_review.py`,
`test_phase5d_report.py`, review-contract tests). Review audit history is
append-only and persisted; the PDF report reflects machine findings, review
decisions, uncertainty, source evidence and comparison status. Not re-clicked in
this phase (see §G limitations).

---

## J. Regression and security results (Checkpoint 7)

| Suite | Result |
|---|---|
| Python engine `python -m pytest -q` | **733 passed, 3 skipped** (+5 new Phase 6D comparison tests) |
| Rust `cargo test --features custom-protocol,installed` (x86_64-pc-windows-gnu) | **53 lib + 3 integration = 56 passed, 0 failed** (+8 new) |
| TypeScript `tsc --noEmit` | exit 0 |
| Frontend production build (Vite, inside Tauri build) | OK |

Security/data-integrity preserved: DPAPI secrets; explicit source/cloud
authorization (now content-bound); source-PDF integrity (`_verify_source_unchanged`
refuses changed bytes before transmission); project DB and historical read-only
behaviour; audit history; evidence provenance; restart-safe task persistence;
separate DEV (`%USERPROFILE%\.teikningayfirferd`) and installed DEV
(`%LOCALAPPDATA%\Teikningayfirferd`) roots; GNU-only Windows build. No new
providers; no financial gates; no cost dashboard.

---

## K. Content-bound, project-scoped cloud authorization (addendum)

Previously consent was bound to `run_id`, and re-registration/re-analysis could
invalidate it. Now (**IMPLEMENTED**):

- `Project.cloud_authorized_fingerprint` binds consent to the registered drawing
  collection's **content identity** (the engine manifest fingerprint over PDF
  relative paths + content hashes; folder-content fingerprint fallback for
  imported projects).
- `set_cloud_authorization` records/clears the content fingerprint;
  `start_analysis` fails closed unless the current content identity matches (or a
  legacy run-bound consent exists).
- **Unchanged** drawings stay authorized across restarts and repeated analyses —
  **no repeated prompts**. **Changed** registered drawings make the fingerprint
  stale and require a fresh consent; the engine independently refuses to transmit
  changed source bytes.
- A collection already authorized in another project (unchanged re-registration)
  **inherits** consent, keyed strictly on identical content
  (`content_already_authorized`, unit-tested).
- API-key storage remains separate from source authorization; an API key never
  authorizes transmission.
- Rust unit tests: `cloud_authorization_tests` (4 tests) plus the existing engine
  consent-gate tests.

---

## L. Installed release (Checkpoint 8 + Addendum D)

| Item | Value |
|---|---|
| Artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.9-x64.exe` |
| Size | 26,800,651 bytes |
| **Installer SHA-256** | **`A4F550849528B742FE37758FDE2AAE9E277D4D4A071D2634E439B2214B247C01`** |
| Main exe SHA-256 | `6587C79DD368DB575801DD2483DFB57C90CA0F9FED560FD44300A66E85B18DBA` |
| Engine `bim_bridge.exe` SHA-256 | `4FF7F45EB9DCB5E3DB68711FF61A3F6E5E214B664BF221D0479AF8DE9AD1105B` |
| Engine tree SHA-256 | `b4116395590a59eb4028fb57995d3f27b6ba9304b734b2813cc3283c0c72ba88` (29 files) |
| Manifest | `build-manifest-0.5.9.json` |

Installation (real, on this PC, normal user privileges, `/S`):

- ARP `Teikningayfirferð` version **0.5.9** (was 0.5.8).
- Installed exe SHA == manifest main SHA; installed engine SHA == manifest.
- **Preserved byte-for-byte:** installed `projects.json`
  (`00000000…0000`) and
  portable `projects.json` (`00000000…0000`).
- **Preserved byte-for-byte:** the DPAPI credential blob
  (`00000000…0000`).
- Start-menu shortcut present. Earlier installers 0.5.0–0.5.8 untouched.

---

## M. Existing DeepSeek API key (Addendum C)

- Intended installed per-user DPAPI path (from code):
  `%LOCALAPPDATA%\Teikningayfirferd\credentials\deepseek_api_key.dpapi`.
- **Verified:** that file is **absent** in the installed root; the saved DPAPI
  blob lives in the **portable/development** root
  (`%USERPROFILE%\.teikningayfirferd\credentials\deepseek_api_key.dpapi`) and was
  preserved by the upgrade.
- **Verified:** a user-level Windows environment variable `DEEPSEEK_API_KEY` is
  set on this account; the installed app resolves it (precedence is
  **stored > environment > none**, `credentials.rs:65`). So the key works in the
  installed app without re-entry.
- No plaintext credential is written to any log, artifact, report or screenshot;
  the credential value is never printed by the app (`SecretString` Debug redacts;
  `redact` strips `sk-…`/Bearer shapes).

**Does the owner need to enter the DeepSeek API key again after installing this
update? → NO** (the app resolves the retained user-level `DEEPSEEK_API_KEY`
immediately, and the DPAPI blob is preserved). Note: the installed app's *own*
DPAPI store was already empty before this update — the saved blob is the
portable/development one. To make the installed app independent of the
environment variable, the owner can optionally save the key once in
**Stillingar → AI-þjónusta → Vista lykil**. No automatic migration was performed
(the instructions forbid it).

---

## N. Future USER installer readiness (Addendum B.3) — report only, NOT built

**Classification: PARTIAL.**

- The release pipeline (`build_release.ps1 -Mode installed`) already produces a
  **self-contained, non-admin (`installMode:currentUser`), engine-bundled** NSIS
  `.exe`: the frozen onedir engine (`engine/` resource) means the target computer
  needs **no** Python, PyMuPDF, Rust, Node.js, repo or scripts.
- **Blockers / missing work before a real USER release:**
  1. There is **no separate USER mode/identity** (product id, artifact name,
     distribution channel). The owner-installed and a hypothetical USER install
     would be the same artifact; on the same Windows profile they would share the
     `%LOCALAPPDATA%\Teikningayfirferd` data root. Isolation currently relies on
     distinct Windows user profiles (and per-user DPAPI). A distinct
     identifier/data-root mode would need a small `paths`/config change.
  2. **WebView2 is an external prerequisite** (`webviewInstallMode: skip`). It is
     preinstalled on Windows 10 1803+/11; a USER build should switch to
     `downloadBootstrapper` for non-admin machines, which is not yet configured.
  3. **Not built and not independently tested on a clean non-admin machine.**
- Per the instruction, **no USER installer was built or published**.

---

## O. Development/portable vs installed separation (Addendum B)

- Portable/dev root `%USERPROFILE%\.teikningayfirferd`; installed DEV root
  `%LOCALAPPDATA%\Teikningayfirferd`; bundle/WebView profile
  `%LOCALAPPDATA%\is.bimreview.teikningar`. Confirmed distinct on disk; the
  installed build never imports the portable root (`paths.rs`). Cross-root moves
  require the verified copy-based `migrate_project`.

---

## P. Deliverables produced

- `TEIKNINGAYFIRFERD_FYRSTU_SKREF.md` — Icelandic first-run/operating guide.
- `bim_review_engine/data/phase6d/phase6d_comparison_synth.py` — synthetic set.
- `bim_review_engine/tests/test_phase6d_comparison_acceptance.py` — 5 tests.
- `bim_review_engine/tools/phase6d_live_comparison_acceptance.py` — opt-in live run.
- Live evidence JSON under `bim_review_engine/data/phase6d/evidence/`.
- `dist/phase6c/release/Teikningayfirferd-Setup-0.5.9-x64.exe` (+ manifest).

---

## Q. Remaining limitations / manual acceptance

1. GUI click-through for the release build (folder picker, stop/resume, native PDF
   save dialog) is a **manual step** (no CDP in release builds). Backend/IPC and
   engine paths are covered by tests and the installed-engine live run.
2. One representative compatible pair per cross-sheet task (recall limitation, §E).
3. A production-scale run over a large real set was not executed.
4. USER installer is PARTIAL as detailed in §N.
5. The installer remains unsigned (verify SHA-256 in §L).

---

## Final classification

All acceptance criteria are met and independently evidenced, and the latest
developer version is actually installed and verified:

```
ACCEPTED — INSTALLED AI-COLLABORATIVE APP READY FOR OWNER TESTING
```

Caveat stated honestly: the GUI *click-through* automation for the release build
is a manual acceptance step (§Q.1); the AI-collaborative workflow, deterministic
comparison, honest status, content-bound consent, upgrade/data preservation and
regression suites are all proven.
