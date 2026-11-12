# CONSTRUCTION REVIEW-23 — fresh native Windows-application acceptance

Date: 2026-11-10.
Application: source Tauri/WebView2 debug build
(`C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe`)
against isolated roots under
`C:\Users\goe\AppData\Local\Temp\kilo\cr23\runtime`.

This is **not** an installed/frozen GUI acceptance. It is the actual source
application, driven through its WebView2 CDP target, with a disposable database
and a copied real drawing set.

## Isolation

| Root | Path |
|---|---|
| App/registry | `...\cr23\runtime\app` |
| Engine/data | `...\cr23\runtime\engine` |
| WebView2 profile | `...\cr23\runtime\webview2` |
| Source copy | `...\cr23\source` (4 PDFs copied read-only from the authorized corpus) |
| V2 | `BIM_V2_DEV=1`, `BIM_V2_SYNTHETIC_ROOTS=...\cr23\runtime\engine` |
| OCR | `.venv-ocr` interpreter on `PATH`, approved local models |
| Provider | none configured or called |

No MAIN, DEV or PILOT data root was used. No source drawing was modified.

## Fresh-folder flow

1. The new-project wizard was opened and the native folder picker was used. A
   global-keystroke automation attempt (see “Automation incident”) did not
   complete the picker; the actual fresh project was created through the
   application’s own `inspect_folder` and `create_project` Tauri commands with
   the same folder path. This is the production registration/hash path, not an
   imported review database.
2. `inspect_folder` found 4 PDFs.
3. `create_project` registered and hashed 4 files / 20 pages /
   6,467,478 bytes; source root hash
   `58e01bc484d94f13f52f31677677bcf8d56aa99a3486ed1a02302375b543db69`.
4. The user clicked the single “Innbyggt verkfræðigreiningarlag (heild)” full
   review action. The application started the V2 local offline full review with
   OCR (the intended pilot-equivalent path), not a DEV-only import.
5. Extraction, local OCR, indexing, rules, V1 native comparison and V2
   local execution all ran. No provider request was made.

## Result of the fresh run

| Measure | Result |
|---|---|
| Pages / files | 20 / 4 |
| Native vector pages | 10 |
| Pages requiring OCR | 16 |
| OCR completed / incomplete | 12 / 4 |
| OCR runs / OCR lines / regions | 16 / 1,786 / 76 |
| Drawing views | 33 |
| Dimension annotations | 415 (17 supported, 187 ambiguous, 209 observed, 2 refused) |
| References | 14 |
| Markers | 4 |
| V1/V2 visual comparisons | 0 |
| Rule findings | 6 advisory R-D1 documentary inquiries, 0 confirmed defects |
| Distinct issue groups | 6 |
| Open mandatory questions | 24 |
| Provider responses / live requests | 0 / 0 |
| Uncertain external requests | **0** after the CR23 correction; the pre-fix projection incorrectly said 10 |
| `analysis_mode` | `v2_engineering`, durable status `insufficient` |
| Coverage | partial; pass status `interrupted`; 16 of 20 pages evaluated |
| UI completion wording | “Lokið með takmörkunum” (completed with limitations) |
| Run wall-clock | extraction completed 09:26; indexing interrupted at 09:47:12; detection/V2 completed 09:47:55; UI completion reported before 10:00 |

The 5 pages not indexed are explained in persisted evidence: one page was
interrupted at an OCR-region boundary, and four required OCR pages were
incomplete. The UI does not claim full engineering coverage.

## Capability checks in the actual application

| Check | Result |
|---|---|
| Results loads from a fresh run | PASS |
| Engineering coverage and limitation detail | PASS — “16 af 20 síðum metnar”, 33 limitations, zero-comparison warning |
| Comparison section | PASS — 0 comparisons stated as not evidence of a clean set |
| View-reference inspector | PASS — one printed callout/relationship shown, refused comparison |
| Finding detail with two-sided evidence | PASS — source drawing and missing target shown explicitly |
| Human review decision | PASS — one R-D1 finding set to `accepted`; DB shows 1 accepted / 5 unreviewed |
| Review audit/history | PASS — history records `Óyfirfarið → Samþykkt`, reviewer and timestamp |
| Restart persistence | PASS — app stopped/relaunched; the accepted decision persisted |
| Deterministic assistant | PASS — answered “0 comparisons” with the truthful zero-not-clean statement; no model/network |
| Repeat/idempotence | not re-run in this fresh project; preserved-run idempotence is recorded separately |
| Native Save As | **NOT VERIFIED** — see below |
| Stop/resume in UI | **NOT VERIFIED** — no cancellation was attempted during this bounded run |
| Frozen/installed app | **NOT VERIFIED** — not built or installed |

## Reports

Because native Save As was not automated (safety decision below), both report
kinds were generated through the same production bridge/report builder with an
explicit disposable `--out` path:

| Report | Pages | Findings included | Evidence images | SHA-256 |
|---|---:|---:|---:|---|
| Management | 5 | 6 | — | see report JSON evidence |
| Detailed (after correction) | 20 | 6 | 16 | `28994efbaec9f7f4a90411c88e6217f49fa3a60f900e4879553fc0384e5882b2` |

The detailed report showed the corrected external-request count of 0 and the
corrected report version 1.5.29. The PDFs contain real drawing evidence images
and are therefore **not committed**; only the sanitized report metadata is kept.

This verifies report content and rendering, not the native Save As dialog.

## Automation incident (disclosed)

While attempting to automate the native folder picker, `AppActivate` focused an
unrelated IDE window and `SendKeys` may have typed a local folder path into that
window. No drawing content, credential or command was sent; no form was
submitted. All further global keystroke automation was stopped immediately; the
dialog was closed with a targeted `WM_CLOSE`, and the remaining acceptance used
CDP invocation plus direct UI clicks. The native Save As dialog was deliberately
not automated for the same safety reason.

## Verdict

The source application successfully performs a real folder-to-review workflow,
runs the intended local V1/V2/OCR path without a provider, reports partial
coverage honestly, persists a human decision across restart, produces both
reports and answers the grounded assistant truthfully. Its remaining limitations
are engineering coverage and performance, not a crash or false-success path.

**Source-app native workflow: PASS with disclosed limitations. Frozen/installed
equivalence remains unverified.**

