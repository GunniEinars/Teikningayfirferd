# Stage 4C-2A — final worker-pilot validation and benchmark documentation correction (2026-10-25)

**Status:** implemented and documented locally, **unreleased**, not pushed, not installed.
The concurrent V2 worker pilot remains **OFF by default** and is not activatable by the
installed desktop shell. No provider call, OCR activation, packaging, installation, merge
or release was performed.

**Classification:** `STAGE 4C-2A CORRECTION PASSED — READY FOR FOCUSED VERIFICATION`.

**Owner authorization.** The project owner accepted the independent Stage 4C-2 verdict
**`STAGE 4C-2 INDEPENDENT TECHNICAL REVIEW PARTIAL — SPECIFIC ISSUE REMAINS`** and
authorized only a narrow correction of (A) inconsistent benchmark figures/provenance,
(B) explicit worker-count validation where zero was coerced to one, and (C) documentation
of the live request-ceiling scan limitation. The verified concurrency, ceiling, evidence,
Pause/Resume, crash-recovery and SQLite behavior was preserved. No scheduler, provider
path, schema, OCR, rendering, installed-GUI or release work is included.

## 1. Protected baseline and recovery checkpoint

Verified before any edit:

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `9a4f8c3786b394479880a0349e438d05c8fc3782` |
| Tree | `bb6e80af37f112aeba954557a97bdfd1d7dec9d8` |
| Reviewed implementation | `be1c7311b108897fb292b7b44c8920619f785525` (ancestor of HEAD: verified) |
| Worktree | clean, 0 modified/untracked |
| Tracked files | 658 |

Durable pre-edit recovery checkpoint (git-ignored):

`dist/recovery/stage4c2a-pre-edit-20261025-070756/`

| File | SHA-256 |
|---|---|
| `repo-all-refs.bundle` (complete history; `git bundle verify` okay) | `45265C113E9C568E405F2A5E479765BFAB889B542B30027FD544077110D2D96F` |
| `source-HEAD-9a4f8c3.zip` (git archive of HEAD) | `F9D86BEB92CFFC0F8C1A03DAA294146D79416A9E0EBCE5320ECE8B4202FFCD16` |
| `worktree-sha1-manifest.txt` (`git ls-tree -r HEAD`, 658 files) | `A486FFBC4F070237892CA712B7F2CEA2B51ABC0561BCFB54493A14016E84BAD9` |
| `BASELINE.txt` | `98DFB882400FAB097FABCCDC58BBE883F0DBF529FEDA8857A8BC53D559809877` |

The earlier Stage 4C-2 checkpoint used by the controlled benchmark was also verified:
`dist/recovery/stage4c2-pre-edit-20261024-235954/source-HEAD-695de81.zip` SHA-256
`A4DC3BF0E3731DE6314698136641F6263D8DEC70CCC9046EC991954A513A9AFA`, matching
`PHASE47`.

## 2. Correction A — benchmark documentation and provenance

### 2.1 Authoritative controlled values

The controlled accepted-baseline rows are in
`snapshots/stage4c2/baseline.json` (`generated_at` `2026-10-25T01:40:33Z`,
`interleaved_baseline: true`, baseline engine `accepted-695de810` = source
`695de81093fa520661a2f66b57e0a8741c508ee9` / tree
`3181e761d0174d99d3934a5368a90da970fee4c1`). At 48 files:

| Quantity | Value | Share / note |
|---|---:|---|
| V2 pass (median) | 7,399.4 ms | pass only; excludes fixture ingestion |
| Provider dispatch | 3,007.5 ms | 40.6% of pass |
| Rendering | 2,839.9 ms | 38.4% |
| Reassessment | 882.1 ms | 11.9% |
| Deterministic orchestration | 301.0 ms | 4.1% |
| Durable mirror | 136.3 ms | 1.8% |
| Plan | 99.9 ms | 1.3% |
| Durable plan | 5.1 ms | 0.1% |
| Uninstrumented residual | 127.6 ms | 1.7% |
| Complete discovery + extraction + indexing | 3,579.3 ms | extraction alone 2,771.7 ms |
| End-to-end (complete ingestion + pass) | 10,978.7 ms | 1.2158x vs candidate w4 9,030.2 ms |

All percentages and speed-ups were recomputed from the snapshot aggregate fields
(`pass_s_median`, `timings_ms_median`, `fixtures`), not copied from the earlier prose.
The instrumented stages plus the residual reconcile to the pass total.

### 2.2 Earlier figures that were wrong in the summary

The previous CHANGELOG baseline bullet mixed an earlier exploratory session and an
earlier fixture measurement: provider 2,949 ms / 54.9%, rendering 1,591 ms / 29.6%,
reassessment 430 ms, orchestration 149 ms, durable I/O ≈134 ms, and ingestion/extraction
≈2.10 s. Those values do not come from the controlled `baseline.json`; the ≈2.10 s figure
is extraction in the earlier candidate-engine sequential snapshot. They are no longer
presented as the controlled baseline.

### 2.3 Snapshot identification

- `snapshots/stage4c2/baseline.json` — **authoritative** controlled interleaved accepted
  baseline + candidate (8/24/48 files, 5 repeats, medians).
- `snapshots/stage4c2/sequential-baseline.json` — **earlier exploratory candidate-engine**
  snapshot (`2026-10-25T01:29:59Z`, `baseline_engine: bim_review_engine`, worker count
  `[1]`, no accepted source identity). It is **not** the accepted baseline; its 48-file
  pass median is 5.9267 s and its extraction is 2.1004 s, and those must not be mixed with
  the controlled values. The file is preserved unchanged.
- `snapshots/stage4c2/PROVENANCE.md` — new traceability record: accepted source SHA/tree,
  archive SHA-256, methodology, exact medians, residual, ingestion table, end-to-end table,
  the earlier-snapshot label and the reviewer's separate reproduction.

The independent reviewer's separately reported 48-file reproduction is recorded separately
and identified as reviewer measurement: accepted baseline 7.0807 s, candidate 1 worker
6.9434 s, 2 workers 6.1586 s, 4 workers 5.1095 s, 1.386x V2-pass and ≈1.233x end-to-end.
It is not presented as an implementer snapshot and was not re-run here.

### 2.4 Documentation corrected

CHANGELOG (Stage 4C-2 baseline bullet and the new Stage 4C-2A entry), PHASE47 §2.1/§6/§8,
README, TESTING, OPERATIONS, ARCHITECTURE, SECURITY, AGENTS and the new PROVENANCE record.
Historical measurements and historical phase reports were preserved; the earlier session
is labelled rather than deleted or rewritten.

## 3. Correction B — explicit worker-count validation

### 3.1 Before and after

Before (root cause):

- `bim_engine/v2_dev_runtime.py`: `count = int(worker_pilot or 1)`.
- `desktop/bridge/bim_bridge.py` pipeline path:
  `int(getattr(args, "v2_worker_pilot", 1) or 1)`.
- `desktop/bridge/bim_bridge.py` `v2-dev-run` path:
  `max(1, int(getattr(args, "worker_pilot", None) or 1))`.

Every one of those treats an explicit `0` as absent and silently changes the configuration.

After:

| Input | Result |
|---|---|
| Omitted / `None` | `1` (sequential default) |
| Explicit `1` | accepted |
| Explicit `2` / `4` | accepted only under `BIM_V2_DEV=1` + an authorized synthetic data root |
| Other counts | existing stress rules only (`worker_pilot_stress`, development-only, hard cap 8) |
| Explicit `0` / negative | `V2DevError`: "worker pilot count must be >= 1" |
| Boolean, float, string or other non-integer | `V2DevError`: "worker pilot count must be an integer…" |
| Malformed CLI text | argparse `type=int` refuses it with exit code 2 |
| Unauthorized synthetic/production root | existing refusal, unchanged |
| Environment variable alone | no activation; omitted count remains 1 |
| Installed shell | no forwarding argument (source guard test) |

The shared validator is authoritative. Both bridge entry points now validate before
recording the run mode or constructing/dispatching provider work:
`pipeline --v2-worker-pilot/--v2-worker-stress` and
`v2-dev-run --worker-pilot/--worker-stress`. The `max_workers` (pre-existing
deterministic-wave concurrency) coercion was deliberately **not** changed; it is outside
the worker-pilot contract.

### 3.2 Files changed (implementation commit)

`bim_engine/v2_dev_runtime.py`, `desktop/bridge/bim_bridge.py`,
`tests/test_stage4c2_worker_pilot.py`, `tests/test_bridge_v2_dev.py`.

Implementation commit: `399d0e8bbe22c84c6c31d83bf722c4c42a2d1995`
(`fix(stage4c2a): reject explicit invalid worker-pilot counts`).

## 4. Correction C — live request-ceiling scan limitation

Documented in PHASE47 §8, `OPERATIONS.md` §16 and `ARCHITECTURE.md` §24:

- with a live request ceiling, each admission scans `v2_requirement_results` for
  `provider_visual_read` rows **inside the same `BEGIN IMMEDIATE` admission transaction**;
- the synthetic mock benchmark supplies no live ceiling and therefore does not exercise
  this scan;
- the independent reviewer measured ≈0.4 ms per admission on a clean disposable database
  and ≈93.9 ms per admission on one with ≈20,003 historical provider rows (≈2.25 s extra
  for 24 requests), so it can affect throughput and SQLite contention on long-lived
  databases;
- the global request/content ceilings remain authoritative; no cached count, weaker atomic
  enforcement, schema change or new accounting mechanism was introduced;
- a future optimization (reconciled durable summary or indexed identity) requires separate
  authorization and correctness verification.

## 5. Preserved accepted behavior

Unchanged: exclusive `begin_provider_attempt` claiming; content leader/follower reuse;
stable engineering evidence/findings; human review preservation; atomic global/per-content
ceilings; durable Pause/Resume; Stop/crash recovery and `uncertain` no-automatic-replay;
historical/cumulative cost accounting; consent/source binding; development-only opt-in;
sequential default; Windows job-object isolation. No provider concurrency redesign and no
rendering implementation.

## 6. Verification (this session)

| Check | Result |
|---|---|
| `tests/test_stage4c2_worker_pilot.py` | **12 passed** |
| `tests/test_bridge_v2_dev.py` | **9 passed** |
| Combined focused batch (12 files: Stage 4C-2, bridge, content reuse, Stage 4C-1/4C-1R/4C-1R2/4C-1R2-F1, provider, orchestrator, Phase 7 DEV/lifecycle restart) | **188 passed, 0 failed, 0 skipped** (86.29 s) |
| Live-consent / production-runtime / real-project trial contract tests (`test_v2_live_desktop.py`, `test_v2_production_runtime.py`, `test_v2_real_project_trial.py`) | **48 passed, 0 failed, 0 skipped** (55.36 s; offline/contract only, no network) |
| Re-run of the two directly changed test files after formatting tidy | **21 passed** (40.56 s) |
| Desktop `npm run typecheck` | passed |
| Bridge CLI help | `pipeline --v2-worker-pilot/--v2-worker-stress` and `v2-dev-run --worker-pilot/--worker-stress` present |
| Benchmark harness `--help` | imports and parses normally |
| Local markdown links (changed docs) | verified after this record was added |
| Full Python suite (2,214 tests) | **not re-run** (owner instruction: do not repeat the whole adversarial review) |
| Synthetic performance benchmark | **not re-run** (documentation correction only; no measurement rewritten) |
| Rust/Tauri tests | **not re-run** (no Rust source change) |
| Real provider, OCR or customer data | **not used** |

The regression tests prove: omitted → 1; explicit `0`/negative → error; explicit 1
accepted; 2/4 follow the existing authorization rules; outside authorization rejected;
malformed input has a clear error; environment alone does not activate; the installed
shell forwards nothing; sequential worker=1 behavior is unchanged. The consent/runtime
batch also re-exercised the content-bound live route, atomic accounting and
`max_requests` ceilings offline; it made no provider call.

## 7. Version decisions

**No version constant changed.** `V2_DEV_RUNTIME_VERSION` remains `1.2.0`,
`V2_WORKER_PILOT_VERSION` remains `1.0.0`, provider-integration contract remains `1.2.0`,
durable lifecycle/attempt-history formats remain `1.1.0`, and schema is unchanged. The
correction tightens validation of a still-unreleased configuration contract and adds no
persisted compatibility surface; a version bump would imply a compatibility change that
does not exist.

## 8. Documentation and commits

Documentation successor commit covers: `CHANGELOG.md`,
`PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`, this record, `README.md`, `TESTING.md`,
`OPERATIONS.md`, `ARCHITECTURE.md`, `SECURITY.md`, `AGENTS.md` and
`snapshots/stage4c2/PROVENANCE.md`. Its SHA is reported in the final handover.

No push, merge, tag, installer, package or release was performed. No installed application,
production database, historical SLN21/DEMO21 run, customer drawing, credential, DPAPI
secret or provider endpoint was read or modified. No cloud state was changed.

## 9. Readiness

`STAGE 4C-2A CORRECTION PASSED — READY FOR FOCUSED VERIFICATION`.

This is an implementer report. It is not an independent review or certification. Focused
independent confirmation should re-check the three corrected items and confirm that the
independently verified concurrency behavior is unchanged. Stage 4C-3 and rendering
optimization remain unauthorized and not started.
