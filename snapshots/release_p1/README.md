# Release P1 evidence — PDF extraction baseline

Sanitized, aggregate-only evidence for `RELEASE_P1_PDF_EXTRACTION_ACCEPTANCE.md`.

- `measurement.json` — A–F layer counts from a fresh 44-sheet production-bridge
  run (scan → extract → index → detect) compared with an independent PyMuPDF
  re-read. Sheet files are not named; no client identifiers or absolute paths.
- `contract-summary.json` — review-contract counts for the same run
  (contract 1.32.1, coverage 1.6.0, 13 comparisons, 1 inquiry).

The run database itself is disposable and was not committed. No production
source, schema, comparator or installed data changed in this phase.
