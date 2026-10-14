# PHASE 10 REPORT — Safe project removal, permanent deletion, orphaned-data cleanup & clean re-import

Status: implementation complete; Installed DEV **0.6.12** built, installed and
GUI-verified. Destructive operations were verified with **disposable synthetic
projects only**. `DEMO21` and the real drawing folder are untouched; no `DEMO21`
analysis was started or resumed.

Authoritative companions: [`AGENTS.md`](AGENTS.md), [`SECURITY.md`](SECURITY.md),
[`OPERATIONS.md`](OPERATIONS.md), [`ARCHITECTURE.md`](ARCHITECTURE.md),
[`TESTING.md`](TESTING.md), [`CHANGELOG.md`](CHANGELOG.md).

---

## A. What was added

| Capability | Icelandic label | Entry point | Core |
|---|---|---|---|
| Remove from application | **Fjarlægja úr forriti** | project card | `commands::remove_project` → `Registry::remove` |
| Permanently delete project data | **Eyða verkefni og greiningargögnum** | project card | `commands::delete_project_data` → `deletion.rs` |
| Orphaned-data cleanup | **Hreinsa gömul verkefnagögn** | Settings | `commands::scan_orphaned_projects` / `delete_orphaned_project_data` → `orphans.rs` |

New Rust modules: [`desktop/src-tauri/src/deletion.rs`](desktop/src-tauri/src/deletion.rs),
[`desktop/src-tauri/src/orphans.rs`](desktop/src-tauri/src/orphans.rs).
Changed Rust: [`jobs.rs`](desktop/src-tauri/src/jobs.rs) (exclusive guard, Stop
clears a pause), [`registry.rs`](desktop/src-tauri/src/registry.rs) (mutation
lock), [`commands.rs`](desktop/src-tauri/src/commands.rs), [`lib.rs`](desktop/src-tauri/src/lib.rs).
Changed TS: [`views/verkefni.ts`](desktop/src/views/verkefni.ts),
[`components/settings.ts`](desktop/src/components/settings.ts),
[`api.ts`](desktop/src/api.ts), [`types.ts`](desktop/src/types.ts),
[`i18n.ts`](desktop/src/i18n.ts).

## B. The three operations, precisely

- **Remove** drops only the `projects.json` entry. Nothing on disk changes. It
  does **not** free disk space. The engine database, evidence, caches and the
  original PDFs are preserved; the project may be re-imported.
- **Permanent delete** removes the app-owned directory
  `<engine-data-root>/<project-id>` (SQLite database + WAL/SHM sidecars, `visual/`
  evidence and caches, `reports/`) and then the registration. Original PDFs and
  all other projects are preserved. Reports exported elsewhere are out of reach.
- **Orphan cleanup** finds engine data directories under the canonical root that
  no registration points at. Ownership is confirmed by the **engine** (a read-only
  `runs` probe over the frozen bridge), never by a directory name.

## C. Safety boundaries (see `SECURITY.md` §10)

- The frontend names a **registered project id** or an **orphan directory name**,
  never a path. The target is derived from the canonical engine data root and
  proven to be exactly `<root>/<id>` (final component equals the id; the parent
  canonicalizes to the root).
- Refused: empty/relative paths; drive/filesystem roots; the engine root; parents
  and siblings; anything outside the root; a directory shared with another
  registration; a directory that is, or contains, a reparse point; and any
  overlap with the registered source drawing folder.
- An exclusive job guard blocks a start during remove/delete and blocks
  remove/delete while an analysis is active or paused. The registry mutation lock
  is held across the orphan re-check and removal.
- Copy/delete ordering is filesystem-first with a `pending-deletions.json`
  journal; startup reconciliation never removes a directory.

## D. Clean re-import & consent reset

`create_project` builds a new `prj-*` id, a new engine database and a new run; no
tasks, observations, findings, model responses or skill-run rows carry over.
Content-bound cloud consent is re-derived from the **current** registry, so a
deleted project's authorization is not inherited. A new analysis defaults to a new
visual run (`resume = false`) and enables the current Phase 9 skills. See
[`OPERATIONS.md`](OPERATIONS.md) §13.

## E. Tests

- Rust `cargo test`: **105 passed, 0 failed, 1 ignored** (was 75). New tests cover
  the safety classifier, the deletion/preservation flow, non-destructive removal,
  crash reconciliation, job exclusivity and orphan name/registration refusal.
- Python `pytest`: see [`TESTING.md`](TESTING.md) §1 for the recorded totals;
  [`bim_review_engine/tests/test_phase10_documentation.py`](bim_review_engine/tests/test_phase10_documentation.py)
  guards the Phase 10 labels, paths and changelog.
- Frontend: `npm run typecheck` clean; `npm run test:layout` 27/27.

### E.1 Fresh-context adversarial review

A separate, fresh-context adversarial review examined the destructive filesystem
and concurrency boundaries (`deletion.rs`, `orphans.rs`, `jobs.rs`, `registry.rs`,
the deletion commands and the UI). It found no path-traversal, source-deletion,
cross-project-deletion or false-success defect in the destructive backend, but
did find: a non-atomic registry write that could empty the registry (F1), the
orphan UI counting a non-deletion as success (F2), a pre-existing ability to
register a shared engine directory on import (F3), a missing orphan source-overlap
check (F4), the registry lock being held across the engine probe (F5), and exotic
reparse points being *classified* (not deleted) as deletable (F6). F1–F6 are all
corrected and covered by tests (F5 by running the probe before the lock, in
0.6.12). This review is a fresh-context analysis, not an independent
certification.

### E.2 Focused reviews of the corrected code

A second, focused review (of the 0.6.10 corrections) found four issues (G1–G4):

- **G1 (WARNING)** — permanent delete required the directory name to equal the
  project id, so imported projects could never be permanently deleted. Fixed by
  proving ownership through **canonical confinement (a direct child of the engine
  data root) plus exclusive registration**; an imported directory directly under
  the root is now deletable, while an external directory still fails closed.
  Covered by `permanent_delete_removes_an_imported_directory_under_the_root`,
  `plan_accepts_an_imported_directory_whose_name_differs_from_its_id` and the
  nested/external refusal tests.
- **G2** — the registry mutation lock was held across the engine `runs` probe.
  Fixed: the probe now runs **before** the lock and is bounded by
  `PROBE_TIMEOUT_SECS`; registration, ownership and confinement checks plus the
  removal stay atomic under the lock.
- **G3** — the orphan scan ran on the synchronous command path. Fixed:
  `scan_orphaned_projects` is `async` and runs the scan under `spawn_blocking`.
- **G4** — obsolete i18n keys. Fixed: removed, and the orphan name/usage labels
  are wired into the row.

A third, focused review (of the 0.6.11 corrections) found one data-loss defect and
two related gaps (G5):

- **G5 (data-loss)** — the shared-directory guard was equality-only, so a
  registered project nested *inside* the target would have been deleted as
  collateral. Fixed: containment in either direction (`dirs_overlap`), plus
  `import_project` refuses nested/shared registration. Covered by
  `plan_rejects_a_registration_nested_inside_the_target`.
- **G6** — registered deletion protected only the target project's own source
  folder. Fixed: it now protects every registered project's source folder.
  Covered by `permanent_delete_refuses_when_it_would_remove_another_projects_source`.

Adversarial cases exercised by the Rust tests: forged/unknown id, invalid/missing
registration, path traversal, a junction/reparse target, a shared or nested engine
directory, a path outside the data root, the data root itself, a nested directory,
source-directory overlap (own and others'), a duplicate remove/delete, an
interrupted unregistration, and a still-present directory during reconciliation.

Four internal builds preceded 0.6.12 and are superseded; their artifacts remain
in `dist/` but none is accepted.

- **0.6.8** — GUI verification found the orphan scan passed the engine a canonical
  `\\?\`-verbatim path, which its read-only SQLite open rejects, so every orphan
  was mis-classified *ambiguous*.
- **0.6.9** — fixed the verbatim path (regression test
  `orphans::tests::plain_path_strips_the_verbatim_prefix`).
- **0.6.10** — fixed the findings of a fresh-context adversarial review:
  - **F1** `registry.rs` wrote the registry with remove-then-rename, which could
    leave it absent and thereby turn live engine directories into deletable
    "orphans"; now a single atomic `fs::rename` replace (regression test
    `registry::tests::save_replaces_atomically_and_never_removes_the_registry`).
  - **F2** `settings.ts` counted a `deleted: false` server response as a success;
    now counts only genuine deletions.
  - **F4** `orphans.rs` now refuses a target that overlaps any registered
    project's source folder (shared `deletion::overlaps_source`).
  - **F6** `orphans.rs` classifies any reparse point as *unsafe* even when the OS
    reports it as a directory.
  - **F3** `commands.rs` `import_project` refuses to register a directory that is
    already another project's engine data directory.
- **0.6.11** — corrected a focused review of 0.6.10 (the four issues above).

Releases are immutable, so the corrections ship as 0.6.12 rather than reusing an
earlier artifact.

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.6.12-x64.exe`
  (hashes recorded in `build-manifest-0.6.12.json` and `CHANGELOG.md`).
- Installed non-admin; the installed `Teikningayfirferd.exe` and
  `engine/bim_bridge.exe` hashes equal the manifest.

## F.1 Real Windows GUI verification (Installed DEV 0.6.12, 2026-10-13)

Driven with Windows UI Automation against a **disposable temporary data root**
(`BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT`); the real data root was never targeted.
Evidence: `.kilo/phase10-release/` (screenshots + element dumps).

- **Both card actions render:** `Fjarlægja úr forriti` and
  `Eyða verkefni og greiningargögnum` (danger styling).
- **Remove** preserved the engine database, `visual/` evidence and source PDF,
  and left another project untouched.
- **Permanent delete** required typing the project name, then removed the engine
  directory and database, preserved the source PDF, and showed the success toast
  only after the operation resolved.
- **Imported project (G1)** — a project whose engine directory is a direct child
  of the root but named differently from its id was permanently deleted through the
  UI; its directory/database were removed and its source PDF preserved.
- **Orphan cleanup** (Settings → Hreinsa gömul verkefnagögn) listed the orphaned
  directory with id, recovered name (**Heiti (úr gagnagrunni)**) and disk usage
  (**Pláss**) as *Gömul gögn — hægt að hreinsa*; selecting it and typing
  `eyða gögnum` removed only that directory and preserved the unselected orphan and
  every source PDF.
- The real data root was unchanged (854 files, same `projects.json` hash, 10
  engine directories, `DEMO21` database present) and the source folder still holds
  116 PDFs.

## G. Known limitations

- Permanent deletion removes only an app-owned engine directory that is a direct
  child of the engine data root and exclusively registered to the project;
  externally exported reports/copies are not erased (no forensic-erasure claim).
- A project whose engine directory lies **outside** the application data root can
  be *removed from the application* but not permanently deleted by the app; an
  imported project directly under the root is deletable (review fix G1).
- Orphan cleanup only deletes **verified** orphans; an incomplete/unreadable
  orphan is reported *ambiguous* and is not deleted from the UI.
- A permanent deletion that is interrupted after a partial filesystem removal may
  leave an ambiguous orphan; it is reported and not deleted automatically.
- The engine `runs` probe has no per-process kill after its timeout; a timed-out
  probe is treated as *not verified* and the detached child is reaped by the job
  object when the app exits. The probe no longer runs under the registry lock
  (review fix G2), so a slow probe cannot block other registry mutations.

## H. Preservation statement

`DEMO21` (`prj-1111111111111111`) was not deleted, resumed or re-analyzed. The
original source folder `Drawings (images and pdf)/Greiningarsýnishorn` was not modified.
No engineering drawing was transmitted to any provider during development,
testing or this release build.

## I. Verdict

**READY FOR INDEPENDENT ADVERSARIAL REVIEW.** The capability is implemented,
unit-tested and verified end-to-end in the installed application on synthetic
data. Three review passes (a fresh-context adversarial review and two focused
reviews of the corrections) were performed and all confirmed findings (F1–F6,
G1–G6) were corrected and are covered by tests in the accepted 0.6.12 build. This
report is the author's own evidence; these are fresh-context analyses, not an
independent certification, and `AGENTS.md` requires an independent adversarial
review (especially of the destructive filesystem and concurrency boundaries)
before a release is accepted.

Deferred to the user, by explicit instruction: deleting real `DEMO21` data and
starting a fresh `DEMO21` analysis.
