# RELEASE P2 — SMALL TEXT-ONLY LLM QUALIFICATION

**Date:** 2026-11-03
**Source baseline:** `a89aaaa` (RELEASE P1)
**Contract:** 1.32.1, assistant 1.2.0
**Fixture:** fresh 44-sheet production run from Release P1
**Evidence:** `snapshots/release_p2/qualification.json`
**Production changes in this phase:** **none**
**Verdict:** **TEXT-LLM NO-GO FOR RELEASE INTEGRATION**

---

## 1. Architectural decision

Vision-language models are out of scope for this release. No VLM inference,
image crops, multimodal projectors or new vision benchmarks were run. The
deterministic engine remains the only authority for measurements, identities,
comparisons, findings, coverage and review state.

The only candidate role evaluated was a small **text-only local model** that:

1. interprets a typed question and selects one allowlisted assistant intent;
2. the existing deterministic assistant answers the intent from
   `build_review_contract`;
3. optionally, the model renders that authoritative answer.

The model is never allowed to create or confirm an engineering fact, never gets
database write authority and is never used during automatic drawing analysis.

## 2. Reused production architecture

| Existing component | Role in the test |
|---|---|
| `review_assistant.answer_question` | authoritative deterministic answer and intent |
| `SUPPORTED_INTENTS` (17 families) | allowlist for LLM intent routing |
| `validate_context` | project/run/record validation for selected finding/comparison |
| `build_review_contract` | the only fact source |
| Rust/Python bridge and Results navigation | unchanged; no new UI |

No second chat interface, database, tool set or provider path was created.

## 3. Model qualification

| Item | Value |
|---|---|
| Candidate 1 | `Qwen3.5-4B-Q4_K_M.gguf` — 2,740,937,888 bytes, SHA-256 `00FE7986…11A4`, Apache-2.0, 4.2B parameters |
| Candidate 2 | `Qwen3-4B-Q4_K_M.gguf` — 2,497,280,256 bytes, SHA-256 `7485FE6F…FDF5`, Apache-2.0 |
| Runtime | llama.cpp `llama-server` build 10453, commit `3cb7ffb1a`, Windows x86_64, CPU |
| Transport | loopback `127.0.0.1:18085`, OpenAI-compatible chat completions |
| Thinking | disabled with `chat_template_kwargs.enable_thinking=false`; without it both models spent the whole token budget on reasoning and returned no answer |
| Cloud / API key | none |
| Repository change | none; weights remain outside Git |

Both models were already present locally; nothing was downloaded into the
repository.

## 4. Benchmark design

Sixteen questions on the real 44-sheet contract:

- direct supported questions (overview, counts, equal comparisons, coverage, OCR,
  finding by id);
- natural Icelandic rephrasings;
- English questions;
- selected finding and selected comparison context;
- a false-presupposition question ("the biggest defect");
- a non-existent finding id;
- an off-topic question.

Three modes:

- **A — existing deterministic assistant, unchanged.** It interprets the raw
  question itself.
- **B — LLM intent routing.** The model selects one allowlisted intent
  (`unsupported` or `context.record` allowed); the deterministic assistant then
  answers that intent's canonical question. The model never writes the answer.
- **C — LLM rendering.** The model rewrites the deterministic answer; a
  deterministic validator rejects new numbers, new drawing identifiers or
  certainty claims not present in the authoritative answer.

## 5. Results

### 5.1 Intent routing (mode B)

| Model | Expected intent matched | Completed requests | Timeouts at 10 s |
|---|---:|---:|---:|
| Qwen3.5-4B | 14/16 | 14/14 | 2 |
| Qwen3-4B | 13/16 | 13/13 | 3 |

Every **completed** routing request selected the expected intent. The timeouts
were the first two or three requests, each carrying a fresh ~2,000-token system
prompt; CPU prefill exceeded 10 s. Once the system prompt was cached, calls took
**2.4–4.2 s** (median ≈ 2.7 s, p90 ≈ 4.2 s).

The deterministic assistant matched the expected intent in **12/16**:

- `S08` "Hversu margir samanburðir reyndust eins?" → `comparisons.count`
  instead of `comparisons.equal`;
- `S09` "…hve margar athugasemdir eru skráðar?" → `findings.list` instead of
  `findings.count`;
- `S10` and `S11` (English) → `unsupported`.

Mode B repaired exactly those four cases. This is a real but narrow
conversational benefit.

### 5.2 Free-form rendering (mode C)

| Model | Fidelity OK | Timeouts | New numbers | New identifiers | Certainty claims |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B | 5/12 | 6 | 0 | 0 | 1 |
| Qwen3-4B | 7/12 | 5 | 0 | 0 | 0 |

Completed renderings took **5.8–9.9 s**; the rest hit the 10 s timeout. No
rendering invented a number or identifier, but latency is impractical and the
rendering adds no factual value over the deterministic answer. The one certainty
flag was a correct negation ("er ekki staðfestur galli") that the naive phrase
guard cannot distinguish; it does not change the latency conclusion.

### 5.3 Runtime cost

| Metric | Qwen3.5-4B | Qwen3-4B |
|---|---:|---:|
| Peak RSS | 6.2 GB | 5.0 GB |
| Model load | ≈ 5.5 s | ≈ 5.5 s |
| Cold first prompt | > 10 s | > 10 s |
| Warm routing | 2.4–4.2 s | 2.4–4.2 s |
| Tiny warm request | 0.38–0.79 s | 0.30–0.45 s |

## 6. Strict integration gate

| Gate | Result |
|---|---|
| Measurable conversational benefit | **Pass, narrow**: 12/16 → 16/16 expected intent (warm), only on rephrased and English questions |
| No unsupported engineering assertions | **Pass by construction**: final answers come only from `answer_question` |
| Practical latency budget | **Fail for a first release**: cold > 10 s, warm median 2.7 s, p90 4.2 s |
| Reliability | **Conditional**: cold timeouts require a fallback; no warm errors |
| Free-form rendering | **Fail**: 5.8–9.9 s and 42–58 % timeouts |
| Bundle / licence / size | Model cannot be bundled without a separate size/licence/runtime acceptance gate; not attempted |
| Non-blocking analysis | No inference during analysis; only an on-demand path was tested |

The benefit is a handful of intent-routing repairs that a deterministic synonym
rule could provide with no runtime cost. The optional model would add a 5–6 GB
process, a cold path longer than 10 s, and a packaging/licensing decision that is
explicitly outside this release.

## 7. Decision

**TEXT-LLM NO-GO.** Do not integrate a text model in this release.

- The existing deterministic assistant is preserved and remains the only
  conversational layer.
- No model, provider, API key, cloud call, weight file or runtime dependency is
  added to the application or installer.
- No Results UI or bridge change is made.
- The measured narrow benefit is recorded for a future, separately authorized
  slice; the recommended alternative is deterministic synonym coverage for
  rephrased and English intent phrases.

## 8. What was actually exercised

- 2 locally available text-only GGUF models, one loopback llama.cpp server.
- 16 questions × 2 models in mode B; 12 deterministic answers × 2 models in
  mode C.
- Production `answer_question`, `SUPPORTED_INTENTS` and `validate_context`,
  with a real selected-finding and selected-comparison context.
- No installed/frozen GUI, no production database, no provider, no VLM, no model
  packaging.

## 9. Limitations

- The 16-question set is small and drawn from one real contract; it is a
  qualification, not a linguistic benchmark.
- CPU-only inference on this host; a GPU or a different runtime would change
  latency, not the grounding conclusion.
- The prompt-cache effect means cold latency depends on process lifetime; a
  production adapter would need an explicit warm-up and a hard fallback.
- No free-form rendering quality rubric beyond numeric/identifier fidelity and a
  certainty-phrase guard.
