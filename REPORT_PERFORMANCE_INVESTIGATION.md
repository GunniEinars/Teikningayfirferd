# REPORT-PERF-1 — PDF report performance investigation and bounded optimization

**Date:** 2026-11-05
**Task:** profile and optimize detailed PDF report generation for the accepted
0.9.3 pilot, without changing engineering evidence or report truth.
**Scope:** production source, isolated synthetic fixture, source Tauri/WebView2
development app. This document covers the source optimization; the 0.9.4
release build, installed upgrade and USB delivery are recorded separately in
`REPORT_PERF_RELEASE_ACCEPTANCE.md`.

## 1. Result

**OPTIMIZATION VERIFIED AND SHIPPED IN 0.9.4.**

One production change removes the confirmed bottleneck in report text layout.
On the identical 82-page acceptance-shaped case:

| Metric | Before | After | Change |
|---|---:|---:|---:|
| Total report wall clock (mean of repeated runs) | **18.97 s** | **4.39 s** | **4.32× faster** |
| `Fonts.width` text measurement | 14.3 s | 0.32 s | ~45× faster |
| Page count | 82 | 82 | unchanged |
| Evidence images | 76 | 76 | unchanged |
| Output bytes (detailed/default) | 338,962 | 338,962 | unchanged |
| Peak working set | 102.6 MB | 103.3 MB | +0.7 MB (glyph cache) |
| Page text / decoded images / markers | — | — | **pixel-identical** |

The report content is not changed: text, page breaks, placed evidence images,
image rectangles, drawing primitives, marker positions, review counts, notes and
source references are identical. The optimization is a measurement fast path,
not a resolution or evidence reduction. The byte figures above are from the
original fixture state; the installed 0.9.4 release measured **5.64 s vs
20.12 s** on the same 82-page fixture (3.57×), with byte-identical output
except the random PDF `/ID` (see §8.1).

## 2. Exact baseline and environment

| Item | Value |
|---|---|
| Repository HEAD at measurement | `98486e3df64813eea2cad8fa443aa5917c8da1c6` |
| Working-tree source change | committed in the REPORT-PERF-1 checkpoint |
| Engine report version | `REPORT_VERSION = 1.5.9` |
| PDF engine | PyMuPDF 1.27.2.3 |
| Python | 3.12.10 (64-bit) |
| OS | Windows 11, x86-64 |
| Fixture | isolated copy of the preserved 38-finding production-pipeline fixture (`snapshots/core_results_9`, `snapshots/bulk_review`) |
| Source PDFs | 4 synthetic PDFs, 17.8 kB total |
| Report shape | detailed, scope `all`, include history and evidence, default template, **82 pages / 76 evidence images** |
| Management shape | management, scope `all`, evidence, default template, **6 pages / 4 images** |

The fixture database was opened **read-only** by the benchmark tools. The
production `%LOCALAPPDATA%\Teikningayfirferd` data root was never read or
written. The native test copied the fixture to a disposable
`%TEMP%\kilo\report_perf1` root.

## 3. Pipeline traced

```
Results report card
  → Tauri `generate_review_report` (async, spawn_blocking)
  → native Save As dialog
  → source bridge `review-report` (fresh Python child)
  → report_pdf.build_review_report_pdf
      → collect_report_data
          → build_review_contract (persisted rows, generations, provenance)
          → drawing-set and inventory projections
      → _EvidenceRenderer (one open document per resolved source PDF)
          → render_around_anchor → render_clip (170 dpi crop per evidence side)
      → render_report
          → _Writer.wrap / Fonts.width / Fonts.insert
          → tables, key/value blocks, images, marker overlays
      → atomic temp PDF save (`~name.pid.pdf` → `os.replace`)
  → ReportResult (path, pages, image counts, SHA-256, warnings)
```

Per report: contract projection once, source document open once per unique
file, evidence crop once per recorded side, layout once, one atomic file write.
The database is read-only.

## 4. Measured breakdown (before)

Clean-host repeat runs (`snapshots/report_perf1/baseline-legacy.json`):

| Stage | Time | Calls |
|---|---:|---:|
| `collect_report_data` (contract/data) | 0.05–0.17 s | 1 |
| **`Fonts.width` text measurement** | **14.2–14.4 s** | **35,141** |
| `Fonts.insert` (PDF text write) | 2.82–2.84 s | 3,377 |
| `EvidenceRenderer.render_side` | 0.93–0.97 s | 76 |
| `Writer.image` (embed/caption) | 0.99 s | 76 |
| Final PDF save | 0.12–0.15 s | 1 |
| **Total** | **18.83–19.12 s** | |

`Writer.text` and `Writer.table` cumulative time (13.7 s and 2.4 s) is almost
entirely nested inside `Fonts.width`; it is not a second independent cost.

## 5. Proven root cause

Every wrapped line, table cell and key/value column calls
`Font.text_length`. The detailed report performs **35,141 measurements**. On
this environment a single `Font.text_length` call costs ~0.4 ms because it
crosses the Python/MuPDF boundary, so measurement alone consumed ~76% of the
whole report.

The wrapper also measures growing trial strings (`cur + " " + word`) and
re-measures prefix strings while hard-breaking long tokens, so the count grows
faster than the number of printed lines. Evidence rendering, image embedding,
contract loading, database I/O and file serialization were all measured and are
not the bottleneck (combined < 2 s).

## 6. Code change

`bim_review_engine/bim_engine/report_pdf.py`, `Fonts`:

- cache each code point's em-relative advance (`Font.glyph_advance`) once per
  font instance;
- measure by summing cached advances and multiplying by the font size.

`sum(advance) × fontsize` is exactly the quantity `Font.text_length` computes.
The committed probe (`snapshots/report_perf1/tools/equivalence_probe.py`,
artifact `snapshots/report_perf1/equivalence-probe.json`) compared the fast path
with `text_length` over every BMP code point plus representative astral code
points, 20,000 randomized mixed strings per style (lengths 0–200, sizes 6–16),
and long strings of 500–50,000 characters at three report sizes, for both
regular and bold base-14 fonts and an Arial custom-font run: **342,304
measurements, 0 mismatches, worst absolute delta 0.0**. A fallback to
`text_length` remains for any code point PyMuPDF refuses to report directly; the
regression suite now exercises that fallback and the bold cache-key path
explicitly.

No layout, typography, font, DPI, image, coordinate, report-kind, template,
contract, schema, provider, OCR/VLM or review rule was changed. No version
constant changed because the emitted report is content-identical.

## 7. Correctness proof

The original deterministic A/B (same fixture, same `generated_at`, old
measurement vs new measurement) is preserved as
`snapshots/report_perf1/ab-equivalence.json`. A separate adversarial review
identified comparison blind spots (text positions, drawing style properties and
rendered page pixels), so the tool was strengthened and re-run on a fresh
disposable copy of the same 38-finding fixture. The strengthened artifact is
`snapshots/report_perf1/ab-equivalence-v2.json`:

| Case | Pages | Evidence images | Bytes identical except `/ID` | Text layout | Decoded images | Full drawings | Rendered pixels |
|---|---:|---:|---|---|---|---|---|
| management/default | 6 / 6 | 4 / 4 | yes | identical | identical | identical | identical |
| management/Verkís | 6 / 6 | 4 / 4 | yes | identical | identical | identical | identical |
| detailed/default | 82 / 82 | 76 / 76 | yes | identical | identical | identical | identical |
| detailed/Verkís | 82 / 82 | 76 / 76 | yes | identical | identical | identical | identical |

“Text layout” compares every span's bbox, origin, font, size and colour, so
centred/right-aligned movement would fail. “Full drawings” compares width,
dashes, caps, joins, opacity, even/odd fill, close path and item geometry.
“Rendered pixels” renders each page at 120 dpi and hashes the raster. PyMuPDF
assigns a new random trailer `/ID[<...><...>]` to each document, so raw file
hashes differ; every other byte is identical
(`bytes_identical_except_document_id=true`). The original recorded Verkís case
differed by one byte in total size; that difference is not reproduced in this
re-run and was never used as semantic proof. No evidence is unavailable in
either build (`0`).

Rendered representative pages are preserved in
`snapshots/report_perf1/pages/` (cover, evidence page, management page). Marks,
values, captions, tables, review notes and footer pagination remain legible.

### Tests

- New `bim_review_engine/tests/test_report_performance.py`: **13 passed**
  (exact equality with `text_length`, root-cause cache behaviour, stable wrap).
- Focused report/bridge/provenance/truthfulness suites: **105 passed**
  (`reporting`, `report_export_honesty`, `report_terminology`,
  `pdf_template`, `phase27_pdf_localization`, `core_reports_1`,
  `phase5d_report`, `core3bp_pdf_truth`, `v2_native_pdf_evidence`,
  `bridge_commands`, `phase5c_bridge_review`, new performance tests).
- Additional report-adjacent suites: **7 passed**.
- Desktop: `typecheck`, `test:layout` **145/145**, `test:analysis`,
  `test:analysis-copy`, `test:assistant-context` passed.
- Rust: **173 unit + 3 integration passed, 1 ignored**.

## 8. Native Tauri/WebView2 acceptance (source app, isolated)

The built source debug app was run with isolated `BIM_APP_ROOT`,
`BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER` and CDP on
`127.0.0.1:9334`; only the explicitly identified
`http://tauri.localhost/` target was automated. The production MAIN data root
and the installed 0.9.3 application were not used or modified.

Evidence: `snapshots/report_perf1/native-detailed.json`,
`native-management.json`, `native-cancel.json`, `native-verification.json`.

| Journey | Result |
|---|---|
| Detailed report through the UI + native Save As | **PASS** — 82 pages, 76 images, result card `Fjöldi síðna: 82` |
| Management report through the UI + native Save As | **PASS** — 6 pages, 4 images |
| Truthful progress | **PASS** — button switches to `Bý til skýrslu…` in 43–56 ms; no invented percentage |
| UI responsiveness during generation | **PASS** — max event-loop gap 63.8 ms, no console/page errors |
| Native Save As cancel | **PASS** — explicit cancel toast, no success toast, PDF count unchanged |
| Review decisions / Results state | **PASS** — authoritative review rows and 2 audit events identical to the untouched fixture |
| Report validity | **PASS** — PyMuPDF opens both PDFs; 82/6 pages, 76/4 images, group and evidence sections present |

The native UI clock from click to settled text is 14.7 s (detailed) and 11.6 s
(management) because it includes the automated native Save As dialog
(settle/navigate/type/confirm ≈ 10–12 s). The report file itself is written in
**4.67 s** (detailed) and **1.59 s** (management), matching the engine
measurement.

Not exercised: clicking `Opna skýrslu`. The host's `.pdf` handler is the
human Edge profile; the repository's browser-automation safety rules forbid
driving it. PDF validity and successful opening were verified with PyMuPDF
instead.

## 8.1 Installed 0.9.4 release acceptance

The optimization was shipped in the release-channel 0.9.4 installer
(`CE2C17CE…`, source `bc3d433`) and measured through the **installed** frozen
engines on the same disposable 38-finding fixture:

| Engine | Detailed runs (s) | Mean | Pages | Evidence images |
|---|---|---:|---:|---:|
| installed 0.9.3 (backed up) | 22.497 / 19.298 / 18.575 | 20.123 | 82 | 76 |
| installed 0.9.4 | 5.635 / 5.717 / 5.569 | **5.640** | 82 | 76 |

That is **3.57×** in the installed build. The 0.9.4 management report took
1.621 s (6 pages, 4 evidence images). The two generated detailed PDFs are
byte-identical after normalizing PyMuPDF's random trailer `/ID`, and have
identical text layout, decoded images, full drawings and rendered page pixels.

The installed app itself loaded an isolated synthetic fixture (2 projects,
38 findings, 19 reviewed, 18 needing review, 2 comparisons, OCR available) with
zero console errors. Native Save As through the installed UI was not automated
successfully in this check; the installed engine report builder was verified
directly. See `REPORT_PERF_RELEASE_ACCEPTANCE.md` and
`snapshots/report_perf_release/`.

## 9. The 11-minute observation

The acceptance artifacts show:

- management report created 13:45:01, last written 13:45:03;
- detailed report created 13:56:40.

The backed-up **installed 0.9.3** engine measured the same 82-page fixture at
**18.58–22.50 s** across three runs (mean 20.12 s; artifact
`snapshots/report_perf_release/installed-report-performance.json`). The source
baseline (old code) is 18.8–19.1 s. No measurement reproduces an 11-minute
report computation, and the total engine work is bounded by the measured stages
above.

The 13:45→13:56 interval therefore cannot be attributed to report computation
from the available evidence. The native command opens the Save As dialog
*before* invoking the engine; a dialog left open, unrelated session activity, a
first-run antivirus scan of the frozen engine, or host load can all occupy that
interval without appearing in engine timing. This investigation does not claim
to have explained the 11-minute wall clock; it proves and removes the real
engine bottleneck and adds stage timing so a future recurrence can be
attributed precisely.

## 10. Remaining limitations

- Shipped as 0.9.4. The accepted 0.9.3 installer has been superseded; the
  installed 0.9.4 engine was measured and delivered (see
  `REPORT_PERF_RELEASE_ACCEPTANCE.md`).
- Benchmarks use the preserved synthetic 38-finding fixture, not client
  drawings. The bottleneck is layout-bound and independent of drawing content,
  but a real-collection report should be re-measured at release qualification.
- Peak working set includes the Python interpreter and PyMuPDF; the delta is
  the small per-font advance cache.
- The equivalence depends on the current PyMuPDF contract: `text_length` sums
  per-glyph advances. The project pins `PyMuPDF>=1.24` without an upper bound, so
  a future version that adds kerning or shaping to `text_length` while leaving
  `glyph_advance` per-glyph would change layout. Re-run
  `equivalence_probe.py` and the A/B comparison when the PyMuPDF version
  changes; this slice does not change the dependency policy.
- The single-process full Python suite was not run; focused report/bridge and
  adjacent suites plus the desktop and Rust suites were run. The previously
  recorded long-lived CPython access violation is unchanged and unrelated.
- Native Save As automation is host-specific; source-app save/cancel was
  verified in §8, but native Save As through the installed 0.9.4 UI was not
  re-automated successfully in the release check (see
  `REPORT_PERF_RELEASE_ACCEPTANCE.md` §7).

## 11. Recommendation

Include the change in the next release. It is a minimal, evidence-identical
layout speedup with no schema, contract, comparator, provider, OCR/VLM,
installer or installed-data change. At release qualification, rebuild the
engine and repeat the 82-page installed report measurement; the expected
engine time is ~4–6 s plus the Save As dialog/user time, subject to host load.

## 12. Reproduction

```powershell
# Benchmarks (read-only disposable DB; writes only to %TEMP%)
$env:PYTHONPATH = "<repo>\bim_review_engine"
python snapshots\report_perf1\tools\stage_profile.py `
  --db <disposable>\bim_review.sqlite3 --run-id <run> `
  --out $env:TEMP\report.pdf --scope all --kind detailed --include-history

python snapshots\report_perf1\tools\stage_profile.py ... --legacy-width

# Deterministic equivalence (strengthened v2 comparator; writes only to %TEMP%)
python snapshots\report_perf1\tools\ab_compare.py `
  --db <disposable>\bim_review.sqlite3 --run-id <run> `
  --out-dir $env:TEMP\ab --json-out snapshots\report_perf1\ab-equivalence-v2.json

# Exhaustive Font.text_length vs Fonts.width probe (writes one JSON artifact)
python snapshots\report_perf1\tools\equivalence_probe.py `
  --custom-font C:\Windows\Fonts\arial.ttf `
  --out snapshots\report_perf1\equivalence-probe.json
```

Evidence index: `snapshots/report_perf1/README.md`.
