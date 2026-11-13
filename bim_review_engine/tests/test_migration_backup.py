"""Fail-closed verified backup before an existing database is migrated.

The backup is written inside the migration's ``BEGIN IMMEDIATE`` lock, before
the first DDL statement. These tests use ``tmp_path`` only and never open a real
project database.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime as real_datetime
from datetime import timezone
from pathlib import Path

import pytest

from bim_engine import storage as storage_module
from bim_engine.constants import SCHEMA_VERSION
from bim_engine.storage import BackupError, Database, _SCHEMA_V1_SQL


def _make_v1_db(path):
    """Same v1 shape as ``tests/test_migration.py::_make_v1_db``."""
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '1')")
    conn.execute("PRAGMA user_version = 1")
    conn.execute(
        "INSERT INTO source_files(sha256, size_bytes, first_seen_at, validation_status) "
        "VALUES('a'||substr(hex(randomblob(31)),1,63), 10, '2026-01-01', 'valid')"
    )
    sha = conn.execute("SELECT sha256 FROM source_files").fetchone()[0]
    conn.execute(
        "INSERT INTO pages(page_uid, sha256, page_index, extraction_status) "
        "VALUES('p'||substr(hex(randomblob(31)),1,63), ?, 0, 'extracted')",
        (sha,),
    )
    puid = conn.execute("SELECT page_uid FROM pages").fetchone()[0]
    conn.execute(
        "INSERT INTO text_spans(page_uid, block_no, line_no, span_no, text, x0, y0, x1, y1) "
        "VALUES(?, 0, 0, 0, 'GRUNNMYND', 1.0, 2.0, 100.0, 20.0)",
        (puid,),
    )
    conn.commit()
    conn.close()
    return puid


def _snapshot(path) -> dict[str, int]:
    conn = sqlite3.connect(str(path), isolation_level=None)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        ]
        return {
            table: conn.execute(
                'SELECT COUNT(*) FROM "' + table.replace('"', '""') + '"'
            ).fetchone()[0]
            for table in tables
        }
    finally:
        conn.close()


def _backups(db_path):
    return sorted(db_path.parent.glob(db_path.name + ".pre-v*.bak"))


def _pin_wal(path):
    """Put the file in WAL mode without migrating, so byte hashes are stable."""
    db = Database(path)
    db.close()


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_old_schema_gets_verified_backup_then_migrates(make_config):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    before = _snapshot(cfg.db_path)

    db = Database(cfg.db_path)
    try:
        db.init_schema()
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.migrated_from_version == 1
        assert db.migration_backup_path is not None
        backup = Path(db.migration_backup_path)
        assert backup.parent == cfg.db_path.parent
        assert backup.name.startswith(cfg.db_path.name + ".pre-v1-")
        assert backup.name.endswith(".bak")
        assert backup.exists()

        conn = sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)
        try:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
            assert conn.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()[0] == "1"
        finally:
            conn.close()
        assert _snapshot(backup) == before
        assert _snapshot(cfg.db_path) != before  # migrated
    finally:
        db.close()


def test_already_current_database_creates_no_backup(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()  # fresh v18
    db = Database(cfg.db_path)
    try:
        db.init_schema()
        assert db.migration_backup_path is None
        assert db.migrated_from_version is None
        assert _backups(cfg.db_path) == []
    finally:
        db.close()


def test_new_database_creates_no_backup(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        assert db.migration_backup_path is None
        assert db.migrated_from_version is None
    assert _backups(cfg.db_path) == []


def test_newer_than_engine_is_refused_without_backup(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
    conn = sqlite3.connect(str(cfg.db_path))
    conn.execute(
        "UPDATE meta SET value = ? WHERE key='schema_version'",
        (str(SCHEMA_VERSION + 5),),
    )
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    try:
        with pytest.raises(RuntimeError, match="newer than this engine"):
            db.init_schema()
        assert db.migration_backup_path is None
    finally:
        db.close()
    assert _backups(cfg.db_path) == []


def test_failed_backup_aborts_and_leaves_original_untouched(make_config, monkeypatch):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    _pin_wal(cfg.db_path)
    before = _sha256(cfg.db_path)

    def _raise(self, target):
        raise sqlite3.OperationalError("simulated backup write failure")

    monkeypatch.setattr(Database, "_copy_database_to", _raise)

    db = Database(cfg.db_path)
    try:
        with pytest.raises(BackupError, match="pre-migration backup failed"):
            db.init_schema()
    finally:
        db.close()

    assert _sha256(cfg.db_path) == before
    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert conn.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()[0] == "1"
    finally:
        conn.close()
    assert _backups(cfg.db_path) == []


def test_corrupt_backup_is_removed_and_original_untouched(make_config, monkeypatch):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    _pin_wal(cfg.db_path)
    before = _sha256(cfg.db_path)

    def _reject(self, target, expected_user_version):
        raise BackupError("simulated corrupt backup: integrity_check failed")

    monkeypatch.setattr(Database, "_verify_backup", _reject)

    db = Database(cfg.db_path)
    try:
        with pytest.raises(BackupError, match="simulated corrupt backup"):
            db.init_schema()
    finally:
        db.close()

    assert _backups(cfg.db_path) == []
    assert _sha256(cfg.db_path) == before
    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conn.close()


def test_insufficient_free_space_aborts_before_writing(make_config, monkeypatch):
    cfg = make_config()
    _make_v1_db(cfg.db_path)

    class _Usage:
        total = 1
        used = 1
        free = 0

    monkeypatch.setattr(storage_module.shutil, "disk_usage", lambda _path: _Usage())

    db = Database(cfg.db_path)
    try:
        with pytest.raises(BackupError, match="insufficient free space"):
            db.init_schema()
    finally:
        db.close()
    assert _backups(cfg.db_path) == []


def test_rotation_keeps_three_newest_for_this_database_only(make_config):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    parent = cfg.db_path.parent
    old = [
        parent / (cfg.db_path.name + f".pre-v1-2020010{day}T000000Z.bak")
        for day in (1, 2, 3, 4)
    ]
    for path in old:
        path.write_bytes(b"historic backup placeholder")
    unrelated_a = parent / "other.sqlite3.pre-v5-20200101T000000Z.bak"
    unrelated_b = parent / "notes.bak"
    unrelated_a.write_bytes(b"other database")
    unrelated_b.write_bytes(b"notes")

    with Database(cfg.db_path) as db:
        db.init_schema()
        new_backup = Path(db.migration_backup_path)

    remaining = _backups(cfg.db_path)
    assert len(remaining) == 3
    assert new_backup in remaining
    assert old[3] in remaining
    assert old[2] in remaining
    assert old[0] not in remaining
    assert old[1] not in remaining
    assert unrelated_a.exists()
    assert unrelated_b.exists()


def test_name_collision_gets_a_suffix_and_never_overwrites(make_config, monkeypatch):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    pinned = cfg.db_path.name + ".pre-v1-20261112T160000Z.bak"
    existing = cfg.db_path.parent / pinned
    existing.write_bytes(b"sentinel-do-not-overwrite")

    class _FixedDatetime:
        @classmethod
        def now(cls, tz=None):
            return real_datetime(2026, 11, 12, 16, 0, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(storage_module, "datetime", _FixedDatetime)

    with Database(cfg.db_path) as db:
        db.init_schema()
        assert db.migration_backup_path is not None
        assert Path(db.migration_backup_path).name == (
            cfg.db_path.name + ".pre-v1-20261112T160000Z-1.bak"
        )

    assert existing.read_bytes() == b"sentinel-do-not-overwrite"
    suffixed = cfg.db_path.parent / (
        cfg.db_path.name + ".pre-v1-20261112T160000Z-1.bak"
    )
    assert suffixed.exists()
    conn = sqlite3.connect(suffixed.as_uri() + "?mode=ro", uri=True)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_open_readonly_and_worker_never_back_up(make_config):
    cfg = make_config()
    _make_v1_db(cfg.db_path)

    ro = Database.open_readonly(cfg.db_path)
    try:
        assert ro.migration_backup_path is None
        assert ro.migrated_from_version is None
        assert ro.conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        ro.close()

    worker = Database.open_worker(cfg.db_path)
    try:
        assert worker.migration_backup_path is None
        assert worker.migrated_from_version is None
    finally:
        worker.close()

    assert _backups(cfg.db_path) == []
    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conn.close()


def test_wal_committed_rows_are_captured_consistently(make_config):
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)

    writer = sqlite3.connect(str(cfg.db_path), isolation_level=None)
    try:
        assert writer.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal"
        writer.execute("PRAGMA wal_autocheckpoint = 0")
        writer.execute("BEGIN")
        writer.execute(
            "INSERT INTO text_spans(page_uid, block_no, line_no, span_no, text, "
            "x0, y0, x1, y1) VALUES(?, 1, 0, 0, 'WAL-COMMITTED', 5.0, 6.0, 7.0, 8.0)",
            (puid,),
        )
        writer.execute("COMMIT")
        expected_spans = writer.execute(
            "SELECT COUNT(*) FROM text_spans"
        ).fetchone()[0]
        before = _snapshot(cfg.db_path)
        assert before["text_spans"] == expected_spans == 2

        with Database(cfg.db_path) as db:
            db.init_schema()
            assert db.migrated_from_version == 1
            backup = Path(db.migration_backup_path)
        assert _snapshot(backup) == before
        conn = sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)
        try:
            texts = {
                row[0]
                for row in conn.execute("SELECT text FROM text_spans")
            }
        finally:
            conn.close()
        assert texts == {"GRUNNMYND", "WAL-COMMITTED"}
    finally:
        writer.close()


def test_backup_verification_checks_row_counts(make_config, monkeypatch):
    """A backup missing a row is rejected and the original is not migrated."""
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    _pin_wal(cfg.db_path)
    before = _sha256(cfg.db_path)

    real_verify = Database._verify_backup

    def _drop_one_row_then_verify(self, target, expected_user_version):
        conn = sqlite3.connect(str(target), isolation_level=None)
        try:
            conn.execute("DELETE FROM text_spans")
            conn.commit()
        finally:
            conn.close()
        return real_verify(self, target, expected_user_version)

    monkeypatch.setattr(Database, "_verify_backup", _drop_one_row_then_verify)

    db = Database(cfg.db_path)
    try:
        with pytest.raises(BackupError, match="row count differs"):
            db.init_schema()
    finally:
        db.close()

    assert _backups(cfg.db_path) == []
    assert _sha256(cfg.db_path) == before
    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conn.close()


def test_concurrent_open_creates_one_backup_and_one_migration(make_config):
    """Two processes/threads opening the same old DB: the loser backs up nothing."""
    import threading

    cfg = make_config()
    _make_v1_db(cfg.db_path)
    # Put the file in WAL first: two simultaneous DELETE->WAL conversions can
    # truthfully fail with "database is locked" in the existing constructor,
    # which is unrelated to the backup guarantee under test here.
    _pin_wal(cfg.db_path)
    barrier = threading.Barrier(2, timeout=30)
    results: list[tuple[str | None, int | None]] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def _open_and_migrate():
        try:
            db = Database(cfg.db_path)
            try:
                barrier.wait()
                db.init_schema()
                outcome = (db.migration_backup_path, db.migrated_from_version)
            finally:
                db.close()
            with lock:
                results.append(outcome)
        except BaseException as exc:  # pragma: no cover - failure detail
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=_open_and_migrate) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == []
    assert len(results) == 2
    backed_up = [row for row in results if row[0] is not None]
    skipped = [row for row in results if row[0] is None]
    assert len(backed_up) == 1, results
    assert len(skipped) == 1, results
    assert backed_up[0][1] == 1
    assert skipped[0][1] is None
    assert len(_backups(cfg.db_path)) == 1
    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert conn.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()[0] == str(SCHEMA_VERSION)
    finally:
        conn.close()


def test_fallback_vacuum_into_when_backup_api_unavailable(make_config, monkeypatch):
    """The checkpoint/VACUUM INTO fallback still produces a verified backup."""
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    before = _snapshot(cfg.db_path)
    real_connect = sqlite3.connect

    class _NoBackupConnection:
        backup = None  # hide the real sqlite3.Connection.backup

        def __init__(self, conn):
            self._conn = conn

        def execute(self, *args, **kwargs):
            return self._conn.execute(*args, **kwargs)

        def close(self):
            return self._conn.close()

        def __getattr__(self, name):
            return getattr(self._conn, name)

    def _source(self):
        return _NoBackupConnection(
            real_connect(str(self.db_path), isolation_level=None)
        )

    monkeypatch.setattr(Database, "_open_backup_source", _source)

    with Database(cfg.db_path) as db:
        db.init_schema()
        backup = Path(db.migration_backup_path)
    assert backup.exists()
    assert _snapshot(backup) == before
    conn = sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conn.close()


def test_copy_refuses_existing_target_and_never_deletes_it(make_config):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    target = cfg.db_path.parent / "already-there.bak"
    target.write_bytes(b"a real file that must survive")

    db = Database(cfg.db_path)
    try:
        with pytest.raises(BackupError, match="already exists"):
            db._copy_database_to(target)
    finally:
        db.close()
    assert target.read_bytes() == b"a real file that must survive"


def test_verified_backup_restores_the_pre_migration_database(make_config):
    cfg = make_config()
    _make_v1_db(cfg.db_path)
    with Database(cfg.db_path) as db:
        db.init_schema()
        backup = Path(db.migration_backup_path)
    assert backup.exists()

    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(cfg.db_path) + suffix)
        if sidecar.exists():
            sidecar.unlink()
    cfg.db_path.write_bytes(backup.read_bytes())

    conn = sqlite3.connect(str(cfg.db_path))
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert conn.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()[0] == "1"
        assert conn.execute("SELECT text FROM text_spans").fetchone()[0] == (
            "GRUNNMYND"
        )
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "drawing_identities" not in tables
    finally:
        conn.close()
