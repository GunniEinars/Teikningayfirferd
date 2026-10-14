# PHASE 6D — FINAL ADVERSARIAL REVIEW REPORT

Scope: an independent review of the Phase 6D implementation and closeout, plus
the smallest correction required so the owner can run a practical end-to-end
test. Evidence classes: **PROVEN** (code/runtime/artifact), **VERIFIED**
(paths actually exercised), **NOT VERIFIED**, **LIMITATIONS**.

Consequence of this review: one real, reproducced defect was corrected; a new
developer release **0.5.10** was built, installed and upgrade-verified.

---

## 1. DeepSeek structured-response reliability — DEFECT FOUND & FIXED (HIGH)

**Finding.** Useful, complete model readings were being discarded by an
over-brittle JSON parser, exactly the "provider-generated surrounding text /
multiple JSON fragments" case in the mission.

**Reproduction (installed 0.5.9 engine, run `vis-20261012-110445-678ee152`).**
Two vision tasks failed:

| Task | Kind | Error |
|---|---|---|
| 5 | `tile` | `SchemaError: invalid JSON: JSONDecodeError: Extra data: line 1 column 683 (char 682)` |
| 32 | `region_discovery` | `SchemaError: invalid JSON: JSONDecodeError: Extra data: line 1 column 480 (char 479)` |

The retained raw responses (`visual_model_responses.raw_response`, response ids
5 and 33) are **complete, valid readings**: a single object that the model closed
early with a spurious extra top-level `}` and then continued with its remaining
keys (`{"sheet_summary":{…}},"markers":[…],"observations":[…],…}`).

**Root cause.** `extract_json` (`bim_review_engine/bim_engine/visual_schema.py`,
previously lines 587-610) only tried `json.loads(whole)` and the
`first { … last }` slice. Both raise `Extra data` for this shape, so the whole
response (9 observations + 3 regions, resp. 5 + 2) was thrown away and the task
marked failed — coverage reported `full=1/partial=1`.

**Correction (IMPLEMENTED, smallest coherent change).**
- `visual_schema.py:587` `_recover_fragmented_object` — a *conservative*
  deterministic recovery: `raw_decode` the first JSON value, then merge the
  leftover `,"key": value …}` body. It refuses (returns `None`, leaving the
  strict `SchemaError`) when the leftover does not parse as an object body or
  repeats a top-level key, so two distinct documents / trailing prose / ambiguous
  payloads are never silently merged.
- `visual_schema.py:641` `extract_json_detailed` reports the method
  (`whole`/`slice`/`recovered`); `extract_json` (line 683) delegates.
- `visual_controller.py:998,1013` records a non-silent `visual_json_recovered`
  audit event when a recovery occurred. The parser does **not** mutate
  `response.text`, so the original malformed bytes remain retained in
  `visual_model_responses.raw_response` (provenance preserved).

**Verification.**
- Offline, against the exact stored payloads: both now parse → `recovered`, all
  keys/siblings present (9+3, 5+2). Ambiguous payloads still raise `SchemaError`.
- New regression suite `bim_review_engine/tests/test_phase6d_json_recovery.py`
  (8 tests, includes a controller-level test asserting the recovered discovery
  response persists every observation and emits the audit event).
- **Installed engine, deterministic, no DeepSeek call:** the frozen
  `bim_bridge.exe` bundled in 0.5.10, driven through its dev scripted-fixture mode
  with the malformed payload, produced `status=completed`, `task_states={completed:12}`,
  6 `RECOVERY-PROBE` observations and 6 `visual_json_recovered` audit events
  (previously these tasks failed with `Extra data`).

**Tokenizer / truncation / headroom (checked, no change needed).**
- Truncation is handled explicitly before parsing: `finish_reason=length` →
  `NotVisualizableError` + bounded salvage (`visual_controller.py:986-995`,
  `_salvage_truncated_response:1398`).
- Per-task output budgets are adequate and reasoning-aware:
  `DEFAULT_MAX_OUTPUT_TOKENS=12288`, `OUTPUT_TOKENS_BY_TASK`
  (`constants.py:455-464`), `resolve_max_output_tokens` (`vision.py:118`). The
  installed live run's `finish_reason` was `stop` for the failing tasks — the
  failures were malformed formatting, not truncation.

**Finding (LIMITATION, not fixed): no bounded retry of non-empty invalid JSON.**
The provider only retries *empty* content (`vision.py:977-981`); the installed
bridge sets `max_retries=provider_retries or 0` (`desktop/bridge/bim_bridge.py:1194`)
→ 0. Per-task `visual_tasks.max_attempts=2` is persisted but never enforced, and
`run()` selects only *pending* tasks, so a failed task is not automatically
retried. The deterministic recovery removes the observed failure class; a
bounded provider retry was deliberately not added (it would add paid calls and
change resume semantics). Recommended follow-up, out of this correction's scope.

**Finding (LOW): diagnostic gap.** `visual_model_responses.parsed_ok` is always
recorded `False`: the row is written before parsing
(`visual_controller.py:948` passes `False`) and never updated on success. The raw
text is still retained in the same row, so diagnosis is possible; not fixed
(would alter the response-row contract).

## 2. Complete visual coverage — cause identified (PROVEN)

The 0.5.9 live partial coverage (`full=1/partial=1`, `completed:30/failed:2`) was
caused by **provider-output validation rejection** (the `Extra data` malformation
above), not by unreadable source material, missing evidence, exhausted
follow-ups, or unprocessed eligible tasks. The engine behaved honestly: it kept
salvaged observations, marked the tasks failed, ran further bounded follow-up
inspection, and reported the page `partial`.

- Task de-duplication / resume: `run()` selects only pending tasks and
  `_execute_task` skips a response whose `request_fingerprint` already has a
  successful row (`visual_controller.py:927-934`), so resume/follow-up never
  re-sends successfully completed tasks (VERIFIED by live behaviour and the
  existing resume tests).
- With the correction, the observed failure is recovered deterministically, so
  those tasks now complete; genuinely malformed responses still fail closed and
  are reported honestly as partial.
- Honest parent-job status is backend-enforced: `classify_visual_incomplete`
  (`desktop/src-tauri/src/jobs.rs:440`) treats any failed/skipped/pending task or
  any page without full coverage as `Lokið að hluta`; frontend mirrors it
  (`desktop/src/views/verkefni.ts:645-658`).

## 3. Real model→deterministic comparison — confirmed (PROVEN)

- Model-derived structured observations are persisted independently
  (`visual_comparisons.source_observation_id` / `target_observation_id` point at
  distinct rows), so a repeated model statement is never its own verification.
- Required outcomes proven by the production controller in
  `tests/test_phase6d_comparison_acceptance.py`: contradiction → `different_comparable`;
  equivalent units `2 m` vs `2000 mm` → `equal_comparable`; non-comparable
  elements → `not_comparable`; the cross-sheet relationship resolved by `detect`.
- Live evidence: `data/phase6d/evidence/live_comparison_20261012-104227.json`
  (model read `BITI 7 / 300 mm` and `/350 mm`, `SOJL A / 2 m` vs `/2000 mm`) and
  the installed-engine run (`vis-20261012-110445-678ee152`): both comparisons
  `numeric_measurement` → `different_comparable`,
  `model_verdict_agrees_with_evidence`. Model findings are labelled
  `trust_level=machine_inference_not_human_confirmed` — never presented as
  measured source evidence.
- **Finding (LOW, report accuracy):** `PHASE6D_CLOSEOUT_REPORT.md` §D states both
  live comparisons were `model_verdict_agrees_with_evidence`; the dev-tool
  evidence file `live_comparison_20261012-104227.json` in fact shows the reverse
  direction pair as `model_verdict_conflicts_with_evidence` (the model was
  internally inconsistent; the engine flagged it honestly). The authoritative
  installed-engine run does have both agreeing.

## 4. Installed-app credential handling (PROVEN)

- Precedence is **stored > environment > none** (`credentials.rs:65`,
  `CredentialStore::resolve:220`). Stored is user-scoped DPAPI bound to
  app-entropy `is.bimreview.teikningar.deepseek.credential.v1`.
- On this PC: the installed store
  `%LOCALAPPDATA%\Teikningayfirferd\credentials\deepseek_api_key.dpapi` is
  **absent** (directory exists, empty); a user-level `DEEPSEEK_API_KEY` is set
  (35 chars). Therefore the installed app resolves `CredentialSource::Env` and
  **needs no re-entry**.
- The installed store mechanism (write → read → use) is proven by the production
  Rust tests `credentials::tests::store_save_load_delete_roundtrip` and
  `dpapi_roundtrip_and_wrong_blob_fails` (both pass, 56/56 Rust tests). Writing a
  key into the installed store is a one-click owner action
  (**Stillingar → AI-þjónusta → DeepSeek API-lykill → Vista lykil**) if the owner
  wants independence from the environment variable.
- No secret was exposed, logged, copied or migrated: the value is never printed
  (`SecretString` Debug redacts; `redact`/`redact_secret` strip `sk-…`/Bearer);
  the DPAPI blob was byte-for-byte preserved by the upgrade
  (`00000000…0000`).
- Distinction: the **currently functional** key is the *user environment
  variable* (`DEEPSEEK_API_KEY`); an **app-stored** key would be a DPAPI blob in
  the installed root that wins over the environment. Only the former exists today.

## 5. Installed GUI acceptance (honest classification) — NOT VERIFIED (manual)

The release build disables the WebView2 remote-debugging hook, so CDP is
unavailable and **mouse-driven GUI acceptance was not performed**. IPC/engine
tests are **not** mouse-driven GUI acceptance. The following remain manual owner
steps, with exact Icelandic labels:

1. **Uppsetning:** Start-valmynd → **Teikningayfirferð** opens
   `Teikningayfirferð — Yfirferð teikninga`. Verify **Stillingar** →
   **Kerfisupplýsingar** → **Útgáfa forrits** = `0.5.10`, **Vél innlesanleg** = „Í lagi“.
2. **Lykill:** **Stillingar** → **AI-þjónusta** → **Prófa tengingu**; expect
   **Uppruni lykils** = „Umhverfisbreyta (þróun)“ and **Tengingarstaða** = „Tenging virk“.
   Optional: paste key → **Vista lykil** → **Prófa tengingu** (now „Vistaður lykill“).
3. **Verkefni:** **Verkefni** → **Nýtt verkefni** → native **Veldu teikningamöppu**
   (Windows folder picker) → **Stofna með AI** / **Stofna handvirkt** →
   **Yfirfarðu og staðfestu** → **Stofna verkefni**.
4. **Heimild:** in the analysis card, **Heimild fyrir utanaðkomandi vinnslu** →
   **Veita heimild fyrir þessu verkefni**.
5. **Greining:** choose **Heildargreining** → **Hefja heildargreiningu**; watch
   **Framvinda greiningar** (Lestur og greining, Venslagreining,
   Ákvörðunarbundin greining, Myndgreining).
6. **Stöðva/halda áfram:** **Stöðva greiningu**, then **Halda greiningu áfram**.
7. **Niðurstöður / yfirferð:** **Niðurstöður** → open a finding in
   **Teikningayfirferð** → **Staðfesta** / **Hafna** / **Frekari rannsókn** /
   **Leyst** → **Vista yfirferð**.
8. **PDF:** **Yfirferðarskýrsla** → **Umfang skýrslu** → **Búa til yfirferðarskýrslu**
   (native save dialog) → **Opna skýrslu**.

Expected honest states: **Greiningu lokið** (all pages fully covered) or
**Greiningu lokið að hluta** (some page/task unresolved); **Stöðvað**; **Villa**.

## 6. Installer separation — the three contracts

1. **Source development environment** — `%USERPROFILE%\.teikningayfirferd`
   (portable root). `paths.rs:38,55`. The installed build never imports it.
2. **Installed developer application** — versioned NSIS `currentUser`
   `.exe`; install dir `%LOCALAPPDATA%\Teikningayfirferð`, data root
   `%LOCALAPPDATA%\Teikningayfirferd` (`paths.rs:48,163-184`). This review
   delivered **0.5.10**. `webviewInstallMode: skip`, `installMode: currentUser`
   (`desktop/src-tauri/tauri.installer.conf.json`).
3. **Future independent USER release** — **PARTIAL; not built (as instructed).**
   Already implemented: the pipeline (`build_release.ps1 -Mode installed`)
   produces a self-contained, non-admin, engine-bundled NSIS installer (frozen
   onedir `engine/` => no Python/PyMuPDF/Rust/Node needed on the target).
   Still missing: (a) a distinct **USER identity/data-root/channel** (today a
   USER install would share `%LOCALAPPDATA%\Teikningayfirferd` with the DEV
   install on the same profile; isolation currently relies on separate Windows
   profiles + per-user DPAPI); (b) `webviewInstallMode` should become
   `downloadBootstrapper` for non-admin machines; (c) a **clean-machine,
   non-admin test** — not performed, so **no clean-machine readiness is claimed**.

---

## Release delivered and verified

| Item | Value |
|---|---|
| Artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.10-x64.exe` |
| Size | 26,822,648 bytes |
| Installer SHA-256 | `1E3F84B35FFE25AC5869232F17B9D78DB4FC11CCDC4C5697DE30F2C548319F45` |
| Main exe SHA-256 | `676B79CBFDA7D49B61C7EDB5B706717EB410003E93EC20111FE1BEDEBB67484C` |
| Engine `bim_bridge.exe` SHA-256 | `99740622124955258947B8DF70A607AA00B4BD5ABA298DFA7535AF7DA5878433` |
| Manifest | `dist/phase6c/release/build-manifest-0.5.10.json` |

**Real upgrade 0.5.9 → 0.5.10 on this workstation (VERIFIED):**
ARP shows a single `Teikningayfirferð 0.5.10`. Installed exe SHA == manifest
main exe; installed `engine/bim_bridge.exe` SHA == manifest engine SHA.
**Preserved byte-for-byte:** installed `projects.json`
(`00000000…0000`), portable `projects.json` (`00000000…0000`), portable DPAPI
blob (`00000000…0000`). Start-menu shortcut present. Installers 0.5.0–0.5.9
untouched.

## Regression

| Suite | Result |
|---|---|
| Python engine (`python -m pytest -q`) | **741 passed, 3 skipped** (was 733+3; +8 new recovery tests) |
| Rust (`cargo test --features custom-protocol,installed`, `x86_64-pc-windows-gnu`) | **53 lib + 3 integration = 56 passed, 0 failed** |
| TypeScript (`tsc --noEmit`) | exit 0 |
| Frontend/Vite + Tauri(GNU) + NSIS build | OK |

## Deliberate frozen-baseline refresh (transparency)

The corrected parser lives in `visual_schema.py` / `visual_controller.py`, which
are listed in `snapshots/phase5h/phase5h-baseline-manifest.json`
`phase5h_changed_code_hashes`. That registry is a *change-tracking* index; the
immutable Phase 5F/5G evaluation artifacts and the 11/16 result remain
byte-for-byte unchanged. The two code-hash entries and the referencing
`snapshots/phase5i/phase5i-integrity.json` hash were updated deliberately, with a
`code_registry_rebaselined` note in the manifest recording the reason. The guard
tests (`test_phase5i_frozen_artifacts.py`, `test_phase5j_runner.py`,
`test_phase5j1_corrections.py`) all pass.

## Remaining limitations (NOT VERIFIED / LIMITATIONS)

1. GUI click-through (folder picker, stop/resume, native PDF save) is a manual
   step (§5) — no CDP in release builds.
2. No bounded retry of non-empty invalid JSON; `max_attempts` is recorded but
   unused (§1).
3. `visual_model_responses.parsed_ok` is always `0` (§1).
4. One representative compatible pair per cross-sheet `cross_compare` task
   (recall, not correctness — unchanged from the closeout).
5. A production-scale run over a large real set was not executed.
6. USER installer is PARTIAL (§6); no clean-machine test.
7. The installer is unsigned (verify §Release SHA-256).

```
PHASE 6D FINAL REVIEW — ONE REAL DEFECT FOUND AND FIXED; INSTALLED 0.5.10 READY FOR OWNER TESTING
```
