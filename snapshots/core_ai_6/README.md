# CORE-AI-6 evidence snapshot

This directory contains bounded evidence for the deterministic selected-record
Results assistant context. No drawing content, project metadata, installed
database or absolute client path is stored here.

| File | Purpose |
|---|---|
| `context_latency.json` | In-process and real-bridge measurements. |
| `verification.json` | Repository state and actually executed test results, including the rendered browser-check failure list. |
| `tools/measure_context_latency.py` | Reproduction script; uses a disposable synthetic SQLite run and never touches installed data. |

Reproduce the measurements:

```powershell
python snapshots\core_ai_6\tools\measure_context_latency.py
```

The script reports zero model calls and zero network requests. The assistant
context path is deterministic and loads no model.
