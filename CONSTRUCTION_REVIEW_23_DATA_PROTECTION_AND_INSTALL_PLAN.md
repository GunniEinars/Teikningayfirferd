# CONSTRUCTION REVIEW-23 — installation, upgrade and user-data safety plan

Date: 2026-11-10.
Status: **plan only. Nothing was installed, upgraded, uninstalled or migrated in
CR23.**

## Installed identities and paths

| Distribution | Product | Identifier | App data | Engine data | Installation |
|---|---|---|---|---|---|
| MAIN release | `Teikningayfirferð` | `is.bimreview.teikningar` | `%LOCALAPPDATA%\Teikningayfirferd` | `...\engine\<project-id>` | release NSIS (`currentUser`) |
| DEV qualification | `Teikningayfirferð DEV` | `is.bimreview.teikningar.dev` | `%LOCALAPPDATA%\Teikningayfirferd-DEV` | `...-DEV\engine\<project-id>` | DEV NSIS |
| PILOT | `Teikningayfirferð PILOT` | `is.bimreview.teikningar.pilot` | `%LOCALAPPDATA%\Teikningayfirferd-PILOT` | `...-PILOT\engine\<project-id>` | PILOT NSIS |

The planned CR23 preflight used the PILOT identity. A future Engineering BETA
delivery must choose deliberately between a new PILOT build and a new BETA
identity/version. It must not silently upgrade MAIN.

Additional state:

- project registry and settings under the product app-data root;
- WebView2 profile under the product app-data root;
- generated reports under the path chosen by the user (never inside the engine
  data directory unless the user chooses it);
- source PDFs remain at the user-selected folder; the engine stores a verified
  source snapshot for analysis, not a replacement of the user's files.

## Current installed-data evidence (no mutation)

At the end of CR23:

- MAIN database timestamps are 2026-10-13 … 2026-11-06, older than the CR23
  session start (2026-11-10 09:06).
- DEV database timestamps are 2026-10-16 … 2026-10-19.
- The PILOT profile contains no SQLite database (clean first-run state).
- `dist/phase6c/release` last changed 2026-11-06; the PILOT handoff last
  changed 2026-11-08.
- No command in CR23 targeted any of these roots; all acceptance used
  `%TEMP%\kilo\cr23`.

This is evidence of non-mutation, not a cryptographic guarantee. The next
installer test must still run on a disposable profile.

## Schema and versioning

| Item | Current |
|---|---|
| Application version | 0.5.3 |
| Database schema | 18 (additive migrations only) |
| Contract version | 1.54.1 |
| Report version | 1.5.29 |
| Index rule version | 2.9.18 |
| Rule set | 3.11.0 |

Rules:

- A future schema is refused, never silently rewritten.
- A migrated database is not opened by an older application that cannot
  understand its schema.
- Installed data is never reset, reindexed or migrated during development.
- Historical revisions, findings, comparisons and accepted reviews are
  preserved across upgrades.

## Reversible test plan (authorization-gated)

Use a **disposable Windows user profile or VM**, never the live MAIN/PILOT
profile and never the technical drafter's production data.

### A. Clean installation

1. Confirm the target profile has no product app-data or install directory.
2. Install the signed/unsigned candidate (per policy) with network disabled.
3. Verify product name, identifier, version, executable and installed engine
   hashes against the build manifest.
4. Launch offline; verify the WebView2 runtime is bundled/available and no
   network request is attempted.
5. Create a project from a **copied** test drawing folder.
6. Run the full review; verify source hashing, OCR availability, V1/V2
   authorization, Results and coverage.
7. Record an accepted/rejected review decision; restart; verify persistence.
8. Generate management and detailed PDFs through the native Save As dialog.
9. Verify the assistant answers from persisted facts and never calls a provider.

### B. Upgrade from a copied older PILOT state

1. Copy an older PILOT app-data + engine data directory into the disposable
   profile's matching path.
2. Install the candidate over the copied installation.
3. Verify the pre-install hook removes only `$INSTDIR\engine` and that user data
   is untouched.
4. Verify schema migration (if any), project registry, run/pages, findings,
   comparisons, accepted reviews and notes.
5. Re-open a migrated project, generate reports and run the assistant.
6. Verify a downgrade is refused (`allowDowngrades=false`).

### C. Uninstall / reinstall / rollback

1. Uninstall the candidate; verify only application-owned install files are
   removed and user data remains.
2. Reinstall the previous approved PILOT installer on the copied state.
3. Verify it opens the migrated data or refuses truthfully if the schema is
   newer; never silently reset.
4. Reinstall the candidate and verify the prior state is still intact.
5. Keep a byte-level backup of the copied app-data and engine roots before each
   step.

### D. Failure/recovery

- Kill the frozen engine mid-run; restart; verify stopped/interrupted state,
  no duplicate findings, and a truthful resumable/refused message.
- Corrupt a copied database; verify a clean refusal without touching the
  original.
- Remove write access from a report destination; verify a truthful error and no
  partial success.
- Disconnect the network; verify the full offline review and assistant still
  work.

## Rollback

- Keep the previous approved PILOT installer and its manifest.
- Keep a copy of the pre-upgrade app-data/engine roots.
- If the candidate fails, uninstall it, restore the copied data, and reinstall
  the previous PILOT. Do not restore over MAIN.
- If a schema is newer than the previous app supports, restore the copied data
  rather than attempting a reverse migration.

## Destructive operations

Never run project removal, permanent deletion or orphan cleanup against
`%LOCALAPPDATA%\Teikningayfirferd` or the drafter's data. Those operations are
user-selected only and must be verified on disposable synthetic data.

## Verdict

The installation plan is reversible and preserves the existing products. It
has **not** been executed for the CR23 candidate because no isolated Windows
profile/VM is available and no installer build is authorized.
