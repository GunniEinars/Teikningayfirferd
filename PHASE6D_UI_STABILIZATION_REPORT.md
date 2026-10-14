# PHASE 6D — UI/UX STABILIZATION & NEW INSTALLED DEV RELEASE (0.5.13)

Scope: fix the reported "content clipped below the window, no way to scroll" defect
on the Verkefni page, audit the whole desktop UI for the same class of problem,
add regression coverage, and build + install + verify the next developer release.

Evidence classes: **PROVEN** (observed from code/runtime/artifacts),
**IMPLEMENTED** (production changes), **VERIFIED** (paths actually exercised),
**NOT VERIFIED**, **LIMITATIONS**.

---

## A. Root cause of the original scrolling defect (PROVEN)

The view host `<div>` created in `desktop/src/main.ts` between the topbar and the
page views was `display:block` (it only carried inline `flex:1; min-height:0;
position:relative`). Each page mounts its root with `class="content"`
(`flex:1; min-height:0; overflow:auto`), but those flex properties were **inert**
because the host was not a flex container and its children had no definite
height. The page content therefore grew to its natural height (measured
`scrollHeight ≈ 1681px`) inside a host of `clientHeight ≈ 662px`; the host's
`overflow:visible` let it spill and `.main { overflow:hidden }` clipped the lower
content with **no scroll container anywhere**.

Measured on the unmodified build at 1280×720 (dev harness):

```
.main    clientH 720  scrollH 1739  overflow hidden   <- clipped here
.view-host clientH 662 scrollH 1681 overflow visible
.content clientH 1681 scrollH 1681 overflow auto       <- grew to content, cannot scroll
```

## B. Exact files and layout rules corrected (IMPLEMENTED)

| File | Change |
|---|---|
| `desktop/src/main.ts` | View host now rendered as `h("div", { class: "view-host" })` (l.144). `applyRoute` resets the active view's `scrollTop` on entry (l.159-170). |
| `desktop/src/styles/layout.css` | New `.view-host { flex:1; min-height:0; min-width:0; position:relative; display:flex; flex-direction:column; overflow:hidden }`. `.main` and `.app-shell` height `100vh`→`100%`. `.review-layout` height `calc(100vh - var(--topbar-h) - 20px)`→`100%` (removes the topbar double-count). |
| `desktop/src/styles/components.css` | `.toasts` gains `max-height: calc(100vh - 36px); overflow-y:auto` so a burst of status/error messages can never be pushed off the top of the window. |
| `desktop/scripts/layout_contract_test.mjs` | New dependency-free static regression test (24 checks). |
| `desktop/scripts/layout_browser_check.mjs` | New rendered-geometry test (auto-discovers a Chromium; `--require` for strict CI). |
| `desktop/package.json` | Adds `test:layout` and `test:layout:browser` scripts. |

The fix is at the correct layer: the bounded host is what makes the existing
`.content` contract real, rather than patching one element with a one-off
scrollbar.

## C. Pages and dialogs inspected (VERIFIED)

- **Verkefni**: project list, selected-project details, long file/folder paths
  (wrapped, no horizontal page scroll), metadata, creation wizard modal, import
  modal, delete-confirmation dialog, cloud-authorization + consent callouts,
  Grunn/Heild selection, start/stop/resume buttons, analysis-progress card.
- **Niðurstöður**: results summary, filters, long findings table (scrolls inside
  `.table-wrap`, no page overflow), finding details, report-generation controls.
- **Teikningayfirferð**: 3-pane review workspace, drawing panes with internal
  PDF scroll, findings list scroll, review decision panel scroll, empties.
- **Stillingar** drawer: theme/language, engine paths, AI provider, and the whole
  scrollable drawer body.
- Modals (`.modal` capped to 88vh, `.modal-body` scrolls), toasts, and all nested
  scroll areas.

## D. Responsive / window-size results (VERIFIED)

Real Chromium rendered check (`test:layout:browser`), passing at **1920×1080,
1600×900, 1366×768, and 1180×720** (the configured `minWidth`/`minHeight`):
no page-level vertical or horizontal scroll, view host never overflows, every
overflowing page container is `overflow:auto` and reaches its bottom, and every
interactive control is in-view after scroll-into-view (13/27/44 controls per
page). Review columns at the minimum window: 240 / 304 / 320 px.
`minWidth 1180, minHeight 720` are logical pixels, so 100 %/125 %/150 % Windows
scaling does not reduce the CSS viewport below those values.

## E. Actual rendered GUI verification (VERIFIED — installed 0.5.13)

Native (non-admin) drive of the **installed** app: launch from the Start-menu
shortcut, `MoveWindow` to size, `SetWindowPos(TOPMOST)`, real
`mouse_event` wheel/click input, real screen capture
(`.kilo/evidence/native_gui_capture.ps1`). Screenshots under `.kilo/evidence/`:

| Evidence | Shows |
|---|---|
| `native-verkefni-top.png` | Installed Verkefni page, right panel with a live scrollbar |
| `native-verkefni-wheel-scroll.png` | **The previously-clipped Greining section + "Hefja greiningu"/"Halda greiningu áfram" buttons, reached by real mouse wheel** |
| `native-verkefni-bottom.png` | Analysis-progress panel at the bottom of the page |
| `native-verkefni-1180x720.png` | Minimum window size, full content reachable |
| `native-nidurstodur-top.png`, `native-nidurstodur-scrolled.png` | Niðurstöður top and scrolled |
| `native-review.png` | Teikningayfirferð 3-pane workspace |
| `native-settings.png` | Stillingar drawer |

Dev-harness geometry evidence: `.kilo/evidence/responsive-*.json`,
`verkefni-button-reachability.json`, `review-panel-reachability.json`,
`hscroll-1024x640.json`, `longpath-overflow.json`, `before-*`/`after-*` PNGs.

## F. Remaining limitations / untested conditions (LIMITATIONS / NOT VERIFIED)

1. Native automation covered page navigation, wheel scrolling and the drawer.
   Exhaustive per-control clicking of **every** dialog/field natively was not
   driven; those surfaces were verified in the rendered harness and by code
   inspection. Owner spot-check recommended.
2. At window widths well below the enforced 1180 px minimum (only reachable in a
   browser, not in the packaged app) the 3-pane review collapses the centre
   column; the packaged app cannot be resized that small.
3. Cosmetically, `.table-wrap`'s sticky header sticks to a wrapper that does not
   scroll vertically (pre-existing; not a clipping defect).
4. The installer remains unsigned (verify by SHA-256, §J).

## G. Regression results (VERIFIED)

| Suite | Result |
|---|---|
| TypeScript `tsc --noEmit` | exit 0 |
| `test:layout` (static contract) | **24/24 passed** |
| `test:layout:browser` (rendered) | **PASSED** at 4 sizes |
| Python `python -m pytest -q` | **751 passed, 6 skipped** |
| Rust `cargo test --features custom-protocol,installed` (gnu) | **59 lib + 3 integration = 62 passed, 0 failed** |
| Pester `release_publish.tests.ps1` | all recovery scenarios passed |
| Frontend production build | OK (inside Tauri build) |

## H. Independent adversarial review findings and dispositions

An independent agent reviewed `main.ts`, the four stylesheets, the three views,
`ui.ts`/`settings.ts`, and both new tests, and re-ran the checks.

- **Blocking defects: none.**
- Test false-confidence (tautological "reached bottom", no content wait, no
  overflow-type assertion, SKIP-as-success, weak path guard) → **fixed**: the
  browser check now waits for real content, asserts per-page minimum control
  counts, asserts overflowing containers are `overflow:auto`, asserts the view
  host never overflows, asserts the review layout fits its box, and supports
  `--require`; static test now pins the whole `#app`→`.app-shell`→`.main` chain.
- Toast stack could push older messages off-screen → **fixed** (`.toasts`
  max-height + scroll).
- Inaccurate `applyRoute` comment → **fixed**.
- Remaining non-blocking items are recorded as limitations (§F).

## I. New installed developer version (PROVEN)

Installed dev application version: **0.5.13** (was 0.5.12).

## J. New NSIS `.exe` installer (PROVEN)

```
Path : dist\phase6c\release\Teikningayfirferd-Setup-0.5.13-x64.exe
Size : 27,080,556 bytes
SHA-256 (installer) : 716F70A6DA9C8E6AF953DD9F431B617AC43C9B7E70A323AA06BD302683BF2039
SHA-256 (main exe)  : A0C46558E49512AB6148444F612398AEBAEBB2D75BE08072C3BDCD45B4411E61
SHA-256 (engine exe): 71CEAC1726F2CEBCF3190FF97539847BC0F34B5336CB4A65D9ACF1C75D48E62D
engine tree SHA-256 : 47d7d9d183f7661c6de0cc71c6631e58265460a6405556a28e234e400a135b34 (29 files)
Manifest            : dist\phase6c\release\build-manifest-0.5.13.json
```

Built with the existing GNU-only Tauri 2 toolchain; the Python/PyMuPDF engine
was re-frozen and staged, and the staged tree was asserted byte-identical to the
fresh freeze.

## K. Latest version genuinely installed (PROVEN)

- Installed silently (`/S`), normal user, no admin.
- ARP "Teikningayfirferð" version = **0.5.13**; install dir
  `%LOCALAPPDATA%\Teikningayfirferð`.
- Installed `Teikningayfirferd.exe` SHA == manifest main exe SHA.
- Installed `engine\bim_bridge.exe` SHA == manifest engine SHA; installed engine
  tree SHA == manifest engine tree SHA.
- Start-menu shortcut re-points to the new installed exe.
- **Original scrolling problem re-checked on the new installed version** — fixed
  (§E, `native-verkefni-wheel-scroll.png`).

## L. Existing DeepSeek API key still works without re-entry (PROVEN)

- User-level env var `DEEPSEEK_API_KEY` is present; credential precedence is
  **stored > environment > none**, so the installed app resolves it with no
  re-entry.
- The preserved DPAPI blob
  `%USERPROFILE%\.teikningayfirferd\credentials\deepseek_api_key.dpapi`
  (SHA-256 `00000000…0000`) is
  byte-identical after the upgrade.

## M. DEMO21 project and 116 source drawings preserved (PROVEN)

Byte-identical before and after install:

- Installed data root `%LOCALAPPDATA%\Teikningayfirferd\projects.json`
  SHA-256 `00000000…0000`.
- Installed data tree SHA-256 unchanged.
- Portable `%USERPROFILE%\.teikningayfirferd\projects.json` unchanged.
- Real drawings folder `Drawings (images and pdf)\Greiningarsýnishorn`:
  **116 files, 37,177,594 bytes**, tree SHA-256
  `0b4a2edcb04fc1c32255723c6a59df4d97ed2a531f2d2e1bf4ad55335c8976fe` — unchanged.
  No analysis was started; no source file was modified.

## N. Icelandic — næstu skref fyrir eigandann

1. Opnaðu **Teikningayfirferð** úr Start-valmyndinni (0.5.13 er þegar uppsett).
2. Á **Verkefni**: veldu DEMO21. Hægri hlið (verkskil og **Greining**) rúllar núna
   venjulega með músarhjóli, touchpad eða lyklaborði — allir hnappar
   ("Hefja greiningu", "Halda greiningu áfram", "Skoða niðurstöður", "Eyða
   verkefni" o.s.frv.) eru aðgengilegir.
3. Athugaðu að **Niðurstöður**, **Teikningayfirferð** og **Stillingar** opnist og
   rúlli eðlilega, líka þegar glugginn er minnkaður (lágmark 1180×720).
4. DeepSeek-lykillinn er óbreyttur — engin endurskráning þarf.
5. DEMO21 og allar 116 teikningarnar eru óbreyttar; byrjaðu rúlunargreininguna
   þegar þú ert reiðubúinn.

---

## Final classification

The reported clipping/scrolling defect is fixed and the main pages were verified
for the equivalent usability defect, on a freshly built and **installed** 0.5.13:

```
ACCEPTED — UI STABILIZED, NEW INSTALLED DEV RELEASE VERIFIED
```

Honest caveat: native automation drove page navigation, real mouse-wheel
scrolling and the settings drawer; the remaining exhaustive per-control dialog
click-through is a short manual owner spot-check (§F.1).
