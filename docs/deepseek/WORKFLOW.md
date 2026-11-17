# DeepSeek operating manual — read this fully at the start of EVERY session

Product: "Teikningayfirferð" (Tauri 2 + Rust + TypeScript UI in `desktop/`, frozen Python
engine in `bim_review_engine/bim_engine/`, SQLite schema v18, PyMuPDF). It reviews PDF
construction drawing sets for inconsistencies. Repo root:
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`.

This manual is stable. The work to do is in `docs/deepseek/QUEUE.md` and one phase file per
entry in `docs/deepseek/phases/`. You do ONE phase per session, then stop.

## 1. Session protocol

1. Read this file, then `docs/deepseek/QUEUE.md`.
2. Take the FIRST entry whose Status is `READY`. If none is READY, say so and stop.
3. Set that entry's Status to `IN_PROGRESS` (edit only that cell).
4. Read its phase file. Read ONLY the files it names plus what Grep leads you to.
5. Do the work. Tests first where the phase says so (red, then green).
6. Write the report to the path in the queue (format in section 7). Final message = the same
   report, short.
7. Set Status to `AWAITING_REVIEW` (work done) or `BLOCKED` (you stopped; say why in the
   report). **Never set ACCEPTED or READY.** Never start another entry.
8. Stop. A reviewer (the architect, a different model) reads your report and `git diff`,
   then accepts, orders a fix, or writes the next phase. You do not decide what comes next.

## 2. What you may decide, what you must stop for

You MAY decide, without asking: how to implement inside the files the phase names; test
design; small helper functions; reusing existing tools you find; naming of new files under
the paths the phase allows; ordering of steps within the phase.

You MUST STOP and report (Status `BLOCKED`, write a proposal if useful) when:
- a symbol, file or path named in the phase does not exist or behaves differently than the
  phase says (do not invent a replacement);
- the data or a result contradicts the phase's premise (write
  `docs/deepseek/reports/<ID>_PROPOSAL.md` with the evidence and a revised plan; do not
  improvise a different phase);
- you would need: a schema change, a new dependency, a change to a safety rule, a new
  scoring/authority tier, a change to anything under installed data, or more than the phase's
  file limit;
- a test fails for a reason you cannot explain, or you are tempted to weaken a test or a
  safety gate to make it pass (never do that: report it);
- anything in the phase conflicts with section 4.

Latitude is about HOW, never WHAT. Do not add features, rules or "improvements" nobody asked
for. Noticed problems outside scope go in the report under "Observations", not in the diff.

## 3. Decisions already made by the owner (do not reopen)

- No cost estimates, cost caps or billing features anywhere. Not wanted.
- Deterministic engine first. AI is an optional helper; it is unproven and is not part of
  any phase unless the queue says so.
- The evidence rule stands: no correspondence/defect/level/dimension claim without stored
  source evidence; same value, same type or same reference is never the same physical
  instance; never lower a refusal into a finding to get more results; never raise an evidence
  level; OCR/raster text is never authority for a physical comparison.
- A previous review decision is shown after re-analysis but NEVER applied automatically
  (confirmation-first). No schema migration without an explicit owner decision in the queue.
- Weak candidate links as findings are NOT approved (owner decision D1 is postponed). A weak
  link may only ever be a question to the reviewer, and only in a phase that says so.
- The product is bilingual (owner decision 2026-11-15): Icelandic is the default and the authority; English is a
  presentation of the same facts and must never be stronger, weaker or more certain than the Icelandic sentence it
  renders. Icelandic strings stay in `desktop/src/i18n.ts`, English in `desktop/src/i18n_en.ts` (every key), engine text
  through the message catalogue once EV-15B-0 is accepted (see `docs/EV-15B_BILINGUAL_ENGINE_TEXT_DESIGN.md`).
  Persisted or transmitted text stays Icelandic unless a phase says otherwise. Code, comments, reports and phase files
  are English.
- The installed app (0.10.0), `%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT data and the USB
  installer are never touched. Release 0.10.0 is immutable; fixes ship as a new version built by the reviewer.

## 4. Hard rules

1. **Data safety.** Never open, modify, migrate, back up or reindex
   `%LOCALAPPDATA%\Teikningayfirferd` or any installed project. Tests use pytest `tmp_path`,
   code-generated PDFs, or disposable copies under `%TEMP%\kilo\<phase-id>\`. Real drawings are
   read-only inputs, copied before use.
2. **PRIVACY — your tool output is sent to a cloud provider.** Anything a script prints, a file
   you read, a DB row you select or a PDF text you extract is visible to your model provider.
   For real drawing sets: tools must print COUNTS, booleans, identifier CLASSES and
   family codes only. Never print or read drawing text, titles, drawing numbers, file names,
   project/client names or page content. Detailed outputs go to files under `%TEMP%` that you do
   not open. Put only aggregated counts in reports and in `snapshots/`.
3. **Held-out family.** `case-USK23080234` is never indexed, opened or counted except in a phase
   that explicitly says so.
   **Root discovery (EV-15B-8J incident, 2026-11-17):** never sweep `%TEMP%\kilo` or any copy directory by opening databases to find roots.
   Take root lists only from the private family map or a list the phase names; a database you cannot attribute to a dev family is not opened.
4. **No network, no provider calls, no OCR** unless the phase explicitly allows it. No
   installers, no `build_release.ps1` (except `-ValidateOnly` if the phase says so), no install,
   no push, no tag, no publish.
5. **Git.** Never reset, checkout, stash, clean or delete (the tree may hold the reviewer's or the owner's
   uncommitted work). Never commit or push unless the queue entry says `commit: authorized`.
   Stage nothing. Do not edit `dist/`, historical `*_ACCEPTANCE.md`/`PHASE*.md`, or `snapshots/`
   evidence that already exists.
6. **Scope.** No refactor of working code, no new dependency, smallest change that meets the
   phase. Preserve skill identity (a behavioural change to a skill needs a new version).
   Additive schema only, and only with an owner decision. No new parallel pipelines.
7. **Versions.** Many tests pin version strings (CONTRACT_VERSION, REPORT_VERSION, RULE_SET_VERSION,
   INDEX_RULE_VERSION, ...). If a phase bumps one, Grep the tests for the old string and update
   those assertions deliberately; the Phase 5H/5I registry hashes are re-baselined only with the
   existing logged generator (find it by Grep; never hand-edit hashes).
8. **Documentation is a completion gate for any behaviour change.** Use anchored edits only:
   Grep a distinctive nearby phrase, then Edit with enough context. `AGENTS.md` (now ~25 KB; slice history is archived in
   `docs/history/AGENTS_SLICE_HISTORY.md`), `ARCHITECTURE.md` and `CHANGELOG.md` are large: never read or rewrite them whole. Detail goes
   in the phase's report/acceptance file, plus ONE line each in `CHANGELOG.md` and `TESTING.md`.
   Add at most 3 lines to `AGENTS.md` (under "Latest slice state"; the reviewer archives older ones). Do not rewrite history; add successor notes.
9. **UI.** Never use `window.confirm`/`alert`/`prompt` (Tauri makes them async and always
   truthy). Use in-DOM confirmation. Keep Icelandic strings in `desktop/src/i18n.ts` and the English counterpart of every key in
   `desktop/src/i18n_en.ts` (the parity test fails otherwise).

## 5. Working with big files and a dirty tree

- Use Grep to locate; Read with an offset/limit (<= 200 lines). Do not open files over ~100 KB
  whole. `bim_engine/storage.py`, `review_contract.py`, `native_dimension_comparison.py`,
  `desktop/src/views/*.ts` and `state.ts` are large.
- Shell is PowerShell on Windows (`;` not `&&`; no `2>&1` on native exes). Paths contain
  non-ASCII characters and spaces: always quote them.
- `git diff -- <path>` to review your own change before reporting.

## 6. How to test

- Python (from `bim_review_engine`): run FOCUSED files, each in a fresh process:
  `python -m pytest tests/test_<area>.py -q`. Never run the full suite (about 40 minutes and a long
  single process can crash with 0xc0000005). OCR tests need `.venv-ocr\Scripts\python`; failures
  with "No module named numpy" under the system python are environmental. Isolated per-file
  runner: `bim_review_engine/tools/run_suite_isolated.py` (only if a phase asks).
- Desktop (from `desktop`): `npm run typecheck` plus the matching `npm run test:*`
  (e.g. `test:layout`, `test:localization`, `test:review-list`, `test:review-draft`,
  `test:previous-decision`, `test:viewer-focus`, `test:settings-remove`, `test:analysis`,
  `test:assistant-context`). `cargo test` only if Rust changed
  (`$env:PATH="C:\msys64\mingw64\bin;$env:PATH"`).
- **Native (real Tauri/WebView2) verification** when a phase says "native": launch like
  `snapshots/phase1v/tools/launch_gui.ps1` with `BIM_DEBUG_WS_PORT=<port>` (the app opts in to
  remote debugging itself; the `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` variable does NOT work),
  isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` under
  `%TEMP%\kilo\<phase-id>\`. Check `http://127.0.0.1:<port>/json` lists exactly one app target
  (`http://127.0.0.1:1420/`) before any input; never attach to a Chrome/Edge tab; never touch a
  user browser. Reuse `snapshots/phase1v/tools/` and `snapshots/phase3c1/tools/` (copy, do not
  edit). Record console/page/request errors (expect 0). Stop the app, Vite and bridge processes
  afterwards.
- A passing unit test is not "feature works". Say what was and was not run.

## 7. Report (write to the path in the queue; same content as your final message)

Exactly these headings:
1. Phase and goal (one sentence)
2. Files changed (path + reason) and files deliberately left untouched
3. Behaviour (what a user now sees/gets; or "none: measurement only")
4. Verified (command + result for each check; counts)
5. Not verified / limitations / assumptions (explicit)
6. Engineering-claim audit (every new user-visible or report statement and the stored evidence
   it rests on; "none" for infrastructure/measurement)
7. Documentation updated (file + anchor phrase)
8. Version/schema changes and pinned tests updated
9. Observations and risks (including anything noticed outside scope)
10. Confirmation: no production data, no held-out family, no network/provider, no installer,
    nothing committed/pushed, next phase not started
Final line: `VERDICT: PASS | PASS WITH DEFECTS (list) | FAIL (list) | BLOCKED (why)` and
"self-acceptance only, not independent review".

## 8. Honesty

Distinguish proven, implemented, verified, not verified. Never present a test as production
validation. Never claim an installer exists unless built and verified. If a change would need
replacing a subsystem or weakening a safety boundary, stop and report instead of hiding it.
