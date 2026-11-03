# CORE-AI-4 snapshot index

Evidence for `CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md`. This is a
read-only architecture and integration baseline. No production source, schema,
comparison rule, admission rule, bridge command, installer or installed data was
changed.

All committed evidence is sanitized: no client drawing identifiers, raw PDFs,
crops, absolute source paths, installed database content or credentials are
included. The isolated contract was read from a copy under
`%TEMP%\kilo\core_ai_4`; only aggregate counts, version strings, timings and
transport outcomes are stored here.

| File | Contents |
|---|---|
| `repository_baseline.json` | Verified HEAD/tree/branch, preserved untracked CORE-Q8/Q9 and CORE-AI-1/2/3 artifacts, SHA-256 of the preserved reports, operations not performed. |
| `contract_profile.json` | Sanitized review-contract profile, versions, counts, source-freshness state, assistant contract and measured contract/bridge timings. |
| `qa_mode_a_current_summary.json` | Current 24-question deterministic baseline transport summary (no question/answer text). |
| `test_results.json` | Exact commands and results executed for this increment, and what was not executed. |
| `capability_matrix.json` | Machine-readable capability classifications and source/test evidence. |
| `pytest_wp6_review_assistant.log` | 50 assistant tests passed. |
| `pytest_review_contract_evidence.log` | 79 passed, 1 skipped for review/evidence/identity suites. |
| `npm_*.log` | Desktop typecheck and contract results. |
| `cargo_test.log` | Rust 170 passed, 1 ignored plus 3 integration tests. |

The preserved CORE-AI-3 Q&A evidence (`snapshots/core_ai_3/qa_mode_a.json`,
`snapshots/core_ai_3/qa_qwen35_*.json`, `snapshots/core_ai_3/qa_verdicts_*.json`,
`snapshots/core_ai_3/contract_facts.json`) remains the authoritative
per-question record. This increment did not overwrite or re-score it.
