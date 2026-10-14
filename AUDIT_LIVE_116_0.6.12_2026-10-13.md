# LIVE 116-DRAWING BULK ANALYSIS — READ-ONLY HEALTH AUDIT (0.6.12)

Operational diagnostic report. Date: 2026-10-13. Author: implementation
engineer (read-only audit).

> This report is factual and read-only. It does **not** modify production state,
> task statuses, the run, or any database. It distinguishes **confirmed**
> findings (read directly from persisted state) from **hypotheses**.

---

## 0. Method and safety

- The installed application (0.6.12) and the engine under
  `%LOCALAPPDATA%\Teikningayfirferd` were treated as production state.
- **No production write of any kind was performed.** No pause/resume/stop/retry,
  no migration/reconciliation/recovery, no status or counter change, no engine
  execution against the active project, no build/install.
- The active SQLite database is WAL mode and was mid-write during the audit.
  A **consistent snapshot** was taken with SQLite's **online backup API**
  (`Connection.backup`) from a source connection opened with the `mode=ro` URI
  (`?mode=ro`, `PRAGMA query_only=ON`). This is the same mechanism the engine
  itself uses for read-only historical reads (`Database.open_readonly`). The main
  DB file and its WAL/SHM were never opened for writing, copied raw, or deleted.
- All analysis was performed on the private snapshots. `PRAGMA quick_check` on a
  snapshot returned `ok` (snapshot only; production was not integrity-scanned).
- Three timestamped observations were taken: `20:56:14Z`, `20:57:12Z`,
  `21:00:20Z` (UTC).

---

## 1. Active run identification

| Field | Value (confirmed from DB) |
|---|---|
| Project id | `prj-0000000000000000` |
| Project display name | `DEMO21` (registry name only) |
| Source folder | `…\Drawings (images and pdf)\Greiningarsýnishorn` |
| Analysis `run_id` | `run-20261013-200014-054a25fe` |
| **Visual run id** | `vis-20261013-200203-7ad59c78` |
| Visual run status | `running` |
| Visual phase | `full` |
| Started | `2026-10-13T20:02:03Z` |
| Source PDFs | **116** (discovery: readable=116, errors=0) |
| Source content fingerprint | `0000000000000000000000000000000000000000000000000000000000000000` |
| `manifest_fingerprint` on the run | identical to the above (match) |
| Indexing | 116 pages, 116 drawing identities, 697 markers, 970 references, 2237 relationship edges |
| Installed app version | **0.6.12** (Windows DisplayVersion; install dir `…\Teikningayfirferð`) |
| Engine `engine_version` (recorded) | `0.4.0` (Python engine version string, distinct from app version) |
| DB schema version | 9 |

**Important identity nuance (confirmed).** The registry entry is *displayed* as
`DEMO21`, but its id is `prj-0000000000000000` — a **new** project created
`2026-10-13T20:00:15Z` from a clean re-import of 116 PDFs. The stopped historical
DEMO21 run id referenced in `AGENTS.md` (`prj-1111111111111111`) does **not**
appear in `projects.json` or the engine data directory. This audit therefore
concerns the **new** 116-drawing run, not the historical DEMO21. Nothing in this
audit touched any historical project.

**Consent state (confirmed).** `cloud_authorized=true`,
`cloud_authorized_run = run-20261013-200014-054a25fe` (matches the active run),
and `cloud_authorized_fingerprint` equals the current source-folder hash. Content-
bound authorization is therefore valid for the exact current content. The run row
records `authorized=1`, `is_live=1`.

---

## 2. Run configuration

| Field | Value (confirmed) |
|---|---|
| Provider / model | `deepseek` / `deepseek-flash` (recorded `model_version = DeepSeek-V4.1-Flash`) |
| Prompt / schema / rule versions | `5b.0` / `4.3.0` / `4.4.0` |
| `budget_json.max_concurrency` | **8** |
| Provider `max_retries` | 2 (in-provider bounded retry) |
| **`skills_enabled`** | **1 (true)** |
| Task-level `max_attempts` | 2 (engine cap `_MAX_PROVIDER_ATTEMPTS_PER_TASK = 3`) |
| Worker window | `active_worker_count = min(running, max_concurrency)`; `running` observed at 16 = 2×8 in-flight claim window → UI workers gauge **8/8** |

**Phase 9 Engineering Skills — genuinely enabled (confirmed).**
- `visual_runs.skills_enabled = 1` on the active run.
- **420 skill-bound `observation_extract` tasks** (skill `dimension_consistency`
  v1.0.0) were created at plan time and are currently `pending` — evidence that the
  Phase 9 router ran and scheduled skill-scoped work.
- The deterministic engineering-skills stage and its `visual_skill_runs`
  provenance rows are written **only after all model tasks finish**
  (`visual_controller.py`: `_run_engineering_skills` is called after
  `_run_serial`/`_run_concurrent`). They are therefore **legitimately empty while
  the run is still executing** — this is expected, not a defect. Observations
  likewise carry `skill_id=NULL` until that stage runs.

---

## 3. Task totals and distribution (confirmed)

Total planned tasks: **2,156** (created in a **single instant**
`2026-10-13T20:02:03.929627Z`; `COUNT(DISTINCT created_at)=1`). No follow-up
tasks have been added — **no workload growth** from follow-ups so far.

| Status | obs1 20:56:14Z | obs2 20:57:12Z | obs3 21:00:20Z |
|---|---|---|---|
| completed | 734 | 748 | **801** |
| failed | 27 | 30 | **33** |
| pending | 1379 | 1362 | **1306** |
| running | 16 | 16 | **16** |
| skipped / cancelled | 0 / 0 | 0 / 0 | 0 / 0 |
| **total** | 2156 | 2156 | **2156** |

Distribution by kind (obs3):

| task_kind | total | completed | failed | pending | running |
|---|---|---|---|---|---|
| observation_extract | 1166 | 133 | 17 | 1000 | 16 |
| tile | 463 | 451 | 12 | 0 | 0 |
| cross_compare | 373 | 0 | 0 | 373 | 0 |
| page_overview | 116 | 113 | 3 | 0 | 0 |
| candidate_verify | 38 | 37 | 1 | 0 | 0 |

Note: `dedupe_key` uniqueness holds (2156 tasks, 2156 distinct keys — 0 duplicates
by the `UNIQUE(visual_run_id, dedupe_key)` constraint).

---

## 4. Failure investigation (all failed tasks classified)

**33 failed tasks** at obs3. Classification by error signature:

| Failure class | Count | Where |
|---|---|---|
| **Output truncation** — `NotVisualizableError: provider output truncated (finish_reason=length) at max_output_tokens=…; task marked incomplete` | **30** | observation_extract 17, tile 9, page_overview 3, candidate_verify 1 |
| **Invalid/incomplete model response** — `SchemaError: invalid JSON: JSONDecodeError: Expecting ',' delimiter` | **3** | tile 3 |
| DeepSeek provider/API failure (non-200 / error status) | 0 | — |
| Rate limiting (HTTP 429) | 0 | — |
| Timeout / connection failure | 0 | — |
| Image rendering / extraction failure | 0 | — |
| SQLite / persistence failure | 0 | — |
| Application / scheduling defect | 0 | — |

**Provider transport is entirely clean (confirmed):** 863 requests, **all HTTP
200**, `transport_status` `ok` for 801 and `incomplete` for 62; **0 transport
failures**, **0 rate-limited**. The `incomplete` class is the model stopping on
the length limit, not a transport fault.

**Partial salvage (confirmed):** 21 of the 30 truncation failures persisted the
fully-formed observations received before the truncation point
(`; salvaged N complete observation(s)`), so completed work was not discarded.

**Transient or systematic?** Predominantly one **systematic, bounded** class:
the model returns more output than the per-task output budget on dense sheets, so
`finish_reason=length`. It is spread across task kinds that produce large outputs
(tile/overview/extract), not tied to one drawing, region or skill.

**Same drawing/region/skill repeatedly affected?** Yes, mildly:
- failed tasks span **27 distinct drawings** (obs1: 23, obs2: 25, obs3: 27).
- 1 drawing has 3 failed tasks; 2 drawings have 2; the rest have 1.
- All affected drawings are structural (`Burðarvirki`); several are dense
  plan/section/detail sheets. No skill is shown as the cause; **0 failed tasks
  are skill-bound**.

**Retries:**
- **Task-level retries: none.** No task has `attempts>1`; all 33 failed at
  `attempts=1`. (`attempts` distribution: `0`×1379, `1`×777.)
- **In-task parse retries: yes, bounded.** 29 `visual_format_retry` audit events
  and 29 duplicate request fingerprints show malformed-JSON responses re-sent
  once (`attempt 1/2`, budget `min(max_attempts=2, cap=3)`). 20
  `visual_json_recovered` events show the spurious-trailing-brace recovery path
  also succeeded in some cases.
- **Truncation is deliberately NOT retried** by design
  (`visual_controller.py` comment at the truncation branch: retrying the same
  request/output budget "would truncate again"). It is salvaged and reported
  incomplete. So the 30 truncation failures are **terminal by design**, not lost
  to a retry oversight.
- **Retries remaining:** the 3 invalid-JSON failures already exhausted their
  bounded retry budget. A manual re-run could re-attempt any failed task, but
  each call is billable — a re-run of truncation tasks would likely truncate
  again unless the output budget/prompt is changed.

**Duplicate billing (confirmed bounded):** 29 request fingerprints appear twice,
**all on the same task**, and every duplicate pair has at most **one**
`parsed_ok=1` — i.e. these are the bounded parse-retry calls, **not** duplicate
successful (billable) calls. The duplicate count was **stable at 29 across all
three observations**. Cumulative spend was $2.772 → $2.834 → $3.014, i.e.
**≈$0.05–0.06/min**, linear with request rate. No evidence of unbounded billing.

**Is the failure count still increasing?** Yes, slowly and steadily:
27 → 30 → 33. Rate on the last interval ≈ **0.96 failures/min**; overall failure
ratio = 33 / (801+33) = **3.96 % of terminal tasks**. Failures arrive in small
bursts (0–3/min) aligned with dense tasks; they are not accelerating without
bound.

---

## 5. Health and throughput (three timestamped observations)

| Metric | obs1 20:56:14Z | obs2 20:57:12Z | obs3 21:00:20Z |
|---|---|---|---|
| completed | 734 | 748 | 801 |
| failed | 27 | 30 | 33 |
| pending | 1379 | 1362 | 1306 |
| running | 16 | 16 | 16 |
| provider requests | 790 | 807 | 863 |
| parsed_ok | 734 | 748 | 801 |
| transport failures | 0 | 0 | 0 |
| HTTP non-200 | 0 | 0 | 0 |
| cumulative cost (USD) | 2.772 | 2.834 | 3.014 |
| total tokens | 6.75 M | 6.88 M | 7.30 M |
| observations persisted | 8030 | 8273 | 9050 |
| visual comparisons | 0 | 0 | 0 |
| visual findings | 0 | 0 | 0 |

Derived:
- **obs1→obs2 (58 s):** +14 completed, +3 failed, +17 requests.
- **obs2→obs3 (188 s):** +53 completed, +3 failed, +56 requests →
  **≈16.9 completed/min**, **≈0.96 failed/min**, ≈17.9 requests/min.
- **Overall** (first response 20:02:23 → obs3 21:00:18 = 57.9 min):
  801 completed ≈ **13.8/min** (matches the displayed ≈13 tasks/min).
- **Workers:** 8/8 active (running 16 = bounded 2× in-flight claim window).
- **Real vs displayed progress:** the DB-derived counts are authoritative; the
  user-visible snapshot (707/23) is simply a slightly earlier read than obs1
  (734/27) and has since advanced. No divergence between displayed and real
  beyond normal read lag.
- **ETA:** outstanding = pending 1306 + running 16 = **1322**. At the recent
  16.9/min → ≈78 min; at the overall 13.8/min → ≈96 min. (User estimate 1h47m is
  consistent with the overall rate.)
- **WAL / DB health (non-intrusive):** main DB grew normally
  62.09 MB → 62.56 MB → 64.43 MB; WAL steady at **4.83 MB** (checkpointed/reused,
  not growing); SHM 32 KB; mtimes advance with each observation → active healthy
  writes. `quick_check` on the snapshot = `ok`.
- **Unexpected workload growth:** none (all tasks created in one instant).
- **Run events:** `visual_format_retry`×29, `visual_json_recovered`×20,
  `summary`×2, `resume`×2, `discovery`×1, `created`×1. No error, paused, stalled
  or skill-stage-failure events. The two `resume` events are benign extraction/
  index "manifest verified" logs, **not** crash recovery.
- Per-minute timeline (58 minutes) shows continuous completions of ~7–28/min with
  no zero-progress stall after start.

**Conclusion (health): the pipeline is making healthy, steady forward progress.**

---

## 6. Engineering coverage assessment

- **Drawings with tasks:** 116 / 116. Every page has ≥1 completed task
  (`pages with zero completed = 0`).
- **Complete vs partial:** **0 complete, 116 partial.** No drawing is fully
  covered yet because the run is still executing; coverage must be judged after
  the run reaches terminal state. A high completed-task percentage does **not**
  imply complete engineering coverage here.
- **Cross-drawing comparisons:** all **373 `cross_compare` tasks are still
  pending** — the cross-drawing comparison stage has not run. Cross-drawing
  recall therefore cannot be assessed yet. The reconciled graph is built
  (2237 relationship edges, 116 identities), so the pairs exist.
- **Do failed tasks affect cross-drawing comparisons?** Potentially, for pairs
  that include one of the **27 affected drawings** (a failed `observation_extract`
  leaves that side's structured observations incomplete, so the deterministic
  comparison should *fail closed* rather than fabricate). This is a **recall**
  risk (missed comparisons), **not** a correctness risk (no false positives).
  Impact cannot be quantified until the run completes.
- **Dimension / evidence skills executing?** Skills are enabled and 420 skill-
  bound dimension tasks are queued; the deterministic skill stage and evidence
  classification run at end of execution. Evidence classification is already
  active on observations: 9050 total, of which validated 649 +
  validated_coordinate_approximate 7767, **rejected 471**, quarantined 47,
  unverified-target 23, overview-only 13, contextual 3 — i.e. the deterministic
  filters are visibly rejecting/quarantining weak evidence.
- **Skill routing / provenance persisted correctly?** Not yet observable:
  `visual_skill_runs` is empty and observations have `skill_id=NULL` because the
  skills stage runs only after all model tasks finish. This is expected mid-run;
  it must be re-checked at completion.
- **Findings created / deferred?** `visual_findings = 0` (materialization occurs
  after execution). The **38 deterministic rule findings** (all `severity=inquiry`,
  `review_status=unreviewed`) are already persisted. 449 `potential_inconsistency`
  observations exist across 112 pages, awaiting materialization.
- **Could the failure pattern reduce recall?** **Yes, modestly and locally:** the
  30 truncation failures on 27 dense drawings may leave specific tiles/regions/
  extracts unanalyzed (partially offset by 21 salvaged responses). This reduces
  recall on those drawings/regions. It does not create false positives, and the
  majority of each affected drawing is still analyzed.

---

## 7. Verdict

### A. HEALTHY — CONTINUE RUNNING.

**Precise evidence:**
1. Steady forward progress: 734 → 748 → 801 completed; per-minute completion
   timeline unbroken for 58 minutes; ETA consistent with the displayed estimate.
2. Workers fully utilized: 8/8 active; 16 in-flight (bounded 2× claim window);
   no stalled or idle workers.
3. Provider transport clean: 863/863 HTTP 200, **0** transport failures, **0**
   rate limits, **0** timeouts.
4. Failures are a single dominant, bounded, systematic class (model output
   truncation: 30 of 33) plus 3 invalid-JSON responses, at **3.96 %** of terminal
   tasks; none is a provider outage, DB/persistence or scheduling defect.
5. No unbounded billing: 29 duplicate fingerprints are all bounded in-task parse
   retries with ≤1 success each; duplicate count stable at 29; spend linear
   ($0.05–0.06/min).
6. Persistence healthy: DB growing normally, WAL steady at 4.83 MB, snapshot
   `quick_check=ok`, no write contention or recovery events.
7. No workload growth: all 2156 tasks planned in one instant; no runaway
   follow-ups.
8. Consent valid and content-bound for the exact current 116-PDF fingerprint.

**Not a C (unsafe/stalled) condition:** there is no systemic outage, no
corruption, no persistent worker failure, no unbounded billing, and no stall.

**Monitoring recommendation (advisory, does not interrupt the run):**
- Continue running. Re-check at completion that `visual_skill_runs` and
  skill-attributed observations materialize (Phase 9 provenance).
- Expect the failed count to keep rising slowly (~1/min) as dense tasks are
  processed; the ratio should stay ≈4 %. If the failure ratio climbs sharply or
  the run stalls (completed stops advancing), escalate.
- After the run ends, review the ~27 affected drawings whose failed tasks may
  have reduced local recall; the engine intentionally does not retry truncation,
  so any recovery would be a deliberate, user-authorized re-run (billable).

---

## 8. Confirmed vs hypotheses, and limitations

**Confirmed (read from persisted state / code):** run identity, versions,
fingerprint, consent, concurrency, skills enabled + 420 skill-bound tasks,
task totals/distribution, all 33 failure signatures, salvage counts, retry
behaviour (no task-level retries; bounded in-task parse retries; truncation not
retried by design), duplicate-fingerprint accounting, throughput/cost trend,
DB/WAL health, empty skill-run provenance mid-run, 38 deterministic findings,
470+ rejected/quarantined observations.

**Hypotheses (not proven):**
- The truncation cause is verbose model output exceeding the per-task output
  budget on dense sheets (supported by `finish_reason=length` and the token caps;
  not root-caused beyond that).
- The final recall loss on the 27 affected drawings is modest; unquantified until
  the run completes and comparison/findings materialize.

**Limitations:**
- Three observations over a ~4-minute window; longer-horizon trends are inferred.
- Cross-drawing comparison, skill provenance and finding materialization have not
  run yet, so their final state is not verified here.
- This is a read-only health audit; it is **not** an independent adversarial
  review, certification, or a guarantee of engineering correctness.

---

## 9. Read-only audit inventory (for reproducibility)

Snapshots and per-observation JSON were written **only** under the disposable
temp directory (`%TEMP%\kilo\audit_*.sqlite3`, `audit_obs*.json`); no file under
`%LOCALAPPDATA%\Teikningayfirferd` was created, modified or deleted.
