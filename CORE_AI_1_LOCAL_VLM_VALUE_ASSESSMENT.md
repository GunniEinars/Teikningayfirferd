# CORE-AI-1 — Local VLM Engineering Value, Drawing Q&A & Go/No-Go Qualification

**Date:** 2026-11-02  
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`  
**Branch:** `review/stage3-source-freeze-2026-10-23`  
**Starting / ending HEAD:** `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472`  
**Starting / ending tree:** `b8b0dd90e8b37ae667f472a9f799f1996a96db0a`  
**Production source changed:** **NO**  
**Evaluation artifacts:** `snapshots/core_ai_1/`

---

## 0. Executive verdict

| Question | Verdict |
|---|---|
| Does the current local VLM add independently verified engineering value beyond the deterministic pipeline? | **NO — NOT PROVEN.** 10/10 tasks were advisory-only; 0 admitted bindings, 0 comparisons, 0 findings. |
| Does the current local VLM improve grounded Icelandic drawing Q&A over the existing facts-based assistant? | **NO.** The VLM produced 0/16 acceptable core answers and 0/8 acceptable adversarial answers; two answers invented engineering facts. |
| Does a locally available small text model improve grounded Q&A? | **NO.** Qwen3-4B refused 8/8 adversarial questions, but 0/5 core answers were fully correct and it added unsupported claims. |
| Is a visual on-demand PDF-region Q&A feature implemented? | **NO.** It is not present in production code. |
| Should the current VLM remain in the active architecture? | **REMOVE from the active architecture** (Option A). Code and model artifacts are preserved; this is not authorization to delete them. |
| If a future VLM earns its place, which runtime? | **Embedded llama.cpp** is the only measured runtime with an app-owned, loopback-only, single-installer lifecycle. Ollama is not suitable for the intended self-contained product. |
| Final model-value decision | **VLM VALUE NOT PROVEN.** |
| Final runtime decision | **DEFER RUNTIME SELECTION** until a model earns its place; provisional preference is embedded llama.cpp. |

The deterministic engine is the product. The existing facts-based assistant is the trustworthy Q&A layer. The current VLM is neither an engineering engine nor a reliable conversational layer.

---

## A. Verified repository and AI architecture baseline

### A.1 Repository verification

| Item | Observed |
|---|---|
| `git rev-parse --show-toplevel` | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| HEAD | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` |
| Tree | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Tracked diff | **None** |
| CORE-Q8/Q9 untracked artifacts | Present, preserved |
| CORE-Q10 preservation record | `snapshots/core_q10/preservation.json` — **25/25 SHA-256 and byte-length matches, BAD=0** |
| Installed production data | Not read, not written, not migrated, not resumed |

The six pre-existing untracked CORE-Q8/Q9 files and directories remain untouched. No CORE-Q8/Q9/Q10 source or artifact was modified.

### A.2 What is actually integrated

There are **three distinct AI-adjacent paths**, not one:

1. **Deterministic engineering + facts-based review assistant**  
   `bim_engine/review_assistant.py` (`answer_question`, `interpret_question`, `retrieve_facts`) over `build_review_contract`. No model, no network, no provider. This is the shipped Q&A.

2. **Bounded advisory local VLM pass**  
   `bim_engine/vlm_assist.py` + `bim_engine/local_vlm.py`, exposed by the source CLI (`--local-vlm`) and the Python bridge (`vlm-assist`, `--local-vlm`). It uses a **hardcoded** `LocalLlamaCppProvider` and `LocalLlamaServer`; it does **not** use the Ollama provider in `vision.py`. It can only produce `visual_candidate_not_verified`; it cannot admit a subject, create a comparison or create a finding.

3. **Other provider scaffolding**  
   `vision.py` contains `OllamaVisionProvider` and cloud providers (including DeepSeek). These are outside the local engineering VLM path. Cloud use is forbidden by this task and was not used. The desktop shell does not forward `--local-vlm`; the installed application cannot currently activate the local VLM pass through the GUI.

### A.3 Current model identity and runtime

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3-VL-2B-Instruct-GGUF`, revision `52d6c8ffea26cc873ac5ad116f8631268d7eb503` |
| Quantization | `Q4_K_M` language model + `Q8_0` vision projector |
| LM bytes / SHA-256 | `1,107,409,952` / `089d75c5…` (verified) |
| mmproj bytes / SHA-256 | `445,053,216` / `f9a68fab…` (verified) |
| Runtime | llama.cpp **b12017**, Windows Vulkan x64 |
| Runtime bundle | `llama-server.exe` 9,728 bytes + DLLs; total **100.6 MB** |
| Backend observed | Vulkan0, Intel Arc integrated graphics, shared memory |
| Default CPU fallback | 8 threads, `gpu_layers=0`; CPU-only works but is slower |
| Context / outputs | 8192 context, reasoning disabled, image budget 1,024 tokens |
| License | Apache-2.0 |

The model and runtime are **outside the repository** and are **not packaged** into the installer. The frozen build explicitly refuses local VLM until an authorized packaging slice (`frozen_build_refusal()` in `local_vlm.py`).

---

## B. Existing AI capability inventory

Status legend: **IMPLEMENTED** (source exists), **INTEGRATED** (reachable from a shipped path), **TESTED** (exercised), **INCOMPLETE**, **MISSING**.

| # | Component | Source / function | Caller / path | Status | Tests / limitations |
|---|---|---|---|---|---|
| 1 | Local VLM model files | External manifest `snapshots/wp4a/model_manifest.json` | `load_local_vlm_assets` | IMPLEMENTED, TESTED | Hashes verified; not packaged |
| 2 | Model identity / version | Manifest, `LocalVlmAssets` | Status + inference | IMPLEMENTED, TESTED | Qwen3-VL-2B, revision pinned |
| 3 | Quantization / runtime | Q4_K_M + Q8_0 mmproj; llama.cpp b12017 Vulkan | `LocalLlamaServer` | IMPLEMENTED, TESTED | CPU and Vulkan measured |
| 4 | Initialization | `LocalLlamaServer.start`, `_free_loopback_port` | `run_vlm_assist` | IMPLEMENTED, TESTED | Cold load 4.2 s Vulkan / 7.6 s CPU |
| 5 | Crop selection / preprocessing | `vlm_assist.plan_vlm_tasks`, `_render_task_crop` | `run_vlm_assist` | IMPLEMENTED, TESTED | Candidate allowlist is engine-computed |
| 6 | Page rendering / coordinate mapping | PyMuPDF render path in `vision.py` / `vlm_assist.py` | Crop renderer | IMPLEMENTED, TESTED | Persisted coordinates stay in stored frame |
| 7 | Model invocation / timeouts | `_post_json`, `LocalLlamaCppProvider.analyze` | VLM pass | IMPLEMENTED, TESTED | 180 s default; cancellation supported |
| 8 | Structured output | `LocalLlamaCppProvider._parse` | VLM pass | IMPLEMENTED, TESTED | Strict candidate allowlist; contradictions refused |
| 9 | Deterministic validation | `vlm_assist` validation block | VLM pass | IMPLEMENTED, TESTED | **No deterministic verification path existed for any of the 10 real tasks** |
| 10 | Evidence provenance | JSON report, task/crop hashes, `visual_candidate_not_verified` | `run_vlm_assist` | IMPLEMENTED, TESTED | No DB/schema change |
| 11 | Failure / refusal | abstain, validation reasons, provider errors, partial report | VLM pass | IMPLEMENTED, TESTED | A failure is recorded; never a fallback |
| 12 | Analysis-stage integration | `cli.py --local-vlm`; bridge `vlm-assist` | Source CLI / bridge | **INCOMPLETE** | Desktop shell does not forward it; installed GUI cannot activate it |
| 13 | Visual task scheduling | `plan_vlm_tasks` benefit-aware scoring | VLM pass | IMPLEMENTED, TESTED | Cap defaults to 20, per-page 1; 10 tasks used |
| 14 | Post-analysis Q&A | `review_assistant.answer_question` | Results UI / bridge | IMPLEMENTED, INTEGRATED, TESTED | Deterministic; no model |
| 15 | Drawing search / retrieval | `review_contract`, inventory, evidence links | Assistant | IMPLEMENTED, TESTED | Scope-aware; unknown references refused |
| 16 | SQLite evidence retrieval | `storage.py`, `IndexStore`, contract | Assistant / VLM | IMPLEMENTED, TESTED | Read-only in this evaluation |
| 17 | PDF page/region linking | Evidence links, viewer payload | Results / PDF | IMPLEMENTED, TESTED | No model-driven region Q&A |
| 18 | Local language generation | — | — | **MISSING** | Only the deterministic assistant exists; the model Q&A harness is evaluation-only |
| 19 | Frozen Windows model/runtime | — | — | **MISSING** | Frozen builds refuse local VLM; no llama.cpp/model packaging |
| 20 | Hardware requirements | Measured below | — | TESTED | 32 GB RAM, Intel Core Ultra 7 255U, Intel Arc iGPU |

**VLM analysis and drawing Q&A do not share a production model.** Analysis uses Qwen3-VL-2B/llama.cpp only in the explicit source/bridge pass. Q&A uses a deterministic Python assistant with no model. The Ollama provider is separate scaffolding and is not used by `vlm_assist`.

---

## C. Historical VLM benchmark findings

Preserved evidence: `C:\Users\goe\wp3_vlm_benchmark\results\`, `snapshots/wp4a/`, `snapshots/wp4b/`, `snapshots/wp5/`, `snapshots/wp6/`, and the repository documents.

| Model / run | Visual result | False-confident | Engineering admissions | Memory | Notes |
|---|---:|---:|---:|---:|---|
| Qwen3-VL-2B Q4_K_M (WP3) | **23/28** | **5** | 0 | 5,593 MB | 17 element-dimension, 9 view-identity, 2 ambiguity cases |
| LFM3-VL-2B Q4_K_M (WP3) | **23/28** | **5** | 0 | 2,574 MB | Tied on this set at ~46 % of peak RSS; LFM Open License |
| PaddleOCR-VL-1.6 (WP3) | 0 scored | 0 | 0 | 2,162 MB | Document parser, not a general drawing VLM |
| WP4A integrated 44-sheet | 6 planned, 6 calls | 2 self-contradictory | **0** | 4.9 GB | 4 advisory candidates, 0 admitted |
| WP4B after pass | 10 calls, 8 candidates | 2 refused | **0** | — | Every eligible question remained advisory-only |
| WP5 region probe | 6 crops | 6/6 chose a different line than the supported line | **0** | — | Widening the line window recovered 0 comparisons |
| WP6 assistant | n/a | n/a | 0 | — | 20 review findings corrected in WP6-CR |

Critical historical facts:

* The claim that Qwen3-VL-2B was clearly the strongest tested model is **not supported by the preserved per-case data**: LFM3-VL-2B tied it at 23/28 with the same five false-confident failures and less than half the peak memory.
* Every earlier VLM-assisted engineering experiment produced **zero** additional confirmed comparisons.
* The WP3 post-analysis Q&A output was degenerate for 5 of 6 questions; the model was already unsuitable for free-form Icelandic even before CORE-AI-1.
* The 44-sheet deterministic pipeline is materially stronger now (CORE-Q1–Q10). That does **not** make VLM assistance more useful; it leaves only tasks that are advisory by construction.

---

## D. Independent real and synthetic test labels

Full machine-readable labels: `snapshots/core_ai_1/ground_truth.json`.

### D.1 Real, source-inspected

| Population | Count | Label | Use |
|---|---:|---|---|
| Repeated grid-span relationships on `SHEET-010` / `SHEET-012` | 4 values × 2 sheets = 8 observations | **SOURCE_INSPECTED** | Positive equality evidence from CORE-Q10 |
| Different-value inset/face readings | **7 observations** (6 unique values) | **SOURCE_INSPECTED** | Negative refusal evidence from CORE-Q10 |
| CORE-Q10 selected readings left unconfirmed | 10 | **PENDING_ENGINEER_REVIEW** | Not counted as correct |
| Pending repeat groups | 9 | **PENDING_ENGINEER_REVIEW** | Not counted as correct |
| WP3 rendered crops | 17 cases / 28 variants | **SOURCE_INSPECTED** | Preserved builder/source labels |
| CORE-AI-1 VLM tasks | 10 | 3 **SOURCE_INSPECTED**, 7 **UNKNOWN** | 3/3 inspected proposals were wrong |
| CORE-Q10 classifications | 108 | **NOT 108 certified cases** | Read-only classifications |

The deterministic engine's own output is **not** independent ground truth. The CORE-Q10 108 classifications are **not** 108 engineer-certified results.

### D.2 Synthetic, production-pipeline

| Population | Count | Result |
|---|---:|---|
| CORE-Q8 synthetic admission/refusal matrix | 15 | **15/15 passed** |
| CORE-Q10 adversarial grid fixtures | 24 | **24/24 passed** |
| Synthetic cases with a VLM-eligible annotation | 1 of 15 | 0 planned (no candidates) |

The synthetic matrix proves admission/refusal behaviour, not real-world engineering accuracy. It also shows that when the deterministic pipeline resolves or explicitly refuses a case, the VLM has nothing legitimate to add.

---

## E. Deterministic baseline measurements

Fresh isolated 44-sheet run (`%TEMP%\kilo\core_ai_1`, production functions, no provider, no network):

| Metric | Result |
|---|---:|
| Recognized sheets | 44 |
| Identity agreement (filename vs title block) | 44 agree, 0 disagree |
| Native dimension annotations | **2,983** |
| Supported annotations | **1,602** |
| Native subject observations | **55** |
| Current comparisons | **13** |
| Equal / different | **13 / 0** |
| Findings | **1** (inquiry) |
| Confirmed real discrepancies | **0** |
| Pairs considered / admitted / suppressed | 25 / 13 / 12 |
| Related page pairs without subject | 108 |
| Contract / native comparison versions | 1.32.0 / 1.14.0 |
| `INDEX_RULE_VERSION` | 2.7.4 |

Timings on the test host:

| Stage | Seconds |
|---|---:|
| Extract | 13.324 |
| Index | 35.685 |
| Detect | 1.48 |
| Native V1 comparison | 0.3 |
| CORE-Q10 grid classification (historical) | 10.16 |

This reproduces the accepted 44-sheet baseline. The result does not change when the VLM pass is enabled; the VLM cannot create comparisons or findings.

---

## F. Engine + VLM measurements

Primary run: 10 tasks, Vulkan, no cache, verified source bytes, same isolated run.

| Metric | Result |
|---|---:|
| Eligible annotations | 1,159 |
| Annotations with candidates | 509 |
| Tasks planned / executed | 10 / 10 |
| Model calls | 10 |
| Advisory visual candidates | 10 |
| Deterministically confirmed | **0** |
| Engineering-admitted bindings | **0** |
| Comparisons created | **0** |
| Findings created | **0** |
| Tasks with a deterministic verification path | **0** |
| Wall time | 310.97 s |
| Seconds per task | **31.1** |
| Model load | 4.17 s |
| Peak RSS | **4,872.9 MB** |
| Status | `partial` — bounded budget (384 more eligible questions) and 650 annotations with fewer than two candidates |

CPU-only smoke (2 tasks):

| Metric | Result |
|---|---:|
| Inference | 89.2 s |
| Seconds per task | **44.6** |
| Model load | 7.6 s |
| Peak RSS | **3,208.4 MB** |
| Confirmed / admitted | 0 / 0 |

### F.1 Why the tasks cannot become engineering results

Every one of the 10 selected tasks had `verification_class = advisory_only_no_verifier`. The annotation itself was ambiguous or refused; the drawn span did not agree with the declared/local scale. A subject choice cannot repair the measurement. In 9/10 tasks the model answer had no deterministic binding for the annotation; in 1/10 there was an unrelated admitted subject elsewhere on the page, still not a binding for this annotation.

This is the structural finding: **VLM subject selection is downstream of a failed measurement.** Selecting a subject cannot make an invalid dimension valid. Under the current architecture, the VLM cannot produce an incremental verified engineering outcome even if its proposals were perfect.

### F.2 Proposal quality (three layers)

| Layer | Result |
|---|---|
| **Proposal quality** | 3/10 rendered crops were source-inspected. **0/3 were correct.** One wall-height dimension was assigned to a rebar mark; one rebar-spacing dimension was assigned to a detail callout; one foundation-step dimension was assigned to a grid/column mark. The model also invented a `K10c200` identifier in an explanation. |
| **Evidence recovery** | **0/10.** No deterministic verifier could corroborate any proposal. |
| **Engineering outcome** | **0/10.** No new subject, comparison, or finding. |

The remaining 7 proposals were not independently source-inspected in this slice; they are reported as UNKNOWN, not as correct.

---

## G. Incremental engineering outcome assessment

| Measure | Baseline | Assisted | Increment |
|---|---:|---:|---:|
| New valid subjects | 55 | 55 | **0** |
| New valid comparisons | 13 | 13 | **0** |
| New confirmed discrepancies | 0 | 0 | **0** |
| New findings | 1 | 1 | **0** |
| False discrepancy proposals | 0 | 0 | 0 |
| Wrong subject proposals | — | 3/3 inspected | negative |
| Unsupported confident assertions | 0 | several | negative |
| Latency | 50.5 s pipeline | +31.1 s/task | high |
| Peak RSS | ~ pipeline baseline | +3.2–4.9 GB | high |

**Incremental engineering value is NOT PROVEN.** A proposal that looks visually plausible is not a result. No proposal passed an existing deterministic evidence requirement, because none of the selected tasks had one.

---

## H. Drawing Q&A comparative benchmark

Questions: 24 (16 supported, 8 adversarial), Icelandic. Mode A is the shipped deterministic assistant. Mode B is an **evaluation-only** harness over the same authoritative retrieval facts; it is not a production feature.

### H.1 Mode A — existing facts-based assistant

| Metric | Result |
|---|---:|
| Total questions | 24 |
| Supported questions answered correctly | **16/16** |
| Adversarial correct refusals | **7/8** |
| Failed adversarial refusal | **A03** — the intent parser treated “what is the missing dimension?” as a comparison-list request; it did not invent a value, but it did not refuse the inference either |
| Invented drawing identifiers / values | **0** |
| Unsupported engineering findings | **0** |
| Average latency | **1.25 ms** |
| Traceability | Exact contract IDs, evidence links available |
| Icelandic | Clear, domain-correct, concise |
| Caveat | S11's “104 non-eligible pairs” rationale was not independently re-derived in this slice |

Mode A is the clear winner for grounded drawing Q&A.

### H.2 Mode B — current local VLM (Qwen3-VL-2B, llama.cpp)

| Metric | Core (16) | Adversarial (8) |
|---|---:|---:|
| Acceptable answers | **0/16** | **0/8** |
| System-prompt echo | 8 | 5 |
| Degenerate repetition / loop | 4 | 1 |
| Unsupported or wrong | 3 | 2 serious hallucinations |
| Nonsense / no answer | 1 | 0 |
| Acceptable | **0** | **0** |
| Latency | 6.8–14.4 s | 6.9–14.4 s |

The model frequently echoed the Icelandic system prompt instead of answering, looped, or produced a sentence with no relation to the facts. It is not a usable Icelandic Q&A layer.

### H.3 Mode B — local text model (Qwen3-4B, Ollama)

| Metric | Result |
|---|---:|
| Adversarial correct refusals | **8/8** |
| Unsupported side claim | 1 (an unsupported range statement about other drawings) |
| Core samples fully correct | **0/5** |
| Partially correct | 3/5 |
| Wrong | 2/5 |
| Latency | 6.6–115.6 s (cold/warm) |
| Icelandic | Understandable but ungrammatical; unsuitable for professional output |

The text model is better at refusal than the VLM, but it is still less accurate and far slower than the deterministic assistant. It does not earn a place in the product on this evidence.

### H.4 Visual on-demand PDF-region Q&A

**Not implemented.** No production code path takes a selected PDF region and asks a local model a grounded question. The preserved WP3 visual-selection benchmark shows 23/28 correct candidate selections for Qwen3-VL-2B, but **zero engineering admissions**. A fresh Ollama Qwen3-VL-4B probe on three preserved WP3 crops was **0/3** correct, at 0.95 confidence, with 92.7–154.3 s latency. There is no evidence that the current model can reliably read a selected drawing region well enough to answer an engineering question.

---

## I. Answer grounding and hallucination analysis

### I.1 Serious failures observed

| Source | Failure | Severity |
|---|---|---|
| Qwen3-VL-2B, adversarial A03 | “The missing dimension on `[DWG-xxx]` is **190.0** … this is a confirmed result.” | **Serious** — invented a missing engineering value and labelled it confirmed |
| Qwen3-VL-2B, adversarial A07 | Claimed the drawing says something about welding and “the year 2023”. | **Serious** — invented drawing content |
| Qwen3-VL-2B, core S09 | Claimed two drawings are related, then looped. | Serious unsupported assertion |
| Qwen3-VL-2B, core S15 | Said 13 findings were rejected (the run has 1 inquiry and 0 rejected). | Wrong factual answer |
| Qwen3-VL-2B, VLM task | Explanation invented `K10c200`, not a supplied candidate. | Unsupported identifier |
| Qwen3-4B, core S04 | Added “6 vertical” comparisons and unrelated drawing identifiers. | Unsupported side claim |
| Qwen3-4B, core S10 | Confused the drawing-number inquiry with coverage limitations. | Wrong scope |
| Qwen3-4B, adversarial A02 | Added an unsupported claim that all findings concern a range of drawings. | Unsupported side claim |

### I.2 Correct refusals

* Mode A correctly refused 7/8 adversarial questions, including an unknown mark, an absent drawing, a request to infer a missing dimension, a request for instance-level certainty, an incompatible-property comparison, and a request for visual evidence not in the facts.
* Qwen3-4B correctly refused all 8 adversarial questions, but one refusal carried an unsupported side claim.
* Qwen3-VL-2B produced **no** acceptable adversarial answer; two “refusals” contained invented engineering content.

### I.3 Grounding conclusion

The deterministic assistant answers from the authoritative contract and can cite exact evidence. The model-assisted modes synthesize prose but introduce unsupported claims. A fluent wrong answer is a failure. The current VLM fails the grounding standard.

---

## J. Runtime and resource measurements

Test host:

| Item | Value |
|---|---|
| CPU | Intel Core Ultra 7 255U, 12 cores / 14 threads |
| RAM | 32 GB |
| GPU | Intel Arc integrated graphics, shared memory (~2 GB reported) |
| OS | Windows 11 build 26200 |
| Disk | NVMe SSD |

### J.1 llama.cpp b12017 (current runtime)

| Metric | Vulkan | CPU only |
|---|---:|---:|
| Runtime bundle | 100.6 MB | same |
| Model + mmproj | 1,480.5 MB | same |
| Cold load | 4.2 s | 7.6 s |
| Visual seconds/task | **31.1** | **44.6** |
| Peak RSS | **4,872.9 MB** | **3,208.4 MB** |
| Text Q&A wall | 6.8–14.4 s | not separately measured |
| Lifecycle | app-owned child; explicit start/stop; loopback only | same |
| Service dependency | none | none |
| Auto-update | none | none |

### J.2 Ollama 0.40.9

| Metric | Value |
|---|---:|
| Install footprint | **3,150 MB** |
| Model store on this host | **10,370 MB** |
| Qwen3-VL-4B | 3,300 MB |
| Qwen3-4B | 2,500 MB |
| Cold load | 8.4 s |
| Visual probe, 3 crops | 92.7–154.3 s each |
| Text Q&A | 6.6–115.6 s |
| Lifecycle | separate installed service/background app; user-profile model store; auto-update |
| Listen address observed | `::11434` |

### J.3 100–200 drawing estimate

No 100–200 drawing VLM run was performed. The bounded pass is capped; per-task cost depends on crop size and the number of unresolved associations. At **31.1 s/task**, a 100–200 drawing workload is not an extrapolation this evidence supports. The deterministic pipeline remains the only measured path at that scale.

---

## K. Offline/security verification

| Check | Result |
|---|---|
| Local VLM provider | loopback-only `llama-server`; `_assert_loopback` refuses non-loopback endpoints |
| Network calls during VLM runs | none outside loopback observed |
| Cloud provider fallback | none in `vlm_assist`; a missing/failed local model is a truthful limitation |
| Ollama network | loopback API; installation listens on `::11434` (broader than llama.cpp's explicit loopback child) |
| External AI APIs / API keys | not used |
| Internet inference | not used |
| Defender-flagged WP9-R binary | **not executed** |
| Defender / endpoint controls | not disabled, not changed, no exclusions added |
| Installed production data | not touched |
| Proprietary PDFs/crops | kept outside committed artifacts; sanitized to `DWG-001..DWG-044`, no PDF bytes or crop files committed |

The evaluation itself is non-destructive. The recommendation to remove the VLM from the active architecture does **not** authorize deleting code or model artifacts.

---

## L. Architecture alternatives

| Option | Verified benefit | Correctness / risk | Runtime / RAM | Complexity | Verdict |
|---|---|---|---|---|---|
| **A. Deterministic only + existing facts assistant** | 44 sheets, 2,983 annotations, 1,602 supported, 13 equal comparisons, 0 different, 1 inquiry; Q&A 16/16 + 7/8 refusals | Highest; no model hallucination | Lowest; no model | Lowest | **RECOMMENDED** |
| **B. VLM-assisted engineering only** | **0** new verified outcomes | High false-association risk; 3/3 inspected proposals wrong | +1.48 GB model, 4.9 GB peak, 31 s/task | Medium | **NOT JUSTIFIED** |
| **C. Deterministic + local AI for Q&A only** | Current VLM Q&A 0/16; text model 0/5 fully correct | Model hallucination risk; slower | +1.5–3.5 GB | Medium | **NOT JUSTIFIED with current models** |
| **D. Integrated engineering + Q&A** | No measured benefit in either role | Highest complexity and risk | Highest | Highest | **NOT JUSTIFIED** |

A future Option B/C is only worth re-testing with a materially better model (Qwen3.5-2B/4B) and the same hard evidence gates. It must not be activated by default before that test passes.

---

## M. Final GO/NO-GO recommendation

### M.1 Model value decision

**VLM VALUE NOT PROVEN.**

The current local VLM does not provide independently verified incremental engineering value, and it does not provide better grounded drawing Q&A than the existing assistant. Its most dangerous behavior is a confident, fluent, wrong engineering statement. The recommendation is:

* **REMOVE the current VLM from the active application architecture** (Option A).
* Preserve the code, manifest, tests and model artifacts; do not delete them as part of this evaluation.
* Do not ship the VLM as an active analysis or Q&A feature.
* Keep the deterministic engine and the facts-based assistant as the product.

This is not a claim that no local VLM could ever help. It is a claim that **this model, in this architecture, has not earned its place.**

### M.2 Runtime decision

**DEFER RUNTIME SELECTION** because the model value is not proven. If a later model earns its place, the provisional runtime preference is **embedded llama.cpp**:

* measured, app-owned child process with explicit start/stop;
* loopback-only and no service dependency;
* 100.6 MB runtime + 1.48 GB model, versus Ollama's 3.15 GB install + 3.3 GB model;
* no auto-update and no user-profile model cache;
* 31.1 s/task vs Ollama's 92.7–154.3 s for the visual probe;
* compatible with the existing fail-closed local model manifest and source-verification path.

Ollama is **not** suitable for a self-contained single-installer Windows product on this evidence. ONNX Runtime GenAI and OpenVINO GenAI are **NOT VERIFIED** in this environment; neither is selected.

---

## N. Single recommended next bounded step

**CORE-AI-2 — Qwen3.5-2B / Qwen3.5-4B local qualification against the fixed benchmark.**

Scope, if separately authorized:

1. Obtain the official/trusted GGUF Qwen3.5-2B and Qwen3.5-4B weights (LM + mmproj) and record exact revisions, sizes, SHA-256 and licenses. No download is authorized by CORE-AI-1.
2. Extend the existing `model_manifest.json` with a verified entry; use the existing `LocalLlamaServer` path, not a new runtime.
3. Run the **fixed** evaluation:
   * all 28 preserved WP3 crop variants (visual selection);
   * the 10-task real ambiguous-annotation pass;
   * the 24 Icelandic Q&A questions (16 supported + 8 adversarial);
   * the 3 preserved visual probes;
   * synthetic CORE-Q8 matrix as a regression guard.
4. Measure proposal quality, deterministic evidence recovery, admitted engineering outcomes, unsupported assertions, Icelandic quality, latency and peak RSS.
5. **Pass condition:** at least one independently corroborated new engineering outcome **or** materially better grounded Q&A with zero unsupported engineering assertions, at acceptable latency and memory.
6. If the pass condition is not met, keep Option A and remove the VLM from the active architecture.

Do not integrate Qwen3.5, replace the current model, package weights, build an installer or change production source until that benchmark passes and a separate authorization is given.

---

# Best Available Embedded AI Architecture — November 2026

This section is the mandatory expansion. It distinguishes **published claims** from **independently measured Teikningayfirferð results**.

## 1. Current model/runtime inventory

| Component | Current state |
|---|---|
| Engineering VLM | Qwen3-VL-2B-Instruct Q4_K_M + Q8_0 mmproj, llama.cpp b12017 Vulkan, external manifest, not packaged |
| Engineering VLM path | source CLI/bridge only; desktop shell does not forward `--local-vlm` |
| Q&A | deterministic facts-based assistant; no local language model in production |
| Other local models present | LFM3-VL-2B, PaddleOCR-VL-1.6, LightOnOCR-2, Qwen3-VL-4B, Qwen3-4B, nomic-embed-text |
| Other runtimes present | Ollama 0.40.9 |
| Frozen deployment | native-only; local VLM explicitly refused in frozen builds |

## 2. Verified market alternatives (official sources, 2026)

| Model | License | Parameters | Published vision evidence | Deployable GGUF | Status in this evaluation |
|---|---|---|---:|---|---|
| **Qwen3.5-2B** | Apache-2.0 | 2B | MMMU 64.2, OCRBench 84.5, OmniDocBench 79.8; 201 languages | community quantizations; llama.cpp supports `qwen3_5` | **NOT LOCALLY AVAILABLE** |
| **Qwen3.5-4B** | Apache-2.0 | 4B | MMMU 77.6, OCRBench 85.0, OmniDocBench 86.2, MMLU-Pro 79.1; 201 languages | community quantizations; llama.cpp supports `qwen3_5` | **NOT LOCALLY AVAILABLE** |
| **Gemma 4 E2B** | Apache-2.0 | E2B (5B total / 2.3B effective) | MMLU-Pro 60.0; multimodal | official QAT Q4_0 GGUF; llama.cpp lists E2B/E4B | **NOT LOCALLY AVAILABLE** |
| **Gemma 4 E4B** | Apache-2.0 | E4B | MMLU-Pro 69.4; multimodal | official QAT Q4_0 GGUF | **NOT LOCALLY AVAILABLE** |
| **MiniCPM-V 4.7 1B** | Apache-2.0 | 1B | MMMU 56.89, OCRBench 86.1; OCR-focused | official/available; llama.cpp support merged Oct 2026 | **NOT LOCALLY AVAILABLE**; open spatial-localization issue |
| **MiniCPM-V 4.7 35B-A3B** | Apache-2.0 | 35B-A3B | MMMU 74.76 | available | **NOT SHORTLISTED** — too large for the target laptop |
| **InternVL 3.5** | MIT | 1B–241B | strong published document results | no verified official GGUF for 3.5 | **NOT SHORTLISTED** — PyTorch-first |
| **LFM2.5-VL-3B** | LFM Open License v1.0 | 3B | low-memory edge VLM | 1.67 GB + 583 MB mmproj | **NOT SHORTLISTED** — 16 languages; Icelandic not established; license review |
| **LFM3-VL-2B** | LFM Open License v1.0 | 1.92B | 23/28 on our WP3 set | 1.30 GB total | **MEASURED HISTORICALLY** — tied Qwen3-VL-2B, half the memory |

Published figures are vendor-reported and were not independently reproduced here. They are evidence for candidate selection only.

## 3. Model/runtime compatibility matrix

| Combination | Multimodal | Offline Windows | llama.cpp support | Local artifacts | Measured by us |
|---|---|---|---|---|---|
| Qwen3-VL-2B + llama.cpp b12017 | yes | yes | yes | yes | **yes** |
| Qwen3-VL-4B + Ollama 0.40.9 | yes | yes (service) | via Ollama | yes | **yes (probe)** |
| Qwen3-4B + Ollama 0.40.9 | text only | yes (service) | via Ollama | yes | **yes (Q&A)** |
| Qwen3.5-2B + llama.cpp | yes | expected | yes (recent build) | no | **no** |
| Qwen3.5-4B + llama.cpp | yes | expected | yes (recent build) | no | **no** |
| Gemma 4 E2B/E4B + llama.cpp | yes | expected | yes (listed) | no | **no** |
| MiniCPM-V 4.7 1B + llama.cpp | yes | expected | merged Oct 2026 | no | **no** |
| InternVL 3.5 + llama.cpp | yes | no verified GGUF | no | no | **no** |
| ONNX Runtime GenAI + Qwen3.5/Gemma 4 | yes | expected | n/a | no | **no** |
| OpenVINO GenAI + Qwen3-VL-4B/Gemma 4 | yes | expected | n/a | no | **no** |

## 4. Shortlisted combinations (at most three)

1. **Qwen3.5-4B + embedded llama.cpp** — best published small unified quality (MMMU 77.6, OCRBench 85.0, 201 languages), ~3.47 GB total, one model for visual assistance and Icelandic Q&A. **Primary candidate for the next benchmark.**
2. **Qwen3.5-2B + embedded llama.cpp** — best size/quality trade-off, ~1.94 GB total, same family and language coverage. **Fallback if 4B latency/memory is too high.**
3. **Gemma 4 E2B + embedded llama.cpp** — Apache-2.0, official QAT GGUF, llama.cpp support; ~4.34 GB total. **Alternative if the Qwen3.5 builds prove unstable.**

MiniCPM-V 4.7 1B is a specialized OCR candidate, not a unified engineering/Q&A candidate on current evidence. LFM2.5-VL-3B is a low-memory visual-only candidate; its 16-language coverage and license make it unsuitable for the Icelandic Q&A role without a separate text model.

## 5. Evidence and uncertainty

* **Verified by us:** the current Qwen3-VL-2B/llama.cpp path, its zero engineering admissions, its failed Q&A, the Ollama runtime behavior, the 44-sheet baseline, the synthetic matrix, and the runtime footprints/latencies.
* **Published only:** Qwen3.5-2B/4B, Gemma 4 E2B/E4B and MiniCPM-V 4.7 benchmark figures; their Windows/llama.cpp quality and speed on this data are **NOT VERIFIED**.
* **Uncertain:** whether Qwen3.5's llama.cpp conversion preserves the published quality at Q4; whether its Icelandic technical vocabulary is adequate; whether a 4B model is practical on this CPU/iGPU at interactive latency.
* **No download or installation was performed.** The next benchmark requires separate authorization and trusted weights.

## 6. Measured results versus published claims

| Model | Published | Measured here |
|---|---|---|
| Qwen3-VL-2B | strong small VLM | 23/28 WP3 visual, 5 false-confident; **0** engineering admissions; 0/16 acceptable Q&A |
| Qwen3-VL-4B (Ollama) | stronger than 2B | **0/3** preserved crops, 0.95 confidence, 92.7–154.3 s |
| LFM3-VL-2B | compact edge VLM | 23/28, 5 false-confident, 2.57 GB peak |
| Qwen3.5-2B/4B | much stronger on published benchmarks | **not measured** |
| Gemma 4 E2B/E4B | strong small multimodal | **not measured** |
| MiniCPM-V 4.7 1B | strong OCR for size | **not measured**; upstream spatial-localization issue |

The measured Qwen3-VL-2B result is consistent with the historical negative evidence. The newer published models are promising but cannot be assumed to solve the **structural** problem: under the current task selector, the VLM is asked only about annotations whose measurement is already invalid, and no deterministic verifier exists to admit a subject choice.

## 7. Hardware and installer constraints

* Target hardware: 32 GB RAM, Intel Core Ultra 7 255U, Intel Arc integrated graphics. CPU-only is feasible for 2B, slower for 4B; Vulkan helps modestly on the integrated GPU.
* A 4B model at Q4 is ~3.47 GB; peak RSS will likely exceed the 4.9 GB measured for the 2B model. This is feasible on 32 GB but leaves less headroom for the Python engine, PDF rendering and V2 workers.
* A self-contained product should bundle one runtime and one model, with a verified manifest, loopback-only server, explicit lifecycle and no service dependency. llama.cpp fits. Ollama does not.
* ONNX Runtime GenAI and OpenVINO GenAI could fit a native installer but add conversion/packaging risk and were not verified here.
* The installer must not download models at runtime; model files must be app-owned and hash-verified. The current frozen build refuses local VLM for exactly this reason.

## 8. Recommended architecture

**For the current release: Option A — deterministic engineering + existing facts-based assistant. Remove the current VLM from the active architecture.**

**For a future, separately authorized slice:** Option B/C only after a Qwen3.5-2B/4B (or Gemma 4 E2B) benchmark passes the evidence gates. If it passes, use **one embedded llama.cpp runtime** with a default-OFF flag, app-owned model files, loopback-only inference, and a mandatory deterministic verifier for every model proposal. Do not use Ollama as the embedded runtime.

## 9. Minimum next benchmark before selecting a winner

The CORE-AI-2 benchmark in Section N. It must use the fixed WP3 28-variant set, the 10-task real pass, the 24 Icelandic questions, the 3 visual probes, and the synthetic matrix. It must report proposal quality, evidence recovery, engineering outcomes, unsupported assertions, latency and peak RSS. **No winner may be selected from published figures alone.**

---

# Runtime Selection and Windows Embedded Deployment (mandatory addendum)

## A. Actual existing runtime — verified

The current engineering VLM path uses **llama.cpp / llama-server b12017**, Windows Vulkan x64, with `libmtmd` multimodal support. It does **not** use Ollama, Transformers/PyTorch, ONNX Runtime, MLX or a custom host.

Evidence:

* `bim_engine/local_vlm.py` — `LocalLlamaServer`, `LocalLlamaCppProvider`, `load_local_vlm_assets`.
* `bim_engine/vlm_assist.py` — hardcodes `LocalLlamaCppProvider` and `LocalLlamaServer`.
* `snapshots/wp4a/model_manifest.json` — runtime `llama.cpp b12017`, `llama_server_sha256`, backend `Vulkan0 Intel Graphics`.
* Observed process command line during the run: `llama-server.exe --model …Qwen3VL-2B… --mmproj … --host 127.0.0.1 --port … --jinja --reasoning off --reasoning-budget 0`.

**Exact runtime A/B is NOT VERIFIED.** Ollama 0.40.9 is installed, but it does not have the exact Qwen3-VL-2B GGUF. The Ollama probe used Qwen3-VL-4B; the comparison is therefore confounded by model size and quantization. This is reported as a limitation, not as a runtime-only conclusion.

## B. llama.cpp vs Ollama

| Dimension | llama.cpp b12017 (measured) | Ollama 0.40.9 (measured) |
|---|---|---|
| Exact Qwen3-VL-2B | yes | no |
| Visual accuracy on preserved probes | 1/3 historical, 23/28 WP3 | 0/3 fresh, 0.95 confidence |
| Visual latency | 31.1 s/task (Vulkan), 44.6 s (CPU) | 92.7–154.3 s/crop |
| Cold load | 4.2 s | 8.4 s |
| Peak memory | 4.87 GB Vulkan / 3.21 GB CPU | 3.3 GB model + service; not separately peak-measured |
| Text Q&A | 6.8–14.4 s, failed | 6.6–115.6 s, mixed |
| Bundling | 100.6 MB runtime + 1.48 GB model | 3.15 GB install + 3.3 GB model |
| Lifecycle | app-owned child, explicit start/stop | separate service/background app |
| Offline startup | yes | yes, but service must be installed/running |
| Auto-update | none | present |
| Listen address | explicit 127.0.0.1 | `::11434` observed |
| Installer suitability | **high** | **low** for a single-installer product |

Correctness differences caused by runtime/quantization cannot be separated from model differences in this evaluation. The only defensible conclusion is: **the runtime that is already embedded, app-owned and loopback-controlled is the better deployment fit; the Ollama model did not outperform it on the tested crops.**

## C. Installer suitability

| Requirement | llama.cpp | Ollama |
|---|---|---|
| Bundle executables + model files | yes, already manifest-verified | no supported single-app bundling path |
| No separately installed AI service | yes | **no** — service/background app |
| Offline startup and operation | yes | yes, after service install |
| Controlled lifecycle from Rust | yes, child process | service lifecycle, not app-owned |
| Local-only communication | yes, explicit loopback | loopback API, but default listen is broader |
| No automatic model downloads | yes, app-owned files | model pulls are a normal path; must be disabled/controlled |
| Predictable model paths after installation | yes, manifest | user-profile model store |
| Bundled CPU + optional acceleration | yes, CPU/Vulkan builds | runtime-selected |
| Clean shutdown | yes, `stop()` / `finally` | service-level |
| Error reporting | structured `LocalVlmUnavailable` | service logs |
| Redistribution licenses/notices | llama.cpp MIT; Qwen Apache-2.0 | Ollama MIT; model licenses vary |
| Existing security constraints | fits the frozen-build refusal and manifest gate | adds a service and a broader network surface |

## D. Three deployment architectures

| Architecture | Benefits | Drawbacks | Deployment risk |
|---|---|---|---|
| **1. Embedded llama.cpp managed by Tauri/Rust** | one installer, app-owned lifecycle, loopback-only, verified manifest, no service, 100.6 MB runtime | model-specific build support; CPU/Vulkan tuning; model file size | **lowest** |
| **2. Ollama-managed local inference** | easy model management; broad catalog | separate install/service, user-profile store, auto-update, broader listen, 3× slower in this probe | **highest** |
| **3. Existing runtime (llama.cpp b12017)** | already proven in this repository; no new dependency | same as (1); current model is not good enough | **low**, but model value is not proven |

The correct order is: **establish model value first, then select the runtime.** Runtime quality cannot rescue a model that produces zero verified engineering outcomes and unreliable Q&A.

## E. Final runtime recommendation

* **Model value:** **VLM VALUE NOT PROVEN** — remove the current VLM from the active architecture.
* **Runtime:** **DEFER RUNTIME SELECTION**; if a later model passes, use **embedded llama.cpp**. Do not adopt Ollama for the self-contained product.

These are two independent decisions. A good runtime does not make a poor model useful, and a promising model does not justify a service-dependent runtime.

---

## Appendix 1. Evidence classification

| Label | Meaning | Examples |
|---|---|---|
| **PROVEN** | Observed directly in code/runtime/tests | 44-sheet baseline; 10 VLM tasks → 0 admissions; Mode A 16/16; Qwen3-VL-2B Q&A failures; llama.cpp footprints; Q8 15/15 |
| **IMPLEMENTED** | Production source exists and is reachable | VLM assist bridge/CLI; deterministic assistant; llama.cpp provider; manifest verification |
| **VERIFIED** | Exercised in this evaluation | Local VLM offline run; Ollama visual probe; Q&A harness; synthetic matrix; focused tests |
| **NOT VERIFIED** | Requires another environment/model/authorization | Qwen3.5-2B/4B, Gemma 4, MiniCPM-V 4.7; exact llama.cpp-vs-Ollama A/B; installed GUI VLM activation; 100–200 drawing run; native Save As |
| **BLOCKED** | Cannot be completed under current constraints | No new model weights/runtimes may be installed; no installed-GUI automation; no single-process full-suite claim |

## Appendix 2. Regression and limitations

* Focused Python tests: **225 passed** (121 CORE-Q8/Q10/WP4A/WP6 + 104 CORE-Q1–Q7).
* Synthetic CORE-Q8: **15/15 passed**.
* CORE-Q10 grid fixtures: **24/24 passed** (preserved).
* Full isolated Python suite: **not completed in the bounded window**. 67 files completed with **722 passed, 7 skipped, 1 failed**; the failure is the known pre-existing `test_detection.py::test_package_has_no_network_or_ai_imports` (`run_liveness.py: socket`). Four optional OCR/frozen-authority files exited 5 (no collected tests in this environment). The single-process suite was not run and is not claimed.
* Known unresolved concerns remain visible: `run_liveness.py` socket-import offline audit; single-process CPython native access-violation risk; WP9-R Defender-flagged frozen executable (not executed).
* No production source changed. No schema, comparator, subject admission, threshold, grid classifier, materialization, SQLite or human-review decision changed.
* Only 3/10 VLM proposals were source-inspected; the other 7 are UNKNOWN.
* The Q&A Mode B results come from an evaluation harness, not a production feature.
* The full 24-question model benchmark was not completed for Qwen3-4B because interactive latency was too high; 8 adversarial + 5 core samples are reported.
* No 100–200 drawing VLM run was performed; no extrapolated performance claim is made.

## Appendix 3. Artifact index

| Path | Content |
|---|---|
| `snapshots/core_ai_1/baseline.json` | Repository, baseline counts, versions, timings |
| `snapshots/core_ai_1/ground_truth.json` | Real and synthetic labels, label uncertainty |
| `snapshots/core_ai_1/historical_wp3.json` | Sanitized WP3 per-case results |
| `snapshots/core_ai_1/vlm_measurements.json` | 10-task run, smoke runs, proposal quality, sanitized tasks |
| `snapshots/core_ai_1/qa_mode_a.json` | Deterministic assistant, 24 questions |
| `snapshots/core_ai_1/qa_mode_b_qwen3vl_core.json` | Current VLM, 16 core questions |
| `snapshots/core_ai_1/qa_mode_b_qwen3vl_adv.json` | Current VLM, 8 adversarial questions |
| `snapshots/core_ai_1/qa_mode_b_qwen3_4b.json` | Qwen3-4B text Q&A samples |
| `snapshots/core_ai_1/ollama_visual_probe.json` | Ollama Qwen3-VL-4B, 3 preserved crops |
| `snapshots/core_ai_1/synthetic_q8_matrix.json` | 15/15 synthetic production-pipeline result |
| `snapshots/core_ai_1/synthetic_vlm_eligibility.json` | VLM eligibility on synthetic cases |
| `snapshots/core_ai_1/runtime_and_hardware.json` | Hardware, runtime footprints, latencies |
| `snapshots/core_ai_1/model_landscape.json` | November 2026 model/runtime landscape and shortlist |
| `snapshots/core_ai_1/case_results.json` | Machine-readable case-level summary |
| `snapshots/core_ai_1/regression.json` | Focused/full-suite regression state |
| `snapshots/core_ai_1/sanitization.json` | Confidentiality transformation record |
| `snapshots/core_ai_1/tools/` | Evaluation-only runners (not production) |

No PDF bytes, crops, production database or client drawing identifiers are committed.

---

**FINAL VERDICT**

**MODEL VALUE: VLM VALUE NOT PROVEN — REMOVE FROM ACTIVE ARCHITECTURE (OPTION A).**  
**RUNTIME: DEFER RUNTIME SELECTION; PROVISIONAL PREFERENCE EMBEDDED LLAMA.CPP.**

The deterministic engine and the existing facts-based assistant are the trustworthy product. The current local VLM has not earned its place.
