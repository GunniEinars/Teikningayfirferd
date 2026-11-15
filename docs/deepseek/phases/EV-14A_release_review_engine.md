# EV-14A — Independent adversarial review of the engine changes since 0.9.7 (read-only; findings only, NO fix)

**Why (reviewer + advisor, 2026-11-15).** The owner has authorised a production release (0.10.0) and installation. RELEASING.md
requires an independent adversarial review of the change before release. The change since the 0.9.7 build input
(`943586d`) is 50 commits; the production engine part was written by a Fable session or by the reviewer, never by you, so you
are the non-author. Several slices are still described as "not independently reviewed" (R-J7, EV-9A/EV-9A-F, EV-11A,
EV-9F, EV-9E, EV-9E-R1, Phase 3A review carry). This phase reviews the **decision-affecting engine modules**. Surfaces
(contract, PDF, assistant, desktop) are reviewed in EV-14B and EV-14C.

**You do not fix anything.** You find defects, prove each with a concrete reproduction on synthetic or disposable data, rank
them, and write them up. The reviewer decides the fix phases. A review that finds nothing must say exactly what was
attacked, not "no issues".

## Data rules

* Synthetic fixtures and disposable copies under `%TEMP%\kilo\EV-14A\` only. Dev data only under
  `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` and only for counts. Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`,
  sealed or holdout families, the private truth directory outside `dev_export`, network, providers.
* Report counts, class names and code locations. Do not print drawing identifiers or text from drawings.
* Use `.venv-ocr\Scripts\python.exe` when a test needs OCR; the system Python is enough for everything else.

## Allowed new files only

* `bim_review_engine/tests/test_ev14a_review_probes.py` (each confirmed defect as a test that asserts the CORRECT behaviour
  and is marked `@pytest.mark.xfail(strict=True, reason="EV-14A F<n>: ...")` so the suite stays green and the marker fails loudly
  when the defect is fixed; plus passing regression probes for attacked-and-held claims),
* `docs/deepseek/reports/EV-14A.md`.

Anchored edits only: the queue status cell and one CHANGELOG line. No source, other test, version or document edit.

## Scope (the diff to read: `git diff 943586d..HEAD -- bim_review_engine/bim_engine`)

Read these modules in full; for each, attack the listed questions. Skip `titleblock_shadow.py` except for item 6.

1. `rules.py` (R-E1 3.3.1, R-H1 3.2.0, R-D1 3.5.0, R-E2 3.2.0, R-I1, R-D2, R-J7 wiring) and `detection.py`:
   * R-E1 wildcard semantics (a page with no printed project joins every project group of its number): can two unread pages
     sharing one number produce a duplicate finding per project group (double reporting of the same pair)? Can a wildcard page
     create a duplicate finding with no real second page? Build the cases and run `evaluate`.
   * Determinism: ordering of groups, findings and evidence boxes must not depend on set/dict iteration order or on the page
     order of insertion. Run each rule twice with the input rows shuffled and compare finding fingerprints (fingerprints
     decide review-carry and reviewer decisions, so instability silently orphans decisions).
   * Legacy rows: pages whose `evidence_json` lacks `identity_guard`, `termination_json.ends`, project/discipline fields. Each rule
     must degrade to "no finding / insufficient evidence", never raise. Run every rule on a database built at the pre-change
     shape (strip the new keys from the synthetic rows).
2. `identity_guard.py` + `index_store.py` effective view + every reader of identity columns:
   * Grep all readers of `full_identifier`, `titleblock_identifier`, `sheet_number` or `drawing_identities` in `bim_engine/`
     and `bim_bridge.py`. List each as "effective view" or "raw". Any reader that should use the effective view but reads raw
     is a defect (one rejected number can then be both blank and present in the same run).
   * Stale-evidence withdrawal: after a partial index pass (pending or failed pages) and after a re-index of a changed file,
     is any rejected-number state left behind that hides a number that is now valid? Reproduce with the guard's own test
     helpers on a disposable index.
   * The guard's per-file-constant and project-number rules: construct a legitimate set (every sheet of one file really
     carries the same number, or a project-number-shaped sheet number) and check what is silenced and whether the coverage text
     says so truthfully.
3. `references.py`, `view_references.py`, `reconcile.py`, `duplicate_dimension.py`, `duplicate_submission.py`:
   * R-D1 foreign-typo gate (>=5 characters, one edit or one adjacent transposition) and the reference label/cue changes: look
     for references that now resolve to the wrong page or are silently dropped; produce a before/after count on a synthetic set
     containing normal references with punctuation, ranges, lists and series mentions.
   * `duplicate_dimension.py` nested-extents logic (R-I1): a case where two real contradicting dimensions are wrongly
     classified as nested (a missed error is the costly direction).
4. `dimension_chain_member.py` (R-J7, 1,570 lines, advisory inquiry): can it raise on malformed `termination_json`
   (missing keys, non-numeric, empty lists, one-element chains, negative or zero extents, NaN)? Fuzz it with at least 200
   randomised synthetic rows under a fixed seed; any exception is a defect. Also check that the fingerprint of a finding does not
   include volatile data (timestamps, row ids, iteration order).
5. `indexing.py`, `storage.py`, `analysis_coverage.py`, `findings.py`, `bulk_review.py`, `drawing_set_review.py`:
   * `INDEX_RULE_VERSION` 2.9.22: read the code path that decides when an existing index is re-queued. State precisely whether
     opening an existing project, starting an analysis, or neither causes a re-index, and whether the re-queue can touch a
     project the user did not start (especially a paused project). Reproduce on a disposable copy built from a synthetic project
     created at the previous index version (use the test helpers that create an index at an older version if they exist; if none
     exist, say so).
   * `storage.py`: the new pre-migration backup (`BackupError`, `_prepare_migration_backup`). Attack it: read-only file,
     full disk simulation is not required, but a second process opening the same old database, an already-migrated
     database, a database at the current schema (no backup must be written) and a newer-schema database (must refuse). Confirm
     the number of retained backups never exceeds three. Schema must remain v18; confirm no table or column was added.
   * Review state: confirm no code path writes `review_status`, review events or findings except the existing review paths.
6. `titleblock_shadow.py` (2,062 lines): it must be inert. Prove it with an import-graph test: which modules import it
   (`identity_guard.py` does), and that importing the whole `bim_engine` package does not execute its analysis at import time
   or at index time beyond what the guard intentionally calls. State what the guard calls and what it costs per page (a counts-only
   timing on a synthetic 50-page set).

## Required method

* For every claimed defect: file and line, the minimal reproduction (the probe test), the observed vs expected behaviour, the
  user-visible consequence in one sentence, and a severity from this closed list: `S1` wrong or lost finding, crash, data loss
  or unstable fingerprint on ordinary input; `S2` wrong or misleading statement or a defect only on unusual input; `S3`
  maintainability or documentation. State explicitly which of your claims you could NOT reproduce.
* Also list the claims you attacked and could not break (that is the evidence the review was real).
* Run the suites that touch these modules before and after adding your test file, to show the probes added no failures:
  `tests/test_ev9e_identity_scope.py tests/test_ev9f_identity_guard.py tests/test_ev9a_*.py tests/test_ev3*.py` plus any
  `tests/test_review_carry*.py` (use `python -m pytest <files> -q`).

## Gates and Done when

`git status` shows only the two allowed new files plus the queue cell and one CHANGELOG line. The new test file passes (xfail
counts as pass) under the system Python. Report with the ten headings of the manual, plus a findings table (id, severity,
module, one-line summary, reproduction test id). Verdict line: `VERDICT: <n> defects (S1 a, S2 b, S3 c); <m> claims held`. State
plainly: review by a non-author, read-only, no fix, not itself independently reviewed. Set EV-14A to AWAITING_REVIEW. No commit,
push or tag. Do not start any other entry.
