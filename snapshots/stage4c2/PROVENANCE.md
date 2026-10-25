# Stage 4C-2 snapshot provenance

This file is the traceability record for `snapshots/stage4c2/`. It does not
change benchmark execution or rewrite any measured value. The JSON snapshots are
generated artifacts; do not edit their measurements by hand.

## 1. Authoritative controlled baseline

`baseline.json` is the authoritative Stage 4C-2 comparison.

| Item | Value |
|---|---|
| Generated | `2026-10-25T01:40:33Z` |
| Mode | candidate + interleaved accepted baseline (`interleaved_baseline: true`) |
| Accepted baseline engine | `accepted-695de810` |
| Accepted source commit | `695de81093fa520661a2f66b57e0a8741c508ee9` |
| Accepted source tree | `3181e761d0174d99d3934a5368a90da970fee4c1` |
| Source archive | `dist/recovery/stage4c2-pre-edit-20261024-235954/source-HEAD-695de81.zip` |
| Source archive SHA-256 | `A4DC3BF0E3731DE6314698136641F6263D8DEC70CCC9046EC991954A513A9AFA` |
| Candidate engine | `bim_review_engine` (current source) |
| Harness | `bim_review_engine/tools/benchmark_stage4c2.py` |
| Fixture | deterministic synthetic PDFs: sizes 8, 24, 48 (half native, half scanned twin) |
| Provider | deterministic scripted mock; **artificial** 120 ms latency per call |
| Repeats | 5 per (size, mode, worker) |
| Aggregate | median over repeats |
| Isolation | one subprocess per scenario; each worker count runs a clone of the same prepared run database |

The accepted baseline rows are the `mode: "baseline"` aggregates inside
`baseline.json`. The candidate rows are `mode: "candidate"`. Baseline and
candidate were interleaved in the same session, so host load affects both.

## 2. Controlled 48-file results

V2 pass medians (the pass excludes fixture ingestion):

| Row | Pass (s) | Source |
|---|---:|---|
| Accepted baseline (`695de810`) | 7.3994 | `baseline.json` aggregate |
| Candidate w1 | 7.3538 | `baseline.json` aggregate |
| Candidate w2 | 6.4783 | `baseline.json` aggregate |
| Candidate w4 | 5.4509 | `baseline.json` aggregate |

V2-pass speedup against the accepted baseline: w2 = 1.1422x, w4 = 1.3575x.
Candidate w1 / accepted baseline = 1.0062x (sequential path unchanged within
noise).

Instrumented accepted-baseline stages at 48 files (`timings_ms_median`). Shares
are of the 7.3994 s pass; the final row is time inside the pass that no runtime
stage instrumented, so the listed rows plus the residual reconcile to 100%:

| Stage | ms | Share of pass |
|---|---:|---:|
| Provider dispatch (24 x 120 ms artificial) | 3,007.5 | 40.6% |
| Page rendering | 2,839.9 | 38.4% |
| Reassessment | 882.1 | 11.9% |
| Deterministic orchestration | 301.0 | 4.1% |
| Durable mirror | 136.3 | 1.8% |
| Plan | 99.9 | 1.3% |
| Durable plan | 5.1 | 0.1% |
| Uninstrumented residual | 127.6 | 1.7% |
| **V2 pass total** | **7,399.4** | **100%** |

Ingestion is measured separately by building the fixture once, outside the V2
pass. The complete discovery/extraction/index total is **3.5793 s** at 48 files;
extraction alone is 2.7717 s:

| Size | Discovery (s) | Extraction (s) | Indexing (s) | Complete total (s) |
|---:|---:|---:|---:|---:|
| 8 | 0.0668 | 0.4195 | 0.0652 | 0.5515 |
| 24 | 0.2052 | 1.3400 | 0.1759 | 1.7211 |
| 48 | 0.4375 | 2.7717 | 0.3701 | 3.5793 |

End-to-end (complete ingestion + V2 pass), accepted baseline vs candidate w4:

| Size | Baseline (s) | Candidate w4 (s) | Speed-up |
|---:|---:|---:|---:|
| 8 | 1.6588 | 1.3409 | 1.2371x |
| 24 | 5.2177 | 4.2949 | 1.2149x |
| 48 | 10.9787 | 9.0302 | 1.2158x |

These are synthetic measurements with an artificial latency. They are **not**
real DeepSeek throughput, billing or provider-side concurrency evidence.

## 3. Earlier candidate/sequential snapshot (NOT the accepted baseline)

`sequential-baseline.json` is an **earlier exploratory snapshot**, not the
accepted baseline:

| Item | Value |
|---|---|
| Generated | `2026-10-25T01:29:59Z` |
| `candidate_engine` | `bim_review_engine` |
| `baseline_engine` | `bim_review_engine` |
| Worker counts | `[1]` only |
| Accepted source SHA recorded | **none** |
| Status | earlier candidate-engine sequential run; superseded by the controlled interleaved `baseline.json` |

Do **not** cite `sequential-baseline.json` as the accepted `695de810` baseline,
and do not mix its stage shares or fixture timings with `baseline.json`. Its
48-file pass median is 5.9267 s and its 48-file extraction time is 2.1004 s;
neither belongs in the controlled comparison. The historical file is preserved
unchanged so the earlier session remains auditable.

## 4. Independent reproduction (reviewer-reported, separate identity)

The independent Stage 4C-2 acceptance review separately reproduced the 48-file
comparison and reported:

| Item | Reviewer-reported value |
|---|---:|
| Accepted baseline | 7.0807 s |
| Candidate 1 worker | 6.9434 s |
| Candidate 2 workers | 6.1586 s |
| Candidate 4 workers | 5.1095 s |
| Four-worker V2 speed-up | 1.386x |
| End-to-end speed-up | approximately 1.233x |

These are **independent reviewer measurements**, not implementer measurements,
and they are not stored in these JSON snapshots. They must remain separately
identifiable from the controlled snapshot above; the small absolute-time
difference is host/session variance, and both report the same qualitative
conclusion (about 1.36-1.39x four-worker V2-pass improvement).

## 5. Rule for future readers

- Extraction alone, complete ingestion, V2-pass wall time, end-to-end wall time,
  instrumented stage durations and uninstrumented residual time are different
  quantities. Do not present one as another.
- Do not compare measurements across different sessions or snapshot files unless
  both are explicitly interleaved in the same session.
- `snapshots/stage4c2/baseline.json` is the only accepted-baseline source for the
  Stage 4C-2 figures.
