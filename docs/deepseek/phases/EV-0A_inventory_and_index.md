# EV-0A — Inventory of real drawing sets + native indexing (read-only, counts only)

**Why.** We do not know which real sets are on disk, how big they are, or whether they contain
the printed identities cross-drawing checks need. This phase finds the sets and indexes them
into disposable databases so EV-0B can count. No production code changes.

**Allowed new files only:** `snapshots/ev0/tools/*`, `snapshots/ev0/inventory.json`
(counts only), `docs/deepseek/reports/EV-0A.md`. Nothing else may change except the Status
cell of EV-0A in QUEUE.md. Max 1 small helper script + 1 unit test.

**Rules that matter most here (see WORKFLOW.md section 4):** privacy (print counts, booleans,
family codes only; never drawing text, titles, numbers or file names), held-out family
`case-USK23080234` is excluded entirely, work only on copies under
`%TEMP%\kilo\ev0\<family>\`, no OCR, no network, no provider.

## Steps

1. **Find the sets.** Read ONLY: the availability table in
   `docs/TEIKNINGAYFIRFERD_PRODUCT_IMPROVEMENT_ROADMAP.md` Part 7 (Grep "SET-A"), the manifests of
   the preserved corpus `C:\Users\goe\Build\drawing-corpus\generalization-1` (19 families), and
   `C:\Users\goe\Build\_teikningayfirferd_benchmarks\`. For each candidate set record
   `present` (files exist: verify by counting, do not list names), PDF count, page count,
   native-text pages vs raster pages (cheap check: PyMuPDF text length per page), discipline
   mix if a manifest gives it, and the family code. SET-B was reported absent earlier: confirm or
   correct with evidence. Sets you cannot find are reported as `absent`, not guessed.
2. **Copy and index.** For each present, non-held-out family: copy its PDFs to
   `%TEMP%\kilo\ev0\<family>\src\` and run the PRODUCTION pipeline natively into
   `%TEMP%\kilo\ev0\<family>\data\`. Find the entry point by Grep (the CLI/bridge used by tests
   and by `snapshots/phase1v/tools/build_fixture.py` and `snapshots/generalization_*/`);
   do NOT write a new indexer. Use the profile the desktop's local full review uses for native
   analysis (look in `desktop/src-tauri/src/jobs.rs` for the CLI flags, including
   `--native-dimension-comparison`), without `--offline-ocr` and without any provider. Record
   wall time per family and the final run status. A family that fails to index is recorded
   (error class only) and skipped.
3. **Register and issue detection (booleans/counts only).** For each indexed family record:
   whether any page looks like a drawing register (a page whose native text is mostly a table of
   drawing numbers + titles — count pages, never print text); how many sheets share a printed
   drawing number with another sheet (use the engine's own identity/duplicate-submission data);
   whether several revisions of the same printed drawing number exist.
4. **Write `snapshots/ev0/inventory.json`**: one object per family code with those numbers,
   the exact path of the disposable data root (a `%TEMP%` path is fine to record), and index time.
   No file names, no drawing numbers, no titles.
5. **Unit test.** One small pytest in `tmp_path` for the helper that counts native vs raster
   pages and detects "register-like" pages on a PDF generated in code.

## Done when

- `inventory.json` exists with counts only; every present family has either an indexed data
  root or an error class.
- The report lists: which sets exist, which do not (including SET-B), totals (PDFs, pages,
  native/raster), families with a register-like page, families with multiple revisions of the
  same drawing number, index times, and anything that failed.
- The held-out family is not mentioned except as "excluded".

## Report: `docs/deepseek/reports/EV-0A.md` (10 headings from WORKFLOW.md section 7).
Verdict: `PASS` / `PASS WITH DEFECTS` / `BLOCKED`. Do not start EV-0B.
