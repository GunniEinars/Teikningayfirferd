"""Read-only authoritative review-state snapshot for bulk-review acceptance.

Usage:
    python db_snapshot.py --db <bim_review.sqlite3> [--out <json>]

Reads only. Never opens a write transaction and never modifies the database
(connect in read-only mode). Emits rows, review events, and aggregate counts so
the acceptance probe can compare UI claims with authoritative SQLite state.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path


def _readonly_connect(path: Path) -> sqlite3.Connection:
    uri = f"file:{path.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    return con


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out")
    args = parser.parse_args()
    db = Path(args.db)
    if not db.is_file():
        raise SystemExit(f"database not found: {db}")
    con = _readonly_connect(db)
    try:
        findings = [
            dict(row)
            for row in con.execute(
                "SELECT visual_finding_id AS id, review_status, review_revision, "
                "review_note, reviewed_by, reviewed_at FROM visual_findings "
                "ORDER BY visual_finding_id"
            )
        ]
        events = [
            dict(row)
            for row in con.execute(
                "SELECT event_id, finding_kind, finding_id, previous_status, "
                "new_status, note, reviewed_by, reviewed_at, expected_revision, "
                "resulting_revision, origin FROM review_events "
                "ORDER BY event_id"
            )
        ]
        counts: dict[str, int] = {}
        for row in findings:
            status = row["review_status"] or "unreviewed"
            counts[status] = counts.get(status, 0) + 1
        run_row = con.execute(
            "SELECT run_id FROM runs ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        payload = {
            "db": str(db),
            "run_id": run_row["run_id"] if run_row else None,
            "total": len(findings),
            "counts": counts,
            "findings": findings,
            "events": events,
            "event_count": len(events),
            "revision_sum": sum(int(row["review_revision"] or 0) for row in findings),
        }
    finally:
        con.close()
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
