# Phase 9 - Gate-0 Remediation and Qualification-Readiness Report

Status: **offline readiness correction**. No external DeepSeek request was made under
this report. V2 remains off by default. No installed, SLN21, DEMO21 or client data was
touched. This report accompanies `snapshots/phase9/deepseek-qualification-manifest.json`
v1.3.0, which is a **proposal and authorizes nothing**.

## A. Resolution of the seven original Gate-0 findings

| # | Finding | Resolution |
|---|---|---|
| G0-1 | source fingerprints null | exact per-file SHA-256 and a reproducible collection content fingerprint are pinned in the manifest v1.3.0 |
| G0-2 | authorization identity incomplete | the revised manifest is complete and content-bound; it remains explicitly **unauthorized** pending operator approval |
| G0-3 | synthetic PDFs not byte-reproducible | deterministic save (PyMuPDF `no_new_id`), opt-in; verified byte-identical across separate processes |
| G0-4 | localized regime not wired into the live path | `BIM_V2_LIVE_PILOT_LOCALIZED` threaded by `run_live_pilot`; the runtime enforces the declared regime |
| G0-5 | model identity (`deepseek-chat`) stale | the manifest names `deepseek-flash` / `DeepSeek-V4.1-Flash`, read from the shipped constants |
| G0-6 | ceiling conflict (40/12 vs 30) | cumulative ceiling 30, now enforced experiment-wide across run ids |
| G0-7 | scenario coverage insufficient | one 14-sheet synthetic collection with independent ground truth covering all required scenarios |

## B. PDF determinism correction and cross-process reproduction

Root cause: PyMuPDF `doc.save()` writes a **random trailer `/ID`**, so two generations
of the same drawing differed (the only differing bytes were the `/ID` array).

Correction (opt-in, minimal): `tests/_pdf_save.save_deterministic` calls
`doc.save(..., no_new_id=True)`. `drawing_pdf`, `blank_pdf`, `scanned_from` and
`make_pdf` gained a keyword `deterministic: bool = False`; the default path is
**unchanged**, so no unrelated accepted fixture changed. Only
`tests/_v2_phase9_qualification.py` opts in.

Verification (`tests/test_phase9_fixture_determinism.py`): identical bytes, per-file
SHA-256, content fingerprint and snapshot id across **separate processes**; the default
save is shown to remain non-reproducible; generated PDFs open, render and extract text
correctly with no `/ID`.

## C. Final synthetic collection and ground truth

`tests/_v2_phase9_qualification.py` builds 14 sheets through the production
extract/index path. Ground truth is declared independently of the analysis:

- discrepancies: GRID A-B 7200/7500 (plan-a/plan-b); GRID B-C 5000/5300
  (plan-a/section-c); GRID B-C 7200/5400 (adj-1/adj-2);
- positive controls that must **not** fire: equal B-C on plan-a/plan-b, equal A-B on
  plan-a/section-c, 7200 vs `7200 mm` (units-a/units-b), equal A-B on adj-1/adj-2;
- unrelated repeated labels (rep-1/rep-2) never compared;
- genuinely unresolved: unreadable.pdf;
- raster visual truth: scan-small 9500; scan-multi 9500 and 5400.

Element binding is spatial (A-B at x=297, B-C at x=537, dimension row y=697).

## D. Authorized-content fingerprints and manifest version

Manifest v1.3.0 (`supersedes` 1.2.0), `status` PROPOSED - NOT AUTHORIZED.
Collection content fingerprint
`0f182ee8daee184985dfb93f4f17dfcaae9b16dcc6eed3f114ea757c865345ec`; snapshot id
`6934f4d587e8bae1b7919281814ce1442e93a76474b3715f87ab87ce96b19fa2`; 14 per-file
SHA-256 values recorded. A CI test pins these against a fresh build.

## E. Localized-inspection wiring proof

`tests/test_phase9_live_localized_wiring.py` drives the **sanctioned entry point**
`run_live_pilot`: with the authorization declaring localized escalation it dispatches a
`low_trust_observation` task, renders a genuine `region` crop strictly smaller than the
page, the shipped validator trusts the localized read, and the observation is
source-bound with coordinates inside the crop. With the default (off) no `region`
acquisition is produced. `run_v2_dev_analysis` now fails closed if a caller requests
localized escalation the authorization did not declare.

## F. Offline end-to-end mock rehearsal

`tools/phase9_qualification_rehearsal.py` / `tests/_v2_phase9_rehearsal.py` (sanctioned
entry point + deterministic mock, no network):

- overview pass: 3 external attempts (2 usable), 3 necessary regions;
- escalation pass: 4 external attempts, 3 localized crops, all smaller than the page;
- repeat pass: 0 new dispatches for resolved subjects; 1 external attempt on the
  permanently-unreadable page (honest reporting);
- native-only pages never dispatched.

## G. Engineering recall / FP / FN

Native deterministic analysis of the collection: **TP = 3, FP = 0, FN = 0, recall 1.0**.
The equal/equivalent controls and the unrelated repeated labels did not fire. The
raster-only reads are coverage/readability evidence, not cross-drawing conflicts.

## H. Per-question coverage

After escalation the authoritative ledger reports 3 subjects resolved (both scan
subjects, including two independent questions on scan-multi) and exactly 1 unresolved
mandatory question (the unreadable page); `coverage_complete = False`. Supported
questions close only when their evidence requirement is met; the unsupported question
stays open.

## I. Durable reuse, recovery and cumulative accounting

Lazy schema; exactly-once durable commitment; idempotent materialization; a repeat pass
re-dispatches no resolved subject. **Correction from review:** the ceiling was
per-run-id; `run_live_pilot` now uses
`V2DurableRun.provider_request_count_experiment_wide()`, so a new run id cannot reset
the authorized ceiling (regression: `tests/test_phase9_pilot_experiment_ceiling.py`).
The content gate fails closed on a mismatched fingerprint; the renderer independently
re-hashes each source before rendering, so changed bytes are never transmitted.

## J. Independent adversarial review

Three independent reviewers examined determinism/fingerprints, localized wiring/
coordinates, and ground truth/coverage/accounting. All primary claims were reproduced.
Confirmed findings were corrected (experiment-wide accounting; declared-regime
enforcement). One latent hazard is documented, not triggered: two byte-identical
deterministic sheets would content-deduplicate to one page; a guard test asserts the 14
qualification sheets are distinct.

## K. Regression results

- Python: 1366+ passed, 6 skipped (includes 19 new Phase 9 Gate-0 tests).
- Rust (`desktop/src-tauri`): 104 + assorted passed, 0 failed.
- Desktop: `npm run typecheck` clean; layout contract 27/27 passed.

## L. Integrity / confidentiality

No live provider request; no credential in any artifact; no runtime database or raw
payloads committed; V2 off by default; installed and paused runs untouched; the
qualification collection is fully synthetic.

## M. Proposed live experiment

One content-bound experiment on the collection above, DeepSeek V4.1 Flash
(`deepseek-flash`), one active dispatcher, cumulative ceiling **30** external attempts
(expected ~7), across two invocations (overview, then localized escalation), with the
abort conditions in the manifest. Requires a separate, explicit operator authorization.

## N. Remaining limitations

- Byte-level determinism is PyMuPDF-version-bound; the manifest records no PyMuPDF
  version, so the pinned hashes are reproducible only under the generating version (a
  mismatch fails closed).
- Localized escalation requires a prior overview pass (two invocations).
- The content gate alone does not detect on-disk mutation; the renderer's independent
  re-hash supplies that guarantee.
- `permits_provider` checks provider kind, not model/endpoint.
- No standing comparison to prior tools or V1 is claimed.

## O. Verdict

**READY FOR EXPLICIT LIVE ENGINEERING QUALIFICATION AUTHORIZATION.**

All seven Gate-0 blockers are resolved, the integrated path (native evidence ->
question planning -> overview -> justified localized crop -> validation -> canonical
materialization -> Engineering Skills -> per-question coverage) is proven offline
through the sanctioned entry point, and the final manifest is fully content-bound. No
live call may be made until the user separately authorizes the finalized manifest.
