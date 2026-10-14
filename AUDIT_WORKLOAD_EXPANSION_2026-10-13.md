# DEMO21 WORKLOAD-EXPANSION AUDIT (0.6.12, live 116-drawing run)

Operational, **read-only** audit of the active 116-drawing full analysis.
Date: 2026-10-13. Author: implementation engineer (read-only audit).

> Read-only throughout: no pause/stop/resume, no retry, no migration/recovery,
> no task planning, no model call, no build, no write of any kind to production
> state. All inspection was done against consistent SQLite **online-backup**
> snapshots taken with the source opened `mode=ro`. Snapshots were disposed of
> after inspection (see §9). Where a number is inferred rather than read, it is
> labelled **estimate**; everything else is **measured** from persisted state.

---

## 0. Active run (measured)

| Field | Value |
|---|---|
| Project id / display name | `prj-0000000000000000` / `DEMO21` (registry name only) |
| Analysis run | `run-20261013-200014-054a25fe` |
| **Visual run** | `vis-20261013-200203-7ad59c78` (phase `full`, status `running`) |
| Source PDFs | 116 (readable 116, errors 0) |
| Provider / model | `deepseek` / `deepseek-flash`, live, authorized, **skills_enabled=1** |
| Budget | `max_concurrency=8`; **all spend/task limits NULL** (`allow_unbounded`) |
| Engine / schema | engine `0.4.0`, schema v9 |
| Started | `2026-10-13T20:02:03Z` |

This is the **new** 116-drawing project, not the stopped historical id
`prj-1111111111111111` (`AGENTS.md`). Only one visual run exists; no other
project shows active writes.

---

## 1. What the 5,184 added tasks are, and the code path that created them

### 1.1 Answer in one line (measured)

The initial plan was **2,156** tasks. One **adaptive follow-up round** in the
desktop bridge added exactly **5,184 `region_discovery`** tasks, all at a single
instant `2026-10-13T22:15:10.550Z`. `2,156 + 5,184 = 7,340` — the arithmetic is
exact and closes the reported expansion.

Evidence: `run_events` contains one `visual_followup_enqueued` event
(`event_id=86`, `enqueued=5184`, `round=1`); `visual_tasks.created_at` has
exactly two distinct instants (`20:02:03.93` ×2156, `22:15:10.55` ×5184).

### 1.2 Breakdown by the requested dimensions

| Dimension | Finding (measured) |
|---|---|
| **Task kind** | 100 % `region_discovery` (5,184 / 5,184). No other kind was added. |
| **Planning stage** | Bridge post-pass, not the engine `plan()`; see §1.3. |
| **Follow-up round** | Round **1** of at most 2 (`DEFAULT_MAX_FOLLOWUP_ROUNDS = 2`). |
| **Skill id / version** | **None** — all follow-ups carry `skill_id=NULL`. (Phase-9 skill work, `dimension_consistency` v1.0.0, was in the *initial* plan: 420 skill-bound `observation_extract`, 398 completed / 22 failed.) |
| **Drawing / page** | All **116** pages. Per page: min **17**, max **354**, mean **44.7**. |
| **Parent / trigger** | Every task carries a `source_observation` id (5,184/5,184 populated) plus a `followup_reason`; see §1.4. |

### 1.3 Exact code path (confirmed by reading the code)

```
desktop/bridge/bim_bridge.py
  _run_visual(...)                         # visual step of the pipeline
    controller.run(...)                    # initial plan: 2,156 tasks
    if allow_unbounded and not dry_run and status not blocked/failed/paused:
      _run_visual_followups(...)           # <-- the expansion
        for _ in range(DEFAULT_MAX_FOLLOWUP_ROUNDS):   # = 2
          VisualPlanner(db).plan_effective_followups(run_id, vrid, ...)
            -> plan_followup_inspection(...)           # the trigger scan
            -> plan_render_regions(...)                # page-level tiling fallback
          controller.store.enqueue_tasks(vrid, run_id, tasks)
          db.add_event(run_id, "visual_followup_enqueued", {...})
          controller.run(run_id, visual_run_id=vrid, allow_unbounded=True, ...)
```

`plan_followup_inspection` scans four deterministic sources
(`bim_engine/visual_planning.py`):

1. failed `page_overview`/`tile`/`region_discovery` tasks;
2. `visual_observations.requires_further_inspection = 1 AND validation_status != 'rejected'`;
3. `visual_regions.status = 'required'` (model-requested or comparison-missing);
4. `visual_coverage` pages that are `partial` / `not_covered` / `failed` / `incomplete`.

Each hit becomes a `region_discovery` task anchored on the unresolved area
(a ~520–640 pt higher-resolution crop), deduplicated to **one task per page per
64 pt grid cell** (`(page_uid, round(pdf_x/64), round(pdf_y/64))`), and by a
persisted `dedupe_key` with `UNIQUE(visual_run_id, dedupe_key)`.

### 1.4 Trigger attribution of the 5,184 (measured)

| `followup_reason` bucket | Tasks | Pages |
|---|---|---|
| `requires_inspection` (model/validator flagged an observation) | **3,036** | 116 |
| `model_requested_region` (model asked for a deeper crop) | **2,136** | 116 |
| `failed_task` (a failed tile/overview/region) | **12** | 11 |
| **Total** | **5,184** | 116 |

So the expansion is **not** produced by failed work (12 tasks). It is produced by
the model's and the validator's own **uncertainty signals** on the first pass.

### 1.5 Intended bounded expansion, or unexpected amplification?

**Both, in different senses.** The *mechanism* is intended, designed, documented
in code, durably disclosed, deduplicated and hard-capped at two rounds. The
*magnitude* is an amplification: one round produced **2.4×** the initial plan and
~45 crops per drawing. The dominant driver is that a large share of first-pass
observations are flagged for a deeper look — including **6,282 of 6,844** flagged
observations whose status is already `validated` /
`validated_coordinate_approximate`. A substantial part of that is the
deterministic rule `verify_short_label_evidence` (`visual_schema.py`), which
flags any un-corroborated short label read from a full-page `page_overview` for a
higher-resolution crop. On 116 dense sheets full of marker numbers, this is a
systematic, large fan-out rather than an anomaly.

### 1.6 Bounds on additional work

- **Hard bound (measured from code):** the bridge runs at most
  `DEFAULT_MAX_FOLLOWUP_ROUNDS = 2` follow-up rounds. Round 1 is consumed, so **at
  most one more round** can be added. There is no third round and no other task
  source while resuming the same visual run. This is the safety cap that makes
  the run finite.
- **Per-round theoretical bound (estimate):** ≤ one `region_discovery` per
  (page, 64 pt cell) + ≤ one per page. For an A1 sheet (2384×1684 pt) that is
  ≈38×27 ≈ 1,026 cells → ×116 pages ≈ **119,000 tasks/round**, ≈**238,000** over
  two rounds. The observed 5,184 is far below this.
- **Practical bound (estimate):** driven by the stored flag/region pool, which
  is itself produced by the follow-ups. Round-1 tasks executed so far (761 of
  5,184) have already produced 2,773 new flagged observations and 3,543
  `required` regions. Extrapolated to full round 1 (≈18,900 flagged observations
  / ≈14,000 regions), then heavily de-duplicated against round-1 grid cells,
  **round 2 is expected to add roughly 0.8k–5k tasks**, i.e. an order-of-magnitude
  total of **≈8k–13k tasks**. This is an estimate, not a measurement.

---

## 2. Duplicate / recursive scheduling

| Check | Result (measured) |
|---|---|
| Duplicate `task_id` | **0** |
| Duplicate `dedupe_key` | **0** (7,340 tasks / 7,340 distinct keys) |
| Re-planning of completed work | **None** — the planner keys on persisted `dedupe_key`; `enqueue_tasks` inserts only new keys and the loop breaks when `inserted == 0`. |
| Repeated DeepSeek request for identical work | **No billable duplicate**: 54 request-fingerprint groups appear twice (the bounded in-task JSON parse retry), and **0** of them have two `parsed_ok=1` successes. |
| Follow-up loops | **Bounded** at 2 rounds. Round 1 only, so far. |
| Skill-routing fan-out / relationship-pair amplification | Not the cause here: relationally-scoped cross-compare was 373 tasks in the initial plan (362 completed, 11 failed). The follow-ups are **unskilled** context crops. |
| Can follow-ups spawn another round? | **Yes, but only once more.** `region_discovery` reuses the discovery prompt (`_build_request`, line 1792) and `_store_discovery` re-persists `outcome.regions` and flagged observations — that is what feeds round 2. The 2-round cap terminates it. |

**Quantified unnecessary duplicate work: 0 duplicate tasks, 0 duplicate billable
calls.** The realistic inefficiency is *marginal-value* fan-out (paying to
re-read regions whose first-pass reading was already accepted), not literal
duplicate work. Its billable cost is bounded by the per-crop price — see §4.

---

## 3. Engineering value of the added work

- **What it does:** re-renders a targeted, higher-resolution crop around each
  flagged location and re-runs the discovery reading, producing structured
  observations (`visible_text`, `dimension`, `cross_reference`,
  `section_detail_marker`, `structural_member_identifier`, `elevation_marker`,
  `potential_inconsistency`, …) that the **deterministic** comparison layer
  consumes. It is not free-form re-analysis.
- **Are the targets genuinely unresolved?** Predominantly yes: the triggers are
  model-flagged unreadable/small text, model-requested regions, and failed tiles —
  all coordinate-anchored and named (e.g. `K22c200-P…`, cropped callout strings,
  dimension chains). These are exactly the low-confidence reads most likely to
  hide cross-drawing reference/dimension inconsistencies, so the work has real
  review value.
- **Does it improve coverage or is it excessive fan-out?** Both. It improves
  coverage of the weak spots, but the **scale** is excessive relative to clear
  marginal value: ~45 crops/drawing (up to 354 on one sheet), and the fact that
  **91 %** of flagged observations were already `validated` means much of the
  expansion re-inspects reads the system already accepted. **More tasks do not
  automatically mean better engineering analysis**; round 2 in particular is
  likely diminishing returns.
- **Honesty preserved:** the follow-ups are additive; they materialise candidates,
  never conclusions, and the deterministic comparison still fails closed without a
  relationship edge. No safety boundary is weakened by the expansion.

---

## 4. Failure trends and cost

### 4.1 Failure reclassification vs the previous health audit

| Metric | Previous audit (21:00Z) | This audit (22:58Z) |
|---|---|---|
| Failed tasks | 33 | **113** |
| Truncation (`finish_reason=length`) | 30 | **110** |
| Invalid JSON (`SchemaError`) | 3 | **3** |
| HTTP non-200 / transport failures / rate limits | 0 / 0 / 0 | **0 / 0 / 0** |
| Terminal failure ratio | 33/834 = **3.96 %** | 113/2,923 = **3.87 %** |
| Truncation rate (of requests) | 30/863 = **3.48 %** | 110/2,978 = **3.69 %** |

By kind (22:58Z): `observation_extract` 80, `tile` 12, `cross_compare` 11,
`region_discovery` 6, `page_overview` 3, `candidate_verify` 1.

**Verdict on failures:** no new failure *type* was introduced. Truncation remains
a single systematic, bounded class (dense sheets exceed the per-task output
budget); its **rate is essentially unchanged** (3.48 % → 3.69 %). The only
development is that `region_discovery` (a new task kind) now appears in the
failure mix with 6 truncations of the same class. All failed tasks have
`attempts=1` (no task-level retries); the 3 SchemaError tasks exhausted their
bounded in-task parse retry.

### 4.2 Cost / usage (measured unless noted)

| Metric | Value |
|---|---|
| Provider calls | **2,978** |
| Input / output tokens | 8.21 M / 13.42 M (total **22.13 M**) |
| Cumulative **measured** cost | **$9.0542 USD** (provider-reported `cost_estimate`, all rows) |
| Effective per-crop cost | ≈ **$0.00291** (`region_discovery` avg) |
| Spend rate (measured) | **$0.0519–$0.0542 / min** (snap1→2→3) |
| Throughput (measured) | **15.2 → 19.9 tasks/min**; overall 2,810 / 175.9 min = **16.0/min** |
| ETA for round-1 remainder (estimate) | outstanding 4,417 → ≈**3.7 h** at 19.9/min |
| **Additional cost, round-1 remainder (estimate)** | 4,401 × $0.00291 ≈ **$12.8** |
| **Round-2 cost (estimate)** | 0.8k–5k tasks × $0.00291 ≈ **$2.3–$14.5** |
| **Projected run total (estimate)** | ≈ **$26–$37** (vs ≈$2.9 at the initial plan) |

All token/currency figures are provider-reported; all cost figures are
`cost_estimate` (pricing applied to measured tokens), which is an estimate as
such. Future-cost projections are estimates.

---

## 5. Health monitoring (three timestamped observations)

| Metric | obs1 22:52:54Z | obs2 22:54:33Z | obs3 22:58:19Z |
|---|---|---|---|
| total tasks | 7,340 | 7,340 | **7,340 (stable)** |
| completed | 2,710 | 2,735 | **2,810** |
| failed | 112 | 113 | 113 |
| pending | 4,502 | 4,476 | **4,401** |
| running | 16 | 16 | **16 (8/8 workers)** |
| `region_discovery` completed | 661 | 686 | **761** |
| provider calls | 2,876 | 2,902 | 2,978 |
| cost (USD) | 8.7642 | 8.8498 | 9.0542 |
| total tokens | 21.42 M | 21.63 M | 22.13 M |
| observations | 29,909 | 30,183 | 30,894 |
| flagged (rfi) observations | 6,733 | 6,844 | 7,120 |
| `required` regions | 5,080 | 5,156 | 5,375 |
| DB file bytes | 122.6 MB | 123.3 MB | 125.2 MB |

Checks:

- **Completed increasing** — yes, monotonically (+25 / +75).
- **Workers active** — yes, `running=16` (= 2×8 in-flight claim window) at every
  observation; no idle/stall.
- **Total stabilising or growing** — **stable at 7,340** in this window; round 2
  has not started. Round 1 is ~15 % done.
- **No unbounded billing** — spend is linear at the request rate; 0 duplicate
  billable calls.
- **SQLite integrity & durable progress** — snapshot `PRAGMA quick_check` = `ok`
  and `integrity_check` = `ok`; DB and WAL advance normally; completion counts
  are DB-derived.
- **No runaway recursion** — one follow-up round only, hard-capped; total did not
  change across three observations.

---

## 6. Verdict

### B. EXCESSIVE BUT FINITE — CONTINUE WITH CAUTION

**Why not C (runaway/unsafe):**
1. The expansion is a single designed, durably-disclosed mechanism
   (`visual_followup_enqueued`), hard-capped at **2 rounds** — at most one round
   remains, so it cannot recurse without bound.
2. **No duplicate work or duplicate billing**: 0 duplicate `dedupe_key`, 0
   request-fingerprint groups with two successes.
3. Provider transport clean (2,978/2,978 HTTP 200; 0 rate limits; 0 timeouts);
   no database/persistence or scheduling errors.
4. Healthy, steady progress with 8/8 workers; DB integrity `ok`; total task count
   stable across three observations.

**Why not A (expected/bounded):**
5. The added work is **2.4× the initial plan** (~45 crops/drawing, one sheet 354),
   driven largely by re-inspecting observations the system already accepted
   (6,282/6,844 flagged reads are `validated`).
6. A **second round is still expected** and will add further tasks and cost; the
   projected total (≈$26–$37, ≈8k–13k tasks) is materially above the plan the
   operator saw (2,156 tasks, ≈$2.9).

**Continue** the run: it is safe, finite and still producing value on the weak
reads. **Caution** on cost/ETA and on the likely diminishing returns of round 2.
Do not stop the run without explicit user authorization.

**Recommended follow-up improvements (for AFTER the run; do not apply now):**
- Bound **per-page** follow-ups (e.g. a per-page/per-round cap and/or a minimum
  marginal-resolution gain) so one dense sheet cannot request 354 crops.
- Require a **dedicated uncertainty signal** for a paid re-crop: do not schedule
  a crop purely because a short label was read from an overview when the
  observation already passed validation (or batch nearby flagged cells into one
  crop).
- Surface an **up-front estimate range** (e.g. "initial plan N; up to X after
  adaptive follow-ups") and a live cost cap so a `max_cost`-less run cannot
  surprise the operator.
- Consider a **2-round-budget guard** measured in tasks/cost, not only in rounds.

---

## 7. Preservation

- The active run, the 116 source PDFs, all completed DeepSeek responses
  (`visual_model_responses`), observations, regions, findings and skill-run
  provenance were **not modified**: no pause/stop/resume, no recovery, no
  migration, no reindex, no write of any kind.
- No production code or configuration was changed while the run is active. This
  report is a new standalone document; it does not alter the application.

---

## 8. Confidence and limitations

- **Confirmed (read from persisted state / code):** all task totals and
  distributions, the two creation instants, the single `visual_followup_enqueued`
  event, the 3-way trigger attribution, per-page distribution, `source_observation`
  provenance, dedupe/duplicate results, failure signatures and ratios, transport
  status, cost/token totals, integrity check, and the code path
  `_run_visual_followups → plan_effective_followups → plan_followup_inspection` plus
  the 2-round cap.
- **Estimates (labelled):** round-2 size, projected total cost, projected total
  task count, ETA beyond round 1, and the per-round theoretical 119k/238k bound.
- **Not verified here:** final recall/quality of the run, final skill-run
  provenance, and whether round 2 will actually fire — all depend on the run
  completing and were not measured.
- This is a read-only operational audit; it is **not** an independent adversarial
  review, certification, or a guarantee of engineering correctness.

---

## 9. Snapshot handling

Three consistent snapshots and their helper scripts were kept **only** under the
disposable temp directory (`%TEMP%\kilo`). No file under
`%LOCALAPPDATA%\Teikningayfirferd` was created, modified or deleted. The
snapshots (≈370 MB total) are disposed of immediately after this audit.
