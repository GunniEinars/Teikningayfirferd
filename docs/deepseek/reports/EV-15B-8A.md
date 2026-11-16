# EV-15B-8A — Independent adversarial review of EV-15B-7 (scan identity, shared fusion, the key boundary, services status)

Date: 2026-11-16. Review target: pinned worktree of `a62bce5` (`7b8947d`, `455bc9d`,
`337c52e`, `d510c46` = EV-15B-7; `47640c0` = the key-boundary fix; `a62bce5` = the
raster tool). The later commit `614189c` (EV-15B-8D) and the uncommitted
`EV-15B-8F` changes in the main working tree (left-hand title-block priors,
`OCR_INTEGRATION_VERSION` 1.6.0, result-score reorder) were not reviewed or run.

## 1. Phase and goal

Independently attack the EV-15B-7 claims — scan identity from the body-tile fallback,
vertical text, rotation selection and cost, cache/version identity, shared-fusion side
effects, the key boundary and services-status honesty — find defects, prove each on
synthetic or disposable data, rank them, and change no source.

## 2. Files changed and files deliberately left untouched

Changed (allowed files only):

* `bim_review_engine/tests/test_ev15b8a_review_probes.py` — new. One strict
  `xfail` probe per confirmed defect, asserting the correct behaviour, plus passing
  probes for claims that were attacked and held.
* `docs/deepseek/reports/EV-15B-8A.md` — this report.
* `docs/deepseek/QUEUE.md` — the EV-15B-8A Status cell only.

Not touched: every source file (engine, bridge, Rust, desktop), every other test,
versions, schema, `CHANGELOG.md`, `AGENTS.md`, `TESTING.md`, `dist/`,
`snapshots/`, installed data and the reviewer's uncommitted work in the main tree
(`constants.py`, `ocr_integration.py`, labelled EV-15B-8F in the diff). The review
ran only in `%TEMP%\kilo\EV-15B-8A\src` (pinned `a62bce5`), removed afterwards.

## 3. Behaviour

None: review and measurement only. No fix was made.

## 4. Verified

Working copy: `git worktree add "%TEMP%\kilo\EV-15B-8A\src" a62bce5`; all commands
below ran with cwd `%TEMP%\kilo\EV-15B-8A\src\bim_review_engine` using the main
repository's absolute `.venv-ocr\Scripts\python.exe`.

* `.venv-ocr\Scripts\python.exe -m pytest tests\test_ev15b8a_review_probes.py -q`
  → **14 passed, 9 xfailed** (the 9 are exactly the confirmed defects F1–F5;
  strict `xfail`, so any accidental XPASS would fail the run).
* `.venv-ocr\Scripts\python.exe -m pytest tests\test_ev15b7_scan_identity.py
  tests\test_ev15b7_services_status.py tests\test_ev15b7_local_without_key.py -q`
  → **17 passed** (the reviewed slice's own tests, unchanged).
* Fallback probe (synthetic OCR, no DB): accepted wrong identities — notes block
  with `DRAWING NO.` + `REV` → `A-102`; single-row register → `D-301`; detail
  mini-title block → `D-201`; foreign-discipline stamp → `V-9001`; keynote/legend
  with `SHEET NO.` + `REV` → `K-1`. Refused: a lone `DRAWING NO.` pair (gate false);
  two labelled blocks with different numbers (authority `ambiguous`, no identifier);
  a two-row register (joined candidate values → `ambiguous`).
* Vertical-text probe (synthetic): sideways block (value below label), reversed
  block (value above label) and a wide two-column block all resolve
  `drawing_number=A-101, issue=C, scale=1:50`; the sign trial selects fits 3 / 3 / 3
  against 0 for the wrong sign in the first and third cases. An upright block with
  two vertical dimension strings keeps `issue=C`.
* Rotation cost probe (10 synthetic pages, fake engine): sideways identity regions
  2 → 4 inferences per page (20 → 40, ratio **2.00**); upright identity regions
  2 → 2 (ratio 1.00); hard cap `MAX_ROTATION_ATTEMPTS=4` respected.
* Cache/version probe: an `index_states` row at `2.9.22` is returned by
  `IndexStore.pending_pages(run_id, "2.9.23")` and not by the same call at
  `2.9.22` (the version is the re-queue trigger, not only the status);
  `_params_hash` changes between `OCR_INTEGRATION_VERSION` 1.4.0 and 1.5.0
  (the OCR cache key includes it). Read-only code check: `native_dimension_comparison`
  and `view_references` refuse a persisted index whose rule version is not current.
* Shared-fusion probe (synthetic before/after, with the pre-change projection
  reconstructed exactly): native-only fusion unchanged; a sideways reference on
  one OCR line still extracted; a sideways reference split across two OCR lines
  **loses** `C50.101` (old: `body_standalone`; new: merged into
  `SEE DWGC50.101`, no reference); markers unchanged in 5 synthetic cases
  (0 → 0); a strongly elongated 3-digit marker box changes size semantics but was
  already rejected as an implausible marker in both versions.
* Key-boundary audit: `ai_bridge()` call sites are `test_ai_connection`
  (explicit Settings action, no drawing content), `draft_project_ai` (folder
  fingerprint authorization), and `start_analysis` (live V2 or V1 `cloud`).
  `start_analysis` selects the credential bridge before the V1 consent check but
  returns before `jobs.start`, so no child receives it; the live-V2 and V1 cloud
  branches both check content-bound consent first. OCR worker children use an
  allowlist and never inherit the key. The local `llama-server` child is started
  with `dict(os.environ)`; with `DEEPSEEK_API_KEY` set in the parent, the captured
  `Popen(env=)` contained it (xfail probe F4). This is bounded to a cloud analysis
  whose engine process carries the key and starts the local VLM. Key-variable reads outside the provider modules:
  `vision.py` is the provider config (named); `v2_live_consent.py` and
  `v2_live_pilot.py` read the key only to require its presence for a live run;
  `cli.py` reads a boolean (`api_key_present`); `envloader.py` allows exactly
  `DEEPSEEK_API_KEY`; `redaction.py` lists key names for redaction;
  `ocr_worker.py` filters the child environment; `local_vlm.py` copies the whole
  environment to the local model child (F4).
* Services-status probe: with `cv2` unimportable, `raster_stack` and
  `raster_dimension_apparatus` still report `available=True` and
  `all_core_available=True` (xfail F5); a missing OCR model reported by
  `ocr_status` is correctly `available=False`; an optional local VLM that is off
  does not fail `all_core_available`.
* Not run: `cargo test`, desktop gates, native GUI, real OCR, the full indexing
  controller end to end.

## 5. Not verified / limitations / assumptions

* All defects are reproduced with synthetic `OcrObservation`s and synthetic
  databases; no real scanned PDF, drawing text, production DB or raster population
  was used. Counts are probe counts, not census counts.
* F1 is reproduced at the `build_identity` + `fallback_block_is_title_block`
  decision level, which is the exact predicate `indexing.py` applies, but the
  surrounding `index_page` conditional (first identity unqualified → fallback) was
  read, not executed end to end.
* The shared-fusion reference defect (F3) uses two OCR observations for one
  physical sideways line, as an OCR engine that splits a long rotated line can
  produce. How often real OCR splits reference lines was not measured.
* The rotation-cost ratio uses a fake engine; the wall-clock cost of a real
  inference per quarter turn was not measured.
* The local-VLM key leak is shown by intercepting `Popen`; no real llama-server
  was started. The unrelated deadlock observed while doing so is reported under
  Observations, not as a tested claim.
* Rust, desktop and native UI were not exercised; the key-boundary conclusions
  are source-audit conclusions plus the probes named above.

## 6. Engineering-claim audit

No user-visible or report text was added by this review (no code change). The
reviewed claims and the evidence they rest on:

* "A body-tile fallback needs two distinct field labels, so a notes line is never
  promoted" (`EV-15B-7.md` §1.3) — contradicted: a notes block that also prints
  `REV` passes the same gate (F1). The owner-accepted residual risk was "a detail's
  mini-title block"; the probes also accept a notes block, a register row and a
  foreign stamp, so the stated guarantee is weaker than the wording.
* "Two vertical dimension strings never turn an upright block sideways"
  (`test_ev15b7_scan_identity.py`) — held for 2 of 8 long lines; fails once the
  vertical strings are the majority of the region's long lines (F2).
* "The identity value is protected across quarter turns" — held: the consensus
  selector keeps the identity key and the sign trial resolves sideways blocks; the
  measured price is 2× inferences only on sideways identity regions.
* "The local review stands on its own with no key" — held for the analysis
  modules and the OCR child allowlist; not held for the local VLM child's
  environment (F4).
* "Every local analysis service is probed" (`services_status.py`) — the raster
  entry does not probe OpenCV, although `raster_dimensions` needs it (F5).

## 7. Documentation updated

None by design: the phase allows only the queue status cell, the new test file and
this report. `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `ARCHITECTURE.md` and the
EV-15B-7 report were deliberately not edited (the reviewer owns those after the
review).

## 8. Version/schema changes and pinned tests updated

None. `INDEX_RULE_VERSION` is 2.9.23 and `OCR_INTEGRATION_VERSION` is 1.5.0 in the
pinned tree; both were verified to invalidate an older index/cache (section 4), but
neither was changed. No schema change. No pinned test string was edited.

## 9. Observations and risks

Ranked by severity (wrong result > missed result > cost > wording):

1. **F1 — wrong sheet identity from the body-tile fallback (high, wrong result).**
   `fallback_block_is_title_block` only requires two distinct field labels within
   20 % of the page's longer side of a drawing-number label. A notes block that
   prints `DRAWING NO.` and `REV`; a one-row drawing register; a detail's
   mini-title block; a foreign-discipline vendor stamp; and a legend with
   `SHEET NO.` + `REV` all pass and become `ocr_supported` `full_identifier`
   values. The EV-15B-7 text says a "DRAWING NO." notes line "is never promoted";
   that is only true when no second label is nearby. The owner accepted the
   *detail mini-block* residual risk, not this breadth. Reproduction:
   `test_body_tile_fallback_never_adopts_a_block_that_is_not_the_sheet_title_block`
   (5 cases). Suggested direction for the reviewer: require the block's location
   (right/bottom title-block zone), or at least three distinct labels, or a
   size/title-block-shape test, and exclude any block near a detail glyph; a
   "REV" label next to a notes line must not count as a title block.
2. **F3 — a sideways reference split across two OCR lines is lost (medium, missed
   result).** The shared stored-axis rule makes two OCR boxes of one rotated
   reference line merge into one run without a separator
   (`SEE DWGC50.101`), so `extract_markers_and_references` no longer sees
   `C50.101` as a standalone body reference (the pre-change projection produced
   `body_standalone`). The change is in `observation_to_span`, which is documented
   as shared with references and markers; EV-15B-7 declared "no census on real
   scanned sets" but did not measure this. Markers were unchanged in the probes.
   Reproduction: `test_a_sideways_reference_split_across_two_ocr_lines_is_still_extracted`.
3. **F2 — a mixed OCR crop with a vertical-majority loses an upright revision
   (medium/low, missed result).** `_vertical_context_direction` applies a
   per-region vertical direction to short tokens when contradicted long lines are
   the majority. An upright title block sharing a crop with six vertical dimension
   strings loses `issue=C` (the revision token inherits the vertical direction).
   The current test only covers two vertical strings in a region with the same
   count of horizontal long lines. Reproduction:
   `test_mixed_crop_with_a_vertical_majority_keeps_an_upright_revision`.
4. **F5 — a service reported available that cannot run (medium, status
   honesty).** `raster_stack` is `available` when only NumPy imports (the detail
   even records `opencv: null`), and `raster_dimension_apparatus` is derived from
   `np_ok and ocr_available` without probing OpenCV. `raster_dimensions._lazy_cv()`
   returns `(None, None)` without `cv2` and the apparatus then yields no
   dimensions. The Settings block would tell an operator that raster dimension
   analysis is available when it cannot run. Reproduction:
   `test_services_status_requires_opencv_for_the_raster_apparatus`.
5. **F4 — the local VLM child inherits the API key when the parent has it
   (security hygiene, low–medium; pre-existing, not introduced by `47640c0`).**
   `LocalLlamaServer.start()` passes `dict(os.environ)` to `llama-server`. A local
   review's engine child does not receive the key (the EV-15B-7 fix), so this is
   bounded to a cloud analysis whose engine process carries the key and that also
   starts the local VLM: the local model then receives it even though it needs no
   key and the OCR worker child is allowlisted. Repro:
   `test_local_vlm_child_does_not_receive_the_api_key`; the test sets the variable
   in the parent to exercise the path.
6. **Out-of-scope but serious: `LocalLlamaServer.start()` deadlocks on failure
   (pre-existing).** `start()` holds `self._lock` and calls `self.stop()` on a
   child exit or load timeout; `stop()` acquires the same non-reentrant lock. The
   probe hung until `stop` was monkeypatched. This was discovered while testing
   F4; it is not part of the EV-15B-7 diff, but a local-VLM start failure would
   hang a review. Not tested as a claim (the hang itself was observed).
7. **Key-boundary exceptions (not defects, for the reviewer to decide).**
   `test_ai_connection` sends the key to the provider without a content-bound
   consent; it transmits only provider/model, is an explicit Settings action and
   sends no drawing content. The V1 `heild` wizard path sends `cloud: true`
   unconditionally (only in non-production/dev); the backend still requires a
   recorded content-bound consent before the job starts. The Rust guard for
   "the key only travels with a cloud request" is a source-text assertion, not a
   behavioural test; `cargo test` was not run in this review.
8. **Status text that depends on a key (pre-existing, wording).**
   `analysis_status.ts` reports `consent_missing_key_configured` vs
   `consent_missing_no_key` and, when consent is authorized, says "AI assistance
   is active with a valid content-bound authorization" even when no key is
   configured. No default or auto-run changes with a key; the production V2 path
   needs both recorded consent and the explicit live toggle, and the V1 cloud path
   needs recorded consent. `wizard` disables the optional refine button without a
   key and says so. The "active" sentence should probably include the key state,
   but that is outside EV-15B-7.
9. **Accepted residual risk, now bounded imperfectly.** The owner accepted the
   bounded fallback on the understanding that a "DRAWING NO." notes line is never
   promoted and the residual risk is a detail mini-block. F1 shows the gate does
   not enforce either boundary. Any fix must keep the body-tile fallback's
   legitimate purpose (a real title block missed by the fixed priors) while
   refusing the five body/stamp/table shapes measured here.
10. **Coverage of this review.** No real scanned set, no native GUI, no full
    indexing run, no Rust/desktop gates. The 23 stage-3 fixtures were the
    development set for EV-15B-7 and were not used here; all probes are new
    synthetic shapes.

**Attacked and held.** The following claims were attacked and no defect was found:
two labelled blocks with different numbers stay `ambiguous` with no identifier; a
lone labelled number is refused by the fallback gate; the sideways sign trial
resolves a normal sideways block, a reversed (value-above-label) block and a wide
two-column block with all three fields; two vertical dimension strings in an
otherwise upright block leave the revision and scale upright; no tested sideways
arrangement put a drawing number, revision or scale into the wrong field (the only
vertical-text defect is the missed revision, F2); the extra quarter turns did not
select a worse identity on the tested pages, because the identity-consensus
selector keeps the chosen identifier key across turns; native-only fusion is
byte-identical (no OCR observation reaches the new rule); a one-line sideways
reference is still extracted; markers were unchanged (0 → 0) in all five marker
probes; a missing OCR model is reported unavailable; an optional local VLM that is
off does not fail `all_core_available`; a persisted index at 2.9.22 is re-queued
and the OCR cache key changes with the integration version.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%` root, held-out family
or private truth directory was opened. No network, provider call, OCR model,
installer or build was used. Nothing was committed, staged, pushed or tagged. The
pinned worktree was removed; the main tree's pre-existing uncommitted changes
(labelled EV-15B-8F) were not touched. No other queue entry was started.

VERDICT: PASS WITH DEFECTS (F1 wrong identity; F2 mixed-crop revision loss;
F3 sideways reference loss; F4 local VLM key exposure; F5 raster availability
claim) — self-acceptance only, not independent review.
