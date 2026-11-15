# EV-14F — Release fix phase, Python engine side (fixes confirmed by EV-14A and EV-14B)

**Why (reviewer + advisor, 2026-11-15).** The three release-review entries found no S1. They found small confirmed defects and
test gaps. This entry fixes the **Python** ones in one change with **one** version bump and **one** pinned-hash refresh; the
desktop ones are EV-14G. You are now allowed to change production code, but ONLY what is listed. Everything else is out of
scope: no rule behaviour change beyond item 1, no schema change, no `INDEX_RULE_VERSION` change (it stays `2.9.22`; existing
indexes must NOT re-queue differently from today), no new rule, no refactor.

Read first: `docs/deepseek/reports/EV-14A.md` (F1, F2), `docs/deepseek/reports/EV-14B.md` (F1, F2, F3 and section 10),
`bim_review_engine/tests/test_ev14a_review_probes.py`, `bim_review_engine/tests/test_ev14b_review_probes.py`.

## Items (do exactly these, in this order)

### 1. R-E1: the same unread-project page pair must be reported once (EV-14A F1)

File `bim_review_engine/bim_engine/rules.py`, `DuplicateDrawingIdentity.evaluate` and `_scoped_identifier_groups`
(about lines 805-1000). Today every project group takes ALL unread-project pages ("wildcards"), so two unread pages that share
a number with pages of two different projects are reported once per project group (two fingerprints).

Rule to implement (reviewer decision): **when one printed number has two or more unread-project pages, do not split that
number by project: return the single unscoped group, with `unknown_project_pages` set to the count of unread pages.** Keep
today's behaviour for zero or one unread page (a single unread page still joins every project group, as in EV-9E-R1).
Update the existing Icelandic detail sentence only if it would now be untrue; do not reword anything else.

Invariants (each must be proved, not assumed):

* fingerprints of findings that are NOT affected are byte-identical: unsplit groups, split groups with at most one wildcard,
  every number with no unread page. State the proof (a test that builds those cases and compares the fingerprint seed output
  against a frozen literal computed with the OLD code on the pre-change tree: run the old code first and write the literals
  into the test).
* the three test shapes from the review must pass: (a) all pages of a number unread across projects, expect 1 finding;
  (b) one page in each of two projects plus ONE unread page, expect 2 findings (intended, unchanged); (c) exactly one read project
  plus unread pages, expect one finding; (d) the EV-14A shape (two read projects plus two unread pages), expect exactly 1
  finding that contains the wildcard pair and `unknown_project_pages == 2`, and say in the report that this case now reports
  the two read-project pages in the same finding (the cost: a cross-project pair is no longer separated when two or more unread
  pages share the number; it is an inquiry-level warning and recall is the stated EV-9E-R1 priority).
* flip the strict xfail `test_f1_re1_wildcard_pair_is_reported_once` in `tests/test_ev14a_review_probes.py` into a plain test
  (remove only the marker).
* EV-9E census on copies: `python -m tools.identity_guard_census` is for the guard; use the EV-9E census tooling named in
  `docs/deepseek/QUEUE.md` / `snapshots/ev11/results_9e_scope.json` if it exists. If it cannot be re-run on this machine
  without forbidden data, say so plainly and report instead a synthetic before/after over at least 40 generated numbers
  covering every unread count 0..3 and 1..3 projects (counts of findings before and after, the differences listed).
* bump `DuplicateDrawingIdentity.rule_version` to `3.3.2` and `RULE_SET_VERSION` to `3.19.2` in `constants.py`.

### 2. R-I1: rewrite the F2 xfail as a documented-behaviour test (EV-14A F2, downgraded; NO production change)

In `tests/test_ev14a_review_probes.py` replace the strict xfail `test_f2_ri1_nested_relation_needs_the_member_alternative`
with a passing test pair that documents the two owner shapes: (i) the overall reading owns the sub-extent alternative
(the EV-9A-F modelled case) -> recorded as nested, no conflict finding; (ii) only a member reading owns it -> stays a conflict
(inquiry). Put the sentence "member-only alternatives remain a conflict by design (safe direction); see EV-14A F2 and the
queue log" in the test docstring. Do not touch `duplicate_dimension.py`.

### 3. Non-vacuity of two EV-14A probes

`test_rj7_fuzz_malformed_rows_do_not_raise` must assert how many of the 220 rows reached the classifier (compute from the
rows or from the rule's own counters; the assertion must fail if fewer than, say, a quarter reached it; state the observed
number in the report). The determinism probe must assert its rule set is non-empty (the rules it ran and the finding count per
rule, each > 0 for at least three rules). If the observed numbers show the probes were vacuous, say so in the report; do not
make the thresholds pass by lowering them.

### 4. Non-finite R-J7 numbers (EV-14B F2 and F3)

* `bim_engine/review_contract.py` `_chain_member_projection` (about line 313): every float copied from the persisted
  `comparison_json` (member/overall values, boxes, extents) is passed through a finite check; a non-finite value becomes
  `None`. The whole contract must then pass `json.dumps(contract, allow_nan=False)`.
* `bim_engine/report_pdf.py` `_mm_display` (about line 5312): return `"—"` for NaN and +-inf (`math.isfinite`).
* Flip the two strict xfails in `tests/test_ev14b_review_probes.py` (`..._nonfinite_rj7_payload_stays_strict_json`,
  `..._render_nonfinite_rj7_values_without_crashing`) into plain tests (remove only the marker).
* `desktop/src/types.ts` and `formatMm` are EV-14G's concern; do NOT edit `desktop/`. In the report state exactly which
  `chain_member` fields can now be `null`.
* bump `CONTRACT_VERSION` in `review_contract.py` to `1.68.1`.

### 5. Detailed report must not print the absolute source root (EV-14B F1)

`report_pdf.py` about line 2911: the line `("Heimildamappa", project.get("origin") or "—")` prints the folder NAME only
(`PureWindowsPath(...).name`, falling back to the last component of a POSIX path; if the path has no name, for example a drive
root or a UNC root, print `"—"`). Never print a parent component, a drive letter or a user directory. Flip the strict xfail
`test_reports_do_not_print_the_absolute_source_root` into a plain test and add a test for the drive-root and UNC-root fallbacks.
Grep `tests/` first for `Heimildamappa` and update any pinned expectation honestly (EV-14B found none).
Bump `REPORT_VERSION` in `report_pdf.py` to `1.5.41`.

### 6. Limitations truncation in the detailed report (EV-14B observation 3)

First write a probe: a synthetic run with more than five generic coverage limitations plus the guard-rejection sentence in a
`state == "ok"` set; extract the detailed report text; record whether the guard-rejection sentence and every identity-low or
R-D2 limitation appears. If any limitation silently disappears, fix it so that no coverage limitation is dropped from the
report (the section may show the first five and then state "og N til viðbótar" AND the full list appears in the final
limitations section). If all limitations appear, keep the probe as a regression test and change nothing else. Report which.

### 7. Source-lookup hardening (EV-14B observations)

* A directory junction probe for `project_files.py` source lookup: create a junction (`mklink /J` through `subprocess`, no
  privilege needed) from a registered subfolder name to a directory OUTSIDE the project source root, then resolve a registered
  relative path through it: the lookup must not return a file outside the source root; skip the test cleanly with a stated reason
  only if `mklink /J` fails. If the lookup DOES return the outside file, that is a defect: fix it in
  `project_files.py` (resolve the real path and refuse when it is outside the real source root) and say so.
* `normalize_relative("sub/C:plan.pdf")` must not return a drive-relative `C:plan.pdf`; reject the entry (return the same
  "not found" outcome as other unsafe forms) and add a test. Do not change the outcome for any currently valid relative path:
  run `tests/test_phase4e4_contracts.py` and the EV-14B source-lookup probe before and after.

### 8. Engine-side behaviour of the two automatic recovery commands (record only, plus a test)

`bim_bridge.py cmd_run_recover` and `cmd_visual_recover` are called automatically when a project is opened (they exist
unchanged since 0.9.7). Write a test on a disposable database that builds a run in each of the states `paused`, `stopped`,
`completed`, `failed` and `running` with a LIVE worker lease and calls each command (through the bridge in a subprocess, as the
EV-14B bridge test does): the database must be byte-identical (full table digest) for every state except a genuinely stale
`running` run. Report the observed result per state in a table. If a paused, stopped or completed run is changed by either
command, STOP and report it as BLOCKED with the reproduction (do not fix it).

## Pinned-hash refresh (once, at the end)

`constants.py` changed, so its pinned hash changes. Follow `docs/HANDOFF_SONNET_EV9F_FINISH.md` section A: update the single
hash byte-exactly in `snapshots/phase5h/phase5h-baseline-manifest.json` and then the manifest's hash in
`snapshots/phase5i/phase5i-integrity.json`; never `sed -i` (it rewrites line endings; use a script that preserves them) and never
regenerate anything else. Then update every test that pins `RULE_SET_VERSION`, `CONTRACT_VERSION` or `REPORT_VERSION`
(find them with grep) to the new values, changing only the version literal.

## Documentation (completion gate)

`CHANGELOG.md` (one `## EV-14F` entry), `ARCHITECTURE.md` (a short subsection after "2a-7k": the R-E1 two-unread rule and its
cost, the non-finite policy, the folder-name-only report line), `TESTING.md` (a row for the two probe files: they are now plain
tests, no strict xfail remains from EV-14A/EV-14B), `README.md` only if it states one of the changed versions. Do not edit
`AGENTS.md` (the reviewer does).

## Gates and Done when

Run and report counts (system Python): the two review probe files, `tests/test_ev9e_identity_scope.py`,
`tests/test_ev9f_identity_guard.py`, `tests/test_review_carry.py`, `tests/test_core_reports_1_consistency.py`,
`tests/test_phase5d_report.py`, `tests/test_phase4e4_contracts.py`, `tests/test_bridge_commands.py`, the phase5i frozen-artifact
and pinned-hash tests, then the full isolated suite
(`python tools/run_suite_isolated.py --json <temp>.json`, about 18 minutes, run in the background and wait): expected end state
is the three named baseline files only (the 18 baseline failures of `docs/BASELINE_TEST_FAILURES.md`) and no other failure; the
only remaining strict xfail in the Python tree must be the Verkís merged-label one. Report the exact counts. If a new failure
appears, fix it if it is yours, otherwise report BLOCKED.

`git status` shows only: `rules.py`, `constants.py`, `review_contract.py`, `report_pdf.py`, possibly `project_files.py`, the
two probe files, any test whose pinned version literal changed, the two snapshot JSON files, the four documents above, the queue
cell. Nothing under `desktop/`. No commit, push or tag. Set EV-14F to AWAITING_REVIEW. Do not start any other entry.
