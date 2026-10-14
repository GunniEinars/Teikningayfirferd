# PHASE 6A — SELF-CONTAINED WINDOWS PILOT BUILD

**Status:** portable pilot package produced and exercised on this workstation.
**Live model calls in this phase:** 0 (all acceptance used synthetic drawings and the
deterministic pipeline; the visual provider was never invoked).
**Classification:** see §Final classification.

This report distinguishes **PROVEN** (observed directly from code/runtime/tests),
**IMPLEMENTED** (production changes made), **VERIFIED** (paths actually exercised),
**NOT VERIFIED** and **LIMITATIONS**. It is a builder's report, not independent
certification.

---

## Deliverables (A–K)

| | Deliverable | Location |
|---|---|---|
| A | Portable ZIP + executable | `dist/phase6a/Teikningayfirferd-portable-phase6a.zip` |
| B | Runtime dependency inventory | §Checkpoint A |
| C | Python/PyMuPDF packaging evidence | §Checkpoint B |
| D | Elimination of development-machine paths | §Checkpoint C |
| E | First-launch / restricted-user results | §Checkpoint E |
| F | Offline end-to-end project workflow | §Checkpoint G |
| G | Native PDF-report save-dialog acceptance | §Checkpoint G |
| H | Security and engineering-review safeguards | §Checkpoint F |
| I | Test and adversarial review results | §Checkpoint I |
| J | Exact remaining blockers | §Remaining gaps |
| K | Recommendation for supervised employee testing | §Final classification |

### A — Artifact facts

| Item | Value |
|---|---|
| ZIP | `dist/phase6a/Teikningayfirferd-portable-phase6a.zip` |
| ZIP size | 33,945,437 bytes (32.4 MB) |
| ZIP SHA-256 | `aa58054fc5d309dfb982949baab85683c9c319c3226d7e9c9ba6b4f45a63d2dc` |
| Entries | 34 |
| `Teikningayfirferd.exe` | 7,342,592 bytes · `3c9f3e12eb684db02fdf5ea1ae04c48807eefaf8a24fd8252a0cd27455451a35` |
| `WebView2Loader.dll` | 160,880 bytes · `86545b66cdb0603bc26b626fb9ad610cb6e71f28d468f5ea66df23b03dda96d5` |
| `engine/bim_bridge.exe` | 3,937,729 bytes · `f9a8cd9b516bb3f3cfb2907c33c7be903774d68f23696c01be26612cded9f12f` |
| Bundled engine | 58.6 MB (`engine/_internal` + launcher) |
| Whole package | 65.7 MB, 34 files |

Extracted layout:

```
Teikningayfirferd\
  Teikningayfirferd.exe        (Tauri 2, x86_64-pc-windows-gnu, embedded íslenzkt UI)
  WebView2Loader.dll
  engine\
    bim_bridge.exe             (frozen Python engine launcher)
    _internal\                 (private CPython 3.12 + PyMuPDF + sqlite3 + TLS)
  FYRSTU-SKREF.txt             (íslenzk fyrstu-skref)
  Upplysingar.txt              (forsendur, slóðir, leyfi)
  SHA256SUMS.txt               (33 færslur)
```

Evidence bundle: `dist/phase6a/evidence/` (`engine-e2e-acceptance.json`,
`engine-report.pdf`, `gui-report.pdf`, `gui-diagnostics.json`).

---

## Checkpoint A — PROVEN runtime dependency inventory

Traced startup → window → Rust command → Python bridge → engine import →
PyMuPDF → SQLite → PDF.js/WebView2 → export:

| Layer | Real dependency | Dev-machine assumptions found | Resolution |
|---|---|---|---|
| Window | Tauri 2 (WebView2 Evergreen) | none | `WebView2Loader.dll` next to exe; runtime detected at startup |
| Rust | GNU-built exe, system DLLs only + `WebView2Loader.dll` | none | verified via `objdump -p` |
| Bridge launcher | Python interpreter + `bridge/bim_bridge.py` | `bridge.rs` used `env!("CARGO_MANIFEST_DIR")/../bridge/bim_bridge.py`; interpreter from PATH/`%LOCALAPPDATA%` | **replaced** by bundled `engine/bim_bridge.exe` resolution |
| Engine import | `bim_engine` package | `bim_bridge._engine_dir()` used `parents[2]/bim_review_engine` | **frozen-aware**; bundle path reported |
| Native | PyMuPDF 1.27.2.3 (`_mupdf.pyd` + `mupdfcpp64.dll`), stdlib `sqlite3`, `urllib` for DeepSeek | site-packages on developer machine | **bundled** |
| Storage | SQLite `bim_review.sqlite3` per project | compile-time `CARGO_MANIFEST_DIR/../../bim_review_engine/data` in `default_engine_data_dir()` | **replaced** with runtime per-user root |
| PDF viewer | `pdfjs-dist` bundled by Vite (worker asset) | none | embedded in exe via `custom-protocol` |
| Credentials | DPAPI blob under `%USERPROFILE%\.teikningayfirferd\credentials` | none | unchanged |
| Export | engine `report_pdf.build_review_report_pdf` via `review-report` | none | unchanged |

Confirmed by inspecting the frozen bundle: `import fitz` pulls **no** numpy/PIL/lxml/
cryptography/pdfminer (measured); the only third-party runtime is PyMuPDF.

---

## Checkpoint B — IMPLEMENTED Python packaging (PyInstaller onedir)

* Tool: PyInstaller 6.22.3, `--onedir`, entry `desktop/bridge/bim_bridge.py`,
  `--collect-submodules bim_engine --collect-binaries pymupdf --hidden-import fitz
  --hidden-import pymupdf`, heavy optional libs excluded.
* Result size 58.6 MB; contains CPython 3.12.10 (`python312.dll`), PyMuPDF 1.27.2.3
  (`_mupdf.pyd`, `mupdfcpp64.dll`), `sqlite3.dll`, `libssl-3`/`libcrypto-3`
  (needed for the DeepSeek HTTPS path), `VCRUNTIME140`.
* **No separately installed Python, no pip, no repository at runtime.**
* `doctor` from the extracted package: `frozen=true, engine_importable=true,
  pymupdf_version=1.27.2.3`.
* No hard-coded user-specific directory: the launcher resolves relative to
  `current_exe()`.
* User-selected project paths are passed as **argv/data** to the engine; no shell is
  ever used (`Command::new(...).args(...)`).

**Licensing (redistribution check).** Python 3.12 (PSF License); **PyMuPDF is
AGPL-3.0 or commercial** — redistribution obligations apply and are recorded in
`Upplysingar.txt`; PyInstaller (GPL-2.0 with the bootloader exception); Tauri 2,
`tauri-plugin-dialog`, Rust std (MIT/Apache-2.0); pdf.js (Apache-2.0). No new network
code or package was fetched; the bundle uses the developer machine's existing PyMuPDF.

---

## Checkpoint C — IMPLEMENTED portable path resolution

* **Resources vs per-user data separated.** The engine lives in the (read-only) app
  folder `<exe>\engine\`; all mutable state lives under the per-user root
  `%USERPROFILE%\.teikningayfirferd\` (`projects.json`, `settings.json`,
  `credentials\deepseek_api_key.dpapi`, `engine\<prj>\bim_review.sqlite3`).
* **No DB/credential in the resource directory** (verified: the ZIP leak scan found no
  `*.dpapi`, `*.sqlite3`, `settings.json`, `projects.json`, `*.pdf`).
* **DPAPI per-user protection preserved** (`credentials.rs` unchanged; user-scope
  `CryptProtectData`, app entropy).
* **Per-user isolation preserved** — paths derive from `%USERPROFILE%`; a second
  Windows account does not see another account's data.
* **Historical databases are still never migrated by a read** — the read-only open
  (`_open_ro`, `mode=ro`, `query_only`) is unchanged.
* **Source-file integrity protections preserved** — the Safe Project-File Resolver and
  SHA-256 identity re-check are unchanged; verified end-to-end (source PDF SHA-256 did
  not change).
* `default_engine_data_dir()` no longer emits the compile-time dev path; the only
  remaining compile-time string is the `resolve_script()` **development fallback**, used
  solely when no bundle is present.

---

## Checkpoint D — PROVEN Windows GNU distribution

* `diagnostics` reports `build_target = x86_64-pc-windows-gnu`, `is_windows_gnu = true`.
* `WebView2Loader.dll` present (160,880 bytes); no MSVC anywhere.
* Icelandic UI, PDF.js viewer, Rust/Python bridge architecture preserved.
* Portable ZIP produced; **no administrator installation**, no installer/updater.
* **WebView2 diagnostic IMPLEMENTED** (`runtime_guard` in `lib.rs`): registry
  (`advapi32!RegGetValueW`, per-user + per-machine 32/64-bit views **and** a filesystem
  scan of `Microsoft\EdgeWebView\Application\*\msedgewebview2.exe`) plus a native
  Icelandic `MessageBoxW` and a non-zero exit instead of a silent failure.
* The `run()` error path and the app-data resolution path now also surface an Icelandic
  message box instead of `panic`-aborting with no console output (adversarial finding F1,
  fixed).

---

## Checkpoint E — VERIFIED first-launch experience (via real GUI)

Driven against the packaged layout using the WebView2 DevTools protocol (a debug build,
sharing the exact resolution code), with **isolated per-user roots** so no developer data
was touched:

1. Window opened with the Icelandic shell (title `Teikningayfirferð`).
2. `Stillingar` → entered a synthetic key → **saved** (toast `API-lykill vistaður.`),
   stored as a 262-byte DPAPI blob; `settings.json` contains **no** key; no plaintext
   anywhere under the app data root.
3. A stored key **takes precedence** over `DEEPSEEK_API_KEY` (`Uppruni lykils` changed to
   `Vistaður (örugg geymsla)`).
4. Diagnostics showed the bundled engine (`Python` = `<app>\engine\bim_bridge.exe`,
   `Vél innlesanleg` = `Í lagi`, `PyMuPDF 1.27.2.3`).
5. A project was created through the app; **Grunngreining** ran through the bundled engine
   (`Greiningu lokið.`, `5 / 5 síður`, `YFIRFERÐ 100%`).
6. Findings appeared (`Ákvörðunarbundnar: 2`), were reviewed (`Yfirferð vistuð.`), and the
   decision persisted (separate-process read-back: `review_status=accepted`,
   `reviewed_by=DEMO\user`, 1 audit event).
7. A PDF report was generated through the native save dialog.

**NOT VERIFIED:** the native `Nýtt verkefni` folder picker (a Windows shell dialog) was
not automated on this headless run; project creation was exercised via the app's
`Flytja inn greiningu` workflow instead. Credential authorization remains separate from
cloud-transmission consent (unchanged `set_cloud_authorization`).

---

## Checkpoint F — PROVEN human-review safeguards (no change required)

The safeguard is already present and was confirmed in the running UI and the exported
report:

* Review pane (Icelandic): *„Þetta er mögulegt misræmi skráð af greiningarvél. Það er ekki
  staðfest villa fyrr en sérfræðingur hefur yfirfarið það."*
* Results view: *„Myndrænar athugasemdir eru vélrænar ályktanir, ekki staðfesting
  sérfræðings. Ekkert er merkt sem staðfest villa."*
* Report limitations block: *„Gervigreindarniðurstöður eru tillögur … aðeins staðfestar
  mótsagnir eftir mannlega yfirferð"*, *„…ekki óháð endurskoðun teikninganna."*, and a
  disclaimer that the report is *„ekki formleg verkfræðileg samþykkt, vottun eða
  hönnunaryfirlýsing."*

No presentation correction was needed, so **no UI/report change was made** (scope
discipline). The Phase 5J.1 comparison limitations (model-derived comparison evidence;
unsupported-consistency not machine-caught) remain open and are not presented as
independently verified correctness.

---

## Checkpoint G — VERIFIED acceptance (this machine)

| Acceptance item | Result |
|---|---|
| Launch from an extracted ZIP directory | **VERIFIED** — extracted to an ASCII path, launched, WebView2 window rendered |
| Launch without the original source tree | **VERIFIED** — engine env overrides stripped; no repo on the engine path |
| Packaged Python engine starts | **VERIFIED** — `doctor` `frozen=true` from the extracted package |
| PyMuPDF loads | **VERIFIED** — `pymupdf_version = 1.27.2.3` |
| Open synthetic PDFs (viewer) | **VERIFIED (indirect)** — review panes loaded; source resolution used the engine resolver |
| Offline synthetic analysis | **VERIFIED** — engine CLI and GUI both produced the expected 2 findings |
| Persist and reopen findings | **VERIFIED** — `review-contract` read-back in a fresh process |
| Human review + history after restart | **VERIFIED** — review persisted; `review-history` returned 1 event in a fresh process |
| Real PDF review report | **VERIFIED** — 7 pages, Icelandic text, drawing evidence, page numbers on all pages |
| Page numbers / Icelandic / evidence | **VERIFIED** — `Síða X af 7`, `YFIRFERÐARSKÝRSLA`, `99999-TC-902-20000-*` |
| Stop / resume | **NOT VERIFIED via GUI** (deterministic run completes too fast); engine resumability covered by the existing Python suite |
| API keys not exposed | **VERIFIED** — no plaintext key on disk; key only in DPAPI + child env |
| Does not mutate source PDFs | **VERIFIED** — source SHA-256 unchanged after the whole workflow |
| Historical DB read-only guarantees | **PRESERVED** (code unchanged); not re-exercised in 6A |
| Native Windows save dialog | **VERIFIED** — driven via Win32 dialog messaging (File-name edit id 1001 + `WM_COMMAND` IDOK); report written |

---

## Checkpoint H — PROVEN package integrity

* ZIP verified against the intended inventory: only `Teikningayfirferd.exe`,
  `WebView2Loader.dll`, `engine\*`, and the three text files. **34 entries.**
* `SHA256SUMS.txt` (33 entries) re-verified after extraction: **0 mismatches**.
* Excluded and confirmed absent: API keys, DPAPI files, confidential drawings, real
  project databases, historical live-provider responses, development snapshots, and
  developer-local paths in user-facing reports.

---

## Checkpoint I — Test and adversarial review results

| Check | Result |
|---|---|
| Python engine suite | **708 passed, 3 skipped** (184 s) |
| Bridge byte-compile | `py_compile` OK |
| Rust suite (`cargo test --features custom-protocol`) | **38 passed, 0 failed** |
| Rust release build (`x86_64-pc-windows-gnu`, `custom-protocol`) | OK |
| TypeScript (`tsc --noEmit`) | exit 0 |
| Packaged engine E2E | `frozen=true`, PyMuPDF ok, 2 findings, 7-page report |

**Adversarial review** (focused, read-only, via a separate reviewer): verdict **NO
BLOCKER**. Areas confirmed correct: frozen `_engine_dir` (no dev path trusted, ambient
`BIM_ENGINE_DIR` ignored when frozen), frozen launcher (absolute, no shell, key only in
child env, no `-X`/script args), `default_engine_data_dir` (no `CARGO_MANIFEST_DIR`),
`runtime_guard` FFI/pointer handling (registry probe empirically returns the installed
WebView2 version), and no weakening of DPAPI/read-only-DB behaviour.

Fixes applied in response:
* **F1 (MEDIUM, fixed):** `setup()` used `app_data_dir().expect(...)`; with
  `panic = "abort"` and no console that aborts silently. Replaced with an Icelandic
  message box via `runtime_guard::fatal`.
* **F2 (LOW, fixed):** the shipped bundle now wins over `BIM_BRIDGE_EXE`, so an ambient
  environment variable cannot redirect a packaged build.

Documented, not changed (LOW/NOTE): **F3** the `resolve_script()` dev fallback string is
reachable only if the bundle is missing; **F4** the `BIM_TEST_VISUAL_*` scripted-provider
hook remains env-gated, fails closed, and is the documented offline acceptance mechanism.

---

## Remaining gaps (J) — exact, not substituted

1. **Second-computer / non-administrator acceptance: NOT VERIFIED.** No second Windows
   machine was available. This was **not** replaced by a build success; the single-machine
   result stands alone.
2. **Native "Nýtt verkefni" folder picker: not automated.** The import workflow was used.
   The picker is a standard OS component from `tauri-plugin-dialog`.
3. **GUI stop/resume: not exercised** (the synthetic deterministic run finishes before a
   stop can be issued). Engine-level resumability is unchanged and covered by the suite.
4. **WebView2-missing diagnostic: IMPLEMENTED, not runtime-triggered** (WebView2 is present
   on this machine, so the negative branch was reviewed, not observed).
5. **PyMuPDF AGPL redistribution obligations** must be resolved before broader sharing
   (commercial licence or AGPL compliance). Recorded in `Upplysingar.txt`.
6. The bundled engine is the developer-machine PyMuPDF 1.27.2.3 build; a rebuild on a
   clean toolchain image is recommended before any wider distribution.

---

## Final classification

```
PHASE 6A PARTIAL — SPECIFIC PORTABILITY OR ACCEPTANCE GAPS
```

The portable package itself **works**: it launches from an extracted ZIP with no Python,
no PyMuPDF, no repository and no developer paths, resolves the bundled frozen engine
through a trusted absolute path, protects credentials with per-user DPAPI, runs the
deterministic analysis end-to-end, persists and re-reads findings and review history,
generates a real Icelandic PDF report through the native save dialog, never mutates source
drawings, and carries the human-review safeguards. All automated checks pass and the
focused adversarial review found no blocker.

It is classified **PARTIAL** rather than **ACCEPTED** because a required acceptance item —
**testing on a second, independent Windows computer (ideally a non-administrator
account)** — was **NOT VERIFIED**, and the native folder-picker and GUI stop/resume paths
were not exercised. Per the mission, second-computer acceptance must not be substituted by
a build success.

**Recommendation (K).** Proceed to **supervised employee testing on one additional
non-administrator Windows computer** using the ZIP in `dist/phase6a/`, following
`FYRSTU-SKREF.txt`. Confirm: the window opens (or the WebView2 diagnostic appears), the
bundled engine resolves, a synthetic or non-confidential project analyzes, and the report
saves via the native dialog. Resolve the PyMuPDF AGPL question before any wider
distribution. Do **not** begin company-wide deployment.

No company-wide deployment, installer, updater or automatic distribution was performed or
configured. Work stops here.
