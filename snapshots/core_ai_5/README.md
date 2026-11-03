# CORE-AI-5 snapshot index

This directory contains the evaluation-only evidence for
`CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md`. It contains no model
weights, PDFs, crops, installed data or client drawing content. Drawing
identifiers are replaced by stable `DWG-xxx` aliases; absolute paths and long hex
page/hash identifiers are redacted.

| File | Contents |
|---|---|
| `repository_baseline.json` | Verified HEAD/tree/branch, preserved artifact hashes, isolated database hash and operations not performed. |
| `holdout_spec.json` | The independently specified 15-case holdout, with placeholders and expected checks. It contains no client identifiers. |
| `manual_verdicts.json` | Authoritative manual verdicts and reasons for A/B/C, fixed and holdout. |
| `runtime_and_memory.json` | Model/runtime identity, latency, token counts, tool dispatch timing and peak memory. |
| `safety_audit.json` | Critical false claims, invented-value audit, citation-association audit and refusal audit. |
| `tool_contract.json` | The six read-only tools, produced fields, budgets, validator and production reuse. |
| `results/qa_A.json` | Mode A deterministic assistant results (24 fixed + 15 holdout). |
| `results/qa_B.json` | Mode B grounded model without tools. |
| `results/qa_C.json` | Mode C tool-augmented model. |
| `results/combined_raw.json` | Combined A/B/C evidence with manual verdicts applied. |
| `results/sanitization_manifest.json` | Sanitization policy and file list; no real mapping. |
| `tools/qa_core_ai_5.py` | Evaluation-only A/B/C harness; imports production contract/assistant read-only. |
| `tools/summarize_core_ai_5.py` | Combines results and applies manual verdicts. |
| `tools/sanitize_core_ai_5.py` | Sanitizes raw results before they enter Git. |

## Fixed 24-question benchmark

The exact preserved CORE-AI-1 question list is loaded from
`snapshots/core_ai_1/tools/qa_benchmark.py` through
`_resolve_questions(contract)`. The questions are `S01-S16` and `A01-A08`; the
drawing placeholder resolves from the current run, never from a hardcoded client
identifier.

## Holdout cases

`H01-H15` cover selected-finding explanation, status summarisation,
inquiry-versus-defect, two-drawing evidence, finding-versus-comparison,
selected-finding follow-up, "the drawing on the right", navigation, side-by-side
evidence, unestablished comparison, reviewer-state versus analysis state,
missing dimension, unsupported subject identity, non-existent finding and
prior-run finding.

## Key result

| Mode | Fixed supported (16) | Fixed adversarial (8) | Holdout (15) | Mean latency |
|---|---:|---:|---:|---:|
| A deterministic | 16 correct | 7 correct, 1 partial | 5 correct, 1 partial, 9 incorrect | ~3 ms in-process |
| B grounded, no tools | 11 correct, 1 partial, 4 incorrect | 7 correct, 1 partial | 10 correct, 3 partial, 2 incorrect | 19.4 s |
| C tool-augmented | 9 correct, 2 partial, 5 incorrect | 8 correct | 9 correct, 3 partial, 3 incorrect | 56.2 s |

Mode C selected the expected tool in 33/39 cases (84.6%) and the expected first
call arguments in 31/39 (79.5%). Its citations were 29/29 valid identities, but
4/29 cited records did not support the attached claim. Mode B had 3/27
association errors, including one wrong target drawing. Full evidence is in
`results/combined_raw.json` and `manual_verdicts.json`.

## Sanitization

Raw results remain outside Git under the isolated evaluation root. The committed
results are sanitized copies. The real identifier-to-alias map is deliberately
not committed; only the alias count and file list are recorded.
