# PHASE 5D — PROFESSIONAL ENGINEERING REVIEW REPORTS & MEASURABLE ANALYSIS QUALITY

Report artifact for the Phase 5D delivery. All statements below are drawn from
code, runtime output and test runs in this workspace. Nothing here is a
professional engineering certification.

## A. Baseline verification
- Python engine baseline (pre-change): **568 passed, 2 skipped**.
- Rust baseline (pre-change): **36 tests pass** (33 unit + 3 integration).
- No report/PDF export facility existed before (JSON/text reports only);
  PyMuPDF 1.27.2.3 is available, reportlab is not installed.
- Authoritative contracts confirmed: `review_contract`, `drawing_evidence`,
  `review_mutation`/`review_events`, `findings`/`visual_findings`.
- Production data directory holds a historical **schema v7** database
  (116 drawings, 38 findings, no `review_events`), read without migration.
- Source-only baseline snapshot created at
  `snapshots/phase5d-baseline-20261009-172352.zip` (no drawings, DBs, `.env`,
  credentials or generated reports).

## B. Report architecture
- `bim_engine/report_pdf.py` — data collection (`collect_report_data`) from the
  read-only review contract, A4 layout writer, evidence-excerpt rendering, atomic
  save (`~<name>.<pid>.pdf` then `os.replace`).
- `desktop/bridge/bim_bridge.py` — new `review-report` subcommand (read-only
  `_open_ro`, output-path guard, logo-path restriction).
- `commands.rs` — `generate_review_report` (native save dialog → bridge) and
  `open_last_report` (opens only the server-side last path).
- `capabilities/default.json` — `dialog:allow-save`.
- Frontend `Niðurstöður` — “Yfirferðarskýrsla” card: scope select, explicit
  include/exclude checkboxes, **Búa til yfirferðarskýrslu**, and “Opna skýrslu”.

## C. Generated PDF (visual inspection)
- Production v7 export (scope *allar niðurstöður*, 6 excerpts): **29 pages**.
- Production v7 export (scope *staðfestar*, unreviewed project): **6 pages**,
  0 included / 38 excluded — no unreviewed candidate is shown as confirmed.
- Representative synthetic report (all five review groups): **7 pages**; every
  page rendered to PNG and inspected. One layout defect found (key/value label
  overlap) and fixed by making the label column adaptive.

## D. Icelandic layout and pagination
- Built-in Helvetica family → pristine text round-trip of Icelandic letters,
  parentheses and hyphens.
- Every page carries `Síða X af Y`; consistent header (project identity) and
  footer (run id, revision, date). A4, automatic page breaks, zebra tables.

## E. Source/target evidence excerpts
- Rendered from the **original registered PDFs** via `project_files.resolve_source`
  (registered rel_path + authorized root + sha256 re-verification).
- Exact anchors → red box from the recorded PDF rect; approximate → red
  crosshair from the recorded point; `sheet_only` → text-only reference (no crop).
  A crop is never invented. Cross-drawing findings include both sides.
- Original PDFs unmodified: **116/116 stored sha256 still match**.

## F. Review status and audit-history correctness
- Findings are grouped: confirmed (accepted), investigation (open/deferred),
  unreviewed candidates, rejected/resolved, and superseded/stale (machine_stale
  takes priority so a stale review is never shown as current).
- Tests assert buckets match the database, notes round-trip exactly (Icelandic
  included), original AI text is never rewritten, and count totals equal the DB.

## G. Historical v7 read-only compatibility
- `PRAGMA integrity_check` = ok; `foreign_key_check` = 0 rows.
- After report generation, `schema_version` is still **7**, `review_events` is
  still absent, no WAL sidecar; the report states history is unavailable and
  invents nothing. Tests simulate this and assert no migration.

## H. Native Tauri export workflow
- GNU standalone build succeeds: `bim-teikningar.exe` (3.7 MB) +
  `WebView2Loader.dll` under `C:\Users\<user>\Build\bim-target\x86_64-pc-windows-gnu\release`.
- The release app launches, loads WebView2 and is responsive with the Icelandic
  window title.
- The interactive click-through (button → native save dialog → open) is **not
  automated** in this environment (the OS save dialog cannot be driven);
  the backend export path is fully covered by the bridge tests.

## I. Security and source-data preservation
- The frontend supplies no filesystem read path; data dir/run id come from the
  registered project, only the dialog-chosen **output** path is forwarded.
- `_guard_output_not_source` refuses to overwrite a registered source drawing
  (verified: refusal message + source byte-identical).
- Branding logo is accepted only from a controlled root; no seal/signature is
  fabricated. No secret or credential can enter the report. Generation is local.

## J. Frozen engineering quality benchmark
- `bim_engine/qualification.py` — deterministic, offline harness over a frozen
  synthetic corpus with ground truth held **only** in the harness (never in the
  drawings, never sent to a model). Covers the 12 capability areas; the three the
  deterministic engine does not implement are scored as honest abstention.

## K. Accuracy, false-positive and missed-finding results
- Deterministic corpus: **TP 3, FP 0, FN 0 → precision 1.0, recall 1.0**;
  evidence-anchor ratio 0.83; 3 abstentions; 0 task failures.
- These are small synthetic fixtures and are **not** evidence of general
  real-world engineering accuracy.

## L. Performance measurements and limitations
- Production export with 38 findings / 6 excerpts: ~7 s. “All + evidence” export
  (160 excerpts, 107 pages): bounded by `max_evidence_images=160`.
- Deterministic qualification: ~0.14 s. No fabricated time savings.
- Limitations: pathological single-row table overflow; interactive dialog not
  automated; model-assisted path documented but not executed.

## M. Full regression results
- Python: **582 passed, 2 skipped**. Rust: **36 passed**. TypeScript: 0 errors.
- Frontend production build: OK. GNU release build: OK.

## N. Remaining issues
- Interactive native save-dialog workflow requires manual GUI verification.
- Evidence budget and oversized-cell handling are bounded, not adaptive.

## O. Recommendation for controlled real-project qualification
- Run the deterministic harness in CI on every engine change.
- For model-assisted qualification, use `qualification.model_assisted_plan(...)`
  with a fresh, explicit, bounded allowance; keep authorisation to transmit
  independent of the right to inspect drawings locally.

## Final classification
PHASE 5D ACCEPTED — REPORTING AND QUALITY BASELINE VERIFIED.
Not a professional engineering certification. Installation/distribution not started.
