"""Observe the filesystem effects of a read-only SQLite connection (CORE-Q12R2).

This tool does not modify the source database. It copies the database and any
existing sidecars into a fresh temporary directory, records the directory state,
opens the copy with the same ``mode=ro`` URI used by the package builder, performs
one representative read, closes, and records the resulting directory state.

It deliberately does **not** use SQLite ``immutable=1``: the source database can
change between runs, so immutable mode would be unsafe evidence.

Usage:
    python snapshots/core_q12/tools/observe_sqlite_sidecars.py \
        --db <disposable.sqlite3> --out snapshots/core_q12/data/sqlite-sidecar-observation.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import tempfile
from pathlib import Path


def _files(directory: Path) -> dict[str, int]:
    return {
        path.name: path.stat().st_size
        for path in sorted(directory.iterdir())
        if path.is_file()
    }


def observe(db_path: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="q12r2-sidecar-") as directory:
        work = Path(directory)
        target = work / db_path.name
        shutil.copy2(db_path, target)
        for suffix in ("-wal", "-shm"):
            sidecar = db_path.with_name(db_path.name + suffix)
            if sidecar.exists():
                shutil.copy2(sidecar, work / sidecar.name)
        initial = _files(work)
        connection = sqlite3.connect(
            f"file:{target.resolve().as_posix()}?mode=ro", uri=True
        )
        try:
            journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
            connection.execute("SELECT COUNT(*) FROM runs").fetchone()
            connection.execute("SELECT COUNT(*) FROM run_pages").fetchone()
        finally:
            connection.close()
        after_first = _files(work)
        connection = sqlite3.connect(
            f"file:{target.resolve().as_posix()}?mode=ro", uri=True
        )
        try:
            connection.execute("SELECT COUNT(*) FROM runs").fetchone()
        finally:
            connection.close()
        after_second = _files(work)
    created = sorted(set(after_first) - set(initial))
    removed = sorted(set(initial) - set(after_first))
    modified = sorted(
        name
        for name in set(initial) & set(after_first)
        if initial[name] != after_first[name]
    )
    return {
        "scope": "CORE-Q12R2 read-only SQLite sidecar observation",
        "journal_mode": str(journal_mode),
        "source_had_wal_sidecar": db_path.with_name(db_path.name + "-wal").exists(),
        "source_had_shm_sidecar": db_path.with_name(db_path.name + "-shm").exists(),
        "initial_files": initial,
        "after_first_read": after_first,
        "after_second_read": after_second,
        "created_by_first_read": created,
        "removed_by_first_read": removed,
        "modified_by_first_read": modified,
        "second_read_changed_sizes": after_first != after_second,
        "immutable_mode_used": False,
        "note": (
            "The builder uses a mode=ro SQLite URI. A read-only connection to a "
            "WAL database can still create or touch -wal/-shm sidecars because "
            "SQLite must map the shared-memory index. This observation records "
            "the actual effect on a copy; it does not use immutable mode, which "
            "would be unsafe for a changing database."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    source = Path(args.db)
    installed = (Path.home() / "AppData" / "Local" / "Teikningayfirferd").resolve()
    if source.resolve() == installed or installed in source.resolve().parents:
        raise SystemExit("refusing the installed production data directory")
    payload = observe(source)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
