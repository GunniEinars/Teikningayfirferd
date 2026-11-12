# CONSTRUCTION REVIEW-32 — Real-subject adjudication, user-assisted drawing completion and Windows product acceptance

**Date:** 2026-11-11
**State:** bounded implementation in source, uncommitted, unreleased, not pushed
and not independently reviewed. No schema, comparator, provider, OCR/VLM,
scheduler, installer, release or installed-data change.
**Evidence:** `snapshots/construction_review_32/`.
**Focused records:** `CONSTRUCTION_REVIEW_32_REAL_SUBJECT_ADJUDICATION.md`,
`CONSTRUCTION_REVIEW_32_MISSING_DRAWING_WORKFLOW.md`,
`CONSTRUCTION_REVIEW_32_AECBENCH_AND_DATASETS.md`,
`CONSTRUCTION_REVIEW_32_WINDOWS_AND_REGRESSION.md`.

CR32 asked whether one useful, defensible same-subject cross-drawing family can
be established from the authorized real evidence, and required a human-centred
workflow for collections that are incomplete. It delivers the second; it
honestly refuses the first because the source evidence does not support it.

## 1. Verified source and protection

- Repository root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.
  HEAD `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`, branch
  `review/stage3-source-freeze-2026-10-23`; 341 dirty/untracked entries at CR32
  start were preserved.
- The CR30 checkpoint
  `C:\Users\goe\Build\_archive\teikningayfirferd\cr30-source-final-20261111T1315Z`
  was verified read-only against its own manifest: **2 866 entries, 0 missing,
  0 SHA-256 mismatch**. Nothing was written into the checkpoint.
- No reset, stash, discard, stage, commit, push, tag, installer build,
  installation or release was performed. MAIN/PILOT/USB data was not touched.
- SET-A (`Greiningartest`, 116 authorized structural PDFs) and SET-B
  (`17184-Steypa og stál`) are present. SET-A was read locally only. No drawing
  content was transmitted, committed or embedded in evidence.

## 2. Independent real-subject adjudication (SET-A)

The preserved CR31 run (`run-20261111-140500-6cc0df77`) contains 3 279
annotations (2 551 supported), 2 557 qualified geometric spans, 958 qualified
semantic subjects (954 generic feature spans + 4 leader-bound component
extents), 208 `view_references_view` navigation edges and 304 related page pairs.

A bounded sample of plan→section, plan→detail, repeated-detail, supplied-sheet
and absent-sheet relationships was adjudicated against the persisted evidence
and the real drawing structure:

- **A — navigation:** the 208 printed view references are valid navigation
  evidence.
- **B — source-local subject:** the plan callout pointers reach a region or a
  section, not an admitted component; no source-local subject is proven.
- **C — unique target subject:** the column-schedule sheet
  (`21031-TC-902-20000-3-ZZ-020`) carries section views `1 SNIÐ` … `8 SNIÐ` with
  cross-section dimensions, but the printed type labels (`S1-2`, `S4`, `S5`,
  `Steypt súla 500x500mm`) are separate `declaration_anchor` views with no region.
  The engine cannot prove which printed type owns which section without a layout
  or similarity guess.
- **D/E — property and comparison:** not established. The only admitted
  type-level claim remains `COLUMN TYPE S2` 500 mm = 500 mm; the project-property
  layer contributes 20 equal checks.

**Boundary:** a shared label, a matching geometry or an equal value is never
subject identity. The four leader-bound component extents are instance/axis
specific; comparing them as one type would be a value-derived guess. The
three callouts into the schedule (`S1-2`, `S4`, `S5`) are admitted navigation
edges whose target views carry no admitted subject.

**Result:** **0 new same-subject cross-drawing checks**. This is a measured
coverage limitation, not an engineering-clean claim. All 304 related pairs and
the reason for each refusal are persisted; the 301-pair gap is 284 pairs with no
subject on either page and 17 with one side absent.

**Historical chain-count reconciliation.** The CR7 record's 114 R-J1 chains and
the later 108 figure are not directly comparable to the current count: the
annotation admission, chain rule and index rule versions changed between CR7 and
CR32. A fresh single detection pass on the immutable 116-sheet source yields
**216 qualified chains / 26 pages / 214 exact + 2 rounding + 0 arithmetic
disagreements**. The preserved CR31 database contains two detection passes, so a
naive sum double-counts to 432; each pass is 216. No cross-version improvement is
claimed.

## 3. Implemented production change — user-assisted missing drawings

A user-facing **“Teikningar sem vantar í safnið”** card now appears in Results
when the current run has document-completeness findings. It is derived from the
existing review contract and persisted per-occurrence evidence; no second
reference store, schema, comparator or finding pipeline was added.

It shows, per missing target: the exact referenced drawing identifier, the
persisted resolution status (`Markteikning ekki í pakka`), the supplied drawings
that contain the reference, the occurrence count and the reviewer state. It
opens the finding in Drawing Review, offers **Opna teikningamöppu** (the existing
`reveal_folder`) and **Endurgreina eftir viðbót** (the existing ordinary local
full review, with an explicit confirmation). It states that the missing drawing
is not an engineering defect, what remains unverifiable until it is supplied,
and that the user adds the PDF to the same source folder; source drawings are
never modified or copied by the action.

The projection is a pure, unit-tested helper (`desktop/src/missing_drawings.ts`)
and the rendered card is proven in both the demo browser harness and the actual
isolated Tauri/WebView2 source app.

### Add-drawing proof (engine boundary, disposable SET-A copy)

| Metric | Before (115 sheets) | After add (116 sheets) |
|---|---:|---:|
| References | 1 404 | 1 420 |
| Document-completeness references | 14 | 13 |
| Current findings | 19 | 18 |
| Distinct issue groups | 7 | 7 |
| Comparisons / current | 24 / 24 | 24 / 24 |

The removed referenced sheet `21031-TC-902-20100-3-00-001` (21 occurrences on
A41/A42/A44) was classified as document completeness before and resolved after.
The accepted review on the before-run remained (`accepted`, revision 1, one
audit event); the before-run's 19 findings and 24 comparisons remain as history.
A full re-analysis creates a new immutable run; no duplicate comparison row was
inserted within the new run.

All 67 absent `callout_target` references and both absent `body_standalone`
references are surfaced. The 450 unresolved `note_reference` tokens (steel/
product designations such as `HI215-11-20`) are not drawing references and are
correctly not promoted to document completeness.

## 4. AEC-Bench targeted validation (correction)

The public 27-page Lear Theater set (SHA-256 `9DB33614…`) was inspected
read-only. `L7-05` appears only in the drawing index (page 1), the detail
schedule rows `1/L7-05` and `2/L7-05` (pages 2–12) and the title block of page 13.
No printed `3 / L7-05` group exists in the extractable native text. The real
drawn callouts are US-format `detail# / sheet#` groups on pages 5, 7 and 10.

Therefore **CR31's statement that the native parser missed the planted
`3 / L7-05` callout is not reproducible as a text callout in this asset**; this
record preserves the correction. The real reusable gap is the US
detail#/sheet# convention (bare detail number + sheet code, same line or stacked,
cross-sheet target), which the current same-page dotted-label parser does not
support. No speculative parser was shipped: the available evidence does not
contain the claimed callout and no independent second US-format set is available;
overfitting one planted benchmark is prohibited.

## 5. Windows source-app acceptance (isolated)

The actual source Tauri/WebView2 debug app was launched with isolated
`BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, a dedicated WebView2 profile and its own
CDP target (`http://127.0.0.1:1420/`). With the 116-sheet after-run loaded:

- the Results contract rendered and the missing-drawing card showed **13 real
  missing targets**;
- both actions and the not-a-defect / add-drawing / analysis-impact copy were
  present;
- clicking a target row navigated to **Teikningayfirferð** (Review);
- **Endurgreina eftir viðbót** opened the exact confirmation dialog; cancel closed
  it and started no analysis;
- **Opna teikningamöppu** was not clicked (avoid opening an OS folder window).

A debug-run warning (`could not assign bridge child … to the crash-cleanup job
object: Access is denied`) was observed; the UI remained functional and this is
an environment warning, not a CR32 change. Native Save As, both PDF reports, a
full folder-to-review run, restart/idempotence and the installed/frozen
application were **not** exercised.

## 6. Precision and trust preservation

- The 13 SET-A missing-sheet references and the 5 reference-quality items are
  preserved and remain discoverable; document completeness does not inflate the
  headline engineering count.
- No accepted review, finding, comparison or historical row was deleted or
  rewritten.
- R-J6 remains rank-correlated and advisory; the single-native-project fallback
  and the recovered compatible subgroup were not changed.
- CR25 subject-local correspondence, CORE 3B same-print-base ownership, CR29 OCR
  containment and CR31 finding-precision behaviour were not weakened.

## 7. Regression

- Frontend: `typecheck`, 146/146 layout checks, localization, analysis,
  analysis-view, analysis-copy, assistant-context, review-status, state and the
  new missing-drawings unit test passed.
- Rendered browser harness: the missing-drawing card PASS; the three pre-existing
  `verkefni` unreachable-control failures remain (closed-`<details>` audit defect,
  recorded and not modified). A real crash on a legacy contract without a
  `comparisons` block was corrected.
- Python focused: 140 passed, 1 skipped (references, view references, CR31
  precision, body references, contracts, reporting, export honesty, assistant).
- Rust: 179 unit passed, 1 ignored; 3 integration passed.
- The full Python suite and the real-OCR Stage 3/Verkís baselines were not run;
  the known historical OCR identity failures are not claimed repaired.
- No packaging/installer was built or run.

## 8. Mandatory gates

| Gate | Status | Evidence |
|---|---|---|
| A — source and user-data protection | **ACCEPTABLE** | HEAD/checkpoint verified; no reset/commit/install; originals untouched |
| B — independent eligible-subject truth set | **PARTIAL** | bounded SET-A adjudication; no full independent oracle |
| C — correct source/target relationship authority | **ACCEPTABLE** | 208 navigation edges; no value-derived or proximity subject |
| D — new same-subject engineering checks | **ACCEPTABLE (negative)** | 0 admissible on SET-A; barrier documented |
| E — false-association and refusal quality | **ACCEPTABLE (bounded)** | 0 false associations in admitted navigation; all 69 actionable absent references surfaced |
| F — user-centred missing-drawing behaviour | **ACCEPTABLE** | card + actions + engine add-back + native card/action proof; no diff/supersession UI |
| G — before/after real professional results | **PARTIAL** | SET-A measured; SET-B/SET-C cited, not re-run |
| H — full Windows source-app integration | **PARTIAL** | card/actions verified in the source app; full workflow/report/restart not |
| I — regression and OCR stability | **PARTIAL** | focused Python + Rust + frontend pass; full suite/OCR baselines not run |
| J — frozen Windows readiness | **BLOCKED / NOT ASSESSED** | no packaging or installer; prior frozen blockers unchanged |
| K — canonical documentation | **ACCEPTABLE** | this record plus AGENTS/CHANGELOG/README/TESTING updates |
| L — overall Powerful Engineering BETA usefulness | **PARTIAL** | one measurable user-workflow improvement; no new engineering comparison |

## 9. Remaining blockers and next step

1. **A real value-independent subject family is still missing.** The column
   schedule's type labels are not geometrically bound to their section drawings.
   The next bounded technical step requires a source with a printed type label
   inside the same view region as its section, or a subject-local callout to a
   uniquely identified component. Do not guess this from layout or values.
2. **Full Windows acceptance remains open.** A fresh folder-to-review run,
   native Save As, both reports, restart/idempotence, the installed/frozen shell
   and a genuine upgrade were not exercised.
3. **Full regression remains open.** The long single-process suite and the real
   OCR identity baselines are a separate stability risk.
4. **Frozen delivery is not assessed.** Any installer candidate needs a separate
   authorization, a disposable Windows candidate, and the existing installed
   acceptance procedure.

**FINAL VERDICT: IMPLEMENTATION BLOCKED** for the full CR32 scope. The bounded
user-assisted missing-drawing workflow is implemented and verified; the
same-subject cross-drawing milestone and the full Windows/frozen acceptance are
not complete and are not claimed.
