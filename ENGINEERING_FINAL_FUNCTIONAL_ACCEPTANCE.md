# ENGINEERING FINAL FUNCTIONAL ACCEPTANCE

Date: 2026-10-29 (final functional closeout)
Scope: the implemented native/OCR engineering comparison and both-sided evidence
path, exercised through the **existing Tauri/WebView2 source desktop application**
and through source/back-end runs.

This is a functional acceptance record for the current working tree. It is not a
release, not an installer qualification, and not an independent review. The
working tree contains the prior unreleased engineering slices plus the
acceptance corrections described in §2; HEAD is
`b39cdd52589ffcb117004f7246549d2fcf46726b` (tree
`3e20aed7a4a8fe7297478df660fdf90d4048fc19`) with uncommitted changes.

## 1. Method and separation of evidence

**Actual GUI runs.** The Tauri source application was launched with
`BIM_DEBUG_WS_PORT=9222` against disposable isolated roots under
`C:\Users\goe\AppData\Local\Temp\kilo\final_acceptance\gui`. WebView2 was driven
through its CDP endpoint. `BIM_V2_DEV=1` selected the offline V2 dev path; the
local pinned `.venv-ocr` interpreter provided OCR. Provider environment variables
were removed, and the run made no external provider request. The real native Save
As and folder-picker dialogs were driven with Win32 window messages (the
application's own dialogs; no test stub).

**Source/back-end runs.** The 116-drawing historical collection and the
image-only/mixed OCR collections were run through the source bridge with
disposable data roots, no provider, and the same corrected source. They are
labelled **backend** below and are not presented as GUI proof.

**Tests.** Python 3.12.10, pytest 9.1.1. The focused engineering batches and the
complete Python suite were run in this closeout (§9 records the final suite
result). OCR-engine-specific tests remain skipped without the isolated OCR
environment; the real OCR evidence below comes from the isolated runs, not from
those skips.

**Evidence.** `snapshots/final_functional_acceptance/summary.json` records the
counts, IDs and hashes only. Screenshots and exported PDFs were kept outside Git
because they contain drawing content.

## 2. Defects found and corrected during acceptance

### 2.1 Existing-project geometry revalidation

The first GUI Full Review of the existing 17184 project **failed the comparison
objective**: it produced **0 comparisons**. The database showed
`INDEX_RULE_VERSION` 2.7.0 and annotations 2.3.0, but every page geometry row
still carried 2.0.0.

Root cause: the existing-run processing path did not revalidate persisted
geometry. The stale-geometry requeue in `_register_valid_file` runs only during
discovery; a deliberate Full Review of an unchanged project deliberately does
not create a new run or re-run discovery, and `ProcessingController.resume()`
therefore found no pending page. The old geometry was reused, so the new
thin-chain/annotation rules could not produce the expected subjects.

Correction (source, no schema change): `ProcessingController.process()` now calls
`_requeue_stale_geometry(run_id)` before processing. It re-queues extracted or
alternative pages whose persisted geometry is older than
`TAGGED_DIMENSION_EXTRACTOR_VERSION`, clears the claim/reuse state, marks the
matching `index_states` pending so annotations/chains rebuild, and records
`geometry_revalidation`. Pages with no persisted vector geometry are skipped:
there is no stored geometry to invalidate. Regression tests:
`test_existing_run_reextracts_stale_geometry_on_process` and
`test_page_without_vector_geometry_is_not_reextracted_every_pass`.

After the correction the same GUI project produced geometry 2.1.0 and the 9
comparisons. A third repeated Full Review recorded `pending_before=0,
extracted_now=0` and kept the same 9 comparisons.

### 2.2 Closeout regression: pages without vector geometry were not reused

The closeout focused controller run reproduced one regression in the §2.1
correction. The new geometry check in `_register_valid_file` treated a missing
persisted geometry version as stale, while `_requeue_stale_geometry` correctly
treats the same state as "no vector geometry to invalidate". A second run over
an unchanged collection therefore re-extracted text-only/image-only pages and
reported `reused_pages=0`; `test_new_run_reuses_extraction` failed
(`0 == 3`).

Correction: an absent geometry version is current for reuse, consistent with the
processing path. Only a persisted older version is re-queued. No schema change;
the existing controller test is the regression proof.

### 2.3 Incremental coverage pass was projected as the whole run

The 17184 GUI Results reported **`4 of 44 pages assessed`**, `Auðkenning leyst:
4`, and a read-coverage limitation, while the same Results reconciliation
reported 44 registered pages, 44 vector-read pages and `Vinnsla inntaka: Lokið`.

Root cause: the last Full Review revalidated only the four pages whose persisted
geometry was still stale. That incremental pass is a real, completed four-page
coverage pass. `build_coverage_summary` selected only the newest pass, so the
other 40 pages' still-current coverage rows were invisible. This is a projection
defect: the run had 44 completed page results, not 4.

Correction (source, no schema change): the default run-level coverage projection
now merges the newest completed, enabled, same-index-policy coverage row **per
page**. An explicit `pass_id` request remains strict single-pass history. The
merge is fail-closed:

- a non-completed pass is never merged;
- a disabled pass is never merged;
- a changed source SHA-256 drops the old row;
- a page that is no longer extracted or is blocked by a pending/failed index
  state is dropped;
- a newer partial/unread row always wins over an older full one;
- a pre-v17 carried-forward row without an identity snapshot is dropped unless
  its identity was explicitly not applicable.

On the real 17184 database the corrected projection reports `pages_evaluated=44`,
`pages_total=44`, 44 resolved identities, and `status=fully_analyzed`; the strict
incremental pass still reports its own 4 pages. The source GUI was restarted
against the same isolated data and rendered **`44 af 44 síðum metnar`**,
**`Metnar síður: 44 / 44`**, **`Auðkenning leyst: 44`**, the same **9/9**
comparisons and the 43 V2 questions. The V2 engineering status is unchanged and
remains partial (43 native-binding questions). The PDFs exported earlier in the
acceptance were produced before this projection correction; their comparison,
evidence and review content is unchanged, but any read-coverage line inside those
historical files reflects the old `4/44` projection. A fresh export from the
corrected source reports `44/44`. Regression tests:
`test_incremental_completed_pass_keeps_unchanged_page_coverage` and
`test_incremental_pass_does_not_merge_past_changed_source_or_disabled`.

### 2.4 Results presentation: four distinct meanings

The Results view already separated processing, V1, V2, open questions and
failures in the reconciliation panel, and the PDF already distinguished local
analysis from provider use. The summary area did not state that optional AI was
not used or that the V2 questions were a genuine native-binding limitation
rather than a processing failure.

Correction (presentation only, no accounting change): when a completed V2 run
used no provider, Results now states that local analysis completed without
optional AI and that no request was sent. When every open mandatory question is
`dimensions_not_comparable`, it states that those are a real local binding
limitation, not a processing failure, and that a visual read alone cannot close
them. Actual failures remain visible as `Verk sem mistókust (endanlegt)` and
`Inntök sem mistókust` in the reconciliation panel. The copy keys and view
references are covered by `analysis_copy_contract_test.mjs`.

The copy was rendered in the actual source GUI for both the created two-page
project (`2/2` pages, two native-binding questions) and the 44-page 17184 project
(`44/44` pages, 43 questions), with the 9/9 comparisons still present in the same
view.

## 3. Results matrix

Verdicts are for the bounded functional objective in this record. "PASS" means
the stated path was observed working; it does not mean complete engineering
coverage.

| # | Acceptance item | Method | Evidence | Verdict |
|---|---|---|---|---|
| 1 | 17184: 9 equal type-level comparisons | GUI Full Review | 9/9 `equal_comparable`, 0 different, 0 adapter findings | **PASS** |
| 2 | U1/U2 subject association and values | GUI + contract | U1 2000 mm horizontal/vertical; U2 1500 mm horizontal; source `C50.131`, targets `C50.132/133/134` | **PASS** |
| 3 | Both-sided evidence at both locations | GUI comparison detail + contract | 9/9 comparisons have source and target page and point; the inspected U1 comparison additionally shows mark bbox, dimension line, text bbox, scale error and view key; both PDF panes rendered with markers | **PASS** |
| 4 | Historical 116 result preserved | Backend read-back | 116 identities; 330 V2 + 4 V1 = **334** comparisons; **38** findings (20 `conflicting_marker_target`, 18 `missing_or_unresolved_target`) | **PASS** |
| 5 | Image-only OCR regression | Backend | 5/5 pages; 65 OCR regions; 74 annotations, all advisory (`comparison_eligible=0`, `geometry_corroborated=0`); 0 comparisons; 12 phase-3 findings | **PASS** (advisory evidence only; no comparison) |
| 6 | Mixed native/raster OCR regression | Backend | 3 pages; 27 OCR regions; 64 annotations (20 native supported, 2 ambiguous, 42 OCR observed); 0 admitted OCR subjects; 0 comparisons; 8 phase-3 findings | **PASS** (advisory evidence only; no comparison) |
| 7 | Automatic re-index of an existing project | GUI | 2.6.0/2.1.0/2.0.0 -> 2.7.0/2.3.0/2.1.0 without manual data clearing; 9 comparisons; 44/44 read coverage after §2.3 | **PASS** |
| 7a | First re-index attempt before correction | GUI | 0 comparisons; index/annotations advanced but geometry stayed 2.0.0 | **FAIL** (fixed; §2.1; row 7 is the rerun) |
| 8 | Stable repeated Full Review | GUI | second pass kept 9/1; third pass extracted 0 pages, still 9 comparisons, 1 accepted finding, 0 duplicates | **PASS** |
| 9 | Project creation through the app | GUI wizard | created `prj-18e2fbc15c5227a8` / "Final Acceptance New" from a 2-PDF folder; base analysis and Full Review completed; 2 equal comparisons, 1 duplicate-identity finding | **PASS** |
| 10 | Full Review execution | GUI | 17184 and the new project completed extract/index/detect/visual with no failed step; 0 terminal task failures | **PASS** |
| 11 | Results view counts and truthfulness | GUI | 44 drawings, 1 finding, 0 needing review, 1 reviewed, 9 comparisons/9 equal; explicit "completed with limitations" copy; 44/44 read coverage after §2.3 | **PASS** |
| 12 | Review decision and history | GUI | finding accepted; event `unreviewed -> accepted`, revision 1, reviewer and note persisted | **PASS** |
| 13 | Persistence after application restart | GUI | after restart: 9 comparisons, 1 reviewed, accepted finding and note intact | **PASS** |
| 14 | Management PDF export | GUI native Save As | 6 pages, 241,274 bytes, SHA-256 `9842B349…C19E`; contains 9 comparisons and U1/U2 | **PASS** |
| 15 | Detailed PDF export | GUI native Save As | 45 pages, 1,750,442 bytes, SHA-256 `3313D8A4…01CC`; contains the accepted review and reviewer note; states local analysis, DeepSeek not used and 0 external responses | **PASS** |
| 16 | V2 local execution and truthful partial coverage | GUI + backend read-back | 44/44 dimension-consistency and 44/44 evidence-validation requirements completed; 43 open mandatory `dimensions_not_comparable` questions; 0 advisory; 0 provider requests; 0 failed tasks; UI/PDF `Lokið með annmörkum` / `Hlutaþekja` | **PASS** (truthful partial; not complete coverage) |
| 17 | V2 question classification | Backend read-back | 43/43 native-binding questions; 0 require external vision; 4 pages carry 24 mark-associated annotations and 9 local comparisons; 39 pages have no closed-footprint mark association and are genuinely unsupported by current deterministic binding; no enabled local stage skipped | **PASS** (explained; no coverage relaxation) |
| 18 | Results distinguishes local / AI / limitation / failure | Source UI + actual GUI | GUI rendered `44 af 44 síðum metnar`, `Metnar síður: 44 / 44`, 44 identities, 9/9 comparisons, plus "local analysis completed without optional AI" and "native-binding limitation, not a processing failure"; failures remain in reconciliation; no coverage value changed | **PASS** |
| 19 | Focused controller/re-index/comparison/persistence tests | Python | 124 focused engineering tests passed; the new-run reuse regression (§2.2) now passes | **PASS** |
| 20 | Complete Python regression | Python | **2486 passed, 18 skipped, 0 failed** across four batches (§9) | **PASS** |
| 21 | OCR cross-drawing comparison capability | Backend + evidence read-back | 0 admitted OCR subjects; missing native line/termination/scale/unit/mark evidence enumerated in §5; no safe correction without weakening admission | **NOT SUPPORTED** (explicit functional limitation) |
| 22 | Installed/frozen application | — | no installer built and no installed app exercised from this corrected source; the existing 0.8.2 installer predates these corrections | **NOT VERIFIED** |

## 4. V2 partial coverage explained precisely

### 4.1 What actually executed

The 17184 V2 pass **completed its enabled local work**:

- 44 pages were extracted/indexed and 44 drew the required native/OCR evidence;
- `dimension_consistency` completed for **44/44** pages;
- `evidence_finding_validation` completed for **44/44** pages;
- there were 0 failed or pending V2 tasks and **0 provider requests**
  (`provider_live=false`, `live_requests=0`, no fixture);
- the durable orchestration status is `insufficient`, which the review contract
  maps to an executed-but-partial engineering result, not a failed execution.

The four-page figure in the earlier record was the incremental coverage-pass
projection described in §2.3, not four V2 pages evaluated.

### 4.2 The 43 open questions

All 43 questions are mandatory, non-advisory, origin
`dimensions_not_comparable`, with an empty required-evidence-kind set. Under the
existing question-coverage contract they can be closed only by corrected or
extended **native** annotation evidence (a defensible element/property binding);
a visual-model read may inform a review but cannot close them.

| Category | Pages | Evidence | Meaning |
|---|---|---|---|
| Existing local analysis resolved some subjects | 4 (`C50.131`..`C50.134`) | 6 mark-associated annotations per page; 3 subjects (U1 horizontal, U1 vertical, U2 horizontal) against 3 sibling targets = **9 equal comparisons** | The V1 general-annotation stage did run and produced real local subjects. V2's own text-span/chain layer does not consume that layer, so the V2 question remains open for the other unbound printed tokens. |
| Genuinely unsupported by current deterministic binding | 39 | 0 mark-associated annotations; no printed element mark inside a closed measured footprint; no comparable subject | Not a skipped stage and not an external-vision question. Re-running the same enabled local analysis cannot produce a defensible subject without new evidence or a weaker admission rule. |
| No V2 question raised | 1 | no unresolved text-span dimension on that page | Nothing to ask. |

None of the 43 requires optional external vision inference. None can be closed by
optional AI under the current evidence contract.

### 4.3 Results presentation

Results now distinguishes, in separate copy:

- **local processing completed** (`Vinnsla inntaka: Lokið`, 44/44 pages now shown
  as assessed after §2.3);
- **optional AI not performed** (no provider request; explicit statement);
- **genuine unsupported engineering comparison** (the native-binding limitation,
  explicitly not a processing failure);
- **actual processing failures** (`Verk sem mistókust (endanlegt)` and
  `Inntök sem mistókust`, both zero in this run, plus the red failure/stopped
  status paths).

This is presentation only. The V2 engineering status remains
`Lokið með annmörkum` / `Hlutaþekja`, with 43 open mandatory questions.

## 5. OCR engineering limitation

The image-only and mixed fixtures were re-read after the acceptance run.

**Image-only (5 pages).** There are **0 native text spans** and **0 persisted
page-geometry rows**. The 74 OCR-derived annotations are all `observed`, advisory,
`engineering_level=B`; none is `geometry_corroborated` or comparison-admitted.
Their evidence has `line_segments=[]`, `dimension_line=None`,
`boundary0/1=None`, `span_pt=None`, `declared_scale_denominator=None`,
`printed_unit=None`, `unit_status=unresolved`, `mark_association=None`,
`view_heading_association=None`, and `comparison_subject=None`.

The image-only run's first OCR pass was interrupted; its three fully analyzed
page rows remain historical. The completed retry evaluated two pages, so the
fail-closed run-level read-coverage projection is `2/5`. This does not change
the OCR conclusion above: the five pages' OCR observations are preserved and
all are advisory; the projection is not used as a comparable result.

**Mixed (3 pages).** 20 native printed dimensions are `supported` with a real
dimension line and agreeing declared scale (100), but every one has
`association_json=null` (no closed measured footprint), so none receives a
printed-mark association. The 42 OCR-derived annotations are again level B with
no line, scale or unit. There are 0 admitted OCR subjects and 0 comparisons.

**Precise missing evidence for a real comparable OCR subject.** The existing
contract requires all of: a native vector dimension line, two termination/extension
ticks, a closed footprint, a separate leader, a declared scale that
agrees with the measured span, a printed millimetre declaration, an explicit
element-class note, and a printed element mark geometrically attached to the
same dimension. OCR supplies text and a bbox, but not vector geometry or scale
authority; OCR-derived marks, units and scales are preserved as evidence but
cannot establish comparison context.

Therefore no existing OCR geometry, mark or dimension association can safely
support a real comparable subject in these fixtures. No correction was applied:
the only way to manufacture a comparison would be to weaken the evidence
requirements, which this acceptance explicitly forbids. The application reports
the OCR text as advisory and **cross-drawing OCR comparison is a functional
limitation, not a completed capability**.

## 6. Readiness evidence: GUI versus backend

**Actual GUI evidence (source app):** project creation and metadata; base
analysis and Full Review; automatic re-index of the existing 17184 project;
9 type-level comparisons with U1/U2 subjects; both-sided evidence; opening both
evidence locations; accepting a finding with a reviewer note; persistence after
restart; repeated Full Review stability; the corrected 44/44 coverage display and
the local/optional-AI/native-limitation copy; both PDF exports through the real
native Save As dialogs.

**Backend/source evidence only:** the 116-drawing historical result (334
comparisons, 38 findings); the image-only and mixed OCR evidence and their
advisory annotation counts; the OCR comparison limitation analysis.

**Not evidenced:** installation, installed-GUI operation, frozen OCR packaging
activation, and a GUI run of the 116/OCR collections. The existing 0.8.2
installer was built before the corrections in §2 and is not the acceptance
candidate.

## 7. Final acceptance matrix

| Requirement | State | Evidence class |
|---|---|---|
| Project creation and correct metadata | Pass | GUI |
| Native routing and automatic re-index | Pass | GUI + persisted DB |
| Engineering comparisons | Pass: 9 equal type-level | GUI |
| Two-sided evidence | Pass: 9/9 both sides | GUI + contract |
| Review decision and restart persistence | Pass | GUI |
| Both PDF exports | Pass | GUI native dialogs |
| Repeated Full Review stability | Pass: 0 re-extracted, no duplicates | GUI |
| Historical 334 comparisons preserved | Pass | Backend read-back |
| V2 local execution | Pass: 44/44 requirements, 0 failures | Persisted DB |
| V2 complete engineering coverage | **Not claimed**: 43 native-binding questions | Persisted DB + GUI/PDF |
| Results status truthfulness | Pass: local/AI/limitation/failure distinguished | Source UI + GUI rendering |
| OCR native-text evidence path | Pass: advisory, correctly not admitted | Backend |
| OCR cross-drawing comparison | **Not supported**: missing native geometry/scale/mark | Backend + evidence |
| Full Python regression | See the final suite result recorded here | Source tests |
| Installed/frozen application | **Not verified** | — |

Final Python regression: **2486 passed, 18 skipped, 0 failed** (§9).

## 8. Final decision

**A — READY FOR CONTROLLED INSTALLED USER TEST**

The implemented local workflow works end to end for the defined technician test:
project creation, native routing and automatic re-index, nine real type-level
comparisons with both-sided evidence, human review and persistence, repeated-run
stability, and both PDF exports. All remaining limitations are explicit:

1. V2 engineering coverage is partial (43 native-binding questions; no skipped
   local stage, no processing failure, no external-vision remedy under the
   current evidence contract).
2. Cross-drawing OCR comparisons are not supported by the available evidence.
3. The 116 and OCR/mixed cases are backend-proven, not GUI-repeated.
4. No installer or installed application from this corrected source has been
   exercised. A controlled installed test requires building an installer from
   this source; the existing 0.8.2 installer predates §2 and must not be used as
   the acceptance candidate.
5. The real native dialogs were automated with Win32 messages in the prior GUI
   evidence; the files and project are real.

This is not a claim of complete native/OCR engineering equivalence, complete
engineering coverage, installed release, or organizational certification.

## 9. Final Python regression

The complete source test corpus (220 modules, the same files as
`python -m pytest tests -q`) was run in four alphabetical batches so each batch
stayed bounded. All four exited 0 in the final run:

| Batch | Result | Duration |
|---|---|---|
| 1 | 567 passed, 11 skipped | 5:51 |
| 2 | 618 passed, 4 skipped | 7:25 |
| 3 | 612 passed, 0 skipped | 3:43 |
| 4 | 689 passed, 3 skipped | 3:08 |
| **Total** | **2486 passed, 18 skipped, 0 failed** | **20:09** |

The 18 skips are the OCR-engine/real-inference tests that require the isolated
`.venv-ocr` environment, as in the prior suite; the real OCR evidence in §5
comes from the isolated runs. The new coverage-projection regressions and the
controller reuse regression run inside these batches and passed. The disposable
GUI databases were not modified after the read-only verification; the 334 and
9 comparison results remain intact.

