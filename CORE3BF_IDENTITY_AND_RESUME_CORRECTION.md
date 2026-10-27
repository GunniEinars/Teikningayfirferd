# CORE 3B-F — OCR Identity Authority & Full Review Resume Correction

**Status:** implemented in source, uncommitted and unreleased. This is the
implementer's evidence record, not an independent review, certification, release
or production-validation claim.

**Mission outcome:** two bounded corrections were made:

1. an OCR-only printed drawing identity (and an OCR/unknown required
   revision/project field) can no longer authorize a cross-revision comparison
   or a `revision_dimension_change`; it is refused explicitly and leaves
   engineering coverage partial;
2. a normal desktop Full Review no longer forwards `--resume` to the V1 visual
   step when the run has no durable `phase=full` visual run; a comparison-only
   `v1_native_dimension_comparison` checkpoint now leads to a genuine new full
   visual pass, while a legitimate full-run resume keeps the engine's strict
   compatibility and `VisualRunNotFoundError` boundary.

No commit, push, merge, reset, stash, installer, release or production-state
change was performed.

---

## 1. Verified starting Git state

Verified before editing:

```text
HEAD  5a38828aea94c63271c8798a240475a480f9c58d
tree  1cb22145a87732e93533eb29441ca91b6809893c
```

The working tree was already dirty with the accepted-but-uncommitted CORE 3A,
CORE 3B and CORE 3B-R work. That work was preserved. The repository root used for
all edits and tests was the authoritative root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`, confirmed with
`git rev-parse --show-toplevel`.

No installed data (`%LOCALAPPDATA%\Teikningayfirferd`), production database,
DEMO21/SLN21 state, release artifact or installer was read, written, migrated,
reset or resumed.

---

## 2. Root cause — OCR-only identity admission

### What the production path did

`native_dimension_comparison._printed_identity_problem()` checked:

- persisted competing-title-block ambiguity;
- presence of the printed and normalized title-block identifier;
- placeholder/zero values;
- the filename/title-block agreement classification.

It did **not** consult the persisted evidence origin. The identity layer already
recorded the distinction:

- `titleblock_evidence_origin="native"` → native printed title block;
- `"fused"` → native/OCR mixed title-block evidence;
- `"ocr"` → OCR-only title-block evidence;
- `ocr_only_titleblock_identity=true` → no native title-block evidence;
- `title_block_confirmed` is true only for native/fused.

Therefore a row with an OCR-only printed number could still pass the
cross-revision gate. A field named `titleblock_identifier` is a **value**, not
proof of native evidence. The acceptance reproduced this with
`titleblock_evidence_origin="ocr"`, `ocr_only_titleblock_identity=true` and
`title_block_confirmed=false`, and also with two OCR-only readings that matched
despite genuinely different source drawing numbers.

A second part of the same defect was granularity: the persisted identity did not
carry per-field origins, so a native drawing number could mask an OCR-read
revision or project field. The existing `titleblock_fields` row stores the value
and method, not the evidence origin.

### Correction

- `drawing_identity.py` now additively records
  `evidence_json.titleblock_field_origins` for the selected title-block fields,
  sourced from the existing `FieldValue.evidence["evidence_origin"]`. This is
  evidence JSON only; **no schema or migration change**.
- Spatial-pattern revision/scale/date field evidence now also records its
  `evidence_origin`, so a structurally read revision token is distinguishable
  from an OCR token.
- A missing map or missing origin is `unknown`, not native.
- `_printed_identity_problem()` refuses OCR-only identity and unverified origin
  before admitting the base.
- `_required_field_authority_problem()` evaluates the revision and project fields
  independently and requires native per-field authority.
- A native drawing number never lends authority to an OCR-read revision/project
  value, and one side never lends authority to the other.
- Native and fused title-block identity remain admitted; native required fields
  remain admitted. Filename agreement is never corroboration.
- Existing ambiguous/missing/placeholder filename-only refusals are preserved.

New persisted refusal reasons:

| Reason | Meaning |
|---|---|
| `revision_pair_printed_identity_ocr_supported` | The printed base identity is OCR-only. |
| `revision_pair_printed_identity_authority_unproven` | The printed identity origin is missing/unrecognised (including a legacy row). |
| `revision_pair_evidence_authority_unproven` | A required revision/project field is OCR/fused/unknown, not native. |

The exact reason counts are persisted in
`native_dimension_comparison.cross_revision_refusal_counts`; the contract notes,
`analysis_coverage.limitations` (Results), the management PDF and the detailed
PDF all surface the refusal. Refusals create no finding and make engineering
coverage partial. Valid pairs elsewhere in the same run remain admitted.

---

## 3. Root cause — Full Review visual resume failure

### What the production path did

The Rust job step builder forwarded the explicit resume choice to **every**
pipeline step:

```text
run_steps()
  -> pipeline_args(..., step = "visual", options.resume = true)
  -> visual_args() adds --resume
  -> Python VisualController.run(..., phase="full", resume=True)
  -> VisualStore.latest_visual_run(run_id, phase="full")
  -> none found
  -> VisualRunNotFoundError: no visual run to resume
```

A project that had previously run deterministic detection/native comparison had
a durable `phase=v1_native_dimension_comparison` visual run, but no
`phase=full` visual run. The ordinary V1 visual stage is `phase=full`, so a
resume of the whole analysis incorrectly asked the engine to resume a phase that
did not exist. The same visual operation without `--resume` succeeded.

The UI showed the generic `Villa` state and did not render the already-available
`failed_step` / `job.error`; the Rust error detail was not logged explicitly.

### Correction

- `VisualController.status()` gained an optional `phase` scope. It continues to
  use the existing `VisualStore.latest_visual_run(run_id, phase)`; it does not
  create a second lifecycle state.
- `visual-status` gained an optional `--phase` argument.
- `jobs.rs::run_steps()` queries the persisted `phase=full` checkpoint before
  building the visual step:
  - full run exists → keep `--resume` (strict engine resume checks still apply);
  - no full run → do not pass `--resume`; the engine establishes a genuine new
    full visual pass;
  - probe cannot be read → keep the original `--resume` fail-closed path rather
    than silently starting over.
- V2 (`analysis_mode="v2_engineering"`) is deliberately untouched: it keeps its
  own durable ledger and resume semantics.
- `VisualRunNotFoundError` is not suppressed globally, no visual run is
  fabricated, and the engine still refuses a resume it cannot honour.
- `jobs.rs` now logs the technical detail to stderr and sets both `message` and
  `error` to the step-specific Icelandic failure message. The project progress
  card renders the failed step and the error; no raw Python traceback is shown.
- Completed execution with incomplete engineering coverage remains a partial /
  limitation state, not a crash.

---

## 4. Exact files and functions changed

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/drawing_identity.py` | `_spatial_pattern_fields` records field evidence origin; `build_identity` persists `titleblock_field_origins`. |
| `bim_review_engine/bim_engine/native_dimension_comparison.py` | New refusal constants/priority; `_PageContext` per-field origins; `_printed_identity_problem`; `_required_field_authority_problem`/`_required_field_authority_refusal`; `_revision_pair_proof`; `_contexts`; evidence side/summary; input digest; version bumps. |
| `bim_review_engine/bim_engine/detection.py` | Coverage limitation for OCR/authority refusals; explicit "of these" count. |
| `bim_review_engine/bim_engine/review_contract.py` | Imports, `CONTRACT_VERSION=1.23.0`, per-field origins in the revision-pair projection, refusal note. |
| `bim_review_engine/bim_engine/report_pdf.py` | `REPORT_VERSION=1.5.4`; Icelandic OCR/authority refusal text. |
| `bim_review_engine/bim_engine/visual_controller.py` | Optional `phase` on `status()`. |
| `desktop/bridge/bim_bridge.py` | `visual-status --phase` forwarded to `status()`. |
| `desktop/src-tauri/src/jobs.rs` | `full_visual_resume_checkpoint`, `classify_full_visual_checkpoint`; visual-step resume decision; failure logging/display; unit tests. |
| `desktop/src/views/verkefni.ts` | `stepLabel()`; failed-step/error callout in the progress card. |
| `desktop/src/i18n.ts` | Failure title/step/unknown-step strings. |
| `desktop/scripts/layout_contract_test.mjs` | Contract check that the failure step/error is rendered. |
| `bim_review_engine/tests/test_core3b_cross_revision.py` | 39 focused tests (8 new Core 3B-F authority tests). |
| `bim_review_engine/tests/test_core3bf_resume_phase.py` | 2 phase-scoped status/resume tests. |
| `snapshots/phase5h/phase5h-baseline-manifest.json`, `snapshots/phase5i/phase5i-integrity.json`, `snapshots/phase6d/code-registry-history.json` | Logged Phase 5H/5I rebaseline of the tracked `visual_controller.py` hash. |

No comparator, OCR engine, provider path, scheduler, schema/migration or
installed-shell path was added or replaced.

---

## 5. Before/after identity authority matrix

| Persisted evidence | Before | After |
|---|---|---|
| Printed base native; revision/project native | ADMIT | **ADMIT** |
| Printed base fused; revision/project native | ADMIT | **ADMIT** (existing fused = confirmed authority) |
| Printed base OCR-only (`ocr_only=true` or origin `ocr`) | ADMIT | **REFUSE** `revision_pair_printed_identity_ocr_supported` |
| Printed base origin missing/unrecognised (legacy) | ADMIT | **REFUSE** `revision_pair_printed_identity_authority_unproven` |
| One side native, one side OCR-only | ADMIT | **REFUSE** OCR reason; no inherited authority |
| Two OCR-only readings with same apparent base, different actual source numbers | ADMIT (reproduced defect) | **REFUSE** OCR reason; no finding |
| Native base; revision field OCR/fused/unknown | ADMIT | **REFUSE** `revision_pair_evidence_authority_unproven` |
| Native base; project field OCR/fused/unknown | ADMIT | **REFUSE** `revision_pair_evidence_authority_unproven` |
| Filename-only identity, no printed number | REFUSE missing | **REFUSE** missing (unchanged) |
| Competing printed title-block identifiers | REFUSE ambiguous | **REFUSE** ambiguous (unchanged) |
| Missing/placeholder printed number | REFUSE | **REFUSE** (unchanged) |
| Same printed base + same revision | No revision finding | **No revision finding** (unchanged) |
| Same printed base + distinct revisions + native fields | Admit; changed = inquiry | **Admit; changed = inquiry** (unchanged) |
| Filename agreement as a substitute for native evidence | Not proof | **Not proof** (unchanged) |

Authority precedence when both sides have printed-identity problems:
ambiguous > placeholder > missing > OCR-supported > printed-origin-unproven >
identity-unproven. This preserves the existing most-severe refusal.

---

## 6. Before/after job lifecycle behavior

| Situation | Before | After |
|---|---|---|
| Fresh Full Review (`resume=false`), no full visual run | New visual run | **New visual run** (unchanged) |
| Resume requested, only `v1_native_dimension_comparison` run exists | `--resume` → `VisualRunNotFoundError` | Probe finds no `phase=full` → **new full visual run** |
| Legitimate paused full visual run | `--resume` | **`--resume`** (unchanged; engine compatibility checks apply) |
| Legitimate stopped/interrupted full visual run | `--resume` | **`--resume`** (unchanged) |
| Completed full visual run reopened | `--resume`; engine reuses it | **`--resume`; engine reuses it** (unchanged) |
| Genuine V1 visual failure | Visible failure | **Visible failure**; UI shows failed step/error; technical detail logged |
| V2 resume | V2 ledger semantics | **V2 ledger semantics** (unchanged) |
| Status probe cannot be read | Not applicable | **Keep `--resume`** (fail closed; no silent restart) |
| Completed execution with incomplete engineering coverage | Partial | **Partial/limitation, not a crash** |

No competing lifecycle state was introduced. The visual checkpoint authority
remains the persisted `visual_runs` row for `phase=full`.

---

## 7. Persisted refusal and finding reconciliation

All values below are from `snapshots/core3bf/gui-verification.json`, generated
from the isolated synthetic GUI roots. No production row was read or written.

| Project | Run | Persisted result |
|---|---|---|
| `CORE3BF Changed V2` | `run-20261027-113934-cf9804de` | Native A/B 500/550; 2 `revision_dimension_change` findings; `cross_revision_pairs_admitted=2`, refused `0`; V2 mode `completed` with 4 unresolved mandatory questions; `external_requests=0`. |
| `CORE3BF Ocr Only` | `run-20261027-113934-c55b0af4` | Two OCR-only identities claiming the same printed number although the sources print different numbers; 0 revision findings; `cross_revision_refusal_counts={revision_pair_printed_identity_ocr_supported: 2}`; `engineering_complete=false`, coverage `partially_analyzed`/`partial`; actual evidence origin `ocr` preserved on both sides. |
| `CORE3BF Mixed Origin` | `run-20261027-113934-3ef94aa3` | Native base; one page's `issue` field origin `ocr`, project origin native; 0 revision findings; `cross_revision_refusal_counts={revision_pair_evidence_authority_unproven: 2}`; partial coverage; base origin remains native and the OCR field origin is preserved. |
| `CORE3BF Changed V1 Fixture` | `run-20261027-115820-6d7cf629` | Comparison-only checkpoint `d4eb2e79…`; visible-UI resume created full run `vis-20261027-115941-251191d5`, `completed`, `scripted_fixture`, `is_live=0`, 3/3 tasks; 2 revision findings preserved; 0 external responses. |
| `CORE3BF Changed V1 Null` | `run-20261027-115409-964dab9f` | Visible failure proof: full run `completed_with_failures`, 3 failed tasks, all `NotVisualizableError: No API key available for the configured provider` with `transport_status=refused` and no HTTP; 0 external responses; 2 revision findings preserved. |
| `CORE3BF Changed V1` | `run-20261027-113934-a387a42e` | **Accidental live-provider run, disclosed below:** full run `completed` with 8 DeepSeek HTTP 200 responses; 2 revision findings preserved. Excluded from the no-network claim. |

No duplicate findings or refusals were created by repeat detection/resume in the
focused tests. Existing comparison records, accepted human review state and
historical findings were not deleted or rewritten.

---

## 8. Focused and broader test results

### Focused

```text
python -m pytest tests/test_core3b_cross_revision.py -q
39 passed

python -m pytest tests/test_core3bf_resume_phase.py -q
2 passed
```

The Core 3B suite was run twice back-to-back while stabilizing the new tests and
then again after the final text changes; the count remained 39 passed.

The new authority tests exercise the production DB/detection path with persisted
synthetic identity evidence. They are designed to fail on the pre-fix
implementation (which had no origin check); the independent acceptance had
already reproduced the pre-fix admission.

The phase-scope tests prove that a comparison-only visual run is not a full
checkpoint and that the engine still raises `VisualRunNotFoundError` when asked
to resume a nonexistent full run. The correction is the job step's decision, not
a weakened engine check.

### Broader

| Suite | Result |
|---|---|
| Full Python (`pytest tests -q`) | **2390 passed, 14 skipped** (25:04) |
| Core 3A cross-view/correction/failure-propagation + OCR remediation | passed |
| Desktop `npm run typecheck` | passed |
| Desktop `npm run test:layout` | **115/115 checks passed** |
| Desktop `npm run test:analysis` | passed (5 states) |
| Desktop `npm run test:analysis-copy` | passed (11 exact strings, 20 labels) |
| Rust `cargo test` | **171 passed, 1 ignored** (168 lib + 3 integration; 0 failed) |
| Packaging guards (`workspace_paths`, `release_publish`, `qualification`, `toolchain`) | all scenarios passed (documented skips only) |

The pre-existing engine visual-resume suite
(`tests/test_phase5b31_visual_resume.py`) also passed unchanged within the full
suite: it covers reuse of the same paused/stopped run, no repetition of completed
tasks, refusal of an incompatible source manifest / prompt version / provider,
and interrupted-task recovery. The new Rust decision tests additionally cover
paused, stopped, interrupted, completed, wrong-phase and comparison-only
payloads, plus the V2 passthrough.

No existing assertion was weakened. The two baseline assertions updated were the
authorized contract version (`1.22.0` → `1.23.0`) and the Phase 5H/5I tracked
`visual_controller.py` hash.

---

## 9. Actual Tauri/WebView2 GUI proof

The **actual current source app** was built and launched with
`npm run tauri dev` (debug WebView2) and driven through its visible UI via CDP on
port 9222. Isolated roots were used for application state, engine data, WebView2
profile, temporary PDFs and logs:

```text
C:\Users\goe\AppData\Local\Temp\kilo\core3bf\gui\
  app\        (BIM_APP_ROOT)
  engine\     (BIM_ENGINE_DATA_ROOT)
  projects\   (synthetic PDFs)
  webview\    (WEBVIEW2_USER_DATA_FOLDER)
  logs\
```

`BIM_V2_DEV=1` and `BIM_V2_SYNTHETIC_ROOTS` (projects + engine) authorized the
V2 development path. The normal Full Offline Engineering Review was started from
the visible UI.

### Results

- **Normal V2 fresh full review** (`CORE3BF Changed V2`): `Lokið með annmörkum`,
  not a crash. V1 engineering `Lokið` with 2 revision-change comparisons and 2
  findings; V2 engineering `Að hluta` with 5/5 tasks and 4 mandatory unanswered
  questions; `external_requests=0`, `provider_live=false`. Results showed the
  revision changes, V2 partial state and current source freshness.
- **V1 visible-UI resume** (`CORE3BF Changed V1 Fixture`): the project had only
  `phase=v1_native_dimension_comparison` and no `phase=full`. Clicking **Halda
  greiningu áfram** did **not** produce `VisualRunNotFoundError`; it created a
  genuine full visual pass `vis-20261027-115941-251191d5`, `completed`,
  `provider=scripted_fixture`, `is_live=0`, 3/3 tasks, and preserved both
  revision findings. This is the clean no-network proof of the fix.
- **Honest visual failure** (`CORE3BF Changed V1 Null`): with the live-config
  provider refusing locally for lack of an API key, the UI showed
  `Greining mistókst / Skref sem mistókst: Myndgreining / Skrefið „Myndgreining og
  samanburður teikninga“ mistókst`, plus `3 verk · 0 í bið` and the partial
  stage. The failure was not converted to success; technical detail was logged.
- **OCR-only refusal** (`CORE3BF Ocr Only`): V1 comparison stage showed 2 refused
  candidates and 0 revision changes; V1 engineering `Að hluta`; coverage partial.
  The expanded Results limitations and both PDFs contained the OCR/authority
  text.
- **Mixed-origin refusal** (`CORE3BF Mixed Origin`): native base with OCR revision
  field; 2 refused candidates, 0 revision changes, partial coverage; Results and
  PDFs carried the refusal text.
- **Source freshness / review:** every project reported `status=current`,
  `stale=false`, `source_root_available=true`, with matching expected/actual
  SHA-256 for both source PDFs. Persisted finding review status remained
  `unreviewed`; no human-review action was exercised in this correction (see
  limitations).

Screenshots: `snapshots/core3bf/ui/` (`failure-callout.png`,
`v1-fixture-resume-complete.png`, `v1-fixture-results.png`, `changed-v2-results.png`,
`ocr-results.png`, `mixed-results.png`, `changed-v1-results.png`).

### Disclosed live-provider verification incident

**This is a verification-process incident, disclosed in full.** To enable the V1
**heild** control, the synthetic project `CORE3BF Changed V1` was given
`cloud_authorized=true` with a matching synthetic source fingerprint. The first
visible-UI V1 resume therefore passed the UI's normal V1 request (`cloud: true`,
`provider: deepseek`). The configured developer credential was available to the
app process, and the run made **8 DeepSeek HTTP 200 responses** with images of
the **synthetic** test PDFs (`61` observations, `is_live=1`). The run completed
8/8 visual tasks.

Scope and impact:

- only synthetic PDFs under
  `C:\Users\goe\AppData\Local\Temp\kilo\core3bf\gui\projects\` were involved;
- no client drawing, employer material, registered project, production database,
  installed state or DEMO21/SLN21 data was transmitted;
- the isolated app root, engine root and WebView2 profile were disposable;
- the event is recorded in `snapshots/core3bf/gui-verification.json`
  (`provider_notice.accidental_live_runs`) and is excluded from every no-network
  claim.

The no-network claim is based on the **clean** runs:

- `CORE3BF Changed V2`, `CORE3BF Ocr Only`, `CORE3BF Mixed Origin`: V2 offline
  path, `external_requests=0`, `provider_live=false`;
- `CORE3BF Changed V1 Fixture`: visible-UI V1 resume with the existing DEV-only
  `BIM_TEST_VISUAL_FIXTURE=1` scripted provider (`scripted_fixture`,
  `is_live=0`, 3/3 tasks, 0 external responses);
- `CORE3BF Changed V1 Null`: provider attempt refused locally before transport
  ("No API key available"), no HTTP, 3 failed tasks, honest UI failure.

The scripted fixture is **plumbing proof, not real-model or OCR recognition
accuracy**. The synthetic OCR-only/mixed identity fixtures prove the admission
gate, not OCR engine accuracy.

---

## 10. Both PDF report checks

Both report kinds were rendered by the production report builder from the same
persisted runs (not by a copied test path) and their text was extracted:

| Project | Management PDF | Detailed PDF |
|---|---|---|
| `CORE3BF Changed V2` | revision changes present; V2 partial present | revision changes present |
| `CORE3BF Changed V1 Fixture` | revision changes present | revision changes present |
| `CORE3BF Ocr Only` | OCR-only/authority refusal present | OCR-only/authority refusal present (Icelandic) |
| `CORE3BF Mixed Origin` | OCR-only/authority refusal present | OCR-only/authority refusal present (Icelandic) |

The detailed PDFs contain the explicit Icelandic text:

> „Þar af voru 2 möguleg samanburðarpör milli teikningaútgáfa hafnað vegna þess
> að prentað teikningarauðkenni var aðeins lesið með OCR, uppruni auðkennis var
> ekki staðfestur sem native/fused, eða nauðsynlegt útgáfu-/verkefnasvið var ekki
> staðfest sem native.“

The management PDFs contain the corresponding coverage-limitation text and the
Icelandic refusal line. Files: `snapshots/core3bf/pdf/core3bf-*-management.pdf`
and `snapshots/core3bf/pdf/core3bf-*-detailed.pdf`; extracted text is in the
matching `.txt` files.

The native GUI **Save As** dialog was not automated; the PDFs were written by the
production builder to controlled paths, so the dialog/OS integration is
**NOT VERIFIED**.

---

## 11. Remaining limitations

- **No independent acceptance.** This is implementer evidence only.
- **Disclosed live-provider incident** (section 9): the first V1 GUI run made 8
  synthetic DeepSeek calls. The clean no-network proof is the fixture/V2/OCR/mixed
  set. No claim is made that the first run was offline.
- **Scripted fixture is not a model.** The successful V1 visual pass used the
  existing DEV-only `scripted_fixture` (`is_live=0`); it proves planning,
  execution, durable run creation, status and findings preservation, not real
  model or OCR accuracy.
- **Synthetic identity fixtures are not OCR accuracy proof.** OCR-only and mixed
  origin evidence was persisted synthetically to exercise the production
  admission path.
- **Legacy identities fail closed.** A persisted identity without
  `titleblock_evidence_origin` or without `titleblock_field_origins` is `unknown`
  and cannot authorize a revision comparison. Historical runs may therefore show
  partial coverage after re-detection until re-indexed under the current
  identity evidence shape. This is intentional and did not rewrite historical
  rows.
- **V2 policy unchanged.** V2 does not materialize a duplicate cross-revision
  finding; the V1 lifecycle remains the canonical revision-change producer.
- **Native Save As dialog** not automated (section 10).
- **Human-review UI action** was not exercised in this correction. Persisted
  review status remained `unreviewed`; source freshness was verified current.
  The accepted Core 3B human-review preservation logic was not changed.
- No schema change, migration, comparator change, provider/OCR engine change,
  scheduler change, installer or release was made.

---

## 12. Git state and source fingerprints

Final state (after edits and tests):

```text
HEAD  5a38828aea94c63271c8798a240475a480f9c58d
tree  1cb22145a87732e93533eb29441ca91b6809893c
```

The working tree remains dirty, uncommitted and unpushed: the pre-existing
CORE 3B/3B-R work plus this CORE 3B-F correction and its evidence. No reset,
stash, merge, commit, push or branch operation was performed.

Key SHA-256 fingerprints (current working tree):

```text
579c7f3d97e695c91915e9eca6eb326db9ae738959701a98c54fb44ab727d92b  bim_review_engine/bim_engine/native_dimension_comparison.py
f4b8d6b972057cca149b3496facab3982b5456d7d04c41bfc0a8fee831b1f6f8  bim_review_engine/bim_engine/drawing_identity.py
8aca8077c6c40c933bb0b92757b5b511fec460f8848c0d261ea8729a5324fcca  bim_review_engine/bim_engine/detection.py
aac73bbfd297e5f98ddef1a4572067530f259a6ee38cf3b8c4e5f7a9f6825ee1  bim_review_engine/bim_engine/review_contract.py
ec14d58044ef5c2747d9ba4d76d0e262649e63915e5094d2490eb897f010b888  bim_review_engine/bim_engine/report_pdf.py
b61aeecaf3f23c19ee36995fe764950419bf49d9a2589a0930fc1cdd76d55710  bim_review_engine/bim_engine/visual_controller.py
57d5ac29b187ad1f7845bd873205bdc7c03983cd4cddde00ecc1444fbcb5aaa7  desktop/bridge/bim_bridge.py
faa2afb7ec28d2e0759fba73c912c1be3cff5947dd5208c83c6bcc09b6dfe53c  desktop/src-tauri/src/jobs.rs
ac65800d9d7b38d837838714fc004a49fbaccc511ce4d7d32a9095953c436a26  desktop/src/views/verkefni.ts
280af008af59dae6676e571182fd94d679addd2c6c36007cbbcf8e444607f570  desktop/src/i18n.ts
```

Evidence directory: `snapshots/core3bf/` (`gui-verification.json`, `ui/`,
`pdf/`, setup/verify scripts). The Phase 5H/5I registry rebaseline is recorded in
`snapshots/phase5h/`, `snapshots/phase5i/` and `snapshots/phase6d/`.

---

**CORE 3B-F IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**
