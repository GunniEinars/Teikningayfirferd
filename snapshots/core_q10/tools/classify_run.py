"""CORE-Q10 reproducible read-only grid-axis classification.

Runs the production :func:`bim_engine.grid_axes.classify_run_grid_axes`
projection over an isolated/disposable run database and writes JSON evidence.
It never writes to the database, the installed production directory, or any
comparison/finding table.

Usage:
    python classify_run.py --db <disposable.sqlite3> --out <json>
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.grid_axes import classify_run_grid_axes  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

INSTALLED_ROOT = Path.home() / "AppData" / "Local" / "Teikningayfirferd"


def _refuse_installed(path: Path) -> None:
    try:
        path.resolve().relative_to(INSTALLED_ROOT.resolve())
    except ValueError:
        return
    raise SystemExit(
        "refusing to read the installed production data directory; use a "
        "disposable copy"
    )


class _ReadOnlyDatabase:
    """Minimal read-only adapter accepted by the classifier."""

    def __init__(self, connection: sqlite3.Connection):
        self.conn = connection

    def get_page_geometry(self, page_uid: str):
        return Database.get_page_geometry(self, page_uid)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    db_path = Path(args.db)
    _refuse_installed(db_path)
    if not db_path.exists():
        raise SystemExit(f"database not found: {db_path}")

    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        database = _ReadOnlyDatabase(connection)
        run_id = connection.execute(
            "SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1"
        ).fetchone()[0]
        projection = classify_run_grid_axes(database, run_id)
        # Rank-based presentation labels: never a source file name, drawing
        # number, project name or customer identifier.
        pages = connection.execute(
            "SELECT rp.page_uid FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id=? ORDER BY rf.run_file_id, rp.page_index",
            (run_id,),
        ).fetchall()
        projection["sheet_labels"] = {
            str(row[0]): f"SHEET-{index:03d}"
            for index, row in enumerate(pages, start=1)
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(projection, indent=1, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(projection["summary"], indent=1))
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
