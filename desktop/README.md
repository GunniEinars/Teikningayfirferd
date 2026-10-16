# Teikningayfirferð — Tauri 2 desktop shell (Phase 5A)

An Icelandic desktop application wrapped around the existing Python BIM drawing
analysis engine. It provides project registration, a findings dashboard driven
by the real Drawing Review / Evidence Locator contracts (v1.3.0), and a
side-by-side PDF review workspace with evidence overlays.

This is a **development-only** application. It is not packaged for distribution,
and it is built **exclusively** for the Windows GNU target
(`x86_64-pc-windows-gnu`). MSVC is not used anywhere.

---

## 1. Folder structure

```
desktop/
  package.json            Frontend deps + scripts (vite / tauri)
  vite.config.ts          Fixed dev port 1420, bundled PDF.js worker
  tsconfig.json           Strict TS config
  index.html              CSP + Icelandic boot splash
  scripts/make_icons.py   Generates the icon set from a drawn mark (Pillow)
  bridge/
    bim_bridge.py         Thin JSON adapter around the Python engine
  src/                    Frontend (vanilla TS, no framework)
    main.ts               Shell, sidebar, topbar, router, bootstrap
    i18n.ts               Centralised Icelandic dictionary (all UI strings)
    state.ts              Keyed pub/sub store + async actions
    api.ts                Typed wrappers over the Tauri command surface
    types.ts              Contract types (v1.3.0)
    format.ts             Icelandic number/date/byte formatting
    findings.ts           Filtering + derived statistics
    dom.ts                Tiny DOM helpers + inline icon set
    demo.ts               Dev-only sample data (browser inspection only)
    demo-data.json        Trimmed sample derived from a real engine run
    components/           ui.ts (badges/modal/toast), settings.ts (drawer)
    views/                verkefni.ts, nidurstodur.ts, teikningayfirferd.ts
    pdf/viewer.ts         PDF.js viewer + evidence overlay
    styles/               theme.css, layout.css, components.css, pdf.css
  src-tauri/              Rust shell (Windows GNU)
    Cargo.toml            tauri 2, tauri-plugin-dialog; crate-type = ["rlib"]
    build.rs              Exports BUILD_TARGET; stages icon to an ASCII path
    .cargo/config.toml    Pins GNU target, linker and an ASCII target dir
    tauri.conf.json       Window, CSP, bundle config (active = false)
    capabilities/         Narrow permission set (core + dialog:allow-open)
    src/
      lib.rs              Builder wiring + command registration + AppState
      commands.rs         Tauri command surface (validated inputs only)
      bridge.rs           Locates Python + bridge script, runs JSON commands
      registry.rs         Durable project registry (atomic JSON writes)
      settings.rs         Local settings (theme, Python/engine overrides)
      jobs.rs             Background "Grunngreining" pipeline runner
      error.rs            AppError -> Icelandic messages
  artifacts/screenshots/  Captured UI screenshots (light/dark, all pages)
```

The Python engine lives unchanged at `../bim_review_engine`. See §6.

---

## 2. Windows GNU toolchain

Verified environment:

| Component | Value |
| --- | --- |
| Rust | 1.97.1, default host `x86_64-pc-windows-gnu` |
| Linker/resource compiler | MinGW-w64 GCC 16.1.0 (`C:\msys64\mingw64\bin`) |
| WebView2 Runtime | Installed (Evergreen) |
| Tauri CLI | `cargo-tauri` 2.9.6 (also `@tauri-apps/cli` in devDeps) |
| Python | 3.12 with PyMuPDF 1.27.2.3 |

### Three GNU-specific issues that were solved

The project folder name contains Icelandic characters (`Yfirferð teikninga
númera sniða`). The GNU tools (`ld`, `windres`) receive paths through the ANSI
code page and cannot open non-ASCII paths, so they fail even when the files
exist. Three concrete fixes:

1. **ASCII build directory.** `src-tauri/.cargo/config.toml` pins
   `target-dir = "../../../../bim-target"` (resolves to
   `C:\Users\<user>\Build\bim-target`, pure ASCII) and sets
   `linker = "x86_64-w64-mingw32-gcc"`. This keeps every input the linker sees
   on an ASCII path.

2. **Icon staging (`build.rs`).** `windres` also has to read the icon referenced
   by the generated `.rc`. `build.rs` copies `icons/icon.ico` into the ASCII
   `OUT_DIR` and points `tauri_build::WindowsAttributes::window_icon_path` at the
   staged copy.

3. **No `cdylib`.** The default Tauri template emits `cdylib` + `staticlib` for
   mobile. On Windows GNU, the resulting DLL exceeds the linker's export-ordinal
   limit (`export ordinal too large`). This is a desktop-only app, so the crate
   is `crate-type = ["rlib"]`.

### WebView2Loader.dll handling

For the `gnu` target, `tauri-build` copies `WebView2Loader.dll` from the
`webview2-com-sys` build output into the target directory automatically. Verified
present next to the executable:

```
bim-target/x86_64-pc-windows-gnu/debug/
  bim-teikningar.exe
  WebView2Loader.dll   (160,880 bytes)
```

No manual DLL handling is required, and no administrator privileges are needed.

---

## 3. Building and running

The MinGW `bin` directory must be on `PATH`, and cargo must be run from a
directory where `src-tauri/.cargo/config.toml` is discovered (i.e. from
`desktop/src-tauri`, or by setting `CARGO_TARGET_DIR` + the linker env var as
shown below).

```powershell
# One-time frontend install
npm --prefix desktop install

# Dev (Vite dev server + Tauri window)
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cargo tauri dev            # run from desktop/ (uses beforeDevCommand)

# Production-shaped build without an installer (development exec)
npm --prefix desktop run build
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
$env:CARGO_TARGET_DIR = "C:\Users\<user>\Build\bim-target"
$env:CARGO_BUILD_TARGET = "x86_64-pc-windows-gnu"
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = "x86_64-w64-mingw32-gcc"
cargo build --manifest-path desktop/src-tauri/Cargo.toml
# executable: C:\Users\<user>\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe
```

`bundle.active` is `false`: this produces a working development executable, not
a company installer. `webviewInstallMode` is `skip` because the WebView2 runtime
is already present.

---

## 4. Icelandic localisation

Every user-facing string is defined in `src/i18n.ts` and accessed via `t()` /
`vocab()`. Components never hard-code UI text. This includes navigation, page
titles, buttons, filters, table headers, statuses, severity/confidence/category
vocabulary, empty states, dialogs, tooltips, accessibility labels and the
settings diagnostics.

- Engine vocabulary (review status, severity, confidence, category, location
  status, run status) is mapped to Icelandic in the dictionary.
- Icelandic characters (Á Ð É Í Ó Ú Ý Þ Æ Ö) render correctly; the window title
  and all UI text were verified in the running native application.
- Numbers/dates use Icelandic conventions (`1.234`, `9. okt. 2026 kl. 09:00`).

There is **no** DeepSeek cost, token or billing UI anywhere. Internal API limits
and authorisation live entirely in the Python engine and were not modified.

---

## 5. Data contracts and security

The shell consumes the engine's read-only contracts through
`bridge/bim_bridge.py`, which emits exactly one JSON object per invocation:

- `doctor`, `list-folder`, `runs`, `run-status`
- `review-contract` → Drawing Review contract v1.1.0
- `drawing-evidence` → Drawing Evidence Locator contract v1.1.0
- `review-history` → the append-only audit history for one finding
- `review-finding` / `review-visual-finding` → validated, audited review writes
- `resolve-file` → the engine's **Safe Project-File Resolver**
- `verify-root` → verifies a candidate relocation root by content hash
- `scan`, `pipeline` (extract/index/detect)
- `upgrade-database` → the explicit, separate write operation that migrates a
  historical (pre-v8) project database to the current schema

Read-only contract and dashboard commands (`runs`, `run-status`,
`review-contract`, `drawing-evidence`, `review-history`, plain `resolve-file`,
`verify-root`) open the database strictly read-only and **never migrate it**. A
historical project is read as-is: `review-contract` marks
`review_history.audit_events_available = false` and `review-history` returns an
explicit compatibility message rather than inventing a missing event record.
Migration happens only through an explicit write (`upgrade-database`, or the
ordinary analysis/write commands).

Security properties:

- The frontend cannot name a path to open. `read_source_pdf` resolves the
  `rel_path` through the engine resolver (project-root containment + SHA-256
  identity re-check) before reading any bytes.
- Path traversal and sibling-root escapes are rejected by the resolver
  (verified: `..\..\Windows\System32\...` returns `status: rejected`).
- Relinking only succeeds if every registered file's bytes still match
  (`verify-root`); otherwise nothing is changed.
- Tauri capabilities are narrowly scoped (`core:default` +
  `dialog:allow-open`); there is no shell/fs capability exposed to the frontend.
- Original PDFs are never modified or moved.

---

## 6. Analysis orchestration status

- **Grunngreining** — implemented and functional. `jobs.rs` runs the engine's
  supported pipeline (`resume` → `index` → `detect`) as child processes; progress
  is read from the engine's own persisted coverage counters (never invented);
  stop kills the current step and the run remains resumable.
- **Myndgreining** / **Ítarleg samanburðargreining** — presented but explicitly
  disabled, with an Icelandic explanation, because they require DeepSeek
  authorisation / a cross-drawing visual pass that is out of Phase 5A scope. No
  fake progress or pretend buttons exist.

The Python sidecar is not packaged in Phase 5A. The shell locates Python via
`BIM_PYTHON` / settings / `PATH`, and the bridge script via
`BIM_BRIDGE_SCRIPT` / the compile-time manifest path. This is the documented
development-time execution model.

---

## 7. Protected files

None of the following were modified: original engineering PDFs, historical
findings and review decisions, or any existing engine/agent definitions. New
desktop files live under `desktop/`.

---

## 8. Known gaps / next development checkpoint

1. **Python sidecar packaging.** Bundle a private Python runtime + engine so the
   app does not depend on a system Python (and remove the `%APPDATA%` sandbox
   caveat of Store Python for automated registry seeding).
2. **Review mutations.** `review-finding` exists in the engine CLI; a safe,
   tested mutation contract (with optimistic concurrency) should back the
   currently read-only review actions.
3. **Myndgreining + Ítarleg** execution once DeepSeek authorisation is in scope.
4. **Renderer polish.** Prefetch/keep-alive of PDF pages, and a fit recompute
   strategy tuned for very large sheets.
5. **Installer/distribution** is intentionally out of scope for Phase 5A.
