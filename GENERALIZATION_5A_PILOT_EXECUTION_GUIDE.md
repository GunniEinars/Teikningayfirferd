# GENERALIZATION-5A — Pilot Execution Guide

This is the practical guide for a qualified technical drafter (and the person
supervising the pilot). It assumes the G5A workflow is available in the
application. Read `GENERALIZATION_5A_IN_APP_PILOT_ACCEPTANCE.md` for the
verification evidence and `GENERALIZATION_5A_RELEASE_READINESS.md` for the
build/rollback decision.

**The pilot is a human engineering judgement, not a demonstration run.** Do not
use automated test records as human evidence.

---

## 1. What you need before you start

- A qualified technical drafter who can interpret the drawings.
- A pilot application build/profile that contains this workflow, or the source
  application launched against an isolated root.
- The authorized 44-sheet project/run (the G5 reference collection). The run
  must be the matching source set; a changed source is refused.
- A private working directory. Never use `%LOCALAPPDATA%\Teikningayfirferd`
  (MAIN) for a pilot, and never write into the repository's `snapshots/` with
  real reviewer/drawing content.
- Agreement on confidentiality: the source drawings are the property of the
  project owner. The sidecar contains the reviewer's free text; the exported
  summary does not.

### Critical synthetic/test warning

If the application header shows **Synthetic/test** or **Synthetic/test hamur**,
the records are **not human evidence**. Close the application and relaunch
without `BIM_QUALIFICATION_SYNTHETIC`. The variable is for controlled test
harnesses only. A real pilot must not set it.

---

## 2. Start the application

### Source application (development)

Use the isolated launch pattern, but **omit**
`BIM_QUALIFICATION_SYNTHETIC=1`:

```powershell
$root = Join-Path $env:TEMP 'kilo\generalization_5a\human'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
# Do NOT set BIM_QUALIFICATION_SYNTHETIC for a real pilot.
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
Set-Location <repository>\desktop
npm run tauri dev
```

Copy the project registry/engine database into that root first; do not point
`BIM_ENGINE_DATA_ROOT` at the installed MAIN data.

### Future DEV/user-local pilot build

Install the separately qualified DEV build (distinct product/identifier/data
root, e.g. `Teikningayfirferð DEV` and `is.bimreview.teikningar.dev`). Do not
install it over the production 0.9.5 MAIN installation. Confirm the pilot view
is available and the header does not say Synthetic/test.

---

## 3. Select the project and confirm the evidence gate

1. Select the authorized project in the project selector.
2. Open **Þátttökumat**.
3. Confirm the header shows the expected distribution (e.g. `portable` or
   `installed-dev`) and the expected source-set digest.
4. Confirm six neutral cases are listed and the progress card says
   `0 / 6 Lokið`.
5. If the view says the source set or engine version does not match G5, stop.
   Do not try to work around it; use the matching run or re-run the analysis.

---

## 4. Enter reviewer attribution

- **Hlutverk** — e.g. `technical drafter`.
- **Nafn eða auðkenni** — your name or an agreed reviewer id.
- **Lotuheiti** — a session label, e.g. `pilot-2026-11-08-A`.
- The local OS account is displayed only as a hint. It is not authentication.
- The footer states that decisions are self-declared. Do not describe them as
  independently authenticated in the final report.

The values are stored locally for convenience; they are also copied into every
record.

---

## 5. Work through one case

Do this for `G5-Q1` … `G5-Q6`.

1. **Read the neutral question first.** Do not press the engine reveal yet.
2. Press **Opna gögn**. A modal opens the source and target pages with the
   recorded evidence rectangles. Inspect the actual drawing, page, view and
   marked evidence. Close the modal when you are ready.
3. If the card shows **Gögn sem vantar**, read the list. It is part of the
   question, not an answer.
4. Write **Raunveruleg verkfræðileg túlkun** — what you actually conclude from
   the evidence, in your own words.
5. Write **Röksemd eða leiðrétting** — why, including any correction to the
   stated premise.
6. Record any evidence you needed but could not find in **Gögn sem vantaði í
   þessu tilfelli**.
7. Choose **Gagnsemi aðstoðar** only if you have seen the engine's assistance
   for this case: `Gagnleg`, `Villandi`, `Á ekki við`, or `Ekki metið`.
8. Choose your **Vissuþrep** (1–5).
9. Press **Byrja mælingu** when you begin the substantive assessment. Press it
   again to stop. The application records elapsed seconds. If you do not use
   the timer, the time from opening the card is used; the UI says so.
10. Enter your self-reported **Tími í uppflettingu** (seconds) if you tracked
    lookup time separately.
11. Optional: add one feature-feedback item per line (maximum 10).
12. Choose **Rétt**, **Rangt** or **Ófullnægjandi gögn**.
13. Press **Vista ákvörðun**. Use **Vista drög** instead if you need to stop
    and continue later.

### When to reveal the engine interpretation

Only after you have formed and recorded your own answer, press **Sýna túlkun
kerfisins**. The panel is explicitly labelled as the engine's interpretation,
not the correct answer. Use it to decide whether the assistance was useful or
misleading. It contains, as applicable:

- **Umfang** — `Leiðsögn` (navigation) or `Gerðarstig` (type-level);
- element/property/direction and source/target values, units and scales;
- **Gerðarstig, ekki líkamleg eining** — a type-level comparison does not prove
  the same physical instance;
- navigation relationship status, revision relationship and revision-difference
  acceptance;
- stage-E designation scope and whether cross-view comparison was admitted;
- whether any comparison or finding was written.

Do not copy the panel into your own interpretation. If it contradicts your
view, say so in your reasoning.

### Correcting an earlier judgement

Press **Leiðrétta fyrri ákvörðun**, change the decision/answer as needed, and
give a clear **Ástæða leiðréttingar**. The new record supersedes the old one;
the old record stays in the append-only history. Do not edit the sidecar file
by hand.

### Resuming later

Drafts are written immediately to the append-only sidecar and reloaded when you
reopen the case, including after an application restart. A draft is not a
completed human decision and is not counted as one.

---

## 6. Complete the manual/assisted measurements

The six measurement cards are `G5-T1` … `G5-T6`. Follow their displayed order
and pair. Do not choose the order yourself; the G5 plan balances manual and
assisted exposure.

For each measurement:

1. Read the neutral question. Do not reveal the engine interpretation in the
   case card for a manual measurement.
2. Read the warning: do not reuse an answer from the other side of the pair or
   from a previous run. Press the acknowledgement checkbox only when true.
3. Press **Byrja mælingu** when you start. Work in the application (manual) or
   use the normal review/Results assistance (assisted) as instructed by the
   supervisor. Press **Stöðva mælingu** when you finish.
4. Record:
   - **Tími að verki** — the application timer is preferred; use the
     self-reported field only if you did not use the timer.
   - **Tími í uppflettingu** — your observed lookup time.
   - **Skref í leiðsögn** — how many navigation steps you needed.
   - **Niðurstaða** and **Mat á réttmæti**.
   - Whether the task was supported.
   - How many engine assertions you saw, how many were incorrect/misleading,
     how many useful evidence highlights you used, and how many manual
     corrections you made.
   - Optional notes.
5. Press **Vista mælingu** (or **Vista drög að mælingu** to pause).
6. Complete the other side of the same pair before considering any comparison.

The application records explicit `started_at`/`completed_at` timestamps and the
measured seconds. It never calculates a time saving until both sides of a pair
have observed values. A single measurement is not a time-saving result.

---

## 7. Export the summary

1. Press **Flytja út samantekt**.
2. The summary is written to the application's qualification folder. The modal
   shows the path; **Sýna í möppu** opens the folder.
3. The summary contains counts, provenance hashes, decision/trial status,
   finding reconciliation and no reviewer free text, file paths or drawing
   identifiers. The full free text stays in the append-only sidecar.
4. Confirm the summary reports the expected human/synthetic split. A real pilot
   must show:
   - `completed_human_decisions` = number of human decisions;
   - `synthetic_decisions_excluded` = 0;
   - `synthetic_trials_excluded` = 0;
   - `time_saving_claimed=false` unless both sides of a pair were observed.

Archive the summary and the sidecar under the agreed confidentiality rules.

---

## 8. Completion checklist

- [ ] The header does **not** say Synthetic/test.
- [ ] The source set and engine version match the G5 package.
- [ ] Reviewer role, name and session are entered.
- [ ] `G5-Q1` … `G5-Q6` each have a human decision (not a draft).
- [ ] Any correction has a reason and the old record remains in history.
- [ ] `G5-T1` … `G5-T6` each have a human measurement, in the planned order.
- [ ] Both sides of all three pairs are observed.
- [ ] The export shows six human decisions and six human trials; synthetic
      counts are zero.
- [ ] The summary contains no free text, paths or drawing identifiers.
- [ ] The sidecar and summary are archived; no real data is committed to the
      repository.

---

## 9. What to do if something fails

- **Source/engine mismatch:** stop. Do not edit the package or the sidecar.
  Re-run the analysis from the matching source or select the matching run.
- **A case says Gögn ekki tiltæk:** the persisted evidence no longer matches
  the package. Stop and report the exact `evidence_reason_is`; do not guess.
- **A save is refused:** read the Icelandic refusal. A correction needs a
  reason; a draft cannot be saved after a decision; an invalid decision is
  rejected; a stale run is rejected.
- **The application crashes:** relaunch, reopen the project and the pilot. The
  sidecar is append-only; drafts/decisions should reappear. If a record is
  missing, stop and report rather than recreating it silently.
- **Synthetic/test appears:** you are in a test harness, not a human pilot.
  Close it and relaunch without the synthetic marker.

---

## 10. Honest reporting

At the end, report:

- what the drafter actually decided for each case;
- what evidence was missing;
- whether the assistance was useful, misleading or not applicable;
- the observed manual and assisted measurements;
- that the decisions are self-declared, not independently authenticated;
- any remaining limitations.

Do not claim a time saving unless both sides of the relevant pair were observed.
Do not describe this pilot as a release, certification or installed 0.9.5
capability.
