"""Verify the isolated review-visibility fixture's authoritative SQLite state.

This script never creates or changes review state. It reads the disposable
fixture database produced by `snapshots/bulk_review/tools/build_fixture.py` after
the native single/bulk/restart/results-filter probes and asserts the expected
final statuses, revisions and append-only event chain.

Run:
    python snapshots/review_visibility_unification/tools/verify_sqlite.py \
      --db %TEMP%/kilo/core_results_9/bulk/engine/prj-coreresults9a01/data/bim_review.sqlite3 \
      --out snapshots/review_visibility_unification/native-sqlite.json
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
from pathlib import Path

EXPECTED_STATUS_COUNTS = {"accepted": 21, "rejected": 9, "deferred": 4, "resolved": 4}
EXPECTED_REJECTED = [2, 4, 18, 20, 30, 32, 33, 35, 37]
EXPECTED_EVENTS = 31


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    db_path = Path(args.db).resolve()
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        rows = [
            dict(row)
            for row in con.execute(
                "SELECT visual_finding_id, review_status, review_revision, review_note "
                "FROM visual_findings ORDER BY visual_finding_id"
            )
        ]
        events = [
            dict(row)
            for row in con.execute(
                "SELECT finding_kind, finding_id, previous_status, new_status, "
                "expected_revision, resulting_revision "
                "FROM review_events ORDER BY event_id"
            )
        ]
        status_counts = dict(collections.Counter(row["review_status"] for row in rows))
        rejected = [row["visual_finding_id"] for row in rows if row["review_status"] == "rejected"]
        revisions = {row["visual_finding_id"]: row["review_revision"] for row in rows}
        assert len(rows) == 38, len(rows)
        assert status_counts == EXPECTED_STATUS_COUNTS, status_counts
        assert rejected == EXPECTED_REJECTED, rejected
        assert len(events) == EXPECTED_EVENTS, len(events)
        for event in events:
            assert event["finding_kind"] == "visual_finding", event
            expected = event["expected_revision"]
            resulting = event["resulting_revision"]
            if expected is not None:
                assert resulting == expected + 1, event
        for finding_id, revision in revisions.items():
            finding_events = [e for e in events if e["finding_id"] == finding_id]
            if finding_events:
                assert max(e["resulting_revision"] for e in finding_events) == revision, (
                    finding_id,
                    revision,
                    finding_events,
                )
        result = {
            "database": "disposable synthetic fixture (path redacted)",
            "findings": len(rows),
            "status_counts": status_counts,
            "rejected_ids": rejected,
            "accepted_ids": [row["visual_finding_id"] for row in rows if row["review_status"] == "accepted"],
            "deferred_ids": [row["visual_finding_id"] for row in rows if row["review_status"] == "deferred"],
            "resolved_ids": [row["visual_finding_id"] for row in rows if row["review_status"] == "resolved"],
            "review_events": len(events),
            "revision_sequences": {
                str(fid): [e["resulting_revision"] for e in events if e["finding_id"] == fid]
                for fid in sorted({e["finding_id"] for e in events})
            },
            "assertions": {
                "38 findings": True,
                "status counts exact": True,
                "rejected ids exact": True,
                "31 append-only events": True,
                "each non-null expected revision advanced by one": True,
                "every finding revision equals its last event revision": True,
            },
        }
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
