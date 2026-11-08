# PILOT-6 — Isolation verification

**Date:** 2026-11-08
**Status:** Implemented in source, built locally, installed side-by-side and verified
**Scope:** The isolated technical-drafter PILOT identity only
**Not:** a general production release, a signed distribution, or a claim about the
0.9.5 MAIN release

## 1. Identifiers and directories

| Property | MAIN 0.9.5 | DEV qualification | PILOT |
|---|---|---|---|
| Product name | Teikningayfirferð | Teikningayfirferð DEV | Teikningayfirferð PILOT |
| Application identifier | `is.bimreview.teikningar` | `is.bimreview.teikningar.dev` | `is.bimreview.teikningar.pilot` |
| Executable | `Teikningayfirferd.exe` | `TeikningayfirferdDEV.exe` | `TeikningayfirferdPILOT.exe` |
| Install directory | `%LOCALAPPDATA%\Teikningayfirferð` | `%LOCALAPPDATA%\Teikningayfirferð DEV` | `%LOCALAPPDATA%\Teikningayfirferð PILOT` |
| Data root | `%LOCALAPPDATA%\Teikningayfirferd` | `%LOCALAPPDATA%\Teikningayfirferd-DEV` | `%LOCALAPPDATA%\Teikningayfirferd-PILOT` |
| WebView2 profile | `%LOCALAPPDATA%\is.bimreview.teikningar` | `%LOCALAPPDATA%\is.bimreview.teikningar.dev` | `%LOCALAPPDATA%\is.bimreview.teikningar.pilot` |
| Start menu folder | Teikningayfirferð | Teikningayfirferð DEV | Teikningayfirferð PILOT |
| Uninstall key | `…\Uninstall\Teikningayfirferð` | `…\Uninstall\Teikningayfirferð DEV` | `…\Uninstall\Teikningayfirferð PILOT` |

The pilot installer filename is
`Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe`.
A distinct filename is **not** treated as sufficient isolation: the product name,
Tauri identifier, executable name, install directory, data root, WebView2 profile,
start menu folder and uninstall registration are all distinct, and the packaging
gate refuses any collision with the release or DEV identity.

## 2. Build-time identity gate

`desktop/packaging/qualification.ps1 → Assert-PilotInstallationIsolation` refuses a
pilot build when:

- the pilot product name is empty or equals the release/DEV product name;
- the pilot identifier is empty or equals the release/DEV identifier;
- `pilot-qualification` is missing, `installed` is missing, or
  `dev-qualification` is also enabled;
- `allowDowngrades` is not `false`;
- `nsis` is not the bundle target, the install mode is not `currentUser`, or the
  start-menu folder is empty/equal to the release or DEV folder;
- the pilot executable name is empty/equal to the release or DEV executable name;
- the pilot installer config is missing.

`Resolve-BuildChannel -Channel pilot` writes only to `dist\pilot\<pilot-id>\`,
never to `dist\phase6c` (the release namespace). A duplicate pilot id fails closed
and is never overwritten. The pilot channel requires a clean source tree; only the
DEV qualification channel may build from a dirty tree.

`paths.rs` embeds `installed-pilot` at compile time from the
`pilot-qualification` feature. `check_distribution_matches_identifier` fails
closed if the pilot binary is run under the release or DEV identifier. The
portable/source build is unaffected.

## 3. Runtime data isolation

Verified in the installed pilot (`diagnostics` and `app_info`):

- `distribution = installed-pilot`
- `installed_pilot = true`, `installed = false`, `installed_dev = false`
- `app_data_dir = %LOCALAPPDATA%\Teikningayfirferd-PILOT`
- `engine_data_root = %LOCALAPPDATA%\Teikningayfirferd-PILOT\engine`
- WebView2 created `%LOCALAPPDATA%\is.bimreview.teikningar.pilot\EBWebView`
- The genuine pilot root contained no qualification sidecar after the real
  session; synthetic acceptance data was written only to an isolated
  `%TEMP%` app/engine root.

Pilot-specific safeguards:

- V2 live consent is refused in the pilot distribution; the pilot uses the
  local deterministic/offline runtime.
- The V2 DEV controls are hidden in the pilot (`v2_dev_available = false`).
- The pilot V2 runtime is confined to the pilot root, and the release, DEV and
  portable roots are protected.
- The DEV-only dimension inspector is refused in the pilot.

## 4. MAIN non-modification proof

Content hashes were taken before installation, after installation and after
uninstall. Timestamps were not used as evidence.

| Tree | Before | After install | After uninstall |
|---|---|---|---|
| MAIN install (`%LOCALAPPDATA%\Teikningayfirferð`) | `478CF4F6…7812E2` (131 files) | identical | identical |
| MAIN data (`%LOCALAPPDATA%\Teikningayfirferd`) | `8037E388…2810E6` (2,855 files) | identical | identical |
| MAIN WebView2 (`%LOCALAPPDATA%\is.bimreview.teikningar`) | `9112F48E…280AC` (815 files) | identical | identical |

Key file hashes were also unchanged: `projects.json`, `settings.json`,
`pending-deletions.json`, `Teikningayfirferd.exe` and MAIN `uninstall.exe`.

The complete machine-readable records are in
`snapshots/pilot_6/evidence/main-before.json`,
`main-after-install.json` and `main-after-uninstall.json`, with a summary in
`isolation.json`.

## 5. Side-by-side install / uninstall / reinstall

1. Pilot installed silently with the normal per-user NSIS path (`/S`), exit 0.
2. MAIN's install directory, data root, WebView2 profile and uninstall
   registration were unchanged.
3. The pilot registered `Teikningayfirferð PILOT 0.5.3` separately; MAIN remained
   registered as `Teikningayfirferð 0.9.5`.
4. Pilot uninstall (`/S`) exit 0: the pilot install directory and uninstall
   registration were removed; the pilot data root was preserved; MAIN's trees
   remained byte-identical.
5. Pilot reinstall used the same installer hash; the pilot data root still
   contained the three registered projects, including the review decision
   persisted in the pilot database.
6. MAIN was not uninstalled at any point.

MAIN usability was additionally checked by launching the unchanged MAIN
executable against **isolated** `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` /
`WEBVIEW2_USER_DATA_FOLDER` roots under `%TEMP%`. It opened its normal
`Teikningayfirferð — Yfirferð teikninga` window and responded. A live launch
against the real MAIN data root was deliberately not performed, because that
would write to production state; the byte-identical content hashes are the
stronger non-modification proof.

## 6. Post-acceptance clean state

After the acceptance evidence was captured, the pilot's own data root was cleared
of the copied acceptance projects and engine data. The installed pilot was
launched again and showed `Engin verkefni ennþá`, the PILOT identity and an empty
data root. MAIN remained installed and unchanged. The acceptance data is retained
only as hash/count evidence in `snapshots/pilot_6/evidence/`; no client drawing
database is kept in the pilot data root.

## 7. PILOT-6H recheck

The unchanged installer was installed again in this session to reproduce the
fresh-V2 and Q4 evidence. The artifact hash remained
`A77086FFACF7555DBD09AF5D2FFBDD39A7752E48D3A5F8FF17E7A1CF429860B5`; the
installed executable remained `8907002F…6580C89`; the frozen engine remained
`A299EED5…2B2E7` with 129 files, the qualification asset and the OCR marker.

The pilot was exercised with isolated app/engine roots and a disposable project
under its own data root. MAIN's install, data and WebView2 trees and its key
files were identical before and after. The disposable project data was removed,
the pilot was launched once against its real root, it showed
`Engin verkefni ennþá` with `installed-pilot`, and no genuine qualification
sidecar exists. Synthetic records remain excluded from human totals.

See `snapshots/pilot_6h/evidence/isolation.json`.

## 8. Verdict

**PASS — safe side-by-side installation is proven.** The pilot uses an
independently scoped installation, data, cache/log, WebView2, executable and
uninstall identity. MAIN 0.9.5 and its user data were not modified.
