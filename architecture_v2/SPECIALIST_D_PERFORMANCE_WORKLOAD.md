# SPECIALIST D — Performance and Workload Intelligence

Performance and concurrency analysis of the Teikningayfirferð visual-analysis
pipeline. Independent, read-only investigation. Date: 2026-10-13.

---

## Scope

This report analyses the **workload and concurrency** of the concurrent visual
execution path (`visual_controller.py`) and its adaptive follow-up planner
(`visual_planning.py`), using the 116-sheet DEMO21 run and the Phase 7/8/9
benchmarks as evidence. It answers:

1. Is the 8-worker architecture optimal, and what actually bounds throughput?
2. How does the scheduling model (priority bands, barriers, dependency safety)
   affect utilisation and latency?
3. Where did the DEMO21 follow-up amplification come from, and does policy v2
   select better work without suppressing legitimate uncertainty?
4. What does the run consume (SQLite, WAL, raw responses, rendering, uploads),
   and which consumption is avoidable?
5. What are the biggest provider-latency/throughput levers, including the
   unusual input/output token imbalance?

The report deliberately separates **"execute the same requests faster"** from
**"send more concurrent billable requests."** Per the assignment, the ordering of
priority is: engineering quality, then correctness, then eliminating unnecessary
work, then efficient parallelism — never a dollar-budget argument.

**Read-only statement.** No production code, config, test, database or paused run
was modified. I read repository source and documents, read audit snapshots'
*reported* numbers, and ran one in-memory PyMuPDF render benchmark
(no DB, no project write). I did not open
`%LOCALAPPDATA%\Teikningayfirferd`, did not issue a provider call, and did not
resume DEMO21.

---

## Method & sources

Evidence used, with the strongest first:

- **Code (authoritative).** `visual_controller.py` (claim/dispatch loop
  `_run_concurrent` L1150–1225; worker isolation L536–563; request build
  L1791–1836; gate L262–297; render path L1428–1788),
  `visual_store.py` (atomic claim L236–269, `next_pending_priority` L228–234,
  `enqueue_tasks` L178–199), `storage.py` (WAL/synchronous/busy_timeout
  L1098–1116; tables L585–880), `visual_planning.py` (priorities and follow-up
  policy), `vision.py` (`resolve_max_output_tokens` L118–142; DeepSeek body
  L1073–1106), `deepseek.py` (pricing/normalisation), `constants.py`
  (token budgets L450–494), `desktop/src-tauri/src/jobs.rs` (visual args,
  `DEFAULT_VISUAL_CONCURRENCY = 8`), `desktop/bridge/bim_bridge.py`.
- **Measured run audits.** `AUDIT_LIVE_116_0.6.12_2026-10-13.md`,
  `AUDIT_WORKLOAD_EXPANSION_2026-10-13.md`,
  `REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`,
  `PHASE7_CONCURRENCY_RELEASE_REPORT.md`, and `snapshots/phase7/*.json`.
- **My own measurement.** A read-only PyMuPDF timing run over 30 of the 116 real
  PDFs at the production render config (`dpi=144`, `max_pixels=8_000_000`, PNG),
  mirroring `render_page`/`render_region`.

Numbers are labelled **measured** (read from persisted state or reproduced
here), **derived** (arithmetic on measured numbers) or **inferred/hypothesis**.

---

## Measured baseline

**Concurrency engine (code + audit).** A `ThreadPoolExecutor` bounded to
`max_concurrency` (live = **8**, engine clamp 1..32), with an in-flight claim
window of `2 × concurrency` = **16** tasks. Claiming is exactly-once via
`BEGIN IMMEDIATE` + `UPDATE … WHERE status='pending'` on an ordered index
(`idx_vtasks_claim`). Each worker thread lazily opens its **own** SQLite
connection (WAL, `synchronous=NORMAL`, `busy_timeout=30 000 ms`) and shares the
provider and a process-wide 429 brake. A per-request-fingerprint reservation
prevents duplicate billable calls. A **global priority-band barrier** runs one
priority band at a time, lowest number first, and fully drains it before the
next: `candidate_verify=5`, `page_overview=10`, `tile=20`,
`observation_extract=26`, `cross_compare=30`; follow-ups 12–18
(`FOLLOWUP_PRIORITY`).

**DEMO21 workload (measured).** Initial plan **2 156** tasks — `observation_extract`
1 166, `tile` 463, `cross_compare` 373, `page_overview` 116, `candidate_verify`
38. A single adaptive follow-up round added **5 184 `region_discovery`** tasks
(2.4×, all 116 pages, mean 44.7/sheet, max 354), one instant, round 1 of 2.
Trigger mix: `requires_inspection` 3 036, model-requested region 2 136,
`failed_task` 12. Of 7 695 flagged observations, **92 % were already
accepted** by the deterministic validator.

**Throughput and transport (measured).** 2 978 provider calls, **16.0 tasks/min**
overall at 8 workers, **0** rate limits, **0** HTTP non-200, **0** transport
failures. Derive latency: 8 workers ÷ (16/60 tasks/s) ≈ **30 s per call**.

**Tokens/cost (measured/derived).** 8.21 M input / **13.42 M output**
(output = 1.63× input; per call ≈ 2 757 in / 4 507 out). Provider-reported cost
$9.0542 at 2 978 calls. Given DeepSeek-flash peak prices (input miss $0.30/1M,
output $1.20/1M — 4× input — halved off-peak), output is **≈86 % of cost** and
input ≈14 %; a fixed provider call overhead dominates cost far more than images.

**Token budgets (code).** `max_output_tokens` per task: 12 288 for
`page_overview`/`tile`/`region_discovery`, 8 192 for the others. The visual step
sends **no** `thinking`/`reasoning_effort`/`image_detail`/`max_pixels` override,
so `thinking=None`, `reasoning_effort=None`, `max_output_tokens=None` (auto),
`dpi=144`, `max_pixels=8_000_000`, `image_detail` unset → provider defaults.

**Failures (measured).** 115 terminal failures, **110 = `finish_reason=length`
truncation** (3.9 % of terminal tasks), spread over dense structural sheets.
Truncation is **not retried by design**; partial observations are salvaged.

**Persistence (measured).** DB grew to **≈125 MB**; WAL steady ≈4.83 MB,
`quick_check=ok`. `visual_model_responses.raw_response TEXT` stores the full raw
response for every call (i.e. all output text, including any reasoning);
`visual_observations` held 30 894 rows. Stored bytes scale with output verbosity.

**Rendering (my measurement).** Page overview at 144 dpi capped to 8 Mpx:
**≈180 ms**, PNG **≈608 KB median** (max 936 KB). Region crop ≈600×500 pt:
**≈35 ms**, PNG **≈53 KB median**. Serial region rendering ≈**29 crops/s**.
A page overview is therefore ≈600 KB of base64 (~810 KB) upload per call, and
full-page CPU is ≈180 ms.

---

## Findings

**F1 — The bottleneck is provider inference latency (~30 s/call), not CPU,
SQLite, memory or network.** Rendering a crop is ≈35 ms and a full page ≈180 ms;
even the heaviest task (`cross_compare`: two full pages + crops ≈430 ms CPU) is
<1.5 % of a 30 s call. SQLite writes are short WAL transactions against an
index-seeking claim; the audits show no contention, lock or persistence error.
Memory in flight is a handful of sub-megabyte PNGs. **Consequence:** adding CPU
workers cannot help below the provider ceiling; the only throughput levers are
(a) less work per call, (b) fewer calls, (c) more provider parallelism *if* the
provider permits it. "8" is a provider-throughput question.

**F2 — The 8-worker default is not empirically optimal; it is a fixture default.**
It was chosen as the "fastest *stable*" setting from an **offline** benchmark
(60 synthetic tasks, 0.25 s injected latency). That curve is already strongly
sublinear (speedup 1 / 1.95 / 3.28 / **3.97** at 2/4/8) and the Phase 7 report
itself states the fixture "cannot model provider rate limiting" and that 8
"should be re-confirmed during the authorized live qualification" — which never
happened. The fixture's 0.25 s latency is ~120× smaller than the live ~30 s, so
band-barrier effects are over-represented and provider quota is absent. There is
no live evidence that 8 is optimal; there is live evidence of headroom (0 rate
limits at 8).

**F3 — The global priority-band barrier over-serialises the pipeline
(head-of-line blocking).** Because one band drains completely before the next,
`cross_compare` (30) for a pair (A,B) cannot start until **every**
`observation_extract` (26) for **all 116 pages** has finished, even though it
needs only A and B. Likewise `tile` waits on all `page_overview`; band tails
(e.g. `candidate_verify` 38, then 116 overviews) under-fill the 8 workers near
each boundary. This delays the value-producing cross-drawing stage and wastes
parallelism that is provably safe to expose at pair granularity.

**F4 — Follow-up amplification is marginal-value fan-out, not duplicate billing.**
v1 scheduled a paid crop for **every** `requires_further_inspection=1`
observation regardless of `validation_status`, and treated model-requested
regions created by follow-ups as new work — 5 184 tasks, 92 % re-inspecting
already-accepted reads; the recursive seed is why round 2 was expected to
amplify further. 0 duplicate `dedupe_key`, 0 duplicate billable calls. **Policy
v2** (low-trust-only eligibility, `(page, 64 pt) cell` anti-recursion,
`DEFAULT_FOLLOWUP_PER_PAGE_CAP=25`) correctly removes that class, keeping ≈1 637
of 4 261 pending round-1 tasks and stopping round-2 re-seeding — a real
correctness-preserving reduction. **Residual gap:** the largest *kept* bucket is
**first-pass model-requested regions (~1 532)**. These are genuine uncertainty
but their marginal value is unproven, and the `25/page` cap is a blunt policy
value with no measured recall effect.

**F5 — I/O and rendering waste relative to what the provider actually uses.**
`PROVIDER_NORMALIZE_MAX_PIXELS = 1300×1300 ≈ 1.69 Mpx` (code): the provider
downscales every image to ≈1.69 Mpx and caps ≈1 024 tokens/image. The engine
renders full pages up to **8 Mpx** — ≈4.7× more pixels than survive
normalisation — so a 608 KB PNG (≈810 KB base64) is largely discarded, at ≈180 ms
CPU. There is **no in-process render cache**: the PDF is reopened and the page
re-rendered for **every** task (`_open_source`→`close` per render), and
`cross_compare` re-renders both full pages plus crops. Only the *DB row* is
deduped by `image_sha256`, not the CPU render.

**F6 — The unusual output≫input token profile is the dominant cost and latency
driver, and it is not root-caused.** Output is 1.63× input and 4× the price;
with `thinking` unset the run inherits the provider default, and 110 truncations
show the 12 288-token budget is under pressure on dense sheets. The engine
already records `reasoning_tokens`, but the audits did not break them out, so it
is **not proven** how much of the 13.42 M output is reasoning versus JSON. Both
hypotheses (reasoning traces; verbose per-sheet JSON) point the same way: output
generation, not input/imaging, is the lever.

**F7 — DB growth is proportional to output verbosity.** The 125 MB is dominated
by full raw responses (every call's output text) plus 30 894 observation rows;
it is healthy (WAL steady, integrity ok), but retention is unbounded by content.

---

## Candidate improvements (each with a measurement plan)

Priority order follows the assignment. Items A–C and E–F **eliminate unnecessary
work**; D improves pipelining; G is the only item that *adds concurrent billable
requests* and is explicitly policy-gated.

**A. Per-task-kind output/reasoning policy (biggest single lever).**
Set an explicit reasoning policy per task kind instead of inheriting the provider
default: `thinking=false` (or `reasoning_effort=none`) for read-only
extraction/verification/region crops, retaining reasoning only where whole-sheet
discovery demonstrably needs it. This attacks cost, latency **and** truncation
(calls stop hitting the length limit) without changing the evidence-validation
contract.
*Measurement:* replay a fixed holdout. Read `visual_usage.reasoning_tokens` and
`output_tokens` per kind (already persisted) to quantify reasoning share; assert
output tokens/call and p95 latency fall; assert truncation rate falls; assert
finding recall/precision on the Phase 5F/5I holdout is not reduced. Prove on
`snapshots/phase5i/*` and a new A/B artifact. *This is "same requests, less work
each," not more concurrency.*

**B. Right-size full-page renders to the provider-normalisation budget.**
Render page overviews at the provider's effective budget (≈1.3–1.7 Mpx) while
keeping region crops at full effective dpi (the crop is what buys label
legibility: ≈1200 px over ≈600 pt ≈ 8.3 px/pt vs ≈0.55 px/pt for a normalised
A1). This preserves what the model actually sees while cutting PNG bytes ≈5× and
render CPU ≈4×.
*Measurement:* extend `tests/test_visual_rendering.py` and the render benchmark;
assert `effective_label_height_px` (post-normalisation) is unchanged; measure PNG
bytes, render ms and upload bytes; confirm identical downstream observation
counts offline.

**C. In-process, content-addressed render cache + per-worker document reuse.**
Cache rendered images by `(page_uid, render_kind, rect, dpi, max_pixels)` in a
bounded LRU shared across workers, and keep the source document open per worker
(reopen only when the `_verified_sources` hash/mtime changes). Eliminates
re-rendering the same full page across `page_overview`, `observation_extract`,
and both sides of `cross_compare`.
*Measurement:* instrument renders/task and PDF-opens/task (my benchmark shows
≈180/35 ms each); assert `visual_renders` dedupe and request fingerprints are
byte-identical; assert wall-clock and CPU drop on a page with many dependent
tasks. Local efficiency only — expected small wall-clock gain at ~30 s/call, so
it is justified by CPU/disk/memory hygiene, not headline throughput.

**D. Dependency-aware readiness gating instead of a global band barrier.**
Release a task when *its* inputs are terminal: a `cross_compare` for pair (A,B)
once A's and B's `observation_extract` are done; a `tile` once its page's
`overview` is done. Keeps correctness (still fails closed without inputs) while
letting the cross-drawing stage overlap the extraction of other pages.
*Measurement:* new scheduler test with a scripted dependency probe asserting
"no task starts before its declared prerequisites" (extend
`test_concurrency_preserves_priority_dependency_order`); assert an **identical
persistence signature** serial vs gated
(`test_serial_and_concurrent_persist_equivalent_content`); measure
time-to-first-`cross_compare` and wall-clock on a synthetic
dependency graph. **Must remain deterministic**; a race or non-reproducible
ordering is a release blocker, not a win.

**E. Coalesce adjacent follow-up cells and require marginal-resolution gain.**
Batch neighbouring flagged 64 pt cells within a radius into one larger crop (up
to a pt/image budget) instead of one call per cell, and only crop when the
crop's effective label height genuinely exceeds the overview's by a threshold
(i.e. the crop resolves something new).
*Measurement:* from the run's stored observations, compute crops/page,
**unique new observations per crop**, and holdout recall; assert recall is
preserved while crops/page falls. Keep every low-trust read eligible.

**F. Yield-based stopping rule for follow-ups.** Stop a page/round when the
observed marginal yield (new, non-duplicate observations per crop) drops below a
threshold, instead of a fixed cap.
*Measurement:* build the marginal-yield curve from the paused run's own
`region_discovery` outcomes (read-only) and pin it in `test_followup_policy.py`;
compare tasks retained vs policy v2's fixed 25/page at equal holdout recall.

**G. Measured provider-concurrency ramp — only after A–F (explicitly more
concurrent billable requests).** The 8-worker default is unproven; a controlled
ramp 8→12→16 on a disposable/authorized fixture, watching 429s, throughput and
p95 latency, would establish the real provider ceiling. This is a **policy
decision about sending more concurrent paid requests**, not a free speedup; it
must not precede work-reduction, and must respect the shared brake and one
global bounded gate (no second pool). *Measurement:* tasks/min, 429 count, p95
latency at each rung; stop at the first rung without throughput gain or with
429s.

**H. Bounded, auditable raw-response retention.** zlib-compress or separate the
reasoning trace in `visual_model_responses.raw_response`, or retain full text
only for incomplete/low-trust rows. *Measurement:* DB bytes/call before/after,
`quick_check=ok`, and proof that offline replay still works
(`raw_response_store.replay_validation`).

**I. Input-cache hygiene.** Keep the system prompt a stable prefix across calls
so provider input caching applies. *Measurement:* `cached_tokens` ratio from
`prompt_tokens_details` in `visual_usage`.

---

## Trade-offs

- **A reduces output but risks quality** if reasoning genuinely helps hard
  whole-sheet discovery. Mitigate with a *per-kind* policy (keep reasoning for
  discovery, drop it for extraction/verify), and never weaken the deterministic
  evidence bar. Fewer tokens is not automatically better; recall must be shown
  flat.
- **B/C** trade a small amount of code complexity for CPU/disk/byte savings that
  are small against a 30 s call; they are hygiene wins, not throughput wins. The
  cache must be invalidated on source change or it reintroduces the exact
  staleness the `_verified_sources` memo exists to prevent.
- **D** trades simplicity for parallelism. The band barrier is simple and
  provably dependency-safe; readiness gating must be proven deterministic and
  deadlock-free, or it is a net regression.
- **E/F** trade recall for volume. Coalescing risks losing a *small* label that a
  tight crop would have caught — exactly the class the follow-up exists for — so
  the threshold must be evidence-based, not aggressive.
- **G** trades cost/risk for speed and is the only "more billable concurrency"
  item; it should be the last, smallest, most reversible change.
- **H** trades raw-audit completeness for size.

---

## Failure modes

- **Reasoning disabled on the wrong task** → more hallucinated reads on dense
  sheets. Guard: per-kind policy + unchanged deterministic validation (which
  already rejects/quarantines weak evidence) + recall A/B.
- **Coalesced crop exceeds provider normalisation** → the very resolution sought
  is thrown away. Guard: cap merged crop pixels at the provider budget.
- **Render cache serves stale evidence after a source edit.** Guard: key on the
  source hash/mtime memo already used by `_verify_source_unchanged`.
- **Dependency gating starves or deadlocks** when a prerequisite fails
  permanently. Guard: fail-closed release (a failed prerequisite yields a
  `failed`/`incomplete` outcome, never an infinite wait) and a deterministic
  ordering test.
- **Concurrency ramp triggers 429 storms**; the shared brake serialises calls,
  but transport retries can repeat billable work. Guard: ramp one rung at a time
  and abort on the first 429 cluster.
- **Compression loses forensic detail** needed for adversarial review. Guard:
  keep full text for incomplete/low-trust rows and prove replay.

---

## Recommendation

Prioritise, in order:

1. **A — per-task-kind output/reasoning policy.** It is the largest lever on
   cost, latency and truncation simultaneously, changes no evidence semantics,
   and is measurable from data the engine already stores.
2. **B — right-size full-page renders,** and **C — render cache / document
   reuse.** Low-risk, provable, and they remove work the provider discards.
3. **E + F — evidence-based follow-up selection** (coalesce cells, require
   marginal-resolution gain, yield-based stop), building on the correct direction
   policy v2 already set, closing its residual model-requested-region gap.
4. **D — dependency-aware gating,** after it is proven deterministic.
5. **G — a measured concurrency ramp only last,** and only as an explicit,
   reversible policy decision about additional concurrent billable requests.

Keep the current correctness guarantees untouched throughout: exactly-once
claiming, the per-fingerprint reservation, the shared 429 brake, fail-closed
comparison, and the versioned/auditable follow-up policy. Do not resume the
paused DEMO21 under policy v1.

---

## Open questions

- Is thinking actually enabled in the run, and what share of the 13.42 M output
  is `reasoning_tokens`? (Answerable read-only from `visual_usage` /
  `usage_json` on a disposable snapshot.)
- Does per-task reasoning measurably improve recall, or only inflate output?
- What is the provider's true concurrent-request ceiling (429 boundary)?
- Under v2, is the `25/page` cap recall-neutral, and what is the true marginal
  value of first-pass model-requested regions (~1 532 kept)?
- Could `cross_compare` stream from completed pairs (D) without changing the
  determinism signature?
- How much of the 125 MB is raw responses vs observations, and is compression
  replay-safe?

---

## Confidence & limitations

- **High confidence (code + measured audits):** the concurrency mechanics
  (exactly-once claim, per-thread WAL connections, in-flight window, priority
  barrier), the priority values, the task distribution and follow-up
  attribution, transport cleanliness, token totals, truncation class and rate,
  DB growth, and the token-budget/render configuration. My render timings are
  reproduced measurements on the real PDFs at the production config.
- **Derived, not directly observed:** 30 s/call latency, ~86 % output cost
  share, and the output≫input interpretation. These follow from measured totals
  and verified pricing but were not instrumented per call.
- **Hypotheses:** that reasoning tokens (rather than verbose JSON) are the main
  output driver; that the provider's live concurrency ceiling exceeds 8; that
  the band barrier materially costs wall-clock at live latency. Each has an
  explicit measurement plan above.
- **Limitations:** I did not open the installed production database or make a
  live provider call, so the token imbalance is not root-caused here; the Phase
  7 benchmark is offline and fixture-bound; this is an independent research
  report, not an adversarial review, certification, or a guarantee of
  engineering correctness.
