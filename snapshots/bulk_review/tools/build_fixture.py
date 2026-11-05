"""Build the disposable 38-finding bulk-review acceptance fixture.

This reuses the preserved CORE-RESULTS-9 synthetic production-pipeline fixture
(two findings, real PDFs and native evidence), then clones the visual findings
to 38 rows in the isolated project database. It is test tooling only and never
touches installed user data.

Run:
    python snapshots/bulk_review/tools/build_fixture.py --force
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CORE_BUILDER = REPO / "snapshots" / "core_results_9" / "tools" / "build_fixture.py"
DEFAULT_ROOT = Path(tempfile.gettempdir()) / "kilo" / "core_results_9" / "bulk"
DEFAULT_COUNT = 38
PROJECT_A = "prj-coreresults9a01"


def _clone_findings(db_path: Path, count: int) -> dict:
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT * FROM visual_findings ORDER BY visual_finding_id"
        ).fetchall()
        if len(rows) != 2:
            raise SystemExit(
                f"expected the preserved 2-finding CORE-RESULTS-9 fixture, got {len(rows)}"
            )
        columns = [row[1] for row in con.execute("PRAGMA table_info(visual_findings)")]
        insert_columns = [column for column in columns if column != "visual_finding_id"]
        statement = (
            f"INSERT INTO visual_findings ({','.join(insert_columns)}) "
            f"VALUES ({','.join('?' for _ in insert_columns)})"
        )
        with con:
            existing = int(
                con.execute("SELECT COUNT(*) FROM visual_findings").fetchone()[0]
            )
            for index in range(existing + 1, count + 1):
                source = dict(rows[(index - 1) % len(rows)])
                source["fingerprint"] = hashlib.sha256(
                    f"bulk-review-synthetic-{index}".encode("utf-8")
                ).hexdigest()
                source["title_is"] = f"{source['title_is']} (sýnishorn {index})"
                con.execute(statement, [source[column] for column in insert_columns])
            final = int(
                con.execute("SELECT COUNT(*) FROM visual_findings").fetchone()[0]
            )
            statuses = {
                row[0]: row[1]
                for row in con.execute(
                    "SELECT review_status, COUNT(*) FROM visual_findings "
                    "GROUP BY review_status"
                )
            }
        return {"count": final, "statuses": statuses}
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    normalized = str(root).lower().replace("\\", "/")
    if "core_results_9" not in normalized or "/bulk" not in normalized:
        raise SystemExit(
            "refusing to clean a root outside the disposable core_results_9/bulk fixture"
        )
    if args.count < 2:
        raise SystemExit("--count must be at least 2")
    if root.exists() and not args.force:
        raise SystemExit(f"fixture root already exists: {root} (use --force)")
    if root.exists():
        shutil.rmtree(root)
    subprocess.run(
        [sys.executable, str(CORE_BUILDER), "--root", str(root), "--force"],
        check=True,
    )
    db_path = root / "engine" / PROJECT_A / "data" / "bim_review.sqlite3"
    if not db_path.exists():
        raise SystemExit(f"engine database missing: {db_path}")
    summary = _clone_findings(db_path, args.count)
    fixture_path = root / "fixture.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    fixture["bulk_review"] = summary
    fixture_path.write_text(
        json.dumps(fixture, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "root": str(root),
                "project_id": PROJECT_A,
                "run_id": fixture["projects"]["A"]["run_id"],
                **summary,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
