# EV-14B — Independent adversarial review of the contract, review carry-over, coverage, reports, assistant and file lookup (read-only; findings only, NO fix)

**Why (reviewer + advisor, 2026-11-15).** Second of three release-review entries for 0.10.0 (see EV-14A). EV-14A reviewed the
decision-affecting engine modules (rules, identity guard, references, R-I1/R-J7, indexing, storage backup). This entry reviews
what the user sees and what decisions are stored against: the review contract, the Phase 3A review carry-over, coverage, both PDF
reports, the assistant, and two modules EV-14A's list omitted (`ocr_documentary_qualification.py`, `project_files.py`).
The production code was written by a Fable session or by the reviewer, never by you, so you are the non-author.

**You do not fix anything.** Find defects, prove each with a concrete reproduction on synthetic or disposable data, rank them,
write them up. A review that finds nothing must say exactly what was attacked and **on what non-empty input**.

**Non-vacuity rule (new, from the EV-14A acceptance).** For every "held" claim, the report must say what non-empty input the
probe ran on (for example: "12 findings of 3 rules were rendered", "the fuzz rows reached the classifier: n of m"). A probe whose
subject set was empty proves nothing and must be reported as "not exercised".

## Data rules

Same as EV-14A: synthetic fixtures and disposable copies under `%TEMP%\kilo\EV-14B\`; no `%LOCALAPPDATA%\Teikningayfirferd`,
no sealed/holdout family, no private truth directory beyond `truth\dev_export\` counts, no network, no provider. Counts, class
names and code locations in the report; no drawing identifiers or text from real drawings.

## Allowed new files only

* `bim_review_engine/tests/test_ev14b_review_probes.py` (each confirmed defect as a test asserting the CORRECT behaviour,
  marked `@pytest.mark.xfail(strict=True, reason="EV-14B F<n>: ...")`; passing regression probes for attacked-and-held claims),
* `docs/deepseek/reports/EV-14B.md`.

Anchored edits only: the queue status cell and one CHANGELOG line. Nothing else.

## Scope (diff: `git diff 943586d..HEAD -- bim_review_engine/bim_engine`)

1. **`review_carry.py` (1,253 lines) and the `previous_decision` / `review_carry` blocks of `review_contract.py`.**
   This is the only code that links an old human decision to a new finding. A wrong link silently carries a decision onto changed
   evidence. Attack:
   * identical fingerprint but changed evidence pages / rule version / index version / context: must be `needs_confirmation`, never
     `candidate`; build each variant and assert the class;
   * predecessor note parsing (`Fresh review after verified source change; previous_run=<id>`): malformed, duplicated, an id of a
     run in another database or source root, a self-referencing run, a cycle of two runs, a chain longer than three links, a
     predecessor with no completed detection pass: no exception, no carry beyond the documented rule;
   * confirm by code reading AND by a database snapshot diff (rows before/after calling the projection) that nothing is written:
     no review status, event, finding, comparison or schema row;
   * confirm that a rejected/resolved predecessor decision is never offered as a clean `candidate`.
2. **`review_contract.py`, `findings.py`, `bulk_review.py`, `drawing_set_review.py` (the changed hunks):**
   JSON-serialisability of the whole contract on a run with: zero findings, findings of every rule including R-J7 and the
   guard-rejected pages, legacy rows with null new fields; the contract's size and build time on a synthetic run with 1,000
   findings (report the numbers; flag anything above 5 s); `CONTRACT_VERSION` consistency with what the TypeScript types
   (`desktop/src/types.ts`) expect: compare the field names the contract emits with the interface fields (counts only; a field the
   UI reads that the engine no longer emits is a defect).
3. **`analysis_coverage.py` (coverage 1.30.0):** the `identity_low` rule (fires when at least five drawing pages exist and fewer
   than half carry an extracted number): test 4 vs 5 pages and exactly half, pages with guard-rejected numbers, a set that has
   only raster pages, an empty set. Check every limitation sentence for truthfulness against the numbers it is built from (for
   example a sentence that says "no sheet numbers were read" when some were).
4. **`report_pdf.py` (both report kinds, Verkís and neutral templates):** render both reports on synthetic runs: zero findings;
   findings of every rule; a finding whose text has Icelandic characters (þ ð æ ö á é í ó ú ý), very long text, characters outside
   the Latin range; a run with low-identity coverage; a run with R-J7 findings; unreviewed vs reviewed findings. Assert: no exception;
   page count is stable across two renders; extracted text contains the limitation and "unreviewed/advisory" wording and never
   states that an unreviewed finding is confirmed; the footer `Bls. X af Y` is consistent; no absolute local path of the source
   folder or the user profile appears in the text.
5. **`review_assistant.py` (assistant 1.3.21):** offline (no provider configured). Ask the assistant helper functions the
   questions its tests use plus: which value is correct for an R-J7 or R-I1 finding (it must not choose), how many findings are
   unreviewed (compare with the contract), and the identity coverage numbers. Any number or claim that disagrees with the contract is
   a defect.
6. **`project_files.py` (registered-file lookup for source PDFs in subfolders, commit `894081d`) and `ocr_documentary_qualification.py`:**
   path safety. Try registered relative paths with `..`, an absolute path, a drive-letter path, a UNC path, mixed separators, a
   trailing dot or space, a different case, and a junction/symlink if the platform allows it: the lookup must never return a file
   outside the project source root, and a missing file must give an explicit "not found", not a different file. Read the changed
   hunks of `ocr_documentary_qualification.py` and state what behaviour changed and whether any test covers it.
7. **Re-queue trigger (decides the safety of the live-data upgrade).** Starting from `INDEX_RULE_VERSION` in `constants.py`, find
   every caller that marks pages pending or starts indexing when the stored rule version differs (`index_store.py`, `indexing.py`,
   `bim_bridge.py`, and the Rust job kinds in `desktop/src-tauri/src/`). Produce a table: entry point (bridge command / job kind) ->
   what it does with an old index version -> who triggers it (opening a project, opening Results, clicking start analysis, a
   background timer, nothing). State plainly whether merely opening an existing project can start indexing, whether a paused run
   can be resumed by this path, and whether any entry point can send content to a provider. Code reading plus one disposable-copy
   reproduction of the bridge command that opens a project at an old index version; do not run it against real data.

## Required method

Same as EV-14A: for every defect give file and line, the minimal reproduction (probe test id), observed vs expected, the
user-visible consequence in one sentence, and a severity: `S1` wrong or lost finding, wrong carried decision, crash, data loss or
unstable fingerprint on ordinary input; `S2` wrong or misleading statement, or a defect only on unusual input; `S3` maintainability
or documentation. List what you could NOT reproduce and what you attacked and could not break.

Run before/after: `tests/test_review_carry.py tests/test_ev14a_review_probes.py` and the existing contract/report/assistant tests you
touch (find them with `grep -l review_contract tests/*.py`), to show the new file adds no failures.

## Gates and Done when

`git status` shows only the two allowed new files plus the queue cell and one CHANGELOG line. The new test file passes (xfail
counts as pass) under the system Python. Ten report headings of the manual, a findings table (id, severity, module, one-line
summary, probe test id) and the re-queue table of scope item 7. Verdict line: `VERDICT: <n> defects (S1 a, S2 b, S3 c); <m> claims
held on non-empty input; <k> not exercised`. State plainly: non-author review, read-only, no fix, not itself independently
reviewed. Set EV-14B to AWAITING_REVIEW. No commit, push or tag. Do not start any other entry.
