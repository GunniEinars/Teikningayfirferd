# AGENTS.md — guidance for coding assistants

This file tells automated coding agents (and humans) how to work safely in this
repository. It is intentionally short; the authoritative detail lives in the
linked documents.

## Authoritative documentation (update these, don't duplicate them)

| Topic | File |
|---|---|
| Entry point / overview / limitations | `README.md` |
| Architecture and data flows | `ARCHITECTURE.md` |
| Build + release integrity | `BUILD.md` |
| Developer workflow and conventions | `DEVELOPMENT.md` |
| Tests and acceptance | `TESTING.md` |
| Management demonstration runbook | `DEMO.md` |
| Release procedure | `RELEASING.md` |
| Engineering Skills contract/routing | `ENGINEERING_SKILLS.md` |
| Operation, recovery, diagnostics | `OPERATIONS.md` |
| Consent, credentials, security | `SECURITY.md` |
| Source control / GitHub / release provenance | `GIT_WORKFLOW.md` |
| Version history | `CHANGELOG.md` |

Historical phase reports (`PHASE*.md`, `snapshots/**`) are **evidence**: preserve
them. If an instruction is superseded, mark the current authoritative replacement
rather than deleting history.

## Documentation is a release gate

Every change that alters behaviour, commands, architecture, versions, or
requirements **must** update the relevant document(s) above in the same change,
and note it in `CHANGELOG.md`. A phase/prompt is not complete until its
documentation is current.

## Build and test expectations

Before claiming a change works, run the relevant suites:

```powershell
cd bim_review_engine;  python -m pytest tests -q
cd ..\desktop;         npm run typecheck; npm run test:layout
cd src-tauri;          $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1
```

**Development qualification is not production release publication.** A
`-Channel qualification` build writes only to `dist\qualification\<id>\`; it is
never a release, is never tagged and must never be treated or published as one.
Only `-Channel release` consumes an immutable version. Use
`build_release.ps1 -ValidateOnly` to check a build plan without building.

Prefer the built/native artifacts for runtime claims; mocks prove plumbing only.

Build only from the authoritative repository
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`).
`build_release.ps1` refuses to run from the stale accented siblings (`…sníða`,
`…sína`, `…síða`) and from any source tree that is not the authoritative root
(including a legitimate clone). An explicitly authorized alternate build (CI,
relocation, another developer) requires the deliberate
`-AllowNonCanonicalSource` switch; see `BUILD.md` → "Canonical workspace layout".

## Safety rules (non-negotiable)

- **Do not modify installed data.** `%LOCALAPPDATA%\Teikningayfirferd` is
  production state. Do not write, migrate, reindex, reset or resume it. Validate
  migrations on a disposable copy or an in-test temporary database.
- **Preserve `DEMO21`** (`prj-1111111111111111`): a stopped historical run. Do not
  reset its queue, repeat its tasks, or reinterpret its results. Do not use it
  for new benchmark requests.
- **Paused 116-sheet DEMO21 run.** The active project displayed as `DEMO21`
  (`prj-0000000000000000`) is a *different* project from the stopped historical
  id above. It is **durably paused** with a large pending follow-up backlog.
  Do not resume it, reconcile it, or transmit further content to any provider
  without explicit operator authorization. Follow-up eligibility and
  reconciliation are policy-versioned (see
  `REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`); never resume a run
  planned under an older follow-up policy without reconciling it first.- **No unauthorized cloud transmission.** Live provider calls require explicit,
  content-bound consent and verification of the exact current content
  fingerprint. Historical authorization is not consent for changed files.
- **Never commit secrets** or confidential drawing content.
- **Additive migrations only.** Never drop, rewrite or reinterpret a historical
  row; keep migrations atomic.
- **Preserve skill identity.** A behavioural change to a skill requires a new
  `skill_version`.
- **No new parallel pipelines or autonomous agents.** Extend the existing
  scheduler/controller.
- **Destructive operations are user-selected only.** Never delete `DEMO21`, a
  registered project, or an orphaned project directory during development or
  testing. Verify project removal, permanent deletion and orphan cleanup only on
  disposable synthetic data; never run them against `%LOCALAPPDATA%\Teikningayfirferd`.
  A real orphan may be deleted only after the user has reviewed and explicitly
  selected it in the installed application.

## Review and release requirements

- Substantial changes require an **independent adversarial review**; fix
  confirmed correctness/security defects before release.
- Releases are immutable; use a new version. Follow `RELEASING.md`.
- Validate the **actual installed Windows GUI** for release claims.

## Version control (mandatory workflow)

- Work only in the authoritative repository root confirmed by
  `git rev-parse --show-toplevel` (`…númera sniða`, **not** the stale sibling
  `…númera sníða`). See `GIT_WORKFLOW.md` §1.
- Follow `GIT_WORKFLOW.md` for commit/push conventions, branch strategy, the
  confidentiality exclusions and installer-to-commit traceability.
- **Implementation → tests → adversarial review → corrections → qualified
  commit → push.** Do not accumulate large uncommitted/untracked source backlogs.
- Stage only intended files; never `git add -A` blindly; never commit secrets or
  confidential client/drawing content; never force-push or rewrite history.
- **Never commit or push employer/client material** (real drawings, project
  metadata, review ledgers, production results, installed databases) even to a
  private repository. If such content is already in history, **stop and report**
  with a remediation plan rather than pushing.
- Every future qualified installer must be traceable to one exact commit
  (commit → annotated version tag → installer SHA-256). Record the source SHA
  before building.

## Honesty rules

- Do not overstate: distinguish **proven**, **implemented**, **verified**, and
  **not verified**. Never present a test as production validation unless that
  validation actually happened.
- Do not claim a USER installer exists unless it was built and verified.
- If a change unexpectedly requires replacing a subsystem or weakening a safety
  boundary, **stop and report** instead of hiding the expansion.
