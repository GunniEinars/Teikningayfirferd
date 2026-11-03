# CORE-CHECKPOINT-1 evidence index

Read-only evidence for `CORE_CHECKPOINT_1_UNCOMMITTED_WORK_INVENTORY.md`.
No production source, database, installed data, provider or network path was
changed to produce it.

| File | Content |
|---|---|
| `repository-baseline.json` | Exact branch, HEAD, tree, tracked/untracked/ignored counts, baseline hashes, toolchain and the operations not performed. |
| `uncommitted-inventory.json` | Every one of the 300 pre-existing working-tree entries with status, inferred owner, role, size, SHA-256 and confidentiality flag. |
| `regression-results.json` | Exact focused Python, desktop and Rust commands and observed outcomes, including the three known browser-harness failures. |
| `ignored-summary.json` | Counts of the 14,083 ignored entries by top-level directory and the generated PDF/log evidence under `snapshots/` that must not be `git clean`-ed. |
| `docs-consistency.json` | Confirmed documentation defects, stale claims and the precise correction plan. |
| `commit-plan.json` | Proposed dependency-correct checkpoint sequence, shared-hunk rules and blockers. |
| `tools/build_inventory.ps1` | Reproducible read-only inventory generator. It writes only this directory and excludes itself from the pre-existing inventory. |

## Sanitization

- Paths in the JSON evidence are repository-relative.
- The inventory records a confidentiality flag instead of reproducing the
  suspected identifier or local path.
- No PDF bytes, drawing crops, database rows, model weights or installed data
  are included.
- Files flagged `review:contains-local-absolute-paths` contain a local
  temporary/repository path in their own text; they do not contain drawing
  content. Files flagged `blocked:report-explicitly-forbids-commit` or
  `review:contains-drawing-derived-identifiers` must be resolved before the
  corresponding CORE-AI-2/AI-3 checkpoint.
