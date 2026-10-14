# PHASE 8 — FINAL CLOSEOUT REPORT

**Phase:** Phase 8 — Engineering Skills Foundation.
**Version:** 0.6.5 (installed DEV NSIS, `x86_64-pc-windows-gnu`). Prior accepted
release 0.6.3; interim 0.6.4.
**Status:** **ACCEPTED** — the live Engineering Skills qualification passed and the
qualification documentation/benchmark claims have been corrected for accuracy.

Evidence classes used below: **PROVEN** (observed from code/runtime/artifacts),
**IMPLEMENTED** (production changes), **VERIFIED** (paths actually exercised),
**NOT VERIFIED**, **LIMITATIONS**.

This closeout covers (a) the accepted Phase-8 deliverable, (b) the
documentation/qualification accuracy correction, and (c) the retained measured
baseline for the next Engineering Skills expansion. It makes **no** production
code change, **no** installer build and **no** new model/DeepSeek call.

---

## A. Accepted Phase-8 deliverable (PROVEN)

Two versioned Engineering Skills integrated into the existing analysis engine,
with deterministic routing, additive persistence and measured analytical value:

| Item | Value |
|---|---|
| Skills | `dimension_consistency@1.0.0`, `evidence_finding_validation@1.0.0` |
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.6.5-x64.exe` |
| Installer size / SHA-256 | 27,585,284 bytes · `A4D1069E578A307E4E3F4CA60BBF8BEB26FC2D5CC6EA313C0A8C7DF4BA844E53` |
| Frozen engine `bim_bridge.exe` SHA-256 | `513F58C5FDDDA4AF50EDD2B2D5E2886B2B82DF772101A4A47E7D6974C832C12B` |
| Persistence | schema v9, additive (`visual_skill_runs` + `skill_id`/`skill_version`) |

Analytical result on the synthetic `SYNTH-ACCEPT-061` fixture: the plan-vs-section
dimension discrepancy GT-2 (7200 vs 7500, `GRID A-B`, source
`90001-ST-101-00001-1-00-A01`, target `90001-ST-101-00003-1-00-A01`) that 0.6.3
never surfaced is now materialised as an evidence-localised,
`severity=inquiry` candidate; GT-1/GT-3/GT-7 stay correct; 0 dimension false
positives across the live runs; unsupported claims are suppressed by the evidence
skill. See `PHASE8_ENGINEERING_SKILLS_REPORT.md` and
`PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md`.

---

## B. Live qualification: measured workload (PROVEN)

Measured from persisted state on the clean accepted live skill-enabled run
`vis-20261013-082236-1142a3d5` (`visual_tasks` + `visual_usage`):

| Workload | Value |
|---|---|
| Deterministic skill pass | **0** model tokens (native text + axis geometry only) |
| Live skill-enabled fallback | **2** `observation_extract` tasks · **3,910** tokens · **$0.001300** |

The 2 fallback tasks (task ids 310/311, attributed to
`dimension_consistency@1.0.0`) cover the pages whose native text did not resolve
comparable dimensions (the general-arrangement and detail sheets). The remaining
pages routed deterministically at zero model cost. Clean live run totals: 66 model
calls, 326,345 tokens, $0.233130, 276.4 s (baseline 0.6.3 clean run: 63 calls,
293,787 tokens, $0.09723, 166.7 s — peak/off-peak pricing and model stochasticity,
not the skill).

---

## C. Accuracy correction applied in this closeout (IMPLEMENTED)

The earlier Phase-8 benchmark claim "the skill-enabled workflow adds 0 model
tasks / 0 model tokens" was accurate only for the *deterministic* pass and
misleading for the whole workflow. Corrected to distinguish the two, and to state
explicitly that the complete workflow is **not** always 0-token:

| Artifact | Correction |
|---|---|
| `PHASE8_ENGINEERING_SKILLS_REPORT.md` | Abstract, §4 routing, §5 table, §10, §11 no longer claim a universally 0-token workflow; they state deterministic pass = 0 tokens and live fallback = 2 tasks · 3,910 tokens · $0.001300. |
| `bim_review_engine/tools/phase8_qualification.py` | Replaced the hardcoded `added_model_tasks = 0` with an explicit `deterministic_pass` block (0 tokens) **plus** a `live_skill_enabled_fallback` block that reports `status` (`measured` / `recorded_historical_baseline` / `unavailable`). The live fallback is **derived read-only** from the persisted `visual_tasks`/`visual_usage` rows of the source run (correlated on `visual_run_id` + `task_id`), never silently substituted from constants; partial/NULL usage is flagged incomplete and the recorded constants are preserved separately with their source run. Baseline is scoped to `skills_enabled = 0` runs so skill runs are never folded into the 0.6.3 baseline. |
| `bim_review_engine/tests/test_phase8_qualification.py` | New regression tests: matching data, changed data, genuinely zero usage, missing usage, partial usage, NULL/unmeasured tokens, incorrect run selection, and the three-status distinction (10 tests). |
| `snapshots/phase8/phase8-qualification.json` | Regenerated: all baseline and deterministic values preserved; `live_skill_enabled_fallback.status = measured`, `tasks_with_usage = 2`, `usage_complete = true`, measured totals 2 / 3,910 / $0.0013, recorded baseline retained. |
| `PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md` | Marks the previously reported qualification-claim discrepancy **RESOLVED**. |

The offline harness makes no live model call, but it no longer merely hardcodes the
fallback: it measures the fallback totals from the persisted task/usage rows of the
recorded source run and labels them `measured`, with the accepted constants kept
separately as `recorded_historical_baseline` (used only when the run cannot be
measured). This keeps the artifact honest without a paid re-run.

**Proof of preservation:** regenerating the snapshot with the corrected baseline
scoping reproduced the accepted baseline exactly — 2 runs, 7 findings, 17
comparisons, 100 calls, 262,808 in / 235,584 out / 498,392 total tokens,
$0.160375 — confirming no accepted analysis data was altered.

---

## D. Retained baseline for the next Engineering Skills expansion

The measured live results are the standing baseline for future skill work:

- Deterministic skill pass: **0** additional model tokens.
- Live skill-enabled fallback: **2** additional model tasks, **3,910** tokens,
  **$0.001300**.
- Canonical source run: `vis-20261013-082236-1142a3d5`.
- Machine-readable baseline: `snapshots/phase8/phase8-qualification.json`
  (`deterministic_pass`, `live_skill_enabled_fallback`).

Any expansion that changes routing, the extraction contract, or the evidence gate
should be compared against these numbers.

---

## E. DEMO21 and data preservation (PROVEN)

- **DEMO21** (`prj-1111111111111111`): byte-identical DB
  (`00000000…0000000`, 12,345,678 bytes, `user_version` 8, integrity ok), 116-drawer
  tree hash unchanged, `visual_skill_runs` absent, stale live run untouched.
  `projects.json` SHA-256 unchanged.
- No new model/DeepSeek call was made in this correction; all queries were
  read-only against the synthetic `SYNTH-ACCEPT-061` fixture
  (`prj-18ddec6d8ab85ddc`).

---

## F. Scope discipline (what was NOT done)

- No production engine/app code changed; no installer built or reinstalled.
- No new model or DeepSeek call; no client data touched.
- No change to the accepted qualification verdict or to the GT-2/GT-3 metrics;
  only the token-claim framing (deterministic vs live fallback) was corrected.

---

## G. Remaining limitations

- The offline harness measures the deterministic half only; the live fallback is a
  recorded baseline, not re-measured offline.
- Model-layer observations remain stochastic; only the deterministic dimension
  comparison is asserted as stable.
- GT-6 / GT-8 remain permitted high-uncertainty cases (documented in the live
  qualification report).

---

## Final classification

```
ACCEPTED — PHASE 8 CLOSED
LIVE BASELINE RETAINED: deterministic 0 tokens; live fallback 2 tasks / 3,910 tokens / $0.001300
```
