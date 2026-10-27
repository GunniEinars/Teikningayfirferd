# CORE 3B-R — FINAL INDEPENDENT ACCEPTANCE

**Scope:** Revision identity, provenance, OCR-only title-block authority and the
desktop `Villa` status.

**Date:** 2026-10-27

**Review type:** Read-only source inspection plus isolated synthetic runtime
reproduction. No source, test, fixture, evidence, database or Git state was
modified by this review. The only file created is this report.

---

## 1. Verified baseline and patch integrity

| Item | Observed | Result |
|---|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` | Correct authoritative root |
| HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` | Matches the stated baseline |
| HEAD tree | `1cb22145a87732e93533eb29441ca91b6809893c` | Matches the stated baseline |
| Staged changes | None (`git diff --cached` empty) | PASS |
| Working tree | 21 modified tracked files, 8 untracked paths | Core 3B + Core 3B-R are uncommitted, as stated |

The reviewed patch is the uncommitted worktree, not the committed baseline. Key
source fingerprints observed during the review:

| File | SHA-256 |
|---|---|
| `bim_review_engine/bim_engine/native_dimension_comparison.py` | `4BF745A0788CFFC1F7EF812E40C5504FCD41D59AB9446531B31A6527E5907396` |
| `bim_review_engine/bim_engine/review_contract.py` | `CF750B4645E9C4CF1756D73BC80C657C4BD1447DE2C6FD3897010C424B2719D1` |
| `bim_review_engine/bim_engine/report_pdf.py` | `F71D09E06F921F9B1D270E7A32AC0C41AC861B5553C53B810B9D1614F8CBD1BE` |
| `desktop/src-tauri/src/jobs.rs` | `4296445CE89EA98B283CBD2EEDB369FC7F5E392210FDCDB86B22FB233097D134` |
| `desktop/src/views/verkefni.ts` | `F6B5C67D8B9B3300625AF100A2FFC3AB6C3C8E450915BCDB4DD2BC9DE0F6B97B` |

No change was made to these files or to any other repository file during the
review. The report file itself is untracked and is not part of the reviewed
patch.

The evidence used for the desktop findings is the implementer's isolated
synthetic tree under `%TEMP%\kilo\core3br\gui\` and the committed
`snapshots/core3br/` evidence. Those databases are disposable synthetic data,
not production state.

---

## 2. Original F1/F2 reproducer results

The persisted SQLite databases were queried read-only and reconciled against
the actual synthetic PDF text.

### F1 — Filename-only identity

Synthetic inputs:

- `one/21031-TC-902-20000-1.pdf`, revision `A`, dimension `500`
- `two/21031-TC-902-20000-1.pdf`, revision `B`, dimension `550`
- Both files deliberately omit the printed title-block drawing-number value.

Observed persisted state:

- Both `drawing_identities` rows: `agreement=filename_only`,
  `titleblock_identifier=NULL`, `filename_identifier=21031-TC-902-20000-1`,
  `titleblock_evidence_origin=none`.
- Both comparisons: `comparison_state=not_comparable`,
  `outcome=not_comparable`, `pipeline=v1_native`.
- Both `revision_pair_refusal.reason=revision_pair_printed_identity_missing`.
- `cross_revision_pairs_admitted=0`, `cross_revision_pairs_refused=2`,
  `cross_revision_findings=0`.
- `revision_pair_refusal.base_identifier=NULL` and
  `normalized_base_identifier=NULL`; the filename is recorded only as
  supporting context.
- `analysis_coverage.overall_status=partially_analyzed`,
  `engineering_rules=partial`; the report states that the refusal leaves
  engineering coverage partial.
- `visual_findings=0`.

Result: **PASS.** No revision-change finding, no fabricated printed identity and
truthful incomplete coverage.

One generic `unexpected_duplicate_identifier` advisory remains in the contract
because both files share the filename. It is not a revision-change finding and
is discussed in §12.

### F2 — Competing printed title-block identifiers

Synthetic inputs:

- `rev-a.pdf`: printed `21031-TC-902-20000-1` and `99999-TC-902-20000-9`,
  revision `A`, dimension `500`
- `rev-b.pdf`: printed `21031-TC-902-20000-1` and `88888-TC-902-20000-8`,
  revision `B`, dimension `550`

Observed persisted state:

- Both `drawing_identities` rows retain a selected primary
  `full_identifier=21031-TC-902-20000-1` and
  `titleblock_identifier=21031-TC-902-20000-1`, but their
  `evidence_json.ambiguity` records the competing identifiers:
  - rev-a: `multiple competing title-block identifiers: 21031-TC-902-20000-1, 99999-TC-902-20000-9`
  - rev-b: `multiple competing title-block identifiers: 21031-TC-902-20000-1, 88888-TC-902-20000-8`
- Both comparisons: `not_comparable`, `outcome=not_comparable`.
- Both `revision_pair_refusal.reason=revision_pair_printed_identity_ambiguous`.
- `cross_revision_pairs_admitted=0`, `cross_revision_pairs_refused=2`,
  `cross_revision_findings=0`.
- `revision_pair_refusal.base_identifier=NULL` and
  `normalized_base_identifier=NULL`; the selected primary is retained in
  `identity_evidence` but is not presented as a proven base.
- `identity_evidence.competing_titleblock_identifiers=true` and
  `ambiguity_evaluated=true`.
- `analysis_coverage.overall_status=partially_analyzed`,
  `engineering_rules=partial`, with explicit ambiguity limitations.
- `visual_findings=0`.

Result: **PASS.** The selected primary identifier is not used as unquestioned
authority for the revision pair, and coverage is truthfully partial.

---

## 3. Accepted/rejected revision identity matrix

| Case | Identity evidence | Revisions | Outcome | Result |
|---|---|---|---|---|
| Changed printed pair | Same complete printed `21031-TC-902-20000-1` on both pages; native origin | `A`/`B` | 2 admitted comparisons, 2 `revision_dimension_change` findings (500 vs 550) | PASS |
| Equal printed pair | Same complete printed number; native origin | `A`/`B` | 2 admitted equal comparisons, 0 findings | PASS |
| Different printed numbers | `21031-…-1` vs `21031-…-2` | `A`/`B` | Refused as unproven base (`revision_pair_base_unproven`; legacy pair reason `revision_mismatch`), 0 findings | PASS |
| Filename-only | No printed number; same filename | `A`/`B` | Refused `revision_pair_printed_identity_missing`, 0 findings | PASS |
| Competing printed identifiers | Two admitted printed numbers per page | `A`/`B` | Refused `revision_pair_printed_identity_ambiguous`, 0 findings | PASS |
| Missing revision | Same printed number; one page has no issue/revision field | n/a | Refused `revision_missing`, 0 findings | PASS |
| Placeholder revision | Same printed number; `Útgáfa: 0` without a `REV` label | n/a | Refused `revision_placeholder`, 0 findings | PASS |
| Placeholder drawing number | Printed value `-` | `A`/`B` | Identity is not established; `identity_missing_or_conflicting`, 0 findings | PASS |
| Different filenames, same printed identity | `sheet-alpha.pdf` / `sheet-beta.pdf`, same printed number | `A`/`B` | Admitted; 2 findings; both sides `titleblock_only` | PASS |
| Reversed comparator orientation | Revision `A` carries the larger value | `A`/`B` | Values and provenance follow the actual source/target side; `attribution_consistent=true` | PASS |
| Three revisions | `A`/`B`/`C`, same printed number | `A`/`B`/`C` | 6 pairs considered, 4 admitted, 2 suppressed by the subject anchor, 4 findings; no invented chronology (`revision_order_known=false`) | PASS |
| Repeat detection | Same changed pair detected twice | `A`/`B` | Second pass inserts 0 findings, refreshes 2, total remains 2 | PASS |
| Accepted human review | Reviewer accepts a finding, then detection repeats | `A`/`B` | Review status/note preserved; no duplicate | PASS |
| Source mutation | Source bytes change after detection | `A`/`B` | Findings become `machine_stale`, `current_confirmation=false`, `confirmed_current=0`; review preserved | PASS |
| Unavailable source bytes | Source file removed after detection | `A`/`B` | `source_freshness.stale=true`; no current confirmation; review preserved | PASS |
| OCR-only title-block identity | Printed number supplied only by OCR; `ocr_only_titleblock_identity=true` | `A`/`B` | **Admitted; findings created** | **FAIL — §5** |

The matrix is supported by the focused tests in §7 and by direct persisted-row
inspection for the four desktop evidence projects.

---

## 4. Persisted identity provenance reconciliation

### 4.1 Changed project

Source PDFs:

- `rev-a.pdf`: printed `21031-TC-902-20000-1`, revision `A`, dimension `500`
- `rev-b.pdf`: printed `21031-TC-902-20000-1`, revision `B`, dimension `550`

Persisted `revision_pair` for both comparisons:

| Field | Source | Target |
|---|---|---|
| `rel_path` | `rev-b.pdf` | `rev-a.pdf` |
| `revision` | `B` | `A` |
| `value` | `550.0` | `500.0` |
| `chain_key` | `d22a5b0a62cada2c094de06171f2553eb3dea423303c364360300904e81b0d41` (width) | `364e9d950ad7b1611471fa15cd8b0f8925e2307a5c59014dfdde1bd1d007bf52` (width) |
| `titleblock_evidence_origin` | `native` | `native` |
| `ocr_only_titleblock_identity` | `false` | `false` |
| `identity_agreement` | `titleblock_only` | `titleblock_only` |

The second comparison (depth) has the corresponding chain keys
`8292358cfc66…` and `c170e94644e4…`; the values remain 550/500 and the
provenance orientation is the same.

Reconciled facts:

- Both pages carry the same complete normalized printed title-block number.
- The revisions are explicit and distinct (`A`, `B`).
- Project `77031` and drawing type `Grunnmynd` agree.
- `identity_evidence.source`/`target` page UIDs and paths match the actual
  comparator sides.
- `comparator_orientation=ascending_page_uid`, `attribution_consistent=true`.
- `revision_order_known=false`; no "newer/older" chronology is invented.
- The filename is `null` on both sides; no filename is used as the base.
- The resulting category is `revision_dimension_change`, severity `inquiry`,
  confidence `revision_change`, with explicit "not a confirmed design defect"
  wording.

The identity provenance therefore reconciles with the original source evidence
and remains correct under the comparator orientation. The orientation-swap test
in §7 independently proves that the identity-evidence sides move with the
comparator sides.

### 4.2 Other accepted/rejected projects

- Equal project: same printed number, native origin, `A`/`B`, equal 500/500.
  Two `comparable_equal` comparisons, no finding.
- Filename-only project: no printed number, `agreement=filename_only`.
  Two refusals; no finding.
- Ambiguous project: selected primary plus competing printed identifiers on
  both pages; persisted `ambiguity`; two refusals; no finding.

---

## 5. OCR-only title-block authority — confirmed blocker

### 5.1 What the code does

`_printed_identity_problem()` in
`bim_review_engine/bim_engine/native_dimension_comparison.py` is the authority
gate. It refuses:

- a persisted competing-title-block ambiguity;
- a missing or empty printed title-block identifier;
- a placeholder/zero printed identifier;
- an identity agreement other than `agree` or `titleblock_only`.

It does **not** inspect either of the two fields that the identity layer already
persists for this exact distinction:

- `identity_evidence.titleblock_evidence_origin` (`native`, `fused`, `ocr`, `none`)
- `identity_evidence.ocr_only_titleblock_identity` (`true` when `tb_origin == "ocr"`)

`_contexts()` reads both fields and carries them into `_PageContext` and into
`revision_pair.identity_evidence`, but `_revision_pair_proof()` never refuses on
them. The value-side check at
`native_dimension_comparison.py:2927-2939` already refuses a revision change
whose *dimension observations* are OCR-assisted
(`revision_pair_ocr_evidence_unsupported`). The identity side has no equivalent
bar, even though the identity is the base authority for the entire claim.

### 5.2 Is the OCR-only state producible?

Yes. `drawing_identity.py:1005-1031` records `titleblock_evidence_origin="ocr"`
and `ocr_only_titleblock_identity=true` when all title-block runs are OCR-origin.
`identity_provenance()` classifies that state as `ocr_supported`, with
`title_block_confirmed=false`. The focused test
`tests/test_ocr_remediation.py::test_native_conflict_wins_over_ocr_and_ocr_only_confidence_is_capped`
constructs exactly that state from the production identity builder and passes.
The installed 0.7.9 shell does not activate OCR, but the source qualification
path (`--offline-ocr`, and the desktop offline full-review OCR profile) can.

### 5.3 Reproducer 1 — both sides OCR-only

A disposable changed pair was created through the production
`run_pdf_run` path. Both persisted identity rows were then given the exact
production shape of an OCR-only title block:

```
titleblock_evidence_origin = "ocr"
ocr_only_titleblock_identity = true
agreement = "titleblock_only"
titleblock_identifier = "21031-TC-902-20000-1"
```

The production `DetectionController.detect()` path was run. Result:

```
contexts:
  a.pdf tb=21031-TC-902-20000-1 origin=ocr ocr_only=True problem=None
  b.pdf tb=21031-TC-902-20000-1 origin=ocr ocr_only=True problem=None
report:
  cross_revision_status=completed
  cross_revision_pairs_admitted=2
  cross_revision_different_comparisons=2
  cross_revision_findings=2
  engineering_complete=true
findings: 2
```

`_printed_identity_problem()` returned `None` for both OCR-only pages. The
cross-revision pass reported complete engineering coverage and produced two
revision-change findings. This is an unsupported admission under the project's
own evidence contract: the identity is `ocr_supported`, not
`title_block_confirmed`.

### 5.4 Reproducer 2 — a wrong OCR reading

A second disposable pair was created with *different* real printed numbers:

- `a.pdf`: actual printed `21031-TC-902-20000-1`, revision `A`, dimension `500`
- `b.pdf`: actual printed `99999-TC-902-20000-9`, revision `B`, dimension `550`

The `b.pdf` identity was then given the OCR-only shape above with the value
`21031-TC-902-20000-1`, simulating an OCR misread that matches the other
drawing. Result:

```
contexts:
  b.pdf tb=21031-TC-902-20000-1 origin=ocr ocr_only=True problem=None
  a.pdf tb=21031-TC-902-20000-1 origin=ocr ocr_only=True problem=None
report:
  cross_revision_pairs_admitted=2
  cross_revision_findings=2
findings:
  revision_dimension_change / inquiry / revision_change
```

The production comparison path cannot tell that `b.pdf`'s actual printed number
is different, because the gate trusts the selected OCR-only identity. A wrong
OCR reading can therefore create a revision-change finding against a drawing
that is not a revision of the claimed base.

This is a synthetic persisted-state reproducer, not a real OCR-engine run. It
does not download models and does not introduce an OCR dependency. It isolates
the authority gate; the identity layer's ability to produce the OCR-only state
is separately proven by the focused identity test above.

### 5.5 Does the evidence model already distinguish OCR-only?

Yes, unambiguously:

- `drawing_identity.identity_provenance()` returns
  `identity_provenance="ocr_supported"`, `title_block_confirmed=false`,
  `ocr_supported=true` for OCR-only, and
  `title_block_confirmed=true` for native/fused.
- `analysis_coverage` counts `ocr_supported_pages` separately from
  `title_block_confirmed_pages`.
- `ARCHITECTURE.md` §19.3 documents the same distinction: "Identity provenance
  is exposed separately: title-block-confirmed, native supported, OCR supported,
  filename-only, conflicting, ambiguous, unresolved…".
- The existing OCR-assisted *value* refusal
  (`revision_pair_ocr_evidence_unsupported`) shows that the project already
  treats compounding OCR with revision context as unsafe.

### 5.6 Severity and smallest safe correction

**Severity: high for authority integrity; blocking under the stated central
requirement.** The finding is advisory, not a confirmed design defect, but it is
a *current, unreviewed revision-change claim* derived from an identity the
product itself does not call confirmed. The failure is not merely a confidence
score: the gate reports `engineering_complete=true`, creates findings and, in a
real OCR run, can count the page as resolved while `title_block_confirmed` is
false.

Smallest safe correction boundary (not implemented during this review):

1. In `_printed_identity_problem()`, refuse a page whose
   `ocr_only_titleblock_identity` is true or whose
   `titleblock_evidence_origin` is `"ocr"`.
2. Add a distinct refusal reason, e.g.
   `revision_pair_printed_identity_ocr_supported` (or deliberately reuse the
   existing `revision_pair_ocr_evidence_unsupported` vocabulary), and include
   it in `_PRINTED_IDENTITY_REASON_PRIORITY`.
3. Keep native and fused identity admitted. Do not ban OCR-supported identity
   from display, coverage or the generic identity layer; only refuse it as the
   *base authority for a cross-revision finding*.
4. Add a focused regression: an OCR-only persisted identity is refused with no
   finding and partial coverage; a fused/native pair is still admitted.
5. Surface the refusal reason in the contract/PDF limitation text and bump the
   affected version. No schema migration is required; the provenance fields
   already exist and are already persisted.

A mixed-origin page (native drawing number but OCR revision/project field) is a
related residual gap because `titleblock_fields` does not carry a per-field
evidence origin. I did not reproduce a false mixed-origin pair; the
conservative identity-level refusal above fails closed for the demonstrated
OCR-only title block. If the owner wants mixed-origin granularity, that is a
separate, larger evidence-model change and should be authorized explicitly.

---

## 6. Desktop `Villa` status — exact cause

### 6.1 Where the banner comes from

- `desktop/src-tauri/src/jobs.rs:429-432` sets `phase = "Villa"` and the generic
  message `"Villa kom upp í greiningu."` whenever a pipeline step returns
  `Err`.
- `jobs.rs:768-780` records `failed_step` and an `AppError::Detailed` with the
  failing step label and the bridge reason.
- The frontend `desktop/src/views/verkefni.ts` progress card renders
  `job.phase` and `job.message`, but does **not** render `job.error` or
  `job.failed_step`. That is why the user sees only a generic `Villa`.

### 6.2 The persisted state of all four evidence projects

For every evidence project, `visual-status` reports:

```
phase = v1_native_dimension_comparison
status = completed
progress.resumable = false
```

There is no persisted visual run with `phase = "full"`. The only visual run row
was created by the deterministic native comparison
(`v1_native_dimension_comparison`), not by a visual pass. The revision
comparisons and findings were produced by the preceding `detect` step and are
complete.

### 6.3 Reproduced failure

On a disposable copy of the changed project, the exact visual step was invoked
with the same flags the Rust job sends for a resume:

```
python desktop\bridge\bim_bridge.py pipeline --data-dir <copy> \
  --run-id run-20261027-081047-531d0d48 --step visual \
  --offline-full-review --native-dimension-comparison --phase full \
  --resume --max-concurrency 8
```

Result: exit code **1**

```json
{"ok": false, "error": "VisualRunNotFoundError: no visual run to resume for run-20261027-081047-531d0d48"}
```

The same command **without** `--resume` succeeds:

```
exit 0
visual_run_id = vis-20261027-103719-d506c45f
phase = full
status = completed
tasks = 3 total / 3 run / 3 completed / 0 failed
provider = null
```

Cause: `VisualController.run(resume=True)` asks for the latest visual run with
phase `full` (`visual_controller.py:905-908`). The project's only visual run is
the deterministic comparison phase, so the resume lookup finds nothing and
raises `VisualRunNotFoundError`. The detect step had already completed, which is
why comparisons, findings and PDFs exist despite the failed job.

The implementer's report says the action was "Halda greiningu áfram", which is
the Resume button (`analysis.resume`, `verkefni.ts:742-745`,
`resumeAnalysis = startFullReview(true)`). The persisted state has no `full`
visual run, and the exact `--resume` bridge command reproduces the failure; the
`run_events` `resume` entries are consistent with the action but are not by
themselves proof of the visual `resume` flag. On the available evidence the
failure is the **Resume** path, not a fresh Full Review.

The Resume control is rendered without checking whether a phase-`full` visual
run exists; its enablement depends on `heildReady` and `resumeBlocked`, not on
the visual-run presence (`verkefni.ts:688-706`, `795-801`). That is the UI
boundary that allowed the doomed action to be attempted when the run had no
`full` visual run to resume.

### 6.4 Classification

**A — legitimate failure accurately reported at the job level, with a
non-blocking UI-detail limitation.**

- `Villa` is not a false success or a stale frontend state: the visual step
  really returned a hard error and the Rust job really failed.
- It is not B: the workflow's engineering results were complete, but the job
  itself did fail; the banner is not claiming failure for a completed job.
- It is not C: the normal fresh Full Review path (no resume) succeeds and
  creates a proper `full` visual run; the failure is specific to resuming a run
  that has no phase-`full` visual run.
- It is not D: the bridge boundary and the persisted state are reproducible.

The UX defect is that the banner omits `failed_step` and the bridge reason, and
the Resume control is offered even when no phase-`full` visual run exists. A
truthful status would say that the visual resume stage failed and why. This is
not a Core 3B-R data defect and is not the reason for the acceptance verdict.

The actual Tauri/WebView2 app was not relaunched by this review (see §8 and
§10); the exact bridge command and persisted state were reproduced instead.

---

## 7. Focused regression results

Commands run from `bim_review_engine`:

```
python -m pytest tests\test_core3b_cross_revision.py -q
python -m pytest tests\test_core3a_cross_view.py \
  tests\test_core3a_v1_v2_materialization.py \
  tests\test_core3ar_correction.py \
  tests\test_core3af_failure_propagation.py -q
python -m pytest tests\test_ocr_remediation.py::test_native_conflict_wins_over_ocr_and_ocr_only_confidence_is_capped -q
```

Results:

| Suite | Result |
|---|---|
| Core 3B cross-revision | **31 passed** in 36.33 s |
| Core 3A cross-view/materialization/correction/failure-propagation | **35 passed** in 94.89 s |
| OCR-only identity construction | **1 passed** in 1.09 s |

The Core 3B suite exercises the required cases through real synthetic PDFs,
the production extraction/index/detection path and the production report
builder:

- equal pair → no finding;
- changed pair → `revision_dimension_change`, not a design defect;
- reversed input/value orientation → attribution and chain keys follow the
  actual sides;
- context mismatch, ambiguous revision, missing/placeholder revision →
  refusal and no finding;
- similar-looking but distinct printed identifiers → unproven base;
- filename-only identity → printed-identity-missing refusal;
- competing printed identifiers → printed-identity-ambiguous refusal;
- one printed + one filename-only → refusal;
- matching printed identity with different filenames → admission;
- placeholder printed number → identity refusal;
- same revision → not a cross-revision change;
- three revisions → bounded pairs, no chronology;
- repeat detection → no duplicate findings/refusals;
- accepted human review → preserved;
- source mutation/unavailable bytes → `machine_stale`, no current confirmation,
  review preserved;
- failed cross-revision pass → never full coverage;
- contract and both PDFs expose the revision meaning;
- orientation swap moves identity provenance with the comparator sides.

The Core 3A suites passed in full, so the same-sheet cross-view behavior remains
intact. This was not a full Python-suite run.

---

## 8. Actual desktop evidence and logs

Inspected evidence:

- `snapshots/core3br/ui/changed-results.png`
- `snapshots/core3br/ui/filenameonly-results.png`
- `snapshots/core3br/ui/filenameonly-project.png`
- `snapshots/core3br/ui/ambiguous-results.png`
- `snapshots/core3br/ui/equal-results.png`
- `snapshots/core3br/gui-verification.json`

Observed in the Results screenshots:

- Changed: `Lokið`, full V1 engineering coverage, **2** revision changes.
- Filename-only: `Lokið`, partial coverage, **0** revision changes, explicit
  refusal/limitation text.
- Ambiguous: `Lokið`, partial coverage, **0** revision changes, explicit
  ambiguity/refusal text.
- Equal: `Lokið`, full coverage, **0** revision changes.

Persisted contract counts match:

| Project | Total | Revision-change | Comparisons | Current | Stale |
|---|---:|---:|---:|---:|---:|
| Changed | 3 | 2 | 2 | 3 | 0 |
| Filename-only | 1 | 0 | 2 | 1 | 0 |
| Ambiguous | 1 | 0 | 2 | 1 | 0 |
| Equal | 1 | 0 | 2 | 1 | 0 |

The `total` of 1 in the non-changed projects is the generic
`unexpected_duplicate_identifier` advisory, not a revision finding.

The project card screenshot shows `Síðasta greining: Óþekkt` for the
filename-only project. That project-card field does not reflect the revision
comparison's outcome: the Results view shows `Lokið` and the persisted
run/contract are completed. The reason the card field is unpopulated was not
established (it may be a pre-indexed synthetic setup artifact); I did not
reproduce a live project-card state in a fresh native app launch, so any claim
about project-card freshness is **NOT VERIFIED**.

No external provider or cloud inference was observed in the persisted state:
`analysis_mode.mode=v1`, `provider_live=null`, `external_requests=null`, and the
reports state "Staðbundin greining (engin utanaðkomandi sending)". This review
made no network calls and downloaded no OCR models. It is a persisted-state
claim, not a packet capture.

---

## 9. Results/PDF reconciliation

`snapshots/core3br/pdf/verification.json` reports `pdf_version=1.5.3` and
`all_ok=true` for all eight PDFs. Independent PyMuPDF extraction was also run
during this review; the relevant text is present in the correct encoding:

- Changed detailed: printed title-block label, `21031-TC-902-20000-1`, revision
  B = 550 mm, revision A = 500 mm, "ekki staðfest hönnunarvilla", "Röð útgáfa er
  ekki staðfest", `COLUMN TYPE S2`.
- Changed management: "Breyting á málsetningu", "2 breyting".
- Filename-only detailed/management: "hafnað",
  "2 möguleg samanburðarpör", no printed-title-block revision finding and no
  revision-change finding.
- Ambiguous detailed/management: "hafnað",
  "2 möguleg samanburðarpör", explicit "vantar, óskýrt eða misræmi" limitation,
  no printed-title-block revision finding and no revision-change finding.
- Equal detailed/management: printed number, 2 equal comparisons, no revision
  change, no "ekki staðfest hönnunarvilla".

The management and detailed PDFs agree with the persisted contract for the
revision counts and coverage. The PDF evidence proves content, not native Save
As behavior; the native Save As dialog was not exercised.

A non-blocking presentation issue is noted in §12: the filename-only and
ambiguous detailed PDFs still contain the generic duplicate-identifier advisory
that uses the selected/filename identifier, without repeating the ambiguity or
filename-only origin in that one advisory. It is not a revision finding and did
not produce a revision claim.

---

## 10. PASS/FAIL/NOT VERIFIED matrix

| # | Item | Status | Evidence |
|---:|---|---|---|
| 1 | Baseline HEAD/tree matches | PASS | `git rev-parse` |
| 2 | No staged changes; only intended worktree patch | PASS | `git status`, `git diff --cached` |
| 3 | F1 filename-only refusal | PASS | Persisted DB + source PDFs; no finding; partial coverage |
| 4 | F2 competing-title-block refusal | PASS | Persisted DB + source PDFs; no finding; partial coverage |
| 5 | Valid printed pair admitted | PASS | Changed DB: 2 findings, provenance reconciles |
| 6 | Equal printed pair produces no finding | PASS | Equal DB: 2 equal comparisons, 0 findings |
| 7 | Distinct printed numbers refused | PASS | Focused test; unproven base |
| 8 | Missing/placeholder revision refused | PASS | Focused tests; no finding |
| 9 | Placeholder printed number refused | PASS | Focused test; identity not established |
| 10 | Different filenames, same printed identity admitted | PASS | Focused test |
| 11 | Reversed comparator orientation preserves provenance | PASS | Focused test + changed DB orientation |
| 12 | Three-revision bounded pairing, no chronology | PASS | Focused test |
| 13 | Repeat/resume idempotency at engine level | PASS | Focused tests |
| 14 | Current/stale finding separation | PASS | Focused tests |
| 15 | Human review preservation | PASS | Focused tests |
| 16 | Refusal/engineering coverage integrity | PASS | Persisted contract + focused tests |
| 17 | Core 3A same-sheet behavior intact | PASS | 35 Core 3A tests passed |
| 18 | OCR-only title-block identity authority | **FAIL** | §5 reproducers |
| 19 | `Villa` cause explained as a real stage failure | PASS | Bridge reproducer + `jobs.rs` source |
| 20 | `Villa` live GUI reproduction | NOT VERIFIED | App not relaunched; bridge boundary proven |
| 21 | Results/PDF content agrees with persisted evidence | PASS | PDF extraction + `verification.json` |
| 22 | Native Save As | NOT VERIFIED | Not exercised |
| 23 | Actual source Tauri/WebView2 app relaunch | NOT VERIFIED | Not performed by this review |
| 24 | No external provider/cloud inference in evidence | PASS (persisted state) | `analysis_mode`, contract limitations |
| 25 | Real OCR engine / real misread | NOT VERIFIED | No OCR models run; synthetic persisted state only |
| 26 | Production installed app / production data | NOT VERIFIED / out of scope | No production state touched |

---

## 11. Confirmed blockers and smallest correction boundary

### Confirmed blocker B1 — OCR-only title-block identity can authorize a cross-revision finding

**Reproducible defect:** A page whose title-block identity is OCR-only
(`titleblock_evidence_origin="ocr"`, `ocr_only_titleblock_identity=true`,
`identity_provenance="ocr_supported"`, `title_block_confirmed=false`) passes
`_printed_identity_problem()` and can authorize a cross-revision pair. The
production comparison path then creates `revision_dimension_change` findings and
reports the cross-revision stage complete. In a synthetic wrong-OCR case, two
different actual printed numbers were paired and two findings were created.

**Why it blocks:** The task's central requirement is that revision findings
originate from unambiguous, authoritative drawing identity evidence. The
project's own identity contract distinguishes OCR-supported from
title-block-confirmed, and the value-side revision path already refuses
OCR-assisted observations. The identity side must fail closed at least as
strictly.

**Smallest safe implementation boundary:**

- Refuse a page with `ocr_only_titleblock_identity=true` or
  `titleblock_evidence_origin="ocr"` in `_printed_identity_problem()`.
- Add a distinct refusal reason (or reuse the existing OCR-unsupported
  vocabulary) and priority entry; persist it in `revision_pair_refusal` with
  the existing `identity_evidence`.
- Keep native and fused identity admitted; do not change OCR admission,
  coverage or display policy generally.
- Add one focused test for the OCR-only refusal and one for the fused/native
  admission; assert no finding and partial coverage on refusal.
- Surface the new reason in the contract/PDF limitation text and bump the
  affected version. No schema change is required.

No other confirmed blocker was demonstrated in the Core 3B-R correction. The
`Villa` status is a real visual-resume failure (§6), not a Core 3B-R identity
defect, and does not by itself block the identity correction.

---

## 12. Non-blocking limitations

1. **Resume/visual-state integration.** A Resume action on a run whose only
   persisted visual run is `v1_native_dimension_comparison` fails with
   `VisualRunNotFoundError`. A fresh Full Review (no resume) succeeds. The UI
   shows only the generic `Villa` message and does not render `failed_step` or
   `job.error`. This is a pre-existing workflow/UI limitation, not a Core 3B-R
   comparison defect; it still deserves a separate bounded correction.
2. **Generic duplicate-identifier advisory.** The filename-only and ambiguous
   detailed/management PDFs include an `unexpected_duplicate_identifier`
   advisory that uses the selected/filename identifier. It is not a
   revision-change finding and does not authorize a revision pair, but the one
   advisory does not repeat the ambiguity/filename-only origin. This is a
   presentation-policy issue outside the Core 3B-R revision gate.
3. **OCR identity policy is not fully granular.** `titleblock_fields` does not
   carry a per-field evidence origin; the demonstrated blocker is the
   identity-level OCR-only title block. A mixed-origin page (native number,
   OCR revision/project field) was not reproduced and would require a larger
   evidence-model change to gate per field.
4. **Synthetic evidence only.** The desktop evidence uses synthetic drawings
   and isolated roots, not real client/employer drawings. No real-world OCR
   accuracy, drawing-variant or package-completeness claim is made.
5. **No fresh native GUI run.** The source Tauri/WebView2 app was not relaunched
   by this review, and the native Save As dialog was not exercised. The `Villa`
   cause is proven at the Rust/bridge/persisted-state boundary; the live job
   card is not independently captured.
6. **PDF verification is content-level.** The PDF checks prove that the
   production report builder emitted the persisted claims and refusals; they do
   not prove visual layout, pagination or native Save As.
7. **No full repository suite or release validation.** Only the focused Core
   3A/3B tests and the OCR identity construction test were run. No installer,
   release, push, merge or production-database operation was performed.
8. **OCR-only value evidence is already refused.** The existing
   `revision_pair_ocr_evidence_unsupported` path for OCR-assisted dimension
   observations is intact; the blocker is specifically the identity side.

---

## Final verdict

The two original Core 3B-R identity blockers (filename-only base and competing
printed title-block identifiers) are fixed and independently reproduced. The
valid printed pair preserves correct provenance and orientation, the focused
Core 3A/3B regressions pass, and the desktop `Villa` banner is explained as a
real visual-resume-stage failure rather than a comparison-data failure.

The bounded OCR-only title-block authority defect remains: an uncorroborated
OCR-only identity can authorize a cross-revision pair and a wrong OCR reading
can create a revision-change finding. Under the stated central requirement,
that is a confirmed blocker with a small, fail-closed correction boundary.

**B — CORE 3B NOT ACCEPTED — SPECIFIC CONFIRMED BLOCKER**
