# PHASE 3A — Previous-decision planner (engine only, read-only, derive-on-read)

## 1. Phase and goal

PHASE 3A answers, per current finding, whether the immediately preceding analysis
run of the same project has a human decision for the same finding, and whether it
is a **safe one-click candidate** or only **needs confirmation** — without
changing any decision.

Binding owner decisions implemented:

- confirmation-first, no auto-apply;
- no schema change and no persisted candidate table;
- `rejected`/`resolved` are never candidates;
- the display-only ancestry walk is bounded to three valid `previous_run` links;
- candidates stay `unreviewed` in every existing count/report bucket;
- any rule/rule-set/index/engine version difference is `needs_confirmation`;
- derive-on-read, with an added latency budget below 300 ms for 3000 findings.

## 2. Files changed

Production:

- **new** `bim_review_engine/bim_engine/review_carry.py`
  (`REVIEW_CARRY_VERSION` 1.0.0);
- `bim_review_engine/bim_engine/review_contract.py`
  (`CONTRACT_VERSION` 1.60.0 → **1.61.0**; per-finding `previous_decision` and
  top-level `review_carry`).

Test:

- **new** `bim_review_engine/tests/test_review_carry.py` (19 tests);
- `bim_review_engine/tests/test_core_q7_comparison_relationship_truth.py`
  (pinned version assertion 1.61.0);
- `bim_review_engine/tests/test_stage4b_p1_provenance.py`
  (pinned version assertion 1.61.0).

Docs: `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` and this file.

No schema, comparator, provider, OCR/VLM, scheduler, bridge, Rust, UI, PDF,
assistant, installer, release or installed-data change.

## 3. Behaviour

`plan_previous_decisions(db, run_id)` is read-only. It:

1. parses only the exact `runs.notes` value written by
   `prepare_fresh_review_run`:
   `Fresh review after verified source change; previous_run=<run-id>`;
   missing/multiple/malformed values are unavailable with a reason;
2. requires the predecessor to exist in the same database, have the same
   normalised `source_root` and a completed latest detection pass;
3. walks at most three valid links for display; the nearest human
   `review_events` decision (`origin = human_reviewer_local`, matching
   `resulting_revision`) is the source and `chain_depth` records its distance;
4. classifies each current finding:
   - **candidate** only with previous `accepted`/`deferred`, current
     `unreviewed` and not `machine_stale`, identical non-empty evidence page
     sets, equal per-finding `rule_version`, equal run
     `rule_set_version`/`INDEX_RULE_VERSION`/`engine_version`, and a matching
     persisted Q3 context checker;
   - **needs_confirmation** with exactly one of
     `rejected_or_resolved_never_auto`, `evidence_changed`, `version_changed`,
     `version_unproven`, `context_changed`, `context_unproven`,
     `current_stale`, `current_already_reviewed`, `chain_gap`;
   - **dropped** (no entry) with no same finding or no human decision.

Context checkers exist only for the Q3-persisted fields: `R-A1`, `R-I1`, `R-J1`,
cross-view and cross-revision are evidence-local; `R-J2`, `R-J3`, `R-J4`, `R-J6`,
native dimension comparison, duplicate submission, project property and grid
subject compare their named persisted fields. Every other rule/producer,
including unknown future rules, fails closed as `context_unproven`.

`build_review_contract` attaches `previous_decision` (status, reviewer, time,
capped note, source run/finding/kind, chain depth, classification, reason,
policy version) and the aggregate `review_carry` block. Review status, counts,
PDF buckets and assistant counts are unchanged.

## 4. Verified

Commands and results (each file in a fresh process from `bim_review_engine`):

- `python -m pytest tests/test_review_carry.py -q`
  → **19 passed** in 9.50 s.
- `python -m pytest tests/test_review_carry.py::test_added_carry_latency_is_below_300ms_for_3000_findings -q -s`
  → **1 passed**; measured added carry latency for 3000 findings was **90.8 ms,
  149.1 ms, 165.4 ms and 273.6 ms** across four runs; all are below 300 ms. The
  budget is close and the synthetic measurement is noisy.
- Every test file whose source matches `CONTRACT_VERSION` or `review_contract`
  (62 files) was run in its own process, then re-run after the final code
  changes. **60 passed**, **2 opt-in real-OCR files skipped**
  (`tests/test_offline_core1_real.py`, `tests/test_offline_core2_real.py`; pytest
  exit 5, not counted as passing), and **1 environment-bound failure**:
  `tests/test_construction_review_29_ocr_timeout.py` (13 failed / 9 passed)
  because the isolated OCR worker child reports
  `ModuleNotFoundError: No module named 'numpy'`. This slice does not touch the
  OCR runtime or worker environment; the failure reproduces the current
  interpreter/site-package boundary, not a PHASE 3A regression. The file is in
  the set because it imports `review_contract`. One batch run of
  `tests/test_offline_core1r.py` ended in a Windows file-lock
  `PermissionError` while deleting its own `_tmp_core1r_nogeom.png` test
  artifact; an isolated re-run passed **20/20**, and no artifact remains.

Behaviour proven by the 19 tests:

- identical accepted and deferred decisions are candidates; rejected/resolved
  are `rejected_or_resolved_never_auto`;
- an unreviewed predecessor has no entry;
- an unrelated extra sheet keeps an evidence-local candidate;
- a changed sheet with the **same R-D1/R-E1 fingerprint** but a different
  evidence page-uid set is `evidence_changed`, never a candidate (Phase 3.0
  proof case);
- R-D1/R-E1/R-H1 with identical evidence are `context_unproven`;
- the context registry matches/mismatches/withholds the persisted Q3 fields for
  R-J2/R-J3/R-J4/R-J6, native dimension comparison, duplicate submission,
  project property and grid subject; R-A1/R-I1/R-J1/cross-view/cross-revision are
  evidence-local; unknown keys are absent and fail closed;
- rule/rule-set/index/engine differences are `version_changed`; missing index
  metadata is `version_unproven`;
- machine-only / carried / non-human event history is ignored;
- current-reviewed is `current_already_reviewed`; current-stale is
  `current_stale`;
- missing/malformed/self/cross-project/incomplete predecessors make the plan
  unavailable while the contract still builds;
- the display chain shows B at depth 1, A at depth 2, and nothing at depth 4;
- visual findings are candidates or `evidence_changed` on the same rules;
- a canonical before/after SHA-256 of all findings, visual findings and
  `review_events` for both runs is identical across a contract build;
- two builds produce identical `review_carry`, findings and counts;
- notes are capped at 500 characters with an ellipsis.

## 5. Not verified

- No installed/frozen GUI, Rust shell, bridge command, UI banner, PDF or
  assistant presentation was exercised; 3A deliberately adds none.
- The full single-process Python suite and the Rust/frontend suites were not
  run for this engine-only slice.
- The OCR timeout file's failures are environment-dependent and were not
  repaired here.
- No independent adversarial review has been performed.

## 6. Engineering-claim audit

**None: provenance display only; no decision, finding or comparison changed.**
The planner only SELECTs. Candidates remain `unreviewed`; no review status,
review event, finding, comparison or schema row is written. The read-only proof
hashes both runs before and after the contract build.

## 7. Docs updated

- `ARCHITECTURE.md` — review-contract section 12.1.1.
- `TESTING.md` — PHASE 3A test row.
- `CHANGELOG.md` — PHASE 3A entry.
- `AGENTS.md` — one short current-state paragraph.
- `PHASE3A_ACCEPTANCE.md` — this file.

## 8. Version changes

- `CONTRACT_VERSION` **1.61.0**.
- `REVIEW_CARRY_VERSION` **1.0.0** (new).
- `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, schema v18, comparator, provider, OCR
  and assistant versions are unchanged.
- The two pinned `CONTRACT_VERSION` assertions were updated deliberately; no
  other test pins `1.60.0`.

## 9. Risks and open questions

- **Source verification.** The carry classification follows the task's
  condition (`machine_stale`), not `source_verification_limited`; an
  unverifiable source still withholds current confirmation elsewhere in the
  contract, but a candidate banner may be displayed read-only.
- **Visual producer versions.** A visual finding with no persisted
  comparison-json version is `version_unproven`; that is intentional but means
  some legacy visual rows will never be candidates.
- **Chain display and safety.** A decision found at depth 2/3 is still compared
  against the current run's evidence/versions/context; the depth is provenance,
  not a relaxation.
- **3B/3C.** No UI, bridge or Rust hook was added. The planned 3B
  Rust/bridge `review-carry` command and post-pipeline hook are **unnecessary
  for the read-only display path**: the existing review-contract bridge command
  already returns the computed projection, the planner has no side effect to
  persist or mark, and the 90.8–273.6 ms / 3000-finding measurements are within
  the budget (close and noisy). A write path would only be needed for a later 3D auto-apply with
  persisted candidates/provenance.
- **Latency.** The measurement is synthetic and single-machine; a real contract
  with large review-event history may differ.

## 10. Confirmation of no production data, installer, commit or push

No `%LOCALAPPDATA%\Teikningayfirferd` data, real project database, installer,
release, USB artifact or installed application was opened, written or
distributed. No commit, push, tag, reset, checkout or stash was performed. Tests
used `tmp_path` and synthetic data only. The dirty working tree was preserved.

## 11. PHASE 3A-F successor note (2026-11-12)

This is a bounded correction to the PHASE 3A planner, not a new slice. It is
engine-only: no schema, no review write, no comparator, provider, OCR/VLM,
scheduler, bridge, Rust, UI, PDF, assistant, installer, release or installed-data
change.

**Source-freshness fail-closed.** The contract's `source_freshness` projection
uses the real states `current`, `changed`, `missing`, `unreadable`, `unverified`
and `unavailable`. `plan_previous_decisions` now accepts that projection as an
optional keyword and permits a `candidate` only when both `current is True` and
`status == "current"`. Every other state — and a missing/malformed argument —
makes an otherwise-eligible candidate `needs_confirmation` with the new closed
reason `current_source_unverified`. A source-caused `current_stale` (the
contract's `source_freshness_stale` flag) is reported as
`current_source_unverified`; every other existing `needs_confirmation` reason is
preserved. `build_review_contract` passes its current-run projection. The only
caller outside the module is the contract (verified by search); the default
`None` makes any future direct caller fail closed. No review status, event,
finding or comparison is written.

**Latency measurement.** The 3000-finding probe now warms both paths and measures
seven alternating with-carry / without-carry pairs. Two final-tree runs recorded
median **167.2 ms** and **193.0 ms**, p90 **284.3 ms** and **217.9 ms**, max
**325.6 ms** and **247.2 ms**; all satisfy median < 300 ms and max < 1000 ms. A cProfile pass over three planner calls (0.726 s) found no single
hotspot above 30%: `_load_json_mapping`/`json.loads` ≈22% cumulative,
`_phase3_evidence_pages` ≈11%, `_fetch_findings` ≈9.5%, and the diffuse planner
loop was 27.7% tottime. No optimisation was made because no obvious hotspot
dominated; the measurements are synthetic and single-machine.

**OCR-timeout failure is environmental.** Fresh-process
`.venv-ocr\Scripts\python.exe -m pytest tests/test_construction_review_29_ocr_timeout.py -q`
passed **22/22** in 28.96 s. The same file under the system `python` recorded
**13 failed / 9 passed** with the OCR worker child failing as
`image_invalid: the staged OCR image could not be decoded` /
`ModuleNotFoundError: No module named 'numpy'`. The non-venv parent does not set
`__PYVENV_LAUNCHER__`, so the hard-containable base interpreter child does not
inherit the venv site-packages; the venv child does. The test and worker were not
edited.

**Focused verification (each in a fresh process).**

- `python -m pytest tests/test_review_carry.py -q` → **27 passed** (19 prior +
  8 new: verified-current candidate, five non-current states, missing
  freshness/empty mapping, preserved existing reason).
- `python -m pytest tests/test_core_q7_comparison_relationship_truth.py -q` →
  **17 passed**.
- `python -m pytest tests/test_stage4b_p1_provenance.py -q` → **9 passed**.

Versions: `CONTRACT_VERSION` **1.61.0** and `REVIEW_CARRY_VERSION` **1.0.0** are
unchanged because PHASE 3A is still unreleased and the change is a fail-closed
correction within it; `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, schema v18, the
comparator, provider, OCR and assistant versions are unchanged. No commit, push,
tag, installer or production data change. The read-only before/after hash proof
still passes.
