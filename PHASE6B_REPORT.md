# PHASE 6B — INDEPENDENT WINDOWS PILOT ACCEPTANCE

**Status:** package re-frozen and verified; **independent-machine acceptance NOT PERFORMED.**
**Live model calls in this phase:** 0 (no DeepSeek call was authorized or made).
**Classification:** see §Final classification below.

This report distinguishes **PROVEN** (observed directly from the artifact/code/runtime this
session), **IMPLEMENTED** (production changes made), **VERIFIED** (paths actually exercised),
**NOT VERIFIED** and **LIMITATIONS**. It is not an independent certification.

> **Core finding.** Phase 6B's mission is to close the acceptance gap left open by 6A by
> testing the portable package on a **second, independent Windows PC with a standard
> non-administrator account and no Python/Rust/Node.js/repository**. No such machine (and no
> documented evidence from a person who tested on one) was available to this session. Per the
> mission, that checkpoint is marked **NOT VERIFIED** and the phase stops. A fresh folder, an
> isolated per-user root, or a fresh process **on the developer workstation** is explicitly
> **not** treated as equivalent, and no such substitute is presented as acceptance here.

---

## CHECKPOINT A — PACKAGE FROZEN AND VERIFIED (PROVEN)

The original Phase 6A artifact was **not modified, rebuilt or overwritten**. It was hashed and
extracted read-only for manifest verification.

| Item | Value (independently re-computed this session) |
|---|---|
| ZIP | `dist/phase6a/Teikningayfirferd-portable-phase6a.zip` |
| ZIP size | 33,945,437 bytes (32.4 MB) |
| **ZIP SHA-256** | `aa58054fc5d309dfb982949baab85683c9c319c3226d7e9c9ba6b4f45a63d2dc` — **matches the frozen 6A record** |
| `Teikningayfirferd.exe` | 7,342,592 bytes · `3c9f3e12eb684db02fdf5ea1ae04c48807eefaf8a24fd8252a0cd27455451a35` |
| `WebView2Loader.dll` | 160,880 bytes · `86545b66cdb0603bc26b626fb9ad610cb6e71f28d468f5ea66df23b03dda96d5` |
| `engine/bim_bridge.exe` | 3,937,729 bytes · `f9a8cd9b516bb3f3cfb2907c33c7be903774d68f23696c01be26612cded9f12f` |
| Package manifest | `SHA256SUMS.txt`, **33 entries** — all 33 re-verified after extraction: **0 mismatches** |
| Extracted file count | **34** files (matches the 6A record) |
| Main exe architecture | PE machine `0x8664` → **x86_64** (matches `x86_64-pc-windows-gnu`) |
| Bundled engine interpreter | CPython **3.12.10** (`engine/_internal/python312.dll`) |
| Bundled PyMuPDF | **1.27.2.3** (`pymupdf/_mupdf.pyd`, `pymupdf/mupdfcpp64.dll`; doctor evidence in `dist/phase6a/evidence/`) |
| Required Windows architecture | Windows 10/11, **64-bit (x86_64)** |
| WebView2 requirement | **Microsoft Edge WebView2 Runtime (Evergreen)**; missing-runtime → native Icelandic message box + non-zero exit |
| Expected per-user data locations | `%USERPROFILE%\.teikningayfirferd\` → `settings.json`, `projects.json`, `credentials\deepseek_api_key.dpapi`, `engine\<prj>\bim_review.sqlite3` |
| Confidential content in package | **None.** Leak scan of the extracted tree found **no** `*.dpapi`, `*.sqlite3`, `settings.json`, `projects.json`, `*.pdf`, or credentials |

**License / redistribution review status (flagged, not resolved).** The bundle redistributes
**PyMuPDF (AGPL-3.0 or commercial)** — recorded in `Upplysingar.txt`. The AGPL redistribution
question is **flagged for the appropriate organizational/legal review** and is a precondition
for any sharing beyond the bounded internal pilot. Other components: Python 3.12 (PSF),
PyInstaller (GPL-2.0 + bootloader exception), Tauri 2 / `tauri-plugin-dialog` (MIT/Apache-2.0),
pdf.js (Apache-2.0), WebView2Loader.dll (Microsoft SDK). No new network code or package was
fetched.

**LIMITATION.** The bundled engine is the developer-machine PyMuPDF 1.27.2.3 build (a 6A
limitation, unchanged); a rebuild on a clean toolchain image is recommended before wider
distribution.

---

## CHECKPOINT B — INDEPENDENT MACHINE TEST (NOT VERIFIED)

| Requirement | Status |
|---|---|
| A second, separate Windows PC | **NOT AVAILABLE** to this session |
| Non-administrator account on that PC | **NOT AVAILABLE** |
| Machine with no installed Python / Rust / Node.js / development repository | **NOT AVAILABLE** |
| Documented evidence supplied by the person performing the test | **NOT SUPPLIED** |
| Independent extraction → SHA-256 integrity check → startup | **NOT VERIFIED** |
| Independent bundled-engine launch + PyMuPDF load | **NOT VERIFIED** |
| Independent Icelandic UI / error-message check | **NOT VERIFIED** |
| Independent no-administrator-privilege check | **NOT VERIFIED** |
| Independent no-developer-path-dependency check | **NOT VERIFIED** |

**Environment reachable from this session (for the record only — this is the developer
workstation, not the independent machine):**

* OS: **Microsoft Windows 11 Enterprise**, version **10.0.26200**, **AMD64**.
* Current interactive account: `demo\user`, **not** in the local Administrators role
  (`IsInRole(Administrator) = False`). This is a *non-administrator* account, but it is on the
  developer machine, which **does** carry the development toolchain — so it satisfies neither
  the "separate PC" nor the "no dev tools" condition.
* Reachable storage is the local `C:` volume plus a corporate file share and a
  mapped document-management drive. None is an independent test PC that GUI
  acceptance could be driven on.

Per the mission, this checkpoint is **NOT VERIFIED**. The remaining on-machine checkpoints
(C, D) cannot therefore be recorded as independent acceptance.

---

## CHECKPOINT C — REAL GUI ACCEPTANCE (NOT VERIFIED on an independent machine)

The end-to-end GUI workflow (native folder picker → new project → metadata → local analysis →
offline simulated visual workflow → findings/evidence → human review → restart/history →
stop/resume → PDF save → report inspection; source-PDF hash before/after) **was not exercised on
an independent Windows PC** in this phase.

For traceability only, the **6A** self-test (same workstation) reported VERIFIED: Icelandic
shell, project analysis via the bundled engine, 2 findings, persisted review with audit history
across a fresh process, and a real 7-page Icelandic PDF report saved through the native dialog
(source-PDF SHA-256 unchanged). Those are **6A results on the developer workstation** and are
**not** substituted here as 6B independent acceptance. The 6A gaps (native `Nýtt verkefni`
folder picker not automated; GUI stop/resume not exercised; WebView2-missing branch not
runtime-triggered) remain open.

---

## CHECKPOINT D — SECURITY AND FIRST-LAUNCH CHECKS

**Code/package-level evidence (PROVEN by this session's inspection) — NOT a substitute for
first-launch behavior on the independent account:**

| Check | Code/artifact evidence | Independent-machine result |
|---|---|---|
| Project data under the user profile | Paths derive from `%USERPROFILE%\.teikningayfirferd\`; engine resources are read-only and contain no user data | **NOT VERIFIED** |
| API keys not bundled / not plaintext | Package leak scan: no key material; `credentials.rs` writes the key only as a DPAPI blob; `settings.json` holds non-secret fields only | **NOT VERIFIED** (on account) |
| DPAPI protection with the test account | `CryptProtectData`/`CryptUnprotectData` with **flags = 0 (user scope, no `CRYPTPROTECT_LOCAL_MACHINE`)** + app entropy | **NOT VERIFIED** (on account) |
| Cloud consent separate from key configuration | Distinct `set_cloud_authorization`; per-run `cloud_authorized` / `cloud_authorized_run`; a key alone never authorizes transmission | **NOT VERIFIED** (on account) |
| Cannot silently read arbitrary project DBs | `_open_ro` opens SQLite with `mode=ro` + `PRAGMA query_only=ON`, never `ensure_dirs`/`init_schema` | **NOT VERIFIED** (runtime) |
| Missing/inaccessible dependencies → understandable errors | `runtime_guard` emits a native **Icelandic** `MessageBoxW` and exits non-zero (registry + filesystem WebView2 probe) | **NOT VERIFIED** — WebView2 is present here; the negative branch was not safely triggered |

---

## CHECKPOINT E — DEFECT-ONLY CORRECTIONS

**No corrections made.** No independent test was performed, so no independent defect was
observed; consequently **no production code or package change was made and the package was not
rebuilt**. The frozen ZIP SHA-256 is unchanged. This is a statement about *absence of a
performed test*, not a clean bill of health.

---

## FINAL REPORT (A–K)

**A. Package and license readiness.** The Phase 6A ZIP is frozen and intact: SHA-256
`aa58054f…a63d2dc`, 34 files, manifest 33/33 verified, x86_64, CPython 3.12.10, PyMuPDF
1.27.2.3, no secrets/databases/drawings inside. **License gap:** PyMuPDF **AGPL-3.0/commercial**
redistribution obligations are **flagged for organizational/legal review before any sharing
beyond the bounded internal pilot**.

**B. Independent PC environment.** **NOT AVAILABLE / NOT SUPPLIED.** (Developer workstation for
reference: Windows 11 Enterprise 10.0.26200, AMD64, non-admin `demo\user` but with dev toolchain.)

**C. Standard-user startup results.** **NOT VERIFIED** on an independent machine.

**D. Native folder-picker acceptance.** **NOT VERIFIED** (not automated in 6A either).

**E. Complete offline project workflow.** **NOT VERIFIED** on an independent machine.

**F. Stop/resume and persistence.** **NOT VERIFIED** (independent-machine GUI stop/resume;
engine-level resumability covered only by the existing Python suite).

**G. PDF save and report verification.** **NOT VERIFIED** on an independent machine.

**H. DPAPI and data isolation.** Code-level design confirmed (user-scope DPAPI, per-user paths,
separate cloud consent, read-only DB open); **independent-account runtime NOT VERIFIED**.

**I. Detected defects and fixes.** None detected — because no independent test ran. **NOT
APPLICABLE / NOT VERIFIED.**

**J. Final portable-package SHA-256.**
`aa58054fc5d309dfb982949baab85683c9c319c3226d7e9c9ba6b4f45a63d2dc`
(unchanged; no rebuild — identical to the frozen 6A artifact).

**K. Recommendation for a supervised engineering-user pilot.** **Hold the pilot until the
independent-machine checkpoint is actually executed.** Then run one supervised pilot on **one
additional non-administrator Windows PC** that has **no Python/Rust/Node.js/repository**,
following `FYRSTU-SKREF.txt`, verifying: SHA-256 integrity; window opens (or the WebView2
diagnostic appears); bundled engine resolves (`frozen=true`, PyMuPDF version); synthetic
non-confidential project analyzes; native folder picker works; stop/resume behaves; review
history survives a restart; and the report saves via the native dialog with source-PDF hashes
unchanged. Resolve the **PyMuPDF AGPL** question before any wider distribution. **Do not** begin
company-wide deployment, installer, updater or automatic distribution.

---

## Remaining gaps (exact, not substituted)

1. **Second-computer / non-administrator acceptance: NOT VERIFIED** — no second PC or tester
   evidence was available. Not replaced by any single-machine result.
2. Native `Nýtt verkefni` folder picker — **NOT VERIFIED**.
3. GUI stop/resume — **NOT VERIFIED**.
4. WebView2-missing diagnostic — **IMPLEMENTED**, negative branch **NOT VERIFIED**.
5. PyMuPDF AGPL redistribution obligations — **OPEN, flagged for review**.
6. Bundled engine built from the developer-machine PyMuPDF — clean-toolchain rebuild
   **recommended**.

---

## Final classification

```
PHASE 6B PARTIAL — SPECIFIC ACCEPTANCE GAPS
```

The core acceptance gap 6B was created to close — **a real independent Windows PC with a
non-administrator account and no development toolchain** — could not be exercised, and no
tester-supplied evidence was available. The frozen package itself is provably intact and
unchanged, and the security-relevant behaviors are confirmed at code/package level, but
independent-machine acceptance is **NOT VERIFIED**. This is not a critical deployment or
data-integrity failure (which would be `FAILED`), and it cannot be `ACCEPTED` without the
independent test. Work stops here.
