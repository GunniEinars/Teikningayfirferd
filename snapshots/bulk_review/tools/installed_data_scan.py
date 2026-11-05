"""Aggregate-only integrity scan of an installed Teikningayfirferd data root.

The output deliberately contains no project names, paths, drawing identifiers or
review notes: only file/byte counts, database count, integrity status and
aggregate row counts. Use it on the pre-upgrade backup and on the live data root
to prove the installer preserved user data.

Run:
    python snapshots/bulk_review/tools/installed_data_scan.py ^
        --root <data-root> --label pre-upgrade ^
        --out snapshots/bulk_review/installed-pre-upgrade.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

TABLES = ("runs", "findings", "visual_findings", "review_events")


def scan(root: Path, label: str) -> dict:
    files = [path for path in root.rglob("*") if path.is_file()]
    databases = sorted(root.rglob("*.sqlite3"))
    totals = {table: 0 for table in TABLES}
    failures: list[str] = []
    hashes: list[str] = []
    database_bytes = 0
    for database in databases:
        database_bytes += database.stat().st_size
        hashes.append(hashlib.sha256(database.read_bytes()).hexdigest())
        try:
            # `immutable=1` guarantees this audit cannot create or modify
            # SQLite `-wal`/`-shm` sidecars in a backup.
            connection = sqlite3.connect(
                "file:"
                + str(database).replace("\\", "/")
                + "?mode=ro&immutable=1",
                uri=True,
            )
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                failures.append(
                    f"{database.name}: integrity={integrity}"
                )
            for table in TABLES:
                try:
                    totals[table] += connection.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    ).fetchone()[0]
                except sqlite3.Error:
                    pass
            connection.close()
        except sqlite3.Error as exc:
            failures.append(f"{database.name}: {exc}")
    composite = hashlib.sha256(
        "\n".join(sorted(hashes)).encode("ascii")
    ).hexdigest()
    return {
        "label": label,
        "files": len(files),
        "bytes": sum(path.stat().st_size for path in files),
        "database_count": len(databases),
        "database_bytes": database_bytes,
        "database_composite_sha256": composite,
        "integrity_failures": failures,
        "totals": totals,
        "note": (
            "File/byte counts include SQLite -wal/-shm sidecars; the database "
            "composite covers only the 18 .sqlite3 files and is the stable "
            "pre/post comparison."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = scan(Path(args.root), args.label)
    Path(args.out).write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
