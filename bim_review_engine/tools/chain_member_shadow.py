"""EV-3A — DEV-only wrapper for the inert chain-member shadow.

This command is **not** imported by the bridge (``bim_bridge.py``), the desktop
shell, Rust, the detection pipeline or any other tool. It exists so the shadow
definition can be exercised against a disposable persisted run.

Usage (from ``bim_review_engine``)::

    python tools/chain_member_shadow.py --data-root "%TEMP%\\kilo\\ev3a\\run"
    python tools/chain_member_shadow.py --db path\\to\\bim_review.sqlite3 --run-id <id>
    python tools/chain_member_shadow.py --data-root ... --detail-out "%TEMP%\\kilo\\ev3a\\detail.json"

Default output is a counts-only JSON block (no page identifiers, annotation
keys, drawing text, values or file names). ``--detail-out`` writes the private
records to an explicit path chosen by the operator; those records are evidence
pointers and must not be published.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine.dimension_chain_member import (  # noqa: E402
    shadow_chain_member_contradictions,
)

DB_FILENAME = "bim_review.sqlite3"


def _open_ro(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EV-3A chain-member shadow (read-only).")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--data-root", help="Directory containing bim_review.sqlite3")
    source.add_argument("--db", help="SQLite database path")
    parser.add_argument("--run-id", help="Run id (default: latest run)")
    parser.add_argument(
        "--detail-out",
        help="Private path for the record list (never publish this file)",
    )
    args = parser.parse_args(argv)

    db_path = Path(args.db) if args.db else Path(args.data_root) / DB_FILENAME
    if not db_path.is_file():
        print(f"database not found: {db_path.name}", file=sys.stderr)
        return 2
    conn = _open_ro(db_path)
    try:
        run_id = args.run_id or _latest_run(conn)
        if not run_id:
            print("no run found", file=sys.stderr)
            return 2
        result = shadow_chain_member_contradictions(conn, run_id)
    finally:
        conn.close()

    print(json.dumps(result.to_counts_dict(), indent=2, sort_keys=True))
    if args.detail_out:
        detail_path = Path(args.detail_out)
        detail_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "note": (
                "private evidence pointers; annotation keys and coordinates are "
                "not for publication"
            ),
            "version": result.version,
            "counts": dict(result.counts),
            "records": [record.to_dict() for record in result.records],
        }
        detail_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
