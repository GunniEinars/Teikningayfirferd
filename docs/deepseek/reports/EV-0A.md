# EV-0A — Inventory of real drawing sets + native indexing (read-only, counts only)

## 1. Phase and goal

Find the real drawing sets available on this host and index each present, non-held-out set through
the production native pipeline into disposable databases, recording counts only, so EV-0B can run a
printed-identity census.

## 2. Files changed and files deliberately left untouched

Changed / added:

| Path | Reason |
|---|---|
| `snapshots/ev0/tools/ev0_census.py` (new) | One small measurement helper: per-PDF page census (native vs raster), strict register-like text test, structural aligned-table signal, persisted-identity census, and inventory assembly. No indexer. |
| `snapshots/ev0/tools/test_ev0_census.py` (new) | One pytest for the helper on a PDF generated in code (`tmp_path`). |
| `snapshots/ev0/inventory.json` (new) | Counts-only inventory, one object per family code, with disposable `%TEMP%` data root and index time. |
| `docs/deepseek/reports/EV-0A.md` (new) | This report. |
| `docs/deepseek/QUEUE.md` | Status cell of EV-0A only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`). |

Deliberately untouched: all production Python/Rust/TypeScript source, all tests under
`bim_review_engine/tests` and `desktop/`, `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`,
`ARCHITECTURE.md`, existing `snapshots/**` evidence, `dist/`, USB/installers, the installed 0.9.7
application and `%LOCALAPPDATA%\Teikningayfirferd`, and the held-out family (not copied, indexed,
counted or named).

## 3. Behaviour

None: measurement only. No user-visible behaviour, API, schema, rule, version or UI string changed.

## 4. Verified

### 4.1 Helper test

```
python -m pytest snapshots/ev0/tools/test_ev0_census.py -q
→ 3 passed in 0.35s
```

The test builds a PDF in code with a 15-row code/title table, a notes page of dimension numbers and
one blank (raster-like) page, then asserts page counts, native/raster split, strict register
detection and the structural table signal.

### 4.2 Production indexing

Per family, on a fresh copy under `%TEMP%\kilo\ev0\<family>\src` and a fresh data root:

```
python desktop/bridge/bim_bridge.py scan --data-dir <data> --source <src>
python desktop/bridge/bim_bridge.py pipeline --data-dir <data> --run-id <run> --step extract
python desktop/bridge/bim_bridge.py pipeline --data-dir <data> --run-id <run> --step index
python desktop/bridge/bim_bridge.py pipeline --data-dir <data> --run-id <run> --step detect --native-dimension-comparison
python desktop/bridge/bim_bridge.py run-status --data-dir <data> --run-id <run>
python snapshots/ev0/tools/ev0_census.py census --source-root <src> --data-dir <data> --out <census.json>
```

No `--offline-ocr`, no provider flag, no network. All 21 indexed families ended `status=completed`;
0 families failed to index and 0 PDFs failed to open. Totals over the 21 disposable databases:
356 PDFs, 643 pages, 336 native-text pages, 307 raster pages, 9,683 dimension annotations,
43 comparisons, 38 rule findings, 4 visual findings. Wall time summed per step: extract 344.85 s,
index 168.38 s, detect 43.52 s (each step is its own process, so startup is included).

| family | PDFs | pages | native | raster | index s | detect s | id pages | distinct ids | shared ids | multi-rev ids | table-like | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| case-0-51 | 21 | 21 | 0 | 21 | 0.72 | 0.84 | 0 | 0 | 0 | 0 | 0 | completed |
| case-123-64 | 10 | 10 | 0 | 10 | 0.67 | 0.72 | 0 | 0 | 0 | 0 | 0 | completed |
| case-157-85 | 6 | 6 | 0 | 6 | 0.70 | 0.69 | 0 | 0 | 0 | 0 | 0 | completed |
| case-205-65 | 12 | 12 | 0 | 12 | 0.75 | 0.71 | 0 | 0 | 0 | 0 | 0 | completed |
| case-279-62 | 10 | 10 | 0 | 10 | 0.65 | 0.66 | 0 | 0 | 0 | 0 | 0 | completed |
| case-332-67 | 12 | 12 | 0 | 12 | 0.71 | 0.69 | 0 | 0 | 0 | 0 | 0 | completed |
| case-440-83 | 17 | 17 | 0 | 17 | 0.68 | 0.79 | 0 | 0 | 0 | 0 | 0 | completed |
| case-613-94 | 14 | 14 | 0 | 14 | 1.15 | 1.03 | 0 | 0 | 0 | 0 | 0 | completed |
| case-732-91 | 17 | 17 | 0 | 17 | 0.71 | 0.67 | 0 | 0 | 0 | 0 | 0 | completed |
| case-747-95 | 12 | 12 | 0 | 12 | 0.69 | 0.71 | 0 | 0 | 0 | 0 | 0 | completed |
| case-89-87 | 15 | 15 | 0 | 15 | 0.74 | 0.74 | 0 | 0 | 0 | 0 | 0 | completed |
| case-USK23020107 | 4 | 39 | 15 | 24 | 2.74 | 0.93 | 15 | 15 | 0 | 0 | 0 | completed |
| case-USK23050295 | 1 | 2 | 2 | 0 | 1.21 | 1.04 | 0 | 0 | 0 | 0 | 0 | completed |
| case-USK23070155 | 25 | 75 | 40 | 35 | 12.58 | 3.09 | 38 | 30 | 8 | 0 | 0 | completed |
| case-USK23100364 | 5 | 45 | 16 | 29 | 1.64 | 0.82 | 0 | 0 | 0 | 0 | 0 | completed |
| case-USK24020089 | 2 | 31 | 19 | 12 | 3.87 | 1.08 | 16 | 1 | 1 | 1 | 0 | completed |
| case-USK24030047 | 4 | 20 | 10 | 10 | 2.59 | 1.02 | 10 | 10 | 0 | 0 | 0 | completed |
| case-USK24100226 | 8 | 76 | 25 | 51 | 5.31 | 1.20 | 0 | 0 | 0 | 0 | 0 | completed |
| set-a | 116 | 116 | 116 | 0 | 64.89 | 14.91 | 116 | 116 | 0 | 0 | 1 | completed |
| set-b | 44 | 44 | 44 | 0 | 30.57 | 8.76 | 44 | 44 | 0 | 0 | 0 | completed |
| bench-wcu | 1 | 49 | 49 | 0 | 34.81 | 2.42 | 44 | 36 | 1 | 0 | 1 | completed |

### 4.3 Provider and OCR silence

Across all 21 disposable databases:

```
SELECT COUNT(*) FROM visual_model_responses  → 0 (sum)
SELECT COUNT(*) FROM ocr_lines               → 0 (sum)
```

### 4.4 Set presence

- **SET-A**: present; 116 PDFs, 116 pages, all native text; indexed; 116 title-block identities,
  24 comparisons, 18 rule findings, 0 visual findings; 0 identifiers shared between pages,
  0 multiple-revision identifiers; one structural table-like candidate page.
- **SET-B**: present — corrected against the earlier "absent" statement. The delivery zip exists in
  the user's Downloads folder; extracting it yields exactly 44 PDFs (44 native pages). Indexed:
  44 identities, 18 comparisons, 3 rule findings, 4 visual findings; no shared identifiers and no
  multiple-revision identifiers.
- **SET-C** is the preserved corpus family `case-USK23070155` (25 PDFs / 75 pages, 40 native /
  35 raster) and is included in the corpus totals below; it was not re-described as a separate set.
- **Benchmarks** (`_teikningayfirferd_benchmarks`): one real professional PDF set (49 native pages)
  indexed as `bench-wcu`; archival HABS scans are TIFF/PNG only (2 TIFF + 2 PNG, no PDF), the two
  IFC model groups have 5 and 16 IFC files and no PDFs, and 52 PDFs in the derivative folders are
  controlled CR24/CR25/CR26 fixtures. A further 2 PDFs under `corpus/originals` are benchmark
  working copies, one byte-identical to the WCU source (74 native pages). Only `bench-wcu` was
  indexed as a real set; the others were inventoried but deliberately not indexed as families
  (see §5).
- No candidate set named in the availability table was found absent.

### 4.5 Corpus totals (18 non-held-out families)

195 PDFs, 434 pages, 127 native / 307 raster pages, 0 strict register-like pages, 0 structural
table-like pages, 2,291 dimension annotations, 1 comparison, 14 rule findings, 0 visual findings,
79 pages with an identity, 56 distinct printed identifiers, 9 identifiers shared by more than one
page (32 pages), and 1 identifier with more than one revision value.

Families with shared printed identifiers: `case-USK23070155` (8 identifiers / 16 pages),
`case-USK24020089` (1 identifier / 16 pages) and `bench-wcu` (1 identifier / 9 pages).
Family with several revisions of the same printed identifier: `case-USK24020089` (1 identifier).

Families with a strict register-like page: none.
Families with a structural table-like candidate page: `set-a` (1), `bench-wcu` (1). The benchmark
working-copy folder (not indexed) has 3 such pages; the controlled derivative folders have none.

### 4.6 Privacy check

`inventory.json` contains family codes, counts, booleans, source labels, disposable `%TEMP%` data
roots and timings only. It contains no drawing text, drawing number, title, project/client name or
file name. A search of the file for any held-out family identifier returns no match; the held-out
family was excluded entirely.

## 5. Not verified / limitations / assumptions

- **Evaluation is non-blind.** These are the already known corpus and sets; no untouched real
  professional family exists on this host for this phase.
- **Register detection is a text/structure measurement, not a reading of the drawing.** The strict
  test (≥ 60 % of non-empty lines look like identifier + title rows) found no register page. The
  weaker aligned-column test found one candidate page in SET-A and one in WCU; a candidate can be a
  schedule rather than a register. Confirming which would require reading drawing text, which this
  phase's privacy rules forbid; both are recorded as candidates for EV-0B, not as registers.
- **Raster pages carry no identity/annotation evidence** in a native-only index. 307 of 434 corpus
  pages (71 %) are raster, and 11 of 18 corpus families are entirely raster. Their identity,
  sharing and revision counts are therefore zero by absence of extractable native text, not by
  proof that the drawings have no identifiers. OCR was not authorized and not run.
- **Shared-identifier counts use the engine's persisted `drawing_identities` rows** for the latest
  run (normalized identifier and revision field). They inherit every limitation of the identity
  extractor; they are not a manual reading of title blocks.
- **Benchmark non-indexed groups.** The HABS scans are TIFF/PNG (no PDF converter in scope), the IFC
  model groups are models rather than drawing PDFs, and the derivative PDFs are controlled
  model-derived fixtures already used by CR24–CR26; indexing them would count controlled fixtures
  as real families. Their page counts were still measured and recorded.
- **`case-0-51` and similar families indexed with 0 native pages** reflect raster-only originals at
  this indexing profile; this is consistent with earlier CR/G4 evidence but was not re-verified by
  OCR.
- **Index times are per-step process wall times**, not a single continuous pipeline; they include
  Python/bridge startup. Extract time dominates on raster-heavy families (e.g. 47.0 s for a
  39-page family) and was not investigated further.
- Disposable `%TEMP%` data roots are not release evidence and may be deleted by cleanup.

## 6. Engineering-claim audit

| Statement | Evidence it rests on |
|---|---|
| "No register-like page" | Strict in-page text table-share test over native text (≥ 60 % of non-empty lines with an identifier-shaped token plus a second token, ≥ 10 such rows). Measurement only; no engineering claim. |
| "Table-like candidate page" (SET-A 1, WCU 1) | Structural count of ≥ 10 rows whose first identifier-shaped token shares an x position within 3 pt and whose rows span ≥ 50 pt, from native word boxes. Explicitly a candidate, not a confirmed register, schedule or content claim. |
| "Sheets share a printed drawing number" (9 identifiers / 32 pages in corpus; 1 / 9 in bench-wcu) | Persisted `drawing_identities` rows (`normalized_identifier`) for the current run, grouped per family. Not a physical-instance claim. |
| "Several revisions of the same printed number" (`case-USK24020089`, 1 identifier) | Persisted `drawing_identities.revision_issue` distinct non-empty values for one normalized identifier. Not a revision-order or defect claim. |
| Annotation, comparison, rule-finding and visual-finding counts | Persisted rows in the disposable databases written by the ordinary production detect step. They are counts, not correctness or defect claims; nothing was reviewed. |
| Provider/OCR silence | `visual_model_responses` and `ocr_lines` are 0 in all 21 databases; no provider flag or `--offline-ocr` was passed. |

No new comparison, finding, subject or authority tier was created by this phase; the detect step
wrote only the ordinary rows its existing rules produce in disposable databases.

## 7. Documentation updated

None. This phase changes no behaviour and the allowed-file list permits only the helper, its test,
`inventory.json`, the report and the queue status cell. No `CHANGELOG.md`, `TESTING.md` or
`AGENTS.md` anchor was edited.

## 8. Version/schema changes and pinned tests updated

None. No version constant, schema, migration or pinned test string changed. The database schema in
the disposable roots is the production v18 schema created by `scan`.

## 9. Observations and risks

- **SET-B is present, not absent.** The earlier "absent" claim is superseded: a Downloads zip
  extracts to exactly 44 PDFs, all native, one page each.
- **Raster dominance limits EV-0B.** 307 of 434 corpus pages are raster; 11 of 18 corpus families
  have zero native pages. A printed-identity census on native text alone will be structurally
  silent for those families unless a later, separately authorized phase uses OCR. No OCR was run.
- **One multi-revision identifier and nine shared identifiers exist in the authorized development
  data**, so at least a small revision/duplicate-submission census is feasible for EV-0B.
- **Two structural table candidates** (SET-A, WCU) deserve a bounded, privacy-safe follow-up; they
  may be schedules rather than drawing registers.
- **Disk/time:** all copies and databases are under `%TEMP%\kilo\ev0\`; total native indexing was
  about 9.5 minutes across 21 families including process startup. SET-A alone was 64.9 s index and
  14.9 s detect.
- Nothing outside scope was changed. The dirty working tree was preserved (no reset, checkout,
  stash, clean or delete).

## 10. Confirmation

No production data, installed application or installed database was opened, modified or backed up.
The held-out family was excluded entirely (not copied, indexed, counted or named). No network call,
provider request, OCR inference or model ran. No installer was built, installed or validated; no
push, tag, commit or stage occurred. No other queue entry was started, and no status other than
EV-0A's was edited.

VERDICT: PASS — self-acceptance only, not independent review.
