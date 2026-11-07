# GENERALIZATION-5 evidence snapshot

Date: 2026-11-07
Status: readiness package; human pilot **pending**; not independently reviewed.

## Contents

| File | Purpose |
|---|---|
| `data/case-audit.json` | Read-only verification of the six G4H reviewer cases against the persisted 44-sheet run and authorized source PDFs |
| `data/navigation-review-groups.json` | 191 review occurrences grouped into 26 groups and 2 persisted reason families |
| `data/engine-facts.json` | Verified contract/comparison/coverage/reference counts used by the usefulness proof |
| `data/system-usefulness.json` | Results/contract, both PDF report kinds and deterministic-assistant checks |
| `data/regression.json` | Focused regression, report-builder and native source-app acceptance record |
| `data/reviewer-decisions.jsonl` | Append-only human decisions; **absent/empty until a qualified reviewer records one** |
| `tools/reviewer_workflow.py` | Case verification, neutral task build, evidence crops, append-only recording and aggregation |
| `tools/analyze_navigation.py` | Read-only grouping of the remaining 191 navigation questions |
| `tools/prove_usefulness.py` | Read-only Results/PDF/assistant usefulness proof |
| `tools/launch_g5_gui.ps1` | Isolated source Tauri/WebView2 launch helper (CDP port 9338) |

The six reviewer tasks are at the repository root:
`GENERALIZATION_5_REVIEWER_TASKS.json`. The pending results are at
`GENERALIZATION_5_PILOT_RESULTS.json`. The human-readable records are
`GENERALIZATION_5_PILOT_READINESS.md` and
`GENERALIZATION_5_DEVELOPMENT_PRIORITIES.md`.

## Reproduction

```powershell
$env:PYTHONPATH="$PWD\bim_review_engine"

# 1. Verify the six cases (read-only).
python snapshots\generalization_5\tools\reviewer_workflow.py verify `
  --db <isolated 44-sheet bim_review.sqlite3> `
  --source-root <authorized 44-sheet src> `
  --out snapshots\generalization_5\data\case-audit.json

# 2. Group the remaining 191 navigation questions (read-only).
python snapshots\generalization_5\tools\analyze_navigation.py `
  --db <isolated run> --out snapshots\generalization_5\data\navigation-review-groups.json

# 3. Prove the Results/report/assistant presentation (read-only; renders to %TEMP%).
python snapshots\generalization_5\tools\prove_usefulness.py `
  --db <isolated run> `
  --out snapshots\generalization_5\data\system-usefulness.json `
  --engine-facts snapshots\generalization_5\data\engine-facts.json

# 4. Build the neutral tasks.
python snapshots\generalization_5\tools\reviewer_workflow.py build-tasks `
  --engine-facts snapshots\generalization_5\data\engine-facts.json `
  --out GENERALIZATION_5_REVIEWER_TASKS.json

# 5. Optional reviewer-only crops under %TEMP%.
python snapshots\generalization_5\tools\reviewer_workflow.py render-cases `
  --db <isolated run> --source-root <authorized src> --out-dir <temp>\crops

# 6. After a human reviewer records decisions:
python snapshots\generalization_5\tools\reviewer_workflow.py aggregate `
  --case-audit snapshots\generalization_5\data\case-audit.json `
  --engine-facts snapshots\generalization_5\data\engine-facts.json `
  --navigation snapshots\generalization_5\data\navigation-review-groups.json `
  --regression snapshots\generalization_5\data\regression.json `
  --out GENERALIZATION_5_PILOT_RESULTS.json
```

The isolated GUI root used for the G5 native acceptance is
`%TEMP%\kilo\generalization_5\gui`; the source run copy is
`%TEMP%\kilo\generalization_5\run`; the rendered reports and crops are under
`%TEMP%\kilo\generalization_5\`. None of those are committed.

## Human record

The sidecar is `snapshots/generalization_5/data/reviewer-decisions.jsonl`. It is
append-only. Each record carries the exact engine-provenance hash, the package
hash, the source-set hash, `human_qualification: true`,
`engine_evidence_modified: false`, the reviewer's own rationale and the observed
timings. A correction is a new record with `supersedes`, never a rewrite.

The repository does not contain a human decision. A synthetic record was
written only to a disposable `%TEMP%` sidecar to test validation, duplicate
refusal and supersession; it is not a reviewer result and is not included in
the pilot results.

## Sanitization

Committed evidence contains `SHEET-NNN` labels, view headings, printed marks,
values, units, scales, bounding boxes, counts, status strings and short hashes
only. It contains no client drawing number, project identifier, file name, path,
source image or drawing content.

## Non-claims

- No human qualification decision is recorded.
- No manual-vs-assisted time, correctness or time saving is recorded.
- No new engineering comparison, subject identity, finding, schema, provider,
  OCR/VLM inference, installer, release or push is part of this snapshot.
- Native Save As and installed/frozen 0.9.5 operation are not verified for G5.
