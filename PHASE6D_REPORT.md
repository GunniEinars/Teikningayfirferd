# PHASE 6D — UNBLOCK THE FULL AI VISUAL ANALYSIS & COMPLETE BOUNDED FOLLOW-UP

**Scope:** complete the app↔model pathway that the installed GUI was not reaching,
remove the mandatory financial analysis gate, keep confidentiality consent, and add a
finite targeted follow-up pass. Verified through the **real installed GUI** over the
Tauri IPC with **live DeepSeek V4.1 Flash** on a synthetic, non-confidential fixture.

This report distinguishes **PROVEN** (observed directly from code/runtime/artifact),
**IMPLEMENTED** (production changes), **VERIFIED** (paths actually exercised),
**NOT VERIFIED**, and **LIMITATIONS**.

---

## A. Checkpoint 1 — Verified original blocker (PROVEN)

A full (`heild`) run started from the GUI **could never reach the DeepSeek vision pass**.

Chain (all read from source):

| Layer | Anchor | Behaviour |
|---|---|---|
| Frontend | `desktop/src/views/verkefni.ts:349` | `startAnalysis("heild", { cloud: true, provider: "deepseek" })` — sends **no** `max_requests`/`max_cost` |
| State/API | `desktop/src/state.ts:455`, `desktop/src/api.ts:127` | forwards only the supplied options |
| Rust command | `desktop/src-tauri/src/commands.rs` `start_analysis` | forwarded `req.max_requests`/`req.max_cost` as `None` |
| Rust job runner | `desktop/src-tauri/src/jobs.rs` `pipeline_args` | emitted neither `--max-tasks` nor `--max-cost` |
| Bridge | `desktop/bridge/bim_bridge.py` `pipeline` parser | **had no `--allow-unbounded`** at all |
| Engine | `bim_engine/visual_controller.py:717` | a live run with no budget limit and no unbounded decision is refused: `blocked` |

**Reproduction on the installed frozen engine** (`bim_bridge.exe pipeline --step visual --phase full --provider deepseek --authorize --authorize-collection`, no budget):

```
status = blocked
blocked_reason = "A live visual analysis requires an explicit budget limit
(--max-cost and/or --max-tasks, ...). Refusing to start an unbounded paid run;
pass --allow-unbounded only after an explicit spend decision."
```

**Smallest coherent correction:** add `--allow-unbounded` to the bridge's `pipeline`
parser, forward it from `jobs.rs` when the app decides to run unbounded, set it in
`start_analysis` once the project's cloud consent is recorded, and pass it into
`VisualController.run`. No engine gate was deleted; the explicit decision now exists.

---

## B. Changes (IMPLEMENTED)

| File | Change |
|---|---|
| `desktop/bridge/bim_bridge.py` | `pipeline` accepts `--allow-unbounded` and `--max-followup-rounds`; `_run_visual` forwards `allow_unbounded` to `VisualController.run`; new `_run_visual_followups` runs bounded higher-resolution follow-up rounds; `DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`; `visual` result carries a `followup` summary. |
| `desktop/src-tauri/src/jobs.rs` | `JobOptions.allow_unbounded`; `pipeline_args` emits `--allow-unbounded` for the `visual` step; two new unit tests. |
| `desktop/src-tauri/src/commands.rs` | `start_analysis` sets `options.allow_unbounded = true` for an authorized `heild` run (no mandatory ceiling). |
| `desktop/src/views/verkefni.ts` | Explicit **consent-expired / re-confirm** state; an unfinished visual run is now shown as *partial*, never complete. |
| `desktop/src/i18n.ts` | Added `analysis.cloud.expired` / `analysis.cloud.reconfirm`; removed dead "ekki virkt í þessari útgáfu" strings. |
| `bim_review_engine/tests/test_phase6d_unblock.py` | 8 new regression tests (gate preserved, unbounded bypass, bridge forwarding, collection consent untouched, finiteness, follow-up frontier exhaustion). |

**No** financial gate, cost dashboard, or forced cheap/thorough choice was added.
Internal usage/cost is still recorded (diagnostics), and the technical loop guards
(duplicate-call detection, bounded retries, finite task plan, task de-duplication) are
intact.

---

## C. Checkpoint 2 + live GUI acceptance — PROVEN (installed application)

Two live runs through the installed application's own IPC were performed: 0.5.7
(initial unblock) and 0.5.8 (after the review corrections). Both drove the **installed
binary's own command surface** (`window.__TAURI_INTERNALS__.invoke`) over the WebView2
CDP endpoint — the exact surface the Icelandic UI calls — on a synthetic 2-page PDF
(non-confidential), with the configured user-owned `DEEPSEEK_API_KEY` (as authorized by
the mission for final synthetic acceptance).

0.5.8 run (`run-20261012-101829-8bd2b691`, `vis-20261012-101832-b4475918`):

| Step | Result |
|---|---|
| `create_project` | 1 PDF, 2 pages |
| `set_cloud_authorization` | `cloud_authorized=true`, bound to the current run |
| `start_analysis` level `heild`, cloud `deepseek` | `active=true`, steps `[extract,index,detect,visual]` |
| job completion | `phase="Lokið"`, `completed_steps=[extract,index,detect,visual]`, `failed_step=null` |
| `visual_status` | **`status=completed_with_failures`** (not `blocked`), `provider=deepseek`, `model=deepseek-flash`, `is_live=true` |
| task kinds | `page_overview`=2, `region_discovery`=7 (bounded follow-up executed) |
| task states | completed=7, failed=2 (honest partial) |
| real usage | **17,756 in / 11,368 out tokens, 9 model calls, cost $0.00844932 USD** |
| observations | **30 accepted** across 7 observation types |
| candidate findings | **1** visual finding, `trust_level=machine_inference_not_human_confirmed`, `review_status=unreviewed`, `severity=inquiry` |
| coverage | page `full`=1, `partial`=1 (honestly partial) |
| review contract | professional Icelandic finding with source drawing, evidence provenance, uncertainty and reviewer fields |
| `remove_project` | `true` |

This proves the complete pathway the mission requires: local extraction → indexing →
reference/relationship detection → **DeepSeek visual reading** → structured observation
ingestion → deterministic validation → candidate findings → human-review availability.
**The model is demonstrably involved in the actual installed GUI workflow.** Cost was
recorded for diagnostics and did **not** gate the run.

---

## D. Checkpoint 4 — finite targeted follow-up (PROVEN)

After the main visual pass, `_run_visual_followups` plans follow-ups with the existing
engine and executes them. A follow-up is enqueued only if it renders **genuinely
different evidence** — decided by
`VisualPlanner.plan_effective_followups` (existing tiling infrastructure):

* an anchor is kept only when the crop is a **strict sub-region** of the page (a
  targeted higher-resolution crop);
* an unanchored (or degenerate-anchor) unresolved page is re-inspected with higher-detail
  tiles when `plan_render_regions` can produce them, and dropped otherwise — coverage
  stays honestly partial, and an unchanged whole-page image is never re-sent;
* identical work de-duplicates by the persisted task key
  (`UNIQUE(visual_run_id, dedupe_key)`), so an exhausted frontier inserts nothing;
* an absolute round cap (`DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`) bounds the loop regardless.

Finiteness is proven even under a persistent unresolved region (round 2 inserts nothing
and stops). Evidence: the frozen-engine A/B run reported a bounded `followup` summary;
the live 0.5.8 GUI run executed 7 `region_discovery` follow-up tasks and terminated
(`task_states={completed:7, failed:2}`, coverage `full=1/partial=1`).

---

## E. Checkpoint 3 — app→model grounding and model→app ingestion

The bidirectional loop already exists in the engine (Phase 5I/5J) and is used unchanged:
`VisualPlanner` supplies drawing identities, title-block/native text, reference
relationships, source/target evidence anchors and crops, comparison groups and explicit
limitations (`visual_planning.py`, `visual_evidence.py`); `visual_schema.py` validates
and quarantines ungrounded model output; `visual_comparison.py` performs the final
deterministic numeric/elevation comparison; `cross_check_verdict` never treats a model
quote as its own verification. These components were exercised live (36 observations
ingested, 1 deterministically-shaped candidate). No under-utilization policy remains:
the authorized full run is executed to its natural end.

---

## F. Consent / confidentiality (preserved + improved)

* Cloud transmission still requires explicit, project/run-scoped consent
  (`set_cloud_authorization`); an API key alone never authorizes transmission.
* Stale consent after re-registration is now **explicit**: the UI shows a
  “consent expired” state with a one-click re-confirm (no silent failure).
* The `--allow-unbounded` decision does **not** bypass the collection consent gate —
  proven by `test_unbounded_does_not_bypass_collection_consent`.

---

## G. Regression results (PROVEN)

| Suite | Result |
|---|---|
| Python engine (`python -m pytest -q`) | **728 passed, 3 skipped** (was 708+3; +12 Phase 6D follow-up tests + 8 unblock tests, minus consolidation) |
| Rust (`cargo test --features custom-protocol,installed`, `x86_64-pc-windows-gnu`) | **45 lib + 3 integration = 48 passed, 0 failed** |
| TypeScript (`tsc --noEmit`) | exit 0 |
| Frontend production build (Vite, inside Tauri build) | OK |

---

## H. Checkpoint 7 — installed development release (PROVEN)

| Field | Value |
|---|---|
| Artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.8-x64.exe` |
| Size | 26,671,503 bytes |
| **SHA-256** | `0047752B0F99C460F5A5155A8F035B8870929EB905A971E3978B690A4323B118` |
| Bundled engine `engine/bim_bridge.exe` | `C913DD8AC43A4720BAD638EEEF352EF0169EB6F5A52A8AE1C3781A3327928FD7` |
| Engine tree | `aa0042a0025038ff3ca422be74b4ec5cc7c81a6c3bc7d670096f540b1d831138` (29 files) |
| Main exe | `1E46BD0570ED5DE327070F3D42AE881EFBB986590341E555385B29CD711BC5FC` |
| Manifest | `build-manifest-0.5.8.json` (product `Teikningayfirferð`, UTF-8 verified) |

Earlier installers 0.5.0–0.5.7 are preserved unchanged.

**Real upgrade 0.5.7 → 0.5.8 on this workstation — VERIFIED:**

* ARP: a single `Teikningayfirferð 0.5.8` entry.
* Installed `Teikningayfirferd.exe` SHA == manifest main exe SHA; installed
  `engine/bim_bridge.exe` SHA == manifest engine SHA.
* **Preserved byte-for-byte:** installed `projects.json` (`00000000…0000`) and the
  DPAPI credential (`00000000…0000`).

---

## H.1 Review corrections (adversarial review round) — PROVEN

An independent adversarial review of the first implementation found two defects in
the follow-up loop; both are fixed and covered by new tests.

1. **Unanchored page follow-ups could re-send an unchanged full-page image.**
   Fixed by making the planner decide on *genuinely different* evidence:
   `VisualPlanner.plan_effective_followups` keeps an anchored task only when its
   rendered crop is a **strict sub-region**, routes degenerate/unanchored tasks to
   the existing tiling infrastructure, and drops the follow-up when no new image
   is possible (leaving coverage honestly partial).
2. **A rotated sheet could still produce a byte-identical crop.** Stored
   `width_pt/height_pt` are rotation-applied, while the renderer neutralises
   rotation, so the crop-vs-page frame differed. `plan_effective_followups` now
   tests the crop against **every candidate render frame** (including the
   transposed one for `/Rotate 90|270`) and is conservative on rotated sheets.

New regression coverage (`bim_review_engine/tests/test_phase6d_followups.py`,
12 tests) proves: unanchored no-new-region dropped; anchored crop kept;
degenerate anchored crop dropped, not re-sent; rotated-sheet crop proven
byte-identical to the overview yet not enqueued; legitimate tiling when new detail
is available; default adaptive path enqueues no redundant work; de-duplication;
finite scheduling with a persistent region; resume makes no repeated calls;
`recover_interrupted` leaves completed tasks untouched; follow-up observations
persist and join the validation pipeline; honest completion state. The shared
DeepSeek wire fakes were consolidated into `tests/_deepseek_fakes.py` (same
envelope: `model`/`choices[].message.content`/`finish_reason`/`usage`).

The frozen installed engine reports `frozen=true`, `engine_importable=true`,
PyMuPDF 1.27.2.3, and exposes the new `--allow-unbounded` / `--max-followup-rounds`
flags.

---

## I. Remaining limitations (NOT VERIFIED / LIMITATIONS)

1. **Live acceptance was a bounded synthetic run** (one 2-page non-confidential PDF).
   A production-scale run over a large real set was not executed in this phase.
2. **Stop/resume through the GUI was not exercised live** in this phase; the run is
   short. Engine-level resumability remains covered by the Python suite, and the job
   runner still calls `visual-recover` on a non-clean stop.
3. **PDF report save/open through the native dialog was not re-run** in this phase
   (unchanged code; verified in Phase 6C).
4. **Full GUI click-through automation** (folder picker, mouse-driven buttons) was not
   performed; the workflow was driven through the identical IPC command surface the UI
   calls, plus a smoke launch confirming the window
   (`Teikningayfirferð — Yfirferð teikninga`).
5. **Code signing** remains unavailable; the installer is unsigned (verify §H SHA-256).
6. Concurrency remains serial; `VisualBudget.max_concurrency` is recorded but the run
   loop is still sequential (unchanged; out of scope for this fix).
7. The installer's `__TAURI_BUNDLE_TYPE` patch warns because the `tauri` crate and CLI
   differ slightly; this is pre-existing and does not affect installation (the mission
   forbids toolchain churn here) — noted, not a blocker.

---

## J. Remaining uncertainties / honesty

A run is reported `completed_with_failures` when any task failed or was skipped; the UI
marks the visual stage **partial** and never presents a deterministic-only or partial
visual pass as a completed full AI analysis. Unresolved regions are recorded and queued
for follow-up, not silently dropped.

```
PHASE 6D — COMPLETE AI-COLLABORATIVE PATHWAY VERIFIED IN THE INSTALLED GUI
```

The original blocker is reproduced and fixed, mandatory financial gates are removed,
confidentiality consent is preserved and made explicit, the app↔model loop runs with
live DeepSeek inside the real installed application, targeted follow-up is finite and
never re-sends an unchanged image, and a new versioned installer (0.5.8) upgrades in
place without data loss. Remaining items are acceptance-mechanics and deferred
plan-workstream items (§I), not pathway, consent or data-integrity failures.
