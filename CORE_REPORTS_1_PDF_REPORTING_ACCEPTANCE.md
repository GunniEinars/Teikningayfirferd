# CORE-REPORTS-1 — Existing PDF Reporting Capability, Results Consistency and Native Export Qualification

Date: 2026-11-02
Status: implemented in source, uncommitted, unreleased, not independently reviewed
Scope: verification of the existing reporting system plus bounded truth/presentation corrections

## 1. Starting and ending repository state

| Item | Start | End |
|---|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` | unchanged |
| Branch | `review/stage3-source-freeze-2026-10-23` | unchanged |
| HEAD | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` | unchanged |
| Tree | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` | unchanged |
| Working tree | already contained uncommitted CORE-Q/CORE-AI/CORE-RESULTS-9 work (56 entries) | 57 entries; all pre-existing work preserved |

No reset, clean, checkout, commit, push, tag, package or distribution occurred. No
installed data (`%LOCALAPPDATA%\Teikningayfirferd`) was read or written. The
preserved CORE-Q, CORE-AI and CORE-RESULTS-9 artifacts, including the
uncommitted CORE-RESULTS-9 files, were left intact.

CORE-REPORTS-1 added or changed:

- `bim_review_engine/bim_engine/report_pdf.py` — reporting truth/pagination
  corrections and `REPORT_VERSION` 1.5.8.
- `bim_review_engine/bim_engine/review_contract.py` — corrected Icelandic
  source-freshness notes/limitations and `CONTRACT_VERSION` 1.32.1.
- `bim_review_engine/tests/test_core_reports_1_consistency.py` — new focused
  regression suite.
- Version expectation updates in `test_core_q7_comparison_relationship_truth.py`,
  `test_stage4b_p1_provenance.py`, `test_phase23_release_integration.py` and
  `desktop/scripts/assistant_context_test.mjs`.
- `snapshots/core_reports_1/` — synthetic PDFs, rendered pages, probe summaries
  and native export evidence.
- `CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md` (this record).
- Current-state documentation: `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`,
  `README.md`, `TESTING.md`.

The diff of those documentation files is not solely this task: they already
contained uncommitted text from the preceding CORE-AI/CORE-Q slices. The
CORE-REPORTS-1 sections are identified by name.

## 2. Existing reporting architecture

### 2.1 User-facing PDF pipeline

| Layer | Exact implementation | Callers / wiring | Persisted source | Status |
|---|---|---|---|---|
| Report data collection | `bim_engine/report_pdf.py` → `collect_report_data(db, run_id, options)` | `build_review_report_pdf`; tests; bridge | Review contract built from the run's SQLite database | IMPLEMENTED, INTEGRATED, TESTED |
| Report rendering | `report_pdf.py` → `render_report`, `_management_body`, `_detailed_body`, `_finding_block`, `_comparison_subject_rows`, `_cmp_detail_pairs`, `_limitations` | `build_review_report_pdf` | `contract`, `groups`, `included`, `comparisons`, `review`, `analysis_mode`, `coverage`, `source_freshness`, evidence sides | IMPLEMENTED, INTEGRATED, TESTED |
| Evidence rendering | `_EvidenceRenderer` + `project_files.resolve_source` + `visual_rendering.render_around_anchor` | `_finding_block`, management examples, detailed appendix | source PDF path + expected SHA-256/size + recorded point/rectangle | IMPLEMENTED, INTEGRATED, TESTED; limited by source availability |
| PDF writer | `_Writer` (PyMuPDF): cover, headings, tables, key/value rows, images, footer `Bls. X af Y`, logo | `render_report` | none | IMPLEMENTED, TESTED |
| Branding | `verkis_logo_path()` and packaged `bim_engine/assets/verkis-logo.png` | Verkís template | hash-verified asset | IMPLEMENTED, TESTED |
| Bridge command | `desktop/bridge/bim_bridge.py` → `cmd_review_report`, CLI `review-report` | Rust `generate_review_report` | `--data-dir`, `--run-id`, `--project-root` | IMPLEMENTED, INTEGRATED, TESTED by native export |
| Rust command | `desktop/src-tauri/src/commands.rs` → `generate_review_report`, `ReportRequest` | frontend `api.ts` | passes project/run/options/project root; native `blocking_save_file` | IMPLEMENTED, INTEGRATED, native export verified in source build |
| Results UI | `desktop/src/views/nidurstodur.ts` → `reportSection`, `runReport`, `runOpenLastReport` | Results card | contract-derived options; no report data held in the UI | IMPLEMENTED, INTEGRATED, native export verified in source build |
| Types/API/labels | `desktop/src/types.ts` (`ReviewReportRequest`, `ReviewReportResult`), `desktop/src/api.ts`, `desktop/src/i18n.ts` | UI | option labels and scope presets | IMPLEMENTED, TESTED by typecheck/layout contracts |

### 2.2 Separate machine-readable reporting

`bim_engine/findings_report.py` and `bim_engine/visual_reporting.py` are JSON
projections exposed through the bridge/CLI. They are **not** a second PDF
pipeline and were not changed. A caller that needs JSON does not receive the PDF
renderer and vice versa.

### 2.3 Report types and current user options

| Capability | Implementation | Current options / limits | Classification |
|---|---|---|---|
| Management PDF | `REPORT_KIND_MANAGEMENT`, `_management_body` | Scope: confirmed / reviewed incl. stale / all; evidence on/off; history on/off | IMPLEMENTED, INTEGRATED, TESTED, native export verified |
| Detailed PDF | `REPORT_KIND_DETAILED`, `_detailed_body` | Same scope/evidence/history options; full finding blocks and comparison appendix | IMPLEMENTED, INTEGRATED, TESTED, native export verified |
| Templates | `template="default"` / `"verkis"` | Neutral or Verkís logo branding | IMPLEMENTED, INTEGRATED, TESTED, native export verified |
| Scope presets | `nidurstodur.ts` `REPORT_SCOPE_PRESETS` | Confirmed, reviewed incl. stale, all (incl. unreviewed) | IMPLEMENTED, INTEGRATED, TESTED |
| Include toggles | `reportIncludes` | open, investigation, rejected, stale, history, evidence; confirmed is always included | IMPLEMENTED, INTEGRATED, TESTED |
| Finding descriptions/classification | `_finding_block`, `presentation_is` | Category, review state, evidence authority, technical row, limitation text | IMPLEMENTED, TESTED |
| Engineering comparisons | `_comparison_subject_rows`, `_cmp_detail_pairs` | Current comparisons by subject; detailed current/stale sections | IMPLEMENTED, corrected by CORE-REPORTS-1, TESTED |
| Source drawing references | finding/comparison sides and evidence table | Drawing identifier, relative path, page, anchor, recorded value | IMPLEMENTED, TESTED |
| Evidence images | `_EvidenceRenderer` | Anchor-centered crop, point/rectangle marker, caption, two-sided comparison examples | IMPLEMENTED, TESTED; approximate anchors are labeled, not called verified |
| Review decisions/statuses | `review` block / `review_events` | Accepted, rejected, open, stale; reviewer, revision, note | IMPLEMENTED, TESTED |
| Analysis coverage/limitations | `analysis_coverage`, `coverage`, `_limitations` | Native/OCR evidence, page counts, open questions, source freshness, provider/OCR statements | IMPLEMENTED, TESTED |
| Provider/OCR accounting | `analysis_mode`, `provider_accounting`, `_provider_limitation_lines` | Configured vs attempted vs used vs scripted/local/unknown; external response counts; OCR evidence | IMPLEMENTED, TESTED |
| VLM accounting | read-only `local_vlm` contract block | Not presented in the PDF; VLM is default-off and not run in normal analysis | NOT PRESENT IN PDF (not needed for the normal path), documented |
| Project/run identity | cover, report revision, run id, project number/name | `report_revision`, `generated_at`, `REPORT_VERSION` | IMPLEMENTED, TESTED |
| Preview | none | No in-app page preview before save | MISSING (existing design; not added) |
| Download/export | native Save As; `open_last_report` | PDF only through UI; JSON through bridge/CLI | IMPLEMENTED, native export verified in source build |

## 3. Results-to-report contract mapping

| Results surface | Contract source | Report use | Verified behavior |
|---|---|---|---|
| Finding counts/status | `counts`, `findings[].review_status`, `machine_stale` | Management summary, category rows, groups | Selected scope counts reconcile; stale is separate |
| Accepted/rejected/open | `review_status`, `review` block | Group headings and per-finding review rows | Accepted appears under confirmed; unreviewed under unreviewed; stale under stale |
| Current vs stale comparison | `comparisons.by_current_state`, `current_count`, `stale_count`, `items[].machine_stale` | Management summary/subject table; detailed current section and separate `Úreltir samanburðir` | Stale is never counted as current; detailed marks each stale row `ÚRELDT` with reason |
| Equal vs different | `comparison_state` / `outcome` | Group headings and per-item result | Equal is separated from possible difference; authority is advisory |
| Unsupported/refused relationships | coverage/limitation blocks and comparison states | Coverage limitations, not a finding | Not promoted to a finding or a confirmed discrepancy |
| Analysis coverage | `analysis_coverage`, `coverage`, `engineering_complete` | Management coverage label, detailed coverage table, limitations | Empty run reports partial coverage; stale source reports partial; unavailable source keeps analysis-time coverage but withholds confirmation |
| Source freshness | `source_freshness.status/current/stale/verification_limited` | Top warning, limitations, stale buckets | Changed/unavailable source is explicit; accepted review is preserved as history |
| Verified vs advisory | `evidence_authority`, `authority`, `confidence`, location status | Finding/comparison authority and evidence caption | Native deterministic/advisory labels are preserved; approximate point anchors are not called verified |
| Provider/OCR | `analysis_mode`, `provider_accounting`, OCR coverage | Analysis mode, provider statement, OCR evidence | Configured name is never proof of use; local refusal/scripted/offline are distinct |
| CORE-Q10 grid-axis classifications | read-only `grid_axes` result; not in `comparisons` | Not rendered and not promoted | Confirmed: report never creates a comparison/finding from grid-axis classification |

**Scope semantics.** The selected scope filters the finding groups. The
comparison summary, comparison appendix, inquiry table and coverage describe the
whole run and are labelled as the run's work (`Greiningin framkvæmdi ...`, `Allir
N vistaðir samanburðir ...`); they are not presented as selected confirmed
findings. This is the existing design and was preserved.

## 4. Defects reproduced and bounded corrections

### D-1 — Empty current-state map fell back to all history

**Reproduced:** with two stale comparisons and `by_current_state = {}`, the
management report said `0 núverandi samanburðir` but also `2 sýndi mögulegan
mun` and listed both stale comparisons under current possible differences. The
same truthiness fallback existed in `_limitations` (`by_current_state or
by_state`).

**Root cause:** an explicitly empty current projection was treated as missing,
so the legacy all-history map was used.

**Correction:** `_comparison_state_counts()` uses `by_current_state` whenever
the key exists (including `{}`). Management subject rows and examples are
current-only. Detailed comparison detail is split into current and
`Úreltir samanburðir`; each stale row carries `ÚRELDT` and its reason.

**Evidence:** `stale_A_management_verkis_all_evidence.pdf`,
`stale_A_detailed_verkis_all_evidence.pdf`, probe checks `stale_no_current_claim`,
`stale_not_two_current`, `stale_section`, `stale_marker`.

### D-2 — Double-encoded Icelandic source-freshness text

**Reproduced:** changed/unavailable-source notes and limitations rendered as
`Upprunateikningar hafa breyst Ã¡ diski ...`. They also flowed into Results
through the same contract strings.

**Root cause:** literal strings in `review_contract.py` were double-encoded
UTF-8.

**Correction:** the literals are valid Icelandic; `CONTRACT_VERSION` 1.32.1.
The notes/limitations are shared by Results and both PDFs.

**Evidence:** `tests/test_core_reports_1_consistency.py::
test_changed_source_report_text_is_valid_icelandic`; both PDF kinds contain
`Upprunateikningar hafa breyst` and no `Ã`/`Â`/`â€`.

### D-3 — Empty evidence-examples heading when the source is unavailable

**Reproduced:** a management report with no verifiable source still emitted
`Dæmi með upprunasönnunargögnum` and comparison labels with no images.

**Root cause:** the heading was written before evidence availability was known.

**Correction:** examples are pre-rendered only when the source bytes verify; the
heading is emitted only if at least one image was actually rendered. An
unavailable source now has no empty examples section and reports
`evidence_unavailable=4`.

**Evidence:** `missing_A_management_verkis_all_evidence.pdf` (0 images, no
heading); new regression
`test_unavailable_source_is_truthful_and_shows_no_empty_examples`.

### D-4 — Approximate native evidence labeled as a model assessment

**Reproduced:** a native point anchor was captioned
`Áætluð staðsetning - líkanmat`, while Results says only
`Áætluð staðsetning`. The wording implied model involvement for deterministic
native evidence.

**Correction:** the report label is `Áætluð staðsetning - ekki nákvæm`; the
limitation says other locations are marked approximate, not that every
approximate location is a model assessment. `REPORT_VERSION` 1.5.8.

**Evidence:** `missing_A_detailed_verkis_all_evidence.pdf` evidence table;
regression `test_approximate_evidence_is_not_called_a_model_assessment`.

### D-5 — Page-break continuation and singular grammar

**Reproduced:** a long technical value wrapped across a page boundary and left
an unlabeled continuation at the top of the next page. A one-finding summary
said `1 niðurstöður eru`, `1 bíða`, `1 eru staðfestar` and `1 úreltar`.

**Correction:** `_Writer.key_values` keeps a label/value pair on one page; the
management summary uses singular/plural agreement.

**Evidence:** `A_detailed_verkis_all_evidence_history.pdf` page 5 begins with
the labeled `Tæknileg skráning` row; confirmed/default/no-evidence UI export
says `1 niðurstaða er`, `1 bíður`, `1 er staðfest`, `0 úreltar`.

No report type, comparison policy, evidence store, schema, scheduler, provider,
OCR model, VLM role or installer path was changed.

## 5. Visual evidence presentation

- **Source drawings/pages:** each evidence side is rendered from the persisted
  project source with `resolve_source`, which verifies the expected SHA-256 and
  size. A changed/unavailable file is refused; the report records
  `evidence_unavailable` and does not draw a substitute.
- **Side-by-side:** comparisons show separate source (`Uppruni`/`Heimild`) and
  target (`Viðmið`) crops, not a combined image. This is intentionally less
  interactive than Results and is accurate.
- **Marked points/rectangles:** the renderer draws the recorded point/rectangle
  at the mapped stage coordinates. Native point anchors are labeled approximate;
  a verified rectangle is not invented.
- **Multiple locations:** findings can carry multiple recorded evidence
  locations; the detailed report renders the supported sides. The synthetic
  fixture uses one point per side plus a printed reference.
- **Captions:** drawing identifier, relative path, page, location status and
  recorded text are shown. Custom source-evidence text is included when present.
- **Missing/unavailable:** no empty image box; the warning/limitation and
  `evidence_unavailable` count are explicit. The textual evidence table still
  records the persisted location/value even when the bytes cannot be opened;
  this is a recorded reference, not a claim that the PDF was verified.
- **Navigation:** PDFs do not duplicate the interactive Results workspace.
  There is no in-PDF hyperlink navigation to the source page; captions provide
  drawing/page references only.

## 6. Rendered PDF inspection

The production builder generated 13 variants with 0 failed assertions:

| Variant | Pages | Images | Unavailable | Findings | SHA-256 prefix |
|---|---:|---:|---:|---:|---|
| A management, Verkís, all, evidence | 6 | 4 | 0 | 2 | `dcef86fdb0169ec8` |
| A management, neutral, all, evidence | 6 | 4 | 0 | 2 | `c5967448595dbec7` |
| A detailed, Verkís, all, evidence + history | 11 | 4 | 0 | 2 | `ccd265354d5b99db` |
| A detailed, neutral, all, evidence | 10 | 4 | 0 | 2 | `b371f35a9489fa42` |
| B detailed, Verkís, all, evidence | 8 | 2 | 0 | 1 | `684e646046ae3c01` |
| A detailed, Verkís, confirmed, evidence | 8 | 2 | 0 | 1 | `04cafebde3b2146c` |
| A detailed, Verkís, all, no evidence | 8 | 0 | 0 | 2 | `22ecd1b75b7ab326` |
| stale A management, Verkís, all, evidence | 5 | 0 | 0 | 2 | `f34118d17735182d` |
| stale A detailed, Verkís, all, evidence | 10 | 3 | 1 | 2 | `3fb105f7ed2bfcd4` |
| missing A management, Verkís, all, evidence | 5 | 0 | 4 | 2 | `a81da9be12085d94` |
| missing A detailed, Verkís, all, evidence | 8 | 0 | 4 | 2 | `ce975d2a21e73a57` |
| empty detailed, Verkís, all, evidence | 5 | 0 | 0 | 0 | `020945622c32f171` |
| empty management, Verkís, all, evidence | 4 | 0 | 0 | 0 | `e25e1060e4eb0cb8` |

Individual visual/content outcomes:

| Check | Result |
|---|---|
| Icelandic characters (`Þ`, `ð`, `æ`, `ö`, `ú`, `í`, `Ý`) | Rendered and extract correctly in covers, headings, body, captions and footers |
| Text wrapping/clipping | No clipped words observed; long key/value pairs stay together; table rows do not split |
| Page numbering | `Bls. i af N` on every page of every variant |
| Cover/report identity | Project name/number, run id where applicable, report revision, date and `REPORT_VERSION` present |
| Headings/tables/summaries | Management cover/summary/subject/platform tables and detailed groups render without overlap |
| Evidence placement | Four management crops and detailed crops render inside captions; anchors visible |
| Two-sided comparison | Both `Uppruni`/`Heimild` and `Viðmið` crops render for each comparison; values and drawing identities agree with the contract |
| Review status | Accepted finding under `Staðfestar niðurstöður`; unreviewed under `Óyfirfarnar`; stale separate |
| Limitations | Stale, unavailable and empty runs show explicit warnings; no full-coverage claim in the empty run |
| Blank/unavailable/partial | Missing source: no images, no empty examples heading, warning and evidence table; empty run: explicit no-results and partial coverage |
| Stale detail | `Úreltir samanburðir` with `ÚRELDT` and reason; current totals exclude them |
| No CORE-Q10 promotion | No grid-axis classification appears as a comparison or finding |

Visual evidence is stored in `snapshots/core_reports_1/rendered/` and the full
binary PDFs in `snapshots/core_reports_1/reports/`; the extracted text is in
`snapshots/core_reports_1/text/`.

## 7. Native application export verification

The actual Tauri/WebView2 **debug source app** was run with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointing at
the synthetic fixture. It was driven over CDP; the native Save As dialog was
driven by Windows UI Automation with an absolute path inside a disposable
`core_reports_1` root (the helper refuses a relative or outside-root path).

| Export | Options | UI page count | PDF pages | SHA-256 prefix | Result |
|---|---|---:|---:|---|---|
| Management | all, Verkís, evidence | 6 | 6 | `6f964e490c80fa50` | Saved, footer/Icelandic/evidence checks passed |
| Detailed | all, Verkís, evidence | 10 | 10 | `ffff4a0b4936a738` | Saved, detailed marker and evidence checks passed |
| Management | confirmed, neutral, no evidence | 5 | 5 | `c2246f9ec4bb0d79` | Saved, singular summary and no evidence passed |

Additional UI observations:

- Report selection, kind, template, scope and evidence controls all changed the
  produced report and were transported to the bridge.
- The saved status showed `Fjöldi síðna: N` and the exact absolute path.
- `Opna skýrslu` opened the last saved PDF in the OS viewer (Microsoft Edge).
- Cancelling the native dialog produced `Skýrslugerð var hætt; engin skrá var
  búin til.` and no file.
- The report card had no console errors, page errors or failed requests during
  the final run (0/0/0).
- The report generation path is local (`review-report` → `build_review_report_pdf`); no provider, OCR or VLM call is made by it. Installed data was not touched.

Native evidence: `snapshots/core_reports_1/native/` (three sanitized synthetic
PDFs and `native-export.json`).

## 8. Regression results

| Suite | Result |
|---|---|
| Focused Python report/contract/assistant/stale suite | **158 passed, 1 skipped** (292.80 s) |
| New `test_core_reports_1_consistency.py` | **7 passed** |
| Full isolated Python suite (`tools/run_suite_isolated.py`) | **2,789 passed, 9 skipped, 2 failed** across 239 files; 26 min; no crashes/timeouts |
| Re-run `test_phase23_release_integration.py` after updating its singular-grammar expectation | **3 passed** |
| Remaining full-suite failure | `test_detection.py::test_package_has_no_network_or_ai_imports` — pre-existing `run_liveness.py: socket` audit finding, unrelated to reporting; recorded in AGENTS |
| Optional-environment exits (`exit=5`, no tests) | frozen-OCR/real-OCR/real-offline tests require `.venv-ocr`/frozen artifacts; not run in this environment |
| Desktop | `typecheck` clean; **131/131** layout/contract checks; state, review-list, wizard, analysis, analysis-copy, assistant-context, assistant and localization contracts passed; `test:layout:browser` passed every Results/report/navigation interaction at all four viewports, with the same 3 pre-existing `verkefni` closed-details harness failures reported separately (never counted as passes) |
| Rust | **170 passed + 3 integration passed, 1 ignored** (`cargo test`) |
| Single-process full Python suite | not run; the known long-lived CPython access-violation limitation is unchanged and partitioned coverage is not claimed as a single-process pass |

Focused Python command:

```powershell
cd bim_review_engine
python -m pytest tests/test_core_reports_1_consistency.py tests/test_phase5d_report.py `
  tests/test_reporting.py tests/test_report_export_honesty.py tests/test_pdf_template.py `
  tests/test_phase27_pdf_localization.py tests/test_core3bp_pdf_truth.py `
  tests/test_core_q7_comparison_relationship_truth.py tests/test_core_ai_6_context_assistant.py `
  tests/test_stage4b_p1_provenance.py tests/test_phase4e4_contracts.py `
  tests/test_phase23_release_integration.py tests/test_offline_core1re.py `
  tests/test_offline_core1rf.py tests/test_offline_core1rg.py -q
```

## 9. Documentation maintenance

| Document | Change |
|---|---|
| `ARCHITECTURE.md` | Corrected the report flow (PDF builder vs JSON projections), added §26 with the bounded corrections and versions |
| `AGENTS.md` | Added the CORE-REPORTS-1 current-state paragraph; preserved all historical phase records |
| `CHANGELOG.md` | Added the CORE-REPORTS-1 entry at the top |
| `README.md` | Updated the PDF reporting capability row with the verified behavior and the installed/frozen limitation |
| `TESTING.md` | Added the CORE-REPORTS-1 matrix row and §1.0u acceptance details |
| This record | Full acceptance report and evidence inventory |

Stale statements corrected: `report_pdf.py / findings_report.py export JSON + PDF`
now names the actual split; the current contract/report versions are 1.32.1 and
1.5.8. Historical phase reports were preserved and not rewritten.

## 10. Remaining NOT VERIFIED and limitations

- **Installed/frozen GUI export:** not verified. No installed build was launched;
  the Defender-flagged WP9-R binary was not executed. The verified app is the
  debug source app against isolated synthetic roots.
- **Native Save As on an installed release:** not verified. The source debug
  save dialog was automated only inside a disposable root.
- **Release packaging/publication:** not verified; no build, tag, installer or
  distribution occurred.
- **Real client/project data:** not used. All PDFs are synthetic.
- **VLM accounting in PDF:** the read-only `local_vlm` contract block is not
  presented in the PDF; VLM is default-off and outside the normal report path.
- **Mixed-language coverage limitations:** some persisted coverage limitation
  strings are English (`experimental OCR fusion is disabled...`, `native
  evidence is complete...`) inside an otherwise Icelandic report. This is
  pre-existing engine limitation text shared with Results; it was not translated
  in this slice. It does not contradict the engineering truth.
- **Textual evidence table when source bytes are unavailable:** it still shows
  the recorded location/value with `Áætluð staðsetning`; images are withheld and
  the global warning/limitation says the source could not be verified. It is a
  recorded reference, not a claim that the PDF was opened.
- **No in-app preview:** the existing UI saves and then offers Open; it does not
  preview pages before saving. Not added.
- **Long-lived CPython access violation:** unchanged and not claimed fixed.
- **Browser layout harness:** `npm run test:layout:browser` retains the 3
  pre-existing `verkefni` closed-details visibility failures. The Results report
  card, navigation restore, filtering and review interactions pass at all four
  viewports; the harness defect is unrelated to reporting and was not modified.
- **Independent review:** this is a self-review/build record, not an independent
  adversarial acceptance.

## 11. Next bounded recommendation

Run a focused **installed/frozen report export acceptance** on a disposable
Windows profile using an approved, signed/allowlisted build: verify the same
three exports, native Save As/Open/Cancel, the 6/10/5 page shapes, Icelandic
text and the zero-provider/zero-network condition from the installed shell. This
is a verification slice only; do not add report types, a preview engine, a new
evidence renderer or a second reporting pipeline.

## 12. Evidence inventory

```
snapshots/core_reports_1/
  probe-summary.json                  # 13 variants, 0 failed checks, hashes, page counts
  reports/*.pdf                       # production-builder PDFs (synthetic)
  text/*.txt                          # extracted page text
  rendered/<variant>/page-NN.png      # selected rendered pages
  native/native-export.json           # native UI controls, paths, page counts, diagnostics
  native/ui-management-final.pdf      # actual UI export (synthetic)
  native/ui-detailed-final.pdf        # actual UI export (synthetic)
  native/ui-confirmed-default-final.pdf
  suite-isolated.json                 # full isolated run before the test-expectation fix
  suite-isolated-test_detection.json  # remaining pre-existing failure
  suite-isolated-test_phase23.json    # corrected expectation passes
  tools/report_probe.py               # deterministic report matrix
  tools/native_export_probe.mjs       # CDP native export probe
  tools/save_as_dialog.ps1            # bounded Save As driver (refuses outside root)
```

All artifacts are synthetic and contain no employer/client drawing content.
Paths embedded in the synthetic PDFs are disposable local test paths.

## Verdict

The existing reporting system is preserved and its user-facing PDFs were
verified against the authoritative review contract. The corrections above are
bounded truth/presentation fixes; no report type, comparison policy, schema,
provider, OCR/VLM path or installer was added. Installed/frozen export and
release remain not verified.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
