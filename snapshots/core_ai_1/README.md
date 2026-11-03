# CORE-AI-1 evidence snapshot

This directory contains the non-destructive evaluation artifacts for
`CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`.

## What was evaluated

* The current local VLM: Qwen3-VL-2B-Instruct Q4_K_M + Q8_0 mmproj through
  llama.cpp b12017 Vulkan x64, using the existing production `vlm_assist` path.
* The existing deterministic 44-sheet engineering baseline.
* The existing facts-based Icelandic review assistant.
* An evaluation-only grounded Q&A harness over the same authoritative facts.
* The already-installed Ollama 0.40.9 runtime and its Qwen3-VL-4B / Qwen3-4B
  models, as a runtime comparison.
* The preserved WP3/WP4/WP5/WP6 evidence.
* The CORE-Q8 synthetic production-pipeline matrix and the CORE-Q10 grid set.

## What is deliberately not here

* PDF bytes, rendered crops, page UIDs, source SHA-256 values, crop hashes and
  the isolated run database.
* Client drawing identifiers. They are replaced by `DWG-001..DWG-044`, sorted by
  source file name. Element marks, printed values, axis labels, counts and
  timings are retained as engineering evidence.
* Any production integration change. Only `snapshots/core_ai_1/` and the root
  assessment document are new.

## Artifact index

| File | Content |
|---|---|
| `baseline.json` | Repository baseline, 44-sheet counts, versions, timings |
| `ground_truth.json` | Real/source-inspected/pending labels and label uncertainty |
| `historical_wp3.json` | Sanitized WP3 per-case local-VLM results |

| `vlm_measurements.json` | 10-task VLM run, CPU/Vulkan smoke runs, proposal quality |
| `qa_mode_a.json` | Deterministic assistant on 24 Icelandic questions |
| `qa_mode_b_qwen3vl_core.json` | Current VLM on 16 core questions |
| `qa_mode_b_qwen3vl_adv.json` | Current VLM on 8 adversarial questions |
| `qa_mode_b_qwen3_4b.json` | Qwen3-4B text model samples |
| `ollama_visual_probe.json` | Ollama Qwen3-VL-4B on 3 preserved WP3 crops |
| `synthetic_q8_matrix.json` | 15/15 CORE-Q8 synthetic production-pipeline result |
| `synthetic_vlm_eligibility.json` | VLM eligibility probe on synthetic cases |
| `runtime_and_hardware.json` | Hardware, runtime footprints, latency and memory |
| `model_landscape.json` | November 2026 model/runtime alternatives and shortlist |
| `case_results.json` | Machine-readable case-level summary |
| `regression.json` | Focused and isolated-suite regression state |
| `sanitization.json` | Confidentiality transformation record |
| `tools/` | Evaluation-only runners; not production code |

## Reproduction (isolated, no installed data)

The runners under `tools/` use an isolated `%TEMP%\kilo\core_ai_1` root and
refuse `%LOCALAPPDATA%\Teikningayfirferd`. They require the preserved external
model manifest at `snapshots/wp4a/model_manifest.json` and the preserved WP3
benchmark at `<preserved-WP3-root>`.

```powershell
$env:PYTHONPATH="<repo>\bim_review_engine"
python snapshots\core_ai_1\tools\run_vlm_assist.py --data-dir <isolated> --run-id <id> `
  --manifest <repo>\snapshots\wp4a\model_manifest.json --max-tasks 10 --gpu-layers 99 --no-cache --out <out>
python snapshots\core_ai_1\tools\qa_benchmark.py --data-dir <isolated> --run-id <id> --mode a --out <out>
python snapshots\core_ai_1\tools\qa_benchmark.py --data-dir <isolated> --run-id <id> --mode b `
  --provider llamacpp --manifest <repo>\snapshots\wp4a\model_manifest.json --gpu-layers 99 --out <out>
```

## Headline result

The current VLM was executed successfully offline, but produced **0 admitted
bindings, 0 comparisons and 0 findings**. All 10 selected tasks were
advisory-only because no deterministic verifier existed for the annotation's
own measurement. Mode A answered 16/16 supported questions and refused 7/8
adversarial questions; the current VLM produced 0/16 acceptable core answers and
0/8 acceptable adversarial answers, including two invented engineering values.

The deterministic engine and the facts-based assistant remain authoritative.
The current VLM is recommended for removal from the active architecture; code
and model artifacts are preserved.

