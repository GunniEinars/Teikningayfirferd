# Phase 23 — MAIN release integration and demonstration acceptance

Date: 2026-10-19
Authoritative repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
Data root: `%LOCALAPPDATA%\Teikningayfirferd`
Installed application: `C:\Users\goe\AppData\Local\Teikningayfirferð`

## 1. Git state

| Item | Value |
|---|---|
| Starting commit (Phase 22 HEAD) | `5626dedc85a084245a8cd7b1a1dc442ae64c6170` |
| Accepted DEV branch | `feat/element-bound-column-dimensions` |
| Controlled MAIN integration merge | `28d095c` (`--no-ff`, no conflicts) |
| Phase 23 implementation commit | `19500bf` |
| Final release source commit (built/tagged) | `0a5021877c87caa9bc33636610fe6ddcf6109ef0` |
| Final documentation HEAD | `ad10ceb` (docs-only; installer remains traceable to `0a50218`) |
| Release tag | annotated `v0.7.2` → `0a50218` |
| Working tree | clean; `source_dirty=false` in the build manifest |

`0.7.0` and `0.7.1` were pre-acceptance builds made during this milestone and
were superseded before final acceptance. They are not tagged or released.
Only `v0.7.2` is the release tag.

## 2. Integrated feature inventory

The MAIN release contains the accepted Phase 18–22 DEV capabilities:

- project/PDF ingestion; native text, vector and annotation extraction;
- PyMuPDF 1.27.2.3, Shapely 2.2.0 / GEOS 3.14.1;
- drawing/page/view identities; scale and unit evidence;
- dimension annotation reconstruction and supported property bindings;
- drawing relationship graph and source/target reference resolution;
- view-level reference navigation;
- Phase 22 drawing-set reference completeness review;
- deterministic V2 engineering planner/executor and native comparisons;
- engineering inquiries/findings; durable task execution and progress;
- pause/resume/cancellation safeguards; review decisions;
- professional PDF reporting; optional DeepSeek (`deepseek-flash`);
- full local operation with no API key.

The following boundaries are unchanged: geometric observations, verified local
property evidence, type-level vs physical-instance identity, reference
navigation, package completeness, comparisons, possible discrepancies, AI
suggestions and human conclusions remain distinct. No comparison admission was
widened for this release. New graph edge types are available only to the
read-only graph/reference readers.

## 3. Version

**MAIN 0.7.2** (newer than installed 0.6.16; no DEV qualification metadata).

## 4. Backup and rollback

Backup root:

`C:\Users\goe\TeikningayfirferdAcceptance\phase23-backup-2026-10-19-20261019-093716`

- Full `data-root` copy (all historical project DBs, registry, findings, review
  decisions, provider ledgers and consent records) and the installed 0.6.16
  application directory.
- `BACKUP-MANIFEST.json`: 2,866 files / 660,099,181 bytes, per-file SHA-256,
  file count, SQLite `integrity_check` and `foreign_key_check` results, schema
  versions and key row counts.
- Manifest SHA-256: `b0fc68e33fb3afcbef1fb5a839b3bbcae7474ab49041614aa061de02cb512785`.
- Re-verification pass: 0 missing files, 0 SHA-256 mismatches, all databases
  `integrity_check=ok` with 0 foreign-key violations.
- Disposable restore test: copied a project DB and `projects.json` to a temp
  directory; the installed 0.6.16 engine read the restored DB successfully
  (`run_files=116`, `findings=38`), and `PRAGMA integrity_check` returned `ok`.
- Rollback installer: `rollback\Teikningayfirferd-Setup-0.6.16-x64.exe`,
  SHA-256 `cdd43ba041119a9b5d3479999765239726895609f7a87fdda28bcf4b378ad4ee`.

## 5. Production/historical data integrity

All eleven pre-existing engine project databases were compared before/after using
schema version, table row counts and review/finding state:

- 7 synthetic/earlier projects (schema 8) unchanged;
- `prj-18ddec6d8ab85ddc` (schema 9; 6 files, 41 comparisons, 29 visual findings) unchanged;
- `prj-18de231dec23692c` (schema 9; 13 files, 29 findings) unchanged;
- `prj-18de2f36db66c014` (schema 9; 116 files, 362 comparisons, 503 visual
  findings, 130 run events) unchanged;
- `prj-18df9c8bd9dc9638` (schema 9; 116 files, 324 comparisons, 38 findings,
  6 run events) unchanged.

No historical project was deleted, renamed, reset, resumed or reinterpreted.
SQLite main-file byte hashes changed on some databases because opening/checking
them checkpointed WAL pages; the logical state comparison above is the
authoritative preservation check. No schema migration was applied to historical
projects.

## 6–7. Installer and installed binary

- Installer:
  `dist\phase6c\release\Teikningayfirferd-Setup-0.7.2-x64.exe`
  (42,433,074 bytes; SHA-256
  `021b4cd91fb404a329f53685a45de42e2f709f171dc72f4eb6bd93347f014748`).
- Build manifest: `build-manifest-0.7.2.json`, source commit `0a50218`,
  `source_dirty=false`; installer hash matches the file.
- Installed `Teikningayfirferd.exe`: 14,931,456 bytes; SHA-256
  `83da4a322f1a0811eb56e3a71503da225c4eca499565375bbd14f9f741a2ab86`
  (matches manifest `main_exe_sha256`).
- Installed `engine\bim_bridge.exe`: 7,714,355 bytes; SHA-256
  `c5517dee42e9b05d673a6c34dde580c562473e456f59069b670c37fbd5c2777e`
  (matches manifest `engine_sha256`).
- Uninstall registry entry: display version `0.7.2`, install location the real
  production directory.
- Installer mechanics were exercised in a disposable directory before the
  production install; that test install was removed. An initial attempt followed
  a stale temporary registry location and was corrected by reinstalling with an
  explicit `/D=<production path>`; the final registry and binaries above are
  verified. This is recorded rather than hidden.

## 8. Launch result

- Launched through the installed Start-menu shortcut
  `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk`.
- Process window title: `Teikningayfirferð — Yfirferð teikninga`.
- In-app diagnostics: `app_version=0.7.2`, `installed=true`, `PyMuPDF 1.27.2.3`,
  `Shapely 2.2.0/GEOS 3.14.1`.
- Closed and relaunched; same version, project, results and review states.

## 9. Fresh 116-PDF project and run

| Item | Value |
|---|---|
| Project display name | `SLN21 — Heildaryfirferð 116 burðarvirkisteikninga` |
| Project ID | `prj-d69dfa2c00464a72` |
| Run ID | `run-20261019-095222-4aa71031` |
| Source folder | `C:\Users\goe\TeikningayfirferdAcceptance\SLN21-Full-116-20261017\pdfs` |
| Source files/pages | 116 / 116 |
| Source fingerprint | `647d4c80aa868e7e6e5b1e5af6bcecaf51b5b9e237eada1b6e764949339f8bbc` (matched by the scan) |
| Schema | 13 |
| Run status | `completed` |
| Engine version | 0.4.0 (engine component; installed app 0.7.2) |
| Analysis mode | local V2 engineering; provider `deterministic`, `is_live=0`; no consent record, no provider call |
| Review decisions | none; all 38 findings remain unreviewed |

This is a new project/run lineage in the MAIN data root. No historical
comparison rows were copied into it.

## 10. Local stages completed

1. Import/identify: 116 PDFs.
2. Native extract: text, vectors, geometry, annotations.
3. Index: drawing/view identities, titles, scales/units, references.
4. Detect: engineering inquiry findings.
5. V2 engineering visual: planning, native specification comparisons,
   persistence and review contract.
6. Results contract, GUI inspection and PDF export from the installed engine.

Note: the engine's `runs.completed_at` is the extraction completion timestamp
(09:52:40); the V2 engineering stage completed at 09:54:25. The run status is
`completed`, and engineering coverage is partial (see below).

## 11. Admitted comparisons and findings

- **330** stored comparisons, all `comparable_equal` / closed:
  - 324 baseline native numeric comparisons, all preserved unchanged;
  - 6 additional S2/section-detail numeric comparisons on three drawing pairs.
  - By type: 271 `numeric_measurement`, 59 `elevation_level`.
- **14 distinct engineering subjects** (grouped; not 330 distinct findings).
- **38 inquiry findings**, all unreviewed:
  - 20 `conflicting_marker_target`;
  - 18 `missing_or_unresolved_target`.
- No confirmed engineering error, no rejected finding, no human review decision.

Equality is a closed comparison of recorded readings; it is not a statement that
the design is free of errors.

## 12. Drawing reference / package review

Phase 22 review derived read-only from the same run:

- 970 evaluated reference records; 354 review occurrences; **79 groups**.
- **14** target identifiers absent from the supplied package; **69** referring
  locations in **31** source drawings.
- 7 target identifiers matched only as variants; 4 incomplete/ambiguous
  identifiers.
- 40 groups / 200 occurrences: target drawing present but target view not
  located.
- 21 groups / 73 occurrences: source view not grounded.
- 222 admitted view links (12 view-to-view, 218 cross-drawing).
- 6,527 distinct printed values; 624 unresolved records; 147 drawing-identity
  checks; 3 unit/coverage caveats; 0 ungrounded callouts in the view-reference
  reader.

These are package-review observations, not proof that a contractual deliverable
is missing or that extraction failed. A drawing list/schedule is required to
interpret absent targets.

## 13. Limitations and open questions

- V2 engineering coverage is **partial**: 151 open mandatory questions
  (reference resolution and dimensions not individually resolvable). The GUI
  shows `V2 verkfræðigreining: ÓLOKIÐ — 151 óleystar skylduspurningar`.
  Computational completion is not engineering completion.
- All 38 findings are unreviewed. No engineer has approved the results.
- Package review has 79 groups requiring human interpretation; absent targets
  are not confirmed missing deliverables.
- Source PDFs must remain at the recorded acceptance folder; relinking to a
  different collection without a new analysis is not supported.
- The PDF text layer uses the report's base-14 Helvetica. Icelandic glyphs
  **render correctly** in normal PDF viewers (verified by page rendering), but
  PyMuPDF text extraction maps some special characters to replacement
  characters. This is a pre-existing search/copy limitation of the text layer,
  not a visual defect; it was not changed in this release.

## 14. DeepSeek status

- Provider: `deepseek`, endpoint `https://api.deepseek.com`, model identifier
  `deepseek-flash` (DeepSeek V4.1 Flash 1017); unchanged.
- Adapter, consent gate, image/text payload construction, structured-output
  parsing/schema validation, usage accounting, request IDs, retry and
  cancellation paths are installed and covered by offline tests.
- **No live provider call was made in this milestone.** The new project has no
  project-specific consent record; earlier authorizations were not reused.
- No-key launch verified: `source=none`, `has_stored_key=false`,
  `has_env_key=false`; the project opened, the local Results and package review
  were inspectable, and both PDF reports were exported.
- The live V2 session no longer passes a fixed 4096 output-token cap. `None`
  now resolves to task-specific budgets (`page_overview` 12288, region/tile
  budgets ≥ 8192, with reasoning headroom). Truncated responses remain
  incomplete and are never accepted as complete.
- A configured API key is never treated as transmission consent.
- **Live-provider acceptance: NOT VERIFIED.**

## 15. Measured incremental AI value

**Not measured.** No live AI call was authorized, so there is no incremental
AI-attributed result, comparison or inquiry. Zero is not claimed as a measured
outcome; the experiment was not run.

## 16–17. Installed PDF reports

Both were exported through the installed 0.7.2 GUI, opened and validated with
PyMuPDF. Both were also exported with no API key available.

| Report | Pages | Bytes | SHA-256 | Key/no-key |
|---|---:|---:|---|---|
| Management: `installed072-Yfirlit-greiningar-SLN21-116.pdf` | 6 | 495,850 | `b6a9046516bf32ca61acbdf6c800289af2f4a11485ecfa53b6db362124d09352` | key present, unused |
| Detailed: `installed072-Itarleg-greinargerd-SLN21-116.pdf` | 260 | 10,165,070 | `c8e98684470c67b9aac222a7e8998b7637233aebd1fb1e1a4cc0c7b203184e0e` | key present, unused |
| Management no-key | 6 | 495,850 | `4b5eb01d2d103440cf74656cb8b771a3c719e9d21669df0ea0180bfd8a33c9f3` | no key |
| Detailed no-key | 260 | 10,165,070 | `2a19eeabf458286aa3690078a9b926233ee3567879d3602f21da0a481a6cd427` | no key |

Validation for each:

- opens in PyMuPDF; every page readable;
- `Bls. X af Y` present **on every page**;
- no blank or corrupt pages;
- 4 source crops in management; 160 source crops in detailed;
- report contents match the run: 330 comparisons, 79 groups, 14 absent targets,
  69 locations, 38 findings, partial coverage, package review and AI/provenance
  section;
- Verkís header (logo left, title centred, date right), Verkís footer;
- Icelandic glyphs render correctly on rendered pages;
- unreviewed findings remain unreviewed; no engineer approval is implied.

Management report is deliberately distinct from the detailed technical appendix;
it does not dump all pairwise rows or bury the reader in general-note records.
Exact files are under
`C:\Users\goe\TeikningayfirferdAcceptance\phase23-main-2026-10-19\reports\`.

## 18. GUI source/target inspection evidence

- `gui-project-072.png` — installed 0.7.2 project screen: the new project is
  first, 116 PDFs, 38 inquiries, status `Lokið`, run ID and data root visible.
- `gui-results-072.png` — installed Results overview: 116 drawings, 38 inquiries,
  330 of 330 comparisons, explicit 151-question partial-coverage warning.
- `gui-comparison-071c.png` — comparison detail with source and target PDF
  panes, exact drawing IDs, page 1, source/target pages and 40 mm / 40 mm values.
  (Captured on 0.7.1; the same panes are present in 0.7.2, whose detail text now
  also shows the canonical identifiers.)
- `gui-package-review-071b.png` — drawing-set review summary and grouped counts
  (79 groups / 354 occurrences / 14 absent / 69 locations), category groups.
- `gui-reference-absent-071.png` — absent-target finding: source page rendered,
  target pane explicitly says no target PDF exists; no phantom target drawing.

The comparison detail now keeps canonical stored identifiers and the recorded
reason alongside Icelandic labels:
`Botnplötur að neðan / concrete_cover`,
`Steypuhula (concrete_cover)`, `jafnvirði (equal_comparable / comparable_equal)`,
and `Skráð: deterministic comparison: ...`.

Screenshot hashes are in `evidence-hashes.json`.

## 19. Persistence and relaunch

- App closed and relaunched through the installed shortcut.
- Project `prj-d69dfa2c00464a72` and run `run-20261019-095222-4aa71031`
  remained selected/available.
- Results persisted: 330 of 330 comparisons, 38 findings, 79 package groups,
  14 absent targets, 69 locations, 151 open questions.
- Review states remained unreviewed.
- Exported PDFs remained in the acceptance directory.

## 20. Regression and independent review results

- Python: **1843 passed, 6 skipped, 0 failed** (647 s) on the final backend.
- Rust: **146 passed, 0 failed, 1 ignored**.
- TypeScript: `npm run typecheck` passed.
- Layout contract: **78/78 passed**.
- Packaging scripts: `workspace_paths.tests.ps1`,
  `release_publish.tests.ps1`, `qualification.tests.ps1`,
  `toolchain.tests.ps1` all passed.
- Fresh-run regression: 324 baseline comparisons preserved; 6 new S2/section
  comparisons admitted; 0 baseline rows removed or changed.
- Independent **read-only adversarial subagent review** found and caused fixes
  for: report mojibake labels, management scope counting, loss of canonical
  identifiers/stored reason in comparison detail, a brittle per-page test, a
  non-existent token task name, and a time-dependent template test. A follow-up
  review confirmed the fixes. This is an independent code-review pass inside the
  session, **not** external human certification.

## 21. Visible demonstration project

The new project is the first entry in the installed project list and is fully
analysed. Historical projects (including the two prior 116-drawing runs) remain
visible and preserved; the current app has no safe archival/presentation-profile
mechanism. No project was hidden or deleted to make the screen look cleaner.
This is a deliberate limitation: the operator selects the first, clearly named
new project for the demonstration.

## 22. Remaining release blockers

None for the local demonstration. The only outstanding acceptance limitation is
live DeepSeek transmission, which was not authorized and is **NOT VERIFIED**.
The separate other-computer installer was not started.

## 23. Five-minute walkthrough

See [`DEMO.md`](DEMO.md). It covers: project/source identity; 330 comparisons and
38 inquiries; partial 151-question coverage; 79 package groups / 14 absent
targets / 69 locations; source/target evidence; both reports; no-key operation;
relaunch; and what must not be claimed.

## Verdict

**MAIN LOCAL DEMONSTRATION GO — LIVE AI NOT YET AUTHORIZED OR VERIFIED**
