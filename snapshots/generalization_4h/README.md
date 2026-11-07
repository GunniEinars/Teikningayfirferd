# GENERALIZATION-4H evidence snapshot

Date: 2026-11-07
Status: source implementation, uncommitted, unreleased; not independently reviewed.

## Contents

| File | Purpose |
|---|---|
| `data/authority-audit.json` | Read-only audit of the 289 admitted view links, revision classification, drawing-set review and 13 type-level comparisons |
| `data/drafter-qualification-package.json` | Six sanitized reviewer cases; every human decision field is `null` and status is `pending` |
| `data/pilot-evaluation-template.json` | Pending usefulness worksheet; all aggregates are `null` |
| `data/pilot-evaluation-template.csv` | Same worksheet as a reviewer-friendly CSV with six empty case rows |
| `data/native-acceptance.json` | Source Tauri/WebView2 acceptance facts and report hashes |
| `tools/audit_authority.py` | Reproduces the authority/review audit from an isolated run database |
| `tools/build_qualification_package.py` | Reproduces the six-case reviewer package |
| `tools/setup_gui.py` | Builds a disposable isolated GUI root (primary run copy + empty control project) |
| `tools/launch_gui.ps1` | Launches the source app with the isolated roots and CDP port 9337 |
| `tools/cdp_eval.ps1` | Evaluates JS in the identified application WebView2 target only |

## Reproduction

```powershell
# 1. Build a disposable 44-sheet run (read-only source PDFs)
$env:PYTHONPATH="$PWD\bim_review_engine"
python snapshots\core_q8\tools\reference_run.py `
  --source-root <authorized 44-sheet src> `
  --data-dir <temp>\g4h-run

# 2. Audit and qualification package
python snapshots\generalization_4h\tools\audit_authority.py `
  --db <temp>\g4h-run\bim_review.sqlite3 `
  --out snapshots\generalization_4h\data\authority-audit.json
python snapshots\generalization_4h\tools\build_qualification_package.py `
  --db <temp>\g4h-run\bim_review.sqlite3 `
  --out snapshots\generalization_4h\data\drafter-qualification-package.json

# 3. Isolated native app
python snapshots\generalization_4h\tools\setup_gui.py `
  --db <temp>\g4h-run\bim_review.sqlite3 `
  --source-root <authorized 44-sheet src>
powershell -NoProfile -ExecutionPolicy Bypass -File snapshots\generalization_4h\tools\launch_gui.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File snapshots\generalization_4h\tools\cdp_eval.ps1 `
  -Expression "document.body.innerText.slice(0,500)"
```

The GUI root, database copies and rendered report PDFs live under
`%TEMP%\kilo\generalization_4h\` and are not committed.

## Sanitization

Committed evidence contains `SHEET-NNN` labels, view headings, printed marks,
values, units, scales, bounded boxes, counts and short hashes only. It contains
no client drawing number, project identifier, file name, path, source image or
drawing content. The audit tool explicitly removes the inventory `files` and
`inputs` records before writing.

## Non-claims

- No human qualification decision is recorded.
- No time saving is recorded or claimed.
- Native Save As, installed/frozen GUI and console-error capture are not verified.
- No new engineering comparison, finding, provider call, OCR/VLM inference,
  schema change, installation, release or push is part of this snapshot.
