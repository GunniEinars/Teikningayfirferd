# PHASE 2A — Verified pre-migration backup (engine only, fail-closed)

## Phase and goal

Before an existing file database is migrated, write a consistent, verified copy
beside it so a failed or unwanted migration can be undone by copying the file
back. Engine-only; no DDL, no `SCHEMA_VERSION` change, no UI, no installer.

## Files changed

- `bim_review_engine/bim_engine/storage.py`
  - new `BackupError(RuntimeError)`;
  - `Database.migration_backup_path` / `migrated_from_version`;
  - `_apply_ddl(..., backup_from_version=...)` takes the pre-migration backup
    inside the existing `BEGIN IMMEDIATE` lock, before the first DDL statement;
  - `_migrate` passes its from-version;
  - new `_prepare_migration_backup`, `_create_verified_migration_backup`,
    `_open_backup_source`, `_copy_database_to`, `_verify_backup`,
    `_next_backup_path`, `_rotate_backups`, `_user_version`, `_table_names`,
    `_unlink_quiet`.
- `desktop/bridge/bim_bridge.py` — `upgrade-database` response adds
  `migration_backup` (file name only).
- `bim_review_engine/tests/test_migration_backup.py` — new, 16 tests.
- `bim_review_engine/tests/test_phase5c_bridge_review.py` — the existing
  explicit-upgrade test now asserts the reported backup field and file.
- `ARCHITECTURE.md` §3, `TESTING.md` §6, `RELEASING.md` rollback precautions,
  `CHANGELOG.md`.

## Behaviour

- Hook point: `Database.init_schema()` → `_migrate(from_version)` →
  `_apply_ddl(script, backup_from_version=from_version)`. The backup happens
  after `BEGIN IMMEDIATE` succeeds and after the recorded version is re-read
  under that lock, and before any DDL.
- Never backs up: `:memory:`/URI databases, a new database (no `meta`), an
  already-current database, a newer-than-engine database (refused before
  `_migrate`), `open_readonly`, `open_worker`.
- File name: `<dbfilename>.pre-v<from_version>-<UTC yyyymmddThhmmssZ>.bak` in the
  same directory. A name collision gains `-1`, `-2`, …; an existing file is
  never overwritten.
- Copy: `sqlite3.Connection.backup()` from a **separate** source connection.
  Backing up the connection that holds `BEGIN IMMEDIATE` blocks indefinitely
  (verified experimentally), so the source is opened separately. Fallback when
  the backup API is unavailable: `wal_checkpoint(TRUNCATE)` (best effort) then
  `VACUUM INTO`.
- Verification before DDL: open the copy read-only; `PRAGMA integrity_check`
  must be `"ok"`; `PRAGMA user_version` must equal the source's captured
  `user_version`; the `sqlite_master` table-name set must be identical; every
  table's `COUNT(*)` must match the source.
- Failure: delete the partial copy, raise `BackupError` naming the reason, roll
  back the transaction. The original remains byte-identical and at its old
  version.
- Free space: if free space on the target volume is below 1.2× the logical
  database size (`page_count × page_size`), raise `BackupError` before writing.
- Rotation: after a verified copy, keep the three newest files matching the
  exact escaped filename pattern. Unrelated files and other databases' backups
  are never touched.
- Result surface: `Database.migration_backup_path` (`str|None`) and
  `Database.migrated_from_version` (`int|None`); the bridge
  `upgrade-database` response adds `migration_backup` as a file name only.
- Concurrency: the backup and the DDL share one `BEGIN IMMEDIATE` lock. A second
  opener blocks, then re-reads `meta.schema_version`; if the winner already
  committed the current version it creates no backup, applies no DDL and
  deletes nothing.

## Verified

Focused runs, each in a fresh process from `bim_review_engine`:

- `tests/test_migration_backup.py` — 16 passed (including two concurrent
  openers producing exactly one backup and one migration; the concurrency case
  was repeated 10/10 green after pre-pinning WAL).
- `tests/test_migration.py` — 21 passed.
- `tests/test_phase5c_bridge_review.py` — 11 passed (real bridge subprocess,
  explicit upgrade, reported backup file).
- Every other test file matching the case-sensitive symbols `SCHEMA_VERSION` or
  `_migrate` (23 test files; two helper modules `_cr29_worker_support.py` and
  `_v2_phase5_fixtures.py` are not tests): `test_storage.py`,
  `test_findings_store.py`, `test_ocr_qualification.py`, `test_ocr_storage.py`,
  `test_phase4d1_review_fixes.py`, `test_phase5c_review.py`,
  `test_phase5d_report.py`, `test_phase8_engineering_skills.py`,
  `test_phase9_provider_identity.py`, `test_phase9_question_coverage.py`,
  `test_stage3_two_blocker_2026_10_23.py`, `test_v2_comparison_pipeline.py`,
  `test_v2_drawing_model.py`, `test_v2_live_schema_escalation.py`,
  `test_v2_native_pdf_evidence.py`, `test_v2_orchestrator.py`,
  `test_v2_orchestrator_reliability.py`,
  `test_v2_relationship_reconciliation.py`, `test_v2_response_contract.py`,
  `test_v2_specialist_planning.py` — all passed (one expected skip in
  `test_ocr_qualification.py`).
- New tests cover: old schema → `.bak` with integrity/table set/row counts;
  already-current and new → none; newer-than-engine → refused, none; failed copy
  → `BackupError`, `.bak` removed, original SHA-256 and `user_version`
  unchanged; corrupt copy (verification rejected, one row deleted) → partial
  removed, original untouched; insufficient free space → no write; rotation
  keeps 3 and leaves `other.sqlite3.pre-v5-…bak`/`notes.bak`; collision gets
  `-1` and preserves the pre-existing file; a direct copy onto an existing
  target is refused and the file is preserved; `VACUUM INTO` fallback;
  read-only and worker opens; WAL-committed rows captured with a backlog WAL;
  copying the backup back restores the exact pre-migration version/tables and
  is usable; concurrency.

## Not verified

- No real project database, installed database or frozen/installed engine was
  opened or migrated. All tests use `pytest` `tmp_path`.
- A naturally failing disk (I/O error mid-copy) was not exercised; the failure
  path is proven with an injected copy failure.
- The free-space guard is proven with an injected `shutil.disk_usage`; no real
  volume was filled.
- The `VACUUM INTO` fallback is proven with an injected source connection that
  hides `backup`; the standard build always has `Connection.backup`.
- The 30-second (or longer) cost of `integrity_check` + per-table counts on a
  very large real database was not measured.

## Engineering-claim audit

None: infrastructure only. No engineering rule, comparator, evidence store,
finding, OCR/VLM, provider or coverage behaviour changed.

## Docs updated

`ARCHITECTURE.md` §3 (persistence/migrations), `TESTING.md` §6 (migration
tests), `RELEASING.md` (rollback precautions), `CHANGELOG.md`.

## Version and schema changes

None. `SCHEMA_VERSION` remains 18; no DDL, migration step or table changed.

## Risks and open questions

- The existing constructor sets `PRAGMA journal_mode = WAL` before its
  `busy_timeout`. Two processes simultaneously converting the same
  rollback-journal database to WAL can still produce a truthful
  `database is locked` in one opener before `init_schema` runs. No backup is
  created and no data is changed; the failed opener simply does not open. This
  is pre-existing and outside the backup change. The backup/concurrency test
  pre-pins WAL so it tests the migration race itself.
- The engine's authoritative old version is `meta.schema_version`. Historical
  databases can carry a stale `PRAGMA user_version`; the existing v10/v11/v12
  migration fixtures and the bridge v7 fixture are examples (`meta` is newer
  than the old header, or the header is 0). The backup is therefore verified
  against the source's *actual captured* `user_version`, not a fabricated
  value, and is named with the migration from-version from `meta`. For normal
  databases the two are equal. The backup is still a consistent copy of the
  pre-migration rows and tables; the next successful migration stamps
  `user_version = 18`.
- The byte-identical guarantee covers the backup/migration path.
  `Database.__init__` has always set `PRAGMA journal_mode = WAL` on open; for a
  database still in rollback-journal mode that header change happens before
  `init_schema` and is not part of the backup. Production databases are already
  WAL; the failed-backup tests pin WAL first to isolate the backup itself.
- The migration lock is held while the copy is written, verified (full
  `integrity_check` plus per-table counts) and rotated, so another writer waits
  for that duration (existing busy timeout 30 s). A very large database could
  exceed it and make that other opener fail truthfully with `database is
  locked`; no partial migration or second backup occurs. The cost on a large
  real database was not measured.
- If the backup succeeds but the DDL later fails, the verified backup is kept
  (it is useful evidence); only a failed backup/verification deletes the file.
- Rotation is best-effort: an unlink failure never fails an otherwise verified
  migration.
- The backup is not fsynced separately; `Connection.backup()` completes and the
  file is closed before verification, and verification reopens it by path.

## Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd`), installed application,
installer build/install, `dist/` content, snapshots evidence, commit, push or tag
was touched. The working tree was not reset, checked out or stashed.
