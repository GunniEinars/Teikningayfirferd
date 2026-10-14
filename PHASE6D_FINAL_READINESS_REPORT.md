# PHASE 6D — FINAL 116-PDF BULK-TEST READINESS (REV 0.5.12)

This revision resolves all six findings of the independent `/review` of the
uncommitted changes, re-verifies everything, and installs the resulting DEV
release as **0.5.12**. Evidence classes: PROVEN / IMPLEMENTED / VERIFIED /
NOT VERIFIED / LIMITATIONS.

---

## 1. Structured-response reliability (before this review)

- Bounded per-task retry for a non-empty non-JSON provider response, budget from
  `visual_tasks.max_attempts` (default 2, hard cap 3); every attempt re-validated
  and its raw response + a `visual_format_retry` audit event preserved; truncation
  not retried; transport failures handled by the provider.
- `visual_model_responses.parsed_ok` honestly records success/failure; a
  successful row is marked only after its reading is stored.
- Duplicate-call probe requires `ok=1 AND parsed_ok=1`.
- Bridge `--provider-retries` unset resolves to the provider default (DeepSeek 2);
  explicit `0` honoured.

## 2. Review findings resolved

**Finding 1 — cloud-consent boundary (commands.rs, registry.rs).** Replaced the
`content_bound || legacy_run_bound` check (which reduced to `cloud_authorized`
because `run_id` is immutable) with a backend-computed state:
`consent_state(project)` → `Authorized` only when a stored fingerprint is
non-empty and equals the current content identity; `Required` when not
authorized; `Stale` otherwise (changed content, or a legacy record with no
content identity). A matching `run_id` can never override a mismatching
fingerprint. Legacy records are not silently honored — they require one-time
re-authorization. `set_cloud_authorization` refuses to record an empty
fingerprint and clears both run+fingerprint on revoke. `start_analysis`
(heild+cloud) fails closed on `Stale`/`Required`. PROVEN by 6 new Rust tests
(unchanged / changed+added / legacy / revoked / empty-identity / restart
persistence) and the existing engine source-integrity verification is preserved.

**Finding 2 — backend-authoritative consent (registry.rs, commands.rs,
types.ts, verkefni.ts).** `Project.cloud_consent` is computed by the backend and
attached to every project returned to the GUI; it is transient and stripped by
`Registry::save`. The GUI renders `authorized` / `required` / `stale` directly and
no longer re-derives fingerprint equality. Normal flow is unchanged: authorize a
collection once, then run freely on unchanged authorized content — no per-request
prompts.

**Finding 3 — installer publication integrity (build_release.ps1,
desktop/packaging/release_publish.ps1).** Publication now writes a pending journal
(`.publish-<version>.json`) before the first move and clears it after the second;
step 2 resolves an interrupted publication before the duplicate pre-checks.
A completed pair is immutable; a repairable interruption is completed; an
unrepairable one is cleaned so the version is not permanently blocked; a
mismatching pair throws rather than being overwritten. `release_publish.ps1` also
verifies the present artifact hash in the repair branch. PROVEN by
`release_publish.tests.ps1` (6 scenarios: none/repaired/completed/cleaned/
mismatch-throws/corrupt-artifact-throws).

**Finding 4 — explicit retry ceiling (visual_controller.py).** `run()` forwards
`budget` to `_process_task`/`_execute_task`; before each additional attempt
`_retry_budget_exceeded` re-checks a conservative one-call estimate against actual
spend. With an explicit ceiling the retry is suppressed and the task fails
honestly (`visual_format_retry_budget_limited`); with no ceiling (the default
owner flow) retries always run. PROVEN by `test_explicit_budget_suppresses_additional_retry`
and the existing success-after-retry test.

**Finding 5 — duplicate follow-up planning (visual_planning.py, bim_bridge.py).**
`plan_effective_followups(stats=…)` reports the candidate count it already
computed; `_run_visual_followups` performs one planner pass per round. PROVEN by
`test_plan_effective_followups_reports_candidate_count`; other callers unchanged.

**Finding 6 — registry hash traceability (snapshots/).** The Phase 5H manifest now
records `superseded_hashes` + `replacement_hashes` with a pointer to
`snapshots/phase6d/code-registry-history.json`, which lists every transition
(file, old hash, new hash, version, reason, manifest-hash transitions) and
documents the Phase 5I code map as an archival snapshot. Frozen Phase 5F/5G
artifacts and the 11/16 result are untouched.

**Follow-up re-review** found two further defects, both fixed: the publication
repair branch did not verify the present artifact (fixed + scenario F), and the
Phase 5I `benchmark.py` map is archival and now documented as such (not silently
stale).

## 3. Installer environment separation

SOURCE DEV (this worktree) / INSTALLED DEV (owner's Windows app, versioned `.exe`)
/ USER (future, separately identified, isolated data root + user-entered
credentials). The USER installer was **not** built. Remaining USER gaps: separate
app identity and data root, WebView2 `webviewInstallMode`, clean-machine
acceptance — still PARTIAL.

## 4. Regression (after all corrections)

| Suite | Result |
|---|---|
| Python engine `python -m pytest -q` | **754 passed, 3 skipped** |
| Rust `cargo test --target x86_64-pc-windows-gnu --features custom-protocol,installed` | **59 lib + 3 integration, 0 failed** |
| TypeScript `tsc --noEmit` | exit 0 |
| `desktop/packaging/release_publish.tests.ps1` | 6 scenarios pass |

## 5. Installed DEV release — 0.5.12

| Item | Value |
|---|---|
| Artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.12-x64.exe` |
| Size | 26,943,603 bytes |
| Installer SHA-256 | `FBC4E74E37CA5995A41CF9E310667873627AA9A095BF6AB0802051E0088AFA79` |
| Installed version (ARP + FileVersion) | **0.5.12** |
| Installed exe SHA-256 | `B2EB9BB9D6122BFE7579224DF475F2C6EA0466CEF31174216CA9BBCC6A7C7892` (= manifest) |
| Installed engine SHA-256 | `59E952430F39AC19AC5EB635D20D4C137F6032294A12F62B62EC0D3CFB2E17FE` (= manifest) |
| Engine tree SHA-256 | `fe9cba174f59f9d956a37b2ccf56281b4cb0bea1c819ad578841be75162d017f` (29 files) |
| Manifest | `dist/phase6c/release/build-manifest-0.5.12.json` |

**VERIFIED:** silent non-admin `/S` upgrade from 0.5.11 → 0.5.12 (exit 0); start-menu
launch opens the installed exe; installed exe/engine hashes match the build
manifest. **Preserved byte-for-byte (pre == post SHA-256):** installed
`projects.json`, portable `projects.json`, portable `settings.json`, portable
DPAPI blob, dev DB; installed DPAPI store remains absent; `DEEPSEEK_API_KEY`
(env) present — **no re-entry needed**. Source drawings untouched.

**VERIFIED through the installed 0.5.12 engine:** `doctor` frozen/importable;
malformed-fixture run over 3 synthetic sheets → 3 tasks failed, 6 response rows
(3×2 bounded attempts), all `parsed_ok=0`, 3 `visual_format_retry` events, 0
observations, coverage `failed` — no silent acceptance.

## 6. Historical benchmark integrity

Frozen Phase 5F/5G artifacts and the 11/16 result unchanged
(`test_frozen_phase5f_5g_artifacts_are_unmodified` passes). Only the mutable
change-tracking registry was rebaselined, with superseded+replacement hashes and
reasons recorded in-band and in `snapshots/phase6d/code-registry-history.json`.

## 7. Limitations / NOT VERIFIED

1. **Mouse-driven GUI acceptance not performed** — the release build disables the
   WebView2 remote-debugging hook; the click-through is a manual owner step
   (Icelandic guide §9). Backend/engine and the installed app launch were verified.
2. Explicit-budget accounting is a conservative pre-call projection, not a
   guarantee of the final billed amount (per-attempt actual usage is recorded);
   the default owner flow has no ceiling.
3. `visual_model_responses.attempt` does not distinguish controller retries
   (diagnostic only; raw rows + usage + audit events carry the history).
4. Production-scale run over the real 116-PDF set not executed (owner's first
   supervised test).
5. USER installer remains PARTIAL and was not built.
6. The installer is unsigned — verify the SHA-256 above.

## Final classification

All six review findings are resolved and re-reviewed; all suites are green; the
corrected Installed DEV release **0.5.12** is actually installed and verified, and
its engine demonstrates the reliability corrections. What remains is the owner's
manual GUI acceptance and the cloud-authorization decision.

```
READY — LATEST INSTALLED DEV APPLICATION READY FOR OWNER BULK TEST
```

(after the owner completes the manual checklist in the Icelandic guide §9 and
records the cloud authorization for the 116-PDF collection)
