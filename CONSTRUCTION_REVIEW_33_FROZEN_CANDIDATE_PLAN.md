# CONSTRUCTION REVIEW-33 — Frozen BETA candidate acceptance plan

Date: 2026-11-11
Status: plan only. No installer was built, installed, published or distributed in
CR33. This plan requires a separate explicit owner authorization.

## Candidate identity

- Source: this working tree (CR1–CR33), HEAD `dab60c9` plus the uncommitted CR33
  changes.
- Channel: an unsigned PILOT/qualification-channel candidate, never the release
  channel, never installed over MAIN, never written to the 0.9.x USB.
- Isolated environment: a disposable Windows profile or VM with its own
  `%LOCALAPPDATA%`, no access to production review databases or the authorized
  drawing folder except a disposable copy.
- Record before build: exact source tree hash, `git` status, installer SHA-256,
  build manifest, engine tree hash, time and toolchain versions.

## Acceptance matrix

1. **Frozen engine startup.** `bim_bridge.exe` starts, reports its version and
   the compiled OCR qualification marker; a normal (native-only) freeze must
   refuse OCR without the qualification marker.
2. **Private OCR worker sentinel.** In a qualification build, force an
   inference delay/timeout and verify the worker child is created suspended,
   assigned to its own Job, resumed, and hard-terminated on timeout; a terminated
   inference is `failed`, never a read; the parent survives.
3. **Frozen CR29 Job containment.** Kill the frozen bridge parent during a live
   OCR inference; the real interpreter (not a launcher) must be terminated; no
   orphan; no partial evidence row. The runtime metrics must report
   `interpreter_in_job=true` and the actual termination authority.
4. **Bundled model verification.** Approved RapidOCR/ONNX models and the
   licence/notice payload match the compiled approval record; a forged,
   substituted, missing, extra-resource or symlinked model directory fails
   closed and keeps native analysis valid.
5. **Clean installation.** Install into the disposable profile; confirm no
   writes outside the candidate data root and no removal of a pre-existing
   product. Record the start-menu/uninstall registration.
6. **Fresh project review.** Import a disposable mixed collection through the
   installed UI; complete a full review; verify Results/coverage, both PDFs,
   assistant and review persistence.
7. **Drawing addition.** Repeat the CR33 journey: unresolved reference, source
   evidence, defer, `Bæta við teikningum…`, re-analysis, resolution, history
   preserved, no duplicate finding/comparison.
8. **Native Save As.** Management and detailed PDFs through the real dialog;
   cancel creates no file; verify page counts and content.
9. **Stop/resume/restart.** Start a review, stop it, restart the application,
   resume the same durable run, verify no duplicated work and truthful status.
10. **Database safety.** Confirm an installed review never modifies MAIN or any
    other profile's database; verify schema 18 compatibility on a disposable
    copy of an older database.
11. **Genuine upgrade.** Install an earlier candidate, then upgrade to this one;
    verify the engine directory is replaced, user data is retained and the
    previous project/run loads.
12. **Uninstall/cleanup.** Uninstall; verify the protected data root and original
    drawings are untouched, the engine directory is removed, and no service,
    scheduled task or orphan process remains.
13. **Protected historical siblings.** Confirm `workspace_paths` still refuses
    the stale accented sibling names and that no build writes outside the
    disposable root.
14. **Security scans.** Scan the installer and installed executables; a clean
    scan is evidence for this build only, not a vendor determination. Do not
    add exclusions or allowlists.

## Explicit non-goals

- No distribution, USB update, tag or public release.
- No installed acceptance on the live MAIN profile.
- No new engineering capability claim. The CR32 zero-new-same-subject outcome
  and the missing cross-discipline evidence remain unchanged.
- No dependency, model, schema, index-rule or comparator change is needed for
  CR33; a frozen candidate must preserve `INDEX_RULE_VERSION` 2.9.19, schema 18,
  `RULE_SET_VERSION` 3.14.0 and `CONTRACT_VERSION` 1.60.0.

## Current readiness

- Source-app scope: **PASS** (self-acceptance, not independent).
- Frozen/installed behaviour: **NOT VERIFIED**.
- Distribution: **NOT RELEASED**.

The single next step is the owner authorization described in
`CONSTRUCTION_REVIEW_33_ACCEPTANCE.md` §14.
