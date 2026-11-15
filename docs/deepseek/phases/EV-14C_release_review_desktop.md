# EV-14C — Independent adversarial review of the desktop (TypeScript) surfaces changed since 0.9.7 (read-only; findings only, NO fix)

**Why (reviewer + advisor, 2026-11-15).** Third and last release-review entry for 0.10.0 (after EV-14A engine, EV-14B
surfaces/contract/reports). The desktop part is what the technical drafter touches: Results, Review, the previous-decision
confirmation, the draft store, settings, the PDF evidence viewer and the Icelandic text. 12 desktop files changed since the
0.9.7 build input `943586d` (1,584 insertions); none has had a non-author review. You are the non-author.

**You do not fix anything.** Find defects, prove each with a concrete reproduction (a node probe, a static check or a code
quotation with line numbers), rank them, write them up. A review that finds nothing must say exactly what was attacked and on
**what non-empty input** (non-vacuity rule of EV-14B applies: a probe over an empty subject set is "not exercised").

## Data rules

Synthetic fixtures only (`%TEMP%\kilo\EV-14C\`). No `%LOCALAPPDATA%\Teikningayfirferd`, no installed app, no sealed/holdout
family, no network, no provider. No native GUI run (a separate acceptance step does that); this review is source, node
probes, the existing node test scripts and typecheck.

## Allowed new files only

* `desktop/scripts/ev14c_review_probes.mjs` (run with `node --experimental-strip-types`; each confirmed defect as a probe that
  asserts the CORRECT behaviour and is marked as an expected failure in a way the script reports explicitly, for example an
  `EXPECTED_DEFECTS` list whose members must fail, and whose unexpected pass is itself a reported error; passing probes for
  attacked-and-held claims),
* `docs/deepseek/reports/EV-14C.md`.

Anchored edits only: the queue status cell and one CHANGELOG line placed immediately before the heading
`## EV-14B - ` if it exists, otherwise immediately before `## EV-14A-R - `. Nothing else. Do not add an npm script.

## Scope (diff: `git diff 943586d..HEAD -- desktop/src desktop/src-tauri/src desktop/bridge`)

1. **`previous_decision.ts` (185 lines, new) and its use in `views/nidurstodur.ts`** (the Phase 3C one-click confirmation of a
   carried decision). This applies a human decision to a finding. Attack: confirming against a stale contract (the finding
   changed or the contract was reloaded between render and click); double click / two rapid confirmations (does it submit
   twice or write two events?); a `needs_confirmation` or `chain_gap` entry (the one-click path must not be offered or must
   refuse); `status: null` entries (EV-14B noted `PreviousDecision.status` is typed `string` while the engine emits `null`);
   a candidate whose finding is already reviewed; the list filter `Fyrri ákvörðun` with zero and many candidates. State what
   exactly is sent to the bridge on confirmation (command, fields) and that it is the same path as a manual decision.
2. **`review_draft_store.ts` (233 lines, new):** local draft storage for review notes/decisions. Attack: where it persists
   (localStorage / file / memory), key construction (can a draft of project A be shown on project B or finding B?), what happens
   on a corrupt or old-version stored value, on quota failure, on very long text, on a draft for a finding that no longer exists,
   and whether a draft can ever be submitted without the user clicking save. Does it store anything that is confidential
   beyond what the engine already stores locally? (Name the storage location and the data in it.)
3. **`state.ts` (+274):** project open/refresh/poll flow. Establish and record the list of everything that runs automatically
   on project open (the reconcile functions at `state.ts:1027-1028` `reconcileAbandonedVisual` / `reconcileAbandonedRun` are
   known and exist unchanged in 0.9.7; list anything else that calls the bridge or Rust on open or on a timer). For each:
   what it writes and under which condition (for example "only when status is `running`, no active job and last activity older
   than 120 s"). Attack: a contract/status response that is invalid JSON, `null`, an empty object, or missing the new fields
   (`review_carry`, `previous_decision`, `chain_member`, `identity_coverage`): the view must degrade to an explicit message, not
   a blank pane or an unhandled promise rejection. Also: race when the user switches project while a refresh is in flight (does
   the late response overwrite the newly selected project's state?).
4. **`findings.ts` (+92), `types.ts` (+107):** compare field names the UI reads (`f.<field>`, `contract.<field>` in these files
   and in `views/nidurstodur.ts`) with what `review_contract.py` emits (`build_review_contract`); a field the UI reads that the
   engine no longer emits, or the reverse for a required field, is a defect. Report counts of fields compared in each
   direction (non-vacuity).
5. **`i18n.ts` (+79) and the Icelandic user-visible strings in the other changed files:** run `npm run test:localization`
   and describe what it covers; find untranslated English or mixed-language strings in user-visible text added since 0.9.7
   (list by file and line; the technical/diagnostic English in `v2dev.ts` is out of scope); check that no string claims more
   than the engine states (for example "staðfest" for an advisory R-J7/R-I1 finding, "villa" where the engine says "ábending").
6. **`components/settings.ts` (+105), `settings_remove.ts` (new, 46 lines):** provider/credential settings and the
   removal confirmation. Attack: can an API key or credential be rendered back into the DOM, a toast, `console.*`, an error
   message or a log line; can the removal confirmation be bypassed (empty name, whitespace, case); what exactly is deleted
   and from where; is anything deleted from disk (it must only be what the user named). Run
   `npm run test:settings-remove` and state its input.
7. **`pdf/viewer.ts` (+79), `views/teikningayfirferd.ts` (+302):** evidence box placement and the drawing review view. Attack:
   page rotation 0/90/180/270 and a cropped page for the box-to-viewport transform (a box drawn in the wrong place is a wrong
   evidence claim); a finding with zero boxes, with boxes on a page not in the PDF, with NaN/negative extents; very large page
   counts. If the transform is a pure function, test it directly; otherwise quote the lines and say it was not exercised.
8. **Start / resume / cloud path (read, do not run):** `views/verkefni.ts` start and resume buttons,
   `desktop/src-tauri/src/commands.rs` `start_analysis` and the consent handling, `jobs.rs` step list. Confirm by quotation:
   (a) starting or resuming with the default options cannot transmit to a provider; (b) `cloud:true` requires an explicit
   content-bound consent recorded for the exact content fingerprint; (c) a paused run is resumed only by an explicit click
   and the click path shows what resuming will do (it re-runs the `index` step; say whether the UI says so). Also read the 4-line
   diff of `desktop/bridge/bim_bridge.py` and say what it changes.
9. **Error and empty states:** the Results pane for a project with: no run, a run with zero findings, a failed run, a run whose
   contract has `identity_coverage.state == "identity_low"`, a run with an R-J7 finding. For each, quote the Icelandic message the
   user sees (from source) and say whether it tells the user what to do next. Static reading is acceptable; say so.

## Required method

For every defect: file and line, the minimal reproduction (probe name), observed vs expected, the user-visible consequence in
one sentence, a severity from the closed list `S1` wrong or lost decision/finding, crash or data loss on ordinary input;
`S2` wrong or misleading statement, or a defect only on unusual input; `S3` maintainability or documentation. State which claims
you could NOT reproduce and what you attacked and could not break.

Run before and after adding your file, and report counts: `npm run typecheck`, `test:layout`, `test:analysis`,
`test:analysis-copy`, `test:assistant-context`, `test:previous-decision`, `test:review-draft`, `test:settings-remove`,
`test:localization`, `test:review-status`, `test:review-list`, `test:viewer-focus`, `test:bulk-review`, `test:evidence-context`
(run each once; a pre-existing failure is reported as such, with the same result on `git stash`-free evidence: do not stash,
just show the failing test belongs to an untouched file).

## Gates and Done when

`git status` shows only the two allowed new files plus the queue cell and one CHANGELOG line. The probe script runs and exits 0
with its expected defects reported. Ten report headings of the manual, a findings table (id, severity, file:line, one-line
summary, probe name), the list of automatic on-open actions from item 3, and the item 8 quotations. Verdict line:
`VERDICT: <n> defects (S1 a, S2 b, S3 c); <m> claims held on non-empty input; <k> not exercised`. State plainly: non-author
review, read-only, no fix, no native GUI, not itself independently reviewed. Set EV-14C to AWAITING_REVIEW. No commit, push or
tag. Do not start any other entry.
