# RELEASE-P4 evidence

Sanitized evidence for the final installed-app acceptance of the
`releasep5` qualification candidate.

## What was exercised

The **installed/frozen** `Teikningayfirferð DEV` application (not a browser mock,
not a development-only frontend), launched with:

- `BIM_APP_ROOT=<ISOLATED_APP_ROOT>`
- `BIM_ENGINE_DATA_ROOT=<ISOLATED_ENGINE_ROOT>`
- `WEBVIEW2_USER_DATA_FOLDER=<ISOLATED_WEBVIEW2_PROFILE>`
- `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=<port>`

The verified target URL was `http://tauri.localhost/`. Exactly one DEV process
and one Tauri window were present before each journey; stale instances were
enumerated and terminated after they were found to have contaminated an early
save test. The user's MAIN installation was never used as a test target.

Reports were opened in a dedicated Edge session with a unique temporary
`--user-data-dir` and an explicit `file:///` URL. The user's Edge profile was not
used or driven.

## Evidence files

| File | Contents |
|---|---|
| `installer-identity.json` | exact source/installer/engine hashes, candidate identity, source-dirty status, toolchain and security status |
| `acceptance-results.json` | installed-app matrix: Save As/open/cancel, import wizard, stop/resume, restart, assistant context, PDF.js readiness, offline, upgrade, uninstall, regression, incidents and limitations |
| `source-provenance.md` | HEAD, changed-file hashes, untracked-evidence boundary and reproducibility limits |
| `security-packaging.md` | unsigned status, Defender observations, install/uninstall behaviour and distribution classification |

The authoritative narrative and handoff recommendation are in
`RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md`; the Icelandic drafter instructions
are in `TECHNICAL_DRAFTER_HANDOFF_IS.md`.

## Sanitization

No client drawing content, project metadata, client folder path, API key or
production database row is included. The acceptance project is synthetic and
built by the repository's production fixture builders. Local user paths are
replaced with `<ISOLATED_*>`/`<SYNTHETIC_FIXTURE>` placeholders.

## Verdict

**READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT**, limited to a policy-permitted,
unsigned local pilot. **NOT READY FOR GENERAL SIGNED DISTRIBUTION.** Uncertainties
and unverified items are listed in the acceptance report and are not hidden by
this verdict.
