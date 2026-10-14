# DEMO21 FOLLOW-UP AMPLIFICATION — REMEDIATION REPORT

Date: 2026-10-13. Author: implementation engineer.
Scope: the paused 116-drawing DEMO21 visual run and the adaptive follow-up
planner that added 5,184 `region_discovery` tasks in one round.

> This report is written **after** the read-only workload audit
> (`AUDIT_WORKLOAD_EXPANSION_2026-10-13.md`). The paused run was inspected
> **read-only** through SQLite online-backup snapshots; production state was not
> written. All reconciliation work was demonstrated on a **disposable copy**.
> No Stop/Resume/Start and **no provider call** was issued. No new DEMO21 content
> was transmitted. This is not an independent adversarial review.

---

## A. Confirmed pause status — **DURABLY PAUSED**

Confirmed from the persisted state (two snapshots ≳20 s apart, identical):

| Evidence | Value |
|---|---|
| `visual_runs.status` | **`paused`** (visual run `vis-20261013-200203-7ad59c78`) |
| Pause event | `event_id=130`, `2026-10-13T23:07:42.266Z`, `visual_paused`: "in-flight work settled, completed work preserved, remaining tasks stay pending and resumable" |
| In-flight work | `running` tasks = **0**; last completion `23:07:42.260` = the pause instant |
| New dispatch after pause | **none** — last model response `23:07:42.245`; response count and cost identical across both snapshots |
| Cost at pause (measured) | **$9.5294** (was $9.0542 at the 22:58Z audit instant — the run continued ~9 min) |
| Engine process | **none** running (only the Tauri GUI `Teikningayfirferd.exe` 0.6.12 + its WebView2 child) |
| Control file | absent (pause already consumed; no pending request) |
| Resumability | remaining tasks are `pending`; run is a normal cooperative pause |

**Conclusion:** the run is paused and stable. It did **not** need the operator to
press Pause again. It has not resumed, and nothing in this work resumed it.

Measured task state at pause: total **7,340** = initial **2,156** + round-1
**5,184**; `completed 2,964`, `failed 115`, `pending 4,261` (all pending are
`region_discovery`).

---

## B. Root cause and concrete examples

### B.1 The mechanism (confirmed from code + persistence)

```
_run_visual (bridge)
  controller.run(...)                      # initial plan: 2,156 tasks
  if allow_unbounded and status not in (blocked,failed,paused):
    _run_visual_followups(...)             # <= the expansion
      for round in range(DEFAULT_MAX_FOLLOWUP_ROUNDS=2):
        VisualPlanner.plan_effective_followups(...)
          -> plan_followup_inspection(...)  # the trigger scan
        store.enqueue_tasks(...)            # 5,184 region_discovery (round 1)
        db.add_event("visual_followup_enqueued", {enqueued:5184, round:1})
```

`plan_followup_inspection` collected candidates from four sources and deduplicated
them to one task per `(page, round(pdf_x/64), round(pdf_y/64))` cell. Two of those
sources over-trigger on 116 dense marker-heavy sheets:

1. **every** `visual_observations.requires_further_inspection = 1` observation,
   **regardless of `validation_status`**;
2. **every** `visual_regions.status='required'` region — including regions the
   follow-up round itself created.

### B.2 Measured trigger composition (from the paused DB)

| Source | Tasks in round 1 | Cells |
|---|---|---|
| `requires_inspection` | **3,036** | — |
| model-requested region (free-text reason) | **2,136** | — |
| `failed_task` | 12 | — |

Of the 7,695 `rfi=1` observations, **7,073 (92%) had already been ACCEPTED by the
deterministic validator** (`validated` 1,504 + `validated_coordinate_approximate`
5,569); **4,022 (52%) carried no validator note at all** — their only signal was
the model's own polite `requires_further_inspection:true`. Excluding the accepted
reads alone removes **4,468 of the 4,683 flagged cells**.

### B.3 Concrete redundant vs necessary examples

- **Redundant (should be skipped).** Observation with
  `validation_status='validated_coordinate_approximate'`, empty
  `validation_note`, `requires_further_inspection=1` → a paid crop of an area the
  validator already accepted. 2,399 such pending round-1 tasks are cancelled by
  the corrected policy (see §E).
- **Redundant (recursive).** A `region_discovery` task's own response emits a new
  `regions_requiring_deeper_inspection`. Re-scheduling that same cell is the same
  uncertainty re-paid; 1,872 model-requested cells came from follow-up tasks.
- **Dense-sheet outlier.** One sheet held **354** crops (mean 44.7); the cap in
  §C removes 225 over-cap crops on the live run.
- **Necessary.** `overview_only_small_text` / `quarantined_unverified_identifier`
  reads (the validator explicitly could not support them), grounded
  **first-pass** model-requested regions (e.g. "K22c200-P… cropped at the sheet
  edge", "bar-bending schedule illegible"), failed tiles, and unreadable coverage.
  1,647 pending round-1 tasks are kept by the corrected policy.

**The expansion is marginal-value fan-out, not duplicate billing** (0 duplicate
`dedupe_key`; 0 request-fingerprint groups with two successes). It is excessive
because ~92% of the paid re-crops target reads the deterministic validator had
already accepted, and because follow-ups seed the next round.

---

## C. Proposed safe eligibility and workload-control policy (implemented)

Policy **v2**, implemented in `bim_engine/visual_planning.py` (constants and
logic live in the planner module so the frozen Phase-5H `constants.py` artifact is
untouched). Every follow-up task now carries
`context.followup_policy_version = 2`.

**Eligibility — a paid crop is scheduled only for a *concrete* unresolved target:**

1. a failed discovery `page_overview`/`tile`/`region_discovery` task;
2. an observation whose `validation_status` is **low-trust** —
   `quarantined_unverified_identifier`, `overview_only_small_text`,
   `unverified_target_reference`, `incomplete_output` — i.e. the validator could
   not support it. An accepted read is **not** re-inspected merely because the
   model flagged it;
3. a **model-requested** region that came from a *first-pass* task;
4. a comparison gap (`comparison_missing_observation`);
5. a page whose coverage is partial / not_covered / failed / incomplete_unreadable.

**Anti-amplification (both deterministic):**

- a `(page, 64 pt cell)` already targeted by a `region_discovery` task in this run
  is **never** re-scheduled; a follow-up's own model request is excluded;
- at most **`DEFAULT_FOLLOWUP_PER_PAGE_CAP = 25`** crops per drawing per round,
  chosen by `FOLLOWUP_PRIORITY` (failed 12 < low-trust 13 < comparison 14 <
  model-requested 15 < coverage 18).

**Auditability:** every selection/skip is counted in `stats["skipped_by_reason"]`
(`duplicate_cell`, `already_inspected`, `per_page_cap`) and the policy version is
recorded on every task and every reconciliation. The policy is **versioned**, so a
historical run is never silently re-interpreted.

**Operator control (Gate 3, enforcement primitive implemented):**

- `VisualPlanner.followup_estimate_for(...)` produces the operator-facing data:
  added tasks by kind and drawing, an estimated incremental cost grounded in the
  run's **measured** per-crop cost, already-incurred cost, rounds used/remaining,
  skipped-by-reason, and the coverage consequence of declining.
- the bridge records a `visual_followup_estimate` event before any expansion, and
  a `visual_followup_approval_required` event and stops the round **without
  enqueuing** when `--max-followup-tasks` would be exceeded. Unset ⇒ no extra
  ceiling (previous behaviour), so the operator's `allow_unbounded` decision is
  unchanged until they set a follow-up budget.

The desktop shell wiring for an approval prompt is specified but **not
implemented** (see §G/H); the engine and bridge contract is in place and tested.

---

## D. Expected task/cost impact (measured assumptions)

Measured inputs: `region_discovery` avg cost **$0.002896** (n=945 usage rows);
measured per-observation cells; policy applied to the paused DB.

| Policy | Round-1 cells | Round-1 enqueued | Round 2 | Notes |
|---|---|---|---|---|
| Old (v1) | 4,683 flagged cells | **5,184** | ~0.8k–5k (estimate) | seeded by its own output |
| New (v2) | ~2,963 eligible cells | ≤ ~2,900 (cap 25/page) | ≈ 0 (anti-recursion) | accepted reads skipped |

Resume impact on the **existing** run (reconciliation, §E):

| | Pending before | Kept | Cancelled | Kept cost (est.) |
|---|---|---|---|---|
| Round-1 remainder | 4,261 | **1,637** | **2,624** | 1,637 × $0.002896 ≈ **$4.74** |

Projected run total:

| | Already incurred | + round-1 remainder | + round-2 | Total (estimate) |
|---|---|---|---|---|
| Old | $9.5294 | $12.34 (4,261×) | $2.3–14.5 | **≈$24–36** (audit: $26–37) |
| Corrected | $9.5294 | **$4.74** | ≈$0–1 | **≈$14.3–15.5** |

So the correction removes **~2,624 paid crops (~$7.6)** from the remainder of
round 1 alone, and prevents round-2 amplification. All figures except
`already_incurred ($9.5294, measured)` and the task counts (measured) are
estimates.

---

## E. Safe reconciliation feasibility for the existing run — **DEMONSTRATED on a copy**

A read-only planner method `followup_reconciliation(run_id, visual_run_id)` and an
idempotent store method `cancel_pending_tasks(...)` were added. Each pending task
is re-attributed by its own recorded provenance (`followup_reason` +
`source_observation`):

- `requires_inspection` → kept iff its source observation is **still low-trust**;
- `failed_task` → kept iff the source task is still failed;
- model-requested (free-text reason) → kept iff the source region is still
  `required` **and** was produced by a first-pass task;
- `incomplete_coverage` → kept iff coverage is still incomplete;
- then the 25/page cap.

Demonstrated on a disposable copy of the paused snapshot (never production):

```
BEFORE: {completed: 2964, failed: 115, pending: 4261}
keep: 1637   cancel: 2624
kept_by_reason: {failed_task:10, requires_inspection:95, model_requested_region:1532}
cancelled_by_reason: {observation_now_supported:2399, per_page_cap:225}
AFTER : {cancelled: 2624, completed: 2964, failed: 115, pending: 1637}
completed preserved: 2964   failed preserved: 115
reconciliation event rows: 1     second apply cancelled (must be 0): 0
```

**Preservation guarantees verified:** completed/failed tasks, model responses,
observations, comparisons and findings are untouched (only `status='pending'`
rows are affected, guarded by `AND status='pending'`); no task is deleted or
rewritten if it has started; the plan is deterministic; applying it is idempotent;
one `visual_followup_reconciled` audit event records the policy version, counts,
per-reason breakdown and cap. **No schema change** is required (all columns
exist), so no migration is introduced. No provider call is made.

**Conclusion:** safe in-place continuation *is* demonstrable — by a versioned,
auditable reconciliation applied to the paused run, preserving all evidence, with
no replay of completed provider calls. It must be applied deliberately (dry-run
first) after review; it is **not** applied to the live project by this work.

---

## F. Regression and engineering-quality evidence

- **Full engine suite:** `python -m pytest tests -q` → **854 passed, 6 skipped**
  (includes the accepted Phase 8/9 qualification, holdout, cross-drawing and
  engineering-skills ground-truth tests).
- **New policy tests:** `tests/test_followup_policy.py` — 7 tests pinning:
  accepted read ⇒ no crop; low-trust read ⇒ crop; already-inspected cell ⇒ no
  re-crop; follow-up-derived model request ⇒ excluded; per-page cap; reconciliation
  provenance classification; idempotent apply. All fail against the pre-change
  policy and pass with it.
- **Frozen-artifact guard:** `test_phase5i_frozen_artifacts.py` passes — the
  Phase-5H `constants.py` hash is unchanged (policy constants live in
  `visual_planning.py`).
- **Reconciliation proof:** on the disposable copy (§E).

Honest limitation: no new recall/precision A/B benchmark was run. The policy
tests + the Phase 8/9 fixtures prove the *eligibility, anti-recursion, cap and
auditability* behaviour, not a measured recall delta; **fewer tasks is not by
itself better** and the report does not claim it is. The policy explicitly
**preserves** low-trust reads, first-pass model requests, dimension/reference
conflicts (they arrive as structured observations and comparison gaps) and
failed/coverage gaps.

---

## G. Remaining risks

1. **No independent adversarial review yet** (required by `AGENTS.md` before
   release). This report is by the implementing engineer.
2. **No release built/installed.** The correction is source-only; the running
   installed app 0.6.12 still has policy v1. Do not resume the paused run under
   the old binary.
3. **Shell approval UX unimplemented.** The `visual_followup_estimate` /
   `visual_followup_approval_required` contract is emitted, but no desktop prompt
   consumes it yet; until then the operator sets `--max-followup-tasks` explicitly.
4. **Model-requested crop volume.** First-pass model requests are still the
   largest eligible bucket (~1,532 kept). They are concrete uncertainty but their
   marginal value is unproven; a future skill (see the architectural option) could
   rank them by engineering relevance.
5. **Per-page cap value** (25) is a policy choice; it is configurable but its
   recall effect is not measured.
6. **Round-2 size under v2** is an estimate.
7. **Truncation failures** (115, of which ~110 `finish_reason=length`) are
   terminal-by-design and unaffected; they remain a local recall risk.
8. **The paused run's remaining tasks were planned under v1.** Continuation is
   only safe *after* the §E reconciliation (or a decision to end the optional
   follow-up phase), not by plain Resume.

---

## H. Recommendation

### **REQUIRES USER DECISION** (specific to the paused run), with the fix
### **READY FOR ADVERSARIAL REVIEW** (as a source change).

The paused run must **not** be resumed under the current installed 0.6.12
(policy v1): that would execute the 4,261 pending crops (~$12.3) and likely a
further amplified round. Two safe options:

1. **Fix then continue (recommended):** get the source change independently
   reviewed, build a new immutable versioned Installed DEV NSIS release, apply the
   §E reconciliation to the paused run (dry-run → review → apply; keeps 1,637
   tasks, cancels 2,624), then resume. Expected corrected total ≈ **$14–16**.
2. **End the optional follow-up phase now:** keep the current results and cancel
   the optional round-1 remainder (no further spend). Coverage stays honestly
   partial; nothing is fabricated.

Plain Resume (no fix, no reconciliation) is **NOT SAFE**.

---

## Architectural option: a "Follow-up Evidence & Necessity Skill" worker pool

*Assessment only. Not authorized to change the paused run; not implemented; no
provider calls.*

**Proposal.** A small pool of local deterministic Python verification workers runs
alongside the eight DeepSeek analysis workers and, before dispatch, re-evaluates
whether each follow-up is necessary: reuse validated evidence, consolidate
overlapping regions, assess engineering relevance, and gate costly crops. Normally
zero DeepSeek calls; one global bounded provider concurrency/spend policy; durable
per-decision audit; no autonomous agents or unbounded queues.

**Assessment.**

| Dimension | Dedicated verification pool | Simpler single-scheduler filter (implemented) |
|---|---|---|
| Correctness of the decision | Same deterministic predicates; a pool adds no logic the filter lacks | Eligibility + anti-recursion + cap, in the existing planner before enqueue |
| Throughput | Deterministic verification is CPU-light (SQL + geometry); a thread/process pool only helps if verification is I/O- or CPU-bound. Here it is neither: the real latency is the paid provider call, and verification **cannot** run while tasks are claimed (state/observation race) | Single pass in the existing scheduler; no new pool, no race window |
| Race safety | Risk: verifying "changing observations or task states" while workers mutate them; would need snapshot/claim coordination | Runs atomically against persisted state **before** enqueue; no concurrent mutation |
| Provider concurrency/spend | Extra workers must share one gate; easy to accidentally raise effective concurrency | Unchanged: still one bounded provider path |
| Auditability | Per-decision rows are a plus, but the filter already records reasons + policy version on every task/event | `skipped_by_reason` + `followup_policy_version` + reconciliation event |
| Reconciliation of the 5,184 | A pool could classify them, but so does the read-only `followup_reconciliation` without concurrency risk | Proven on a copy (§E) |
| Complexity / safety | New subsystem, new failure modes, new "second pipeline" — brushes against the repo rule *no new parallel pipelines* | Extends the existing scheduler/planner |

**Recommendation.** Do **not** introduce a separate worker pool for the necessity
decision. The decision is deterministic and cheap; its correctness depends on
reading a **stable** snapshot of observations/regions, which a concurrent pool
actively endangers. Keep it as a **single-scheduler pre-dispatch filter** (as
implemented). If a dedicated "necessity skill" is still wanted, implement it as a
**pure, side-effect-free function/step in the existing controller** (same bounded
provider gate, no autonomous workers), emitting durable per-decision audit rows —
not as an independent queue/pool. Throughput should be measured before any pool is
considered; the evidence here is that verification cost is negligible next to the
provider call, so a pool would add risk without improving end-to-end throughput.

---

## Changes made (source only; no release, no production write)

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/visual_planning.py` | Policy v2 eligibility + anti-recursion + per-page cap + skip-reason stats in `plan_followup_inspection`/`plan_effective_followups`; new read-only `followup_reconciliation`; new `followup_estimate_for` |
| `bim_review_engine/bim_engine/visual_store.py` | Idempotent `cancel_pending_tasks` (pending-only guard) |
| `desktop/bridge/bim_bridge.py` | `visual_followup_estimate` disclosure, `--max-followup-tasks` gate + `visual_followup_approval_required`, contract fields in the visual step payload |
| `bim_review_engine/tests/test_followup_policy.py` | 7 policy/reconciliation regression tests |

`constants.py` was intentionally left byte-identical (frozen Phase-5H artifact).
No schema/migration change. No provider call. No production-state write.
