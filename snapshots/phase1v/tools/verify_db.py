"""Read-only verification of the Phase 1V disposable review database.

Run after the native probe, against the isolated fixture only:

    .venv-ocr\\Scripts\\python.exe snapshots/phase1v/tools/verify_db.py \
        --fixture %TEMP%/kilo/phase1v/gui/fixture.json \
        --native snapshots/phase1v/native-acceptance.json

It asserts that the two native saves appended independent review_events rows,
incremented the finding revision and left the stale synthetic row undecided.
It merges a sanitized ``db_verification`` block into native-acceptance.json.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

STALE_RUN_ID = "vrun-phase1v-synthetic-stale"
EXPECTED_NOTES = {
    "phase1v saved decision note",
    "phase1v save and next note",
}


def _db_path(fixture_root: Path, project_id: str) -> Path:
    registry = json.loads((fixture_root / "app" / "projects.json").read_text(encoding="utf-8"))
    project = next(p for p in registry["projects"] if p["id"] == project_id)
    return Path(project["engine_data_dir"]) / "bim_review.sqlite3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--native", required=True)
    args = parser.parse_args(argv)

    fixture_path = Path(args.fixture).resolve()
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    root = Path(fixture["root"])
    project_a = fixture["projects"]["A"]
    project_id = project_a["project_id"]
    run_id = project_a["run_id"]
    undecided = [
        f for f in project_a["findings"] if not f["machine_stale"] and f["review_status"] == "unreviewed"
    ]
    stale_id = project_a["stale_finding_id"]
    saved_ids = [f["finding_id"] for f in undecided[:2]]
    expected_remaining = [f["finding_id"] for f in undecided[2:]]

    conn = sqlite3.connect(f"file:{_db_path(root, project_id)}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        findings = {
            int(row["visual_finding_id"]): dict(row)
            for row in conn.execute(
                "SELECT visual_finding_id, visual_run_id, review_status, review_revision, "
                "review_note, reviewed_by FROM visual_findings WHERE run_id = ?",
                (run_id,),
            )
        }
        events = [
            dict(row)
            for row in conn.execute(
                "SELECT event_id, finding_kind, finding_id, previous_status, new_status, "
                "note, expected_revision, resulting_revision, reviewed_by "
                "FROM review_events WHERE run_id = ? AND finding_kind = 'visual_finding' "
                "ORDER BY event_id",
                (run_id,),
            )
        ]
    finally:
        conn.close()

    saved_checks = []
    for finding_id in saved_ids:
        row = findings.get(finding_id, {})
        finding_events = [e for e in events if int(e["finding_id"]) == finding_id]
        saved_checks.append(
            {
                "finding_id": finding_id,
                "present": bool(row),
                "review_status": row.get("review_status"),
                "review_revision": row.get("review_revision"),
                "note_present": bool(row.get("review_note")),
                "status_accepted": row.get("review_status") == "accepted",
                "revision_incremented": int(row.get("review_revision") or 0) == 1,
                "event_count": len(finding_events),
                "single_event": len(finding_events) == 1,
                "event_new_status": finding_events[0]["new_status"] if finding_events else None,
                "event_resulting_revision": (
                    finding_events[0]["resulting_revision"] if finding_events else None
                ),
                "event_expected_revision": (
                    finding_events[0]["expected_revision"] if finding_events else None
                ),
                "event_note_expected": (
                    finding_events[0]["note"] in EXPECTED_NOTES if finding_events else False
                ),
                "reviewed_by_present": bool(row.get("reviewed_by")),
            }
        )

    stale_row = findings.get(stale_id, {})
    stale_events = [e for e in events if int(e["finding_id"]) == stale_id]
    current_rows = [
        row for row in findings.values() if str(row.get("visual_run_id")) != STALE_RUN_ID
    ]
    current_undecided = [
        int(row["visual_finding_id"])
        for row in current_rows
        if row.get("review_status") == "unreviewed"
    ]
    current_accepted = [
        int(row["visual_finding_id"])
        for row in current_rows
        if row.get("review_status") == "accepted"
    ]
    current_rejected = [
        int(row["visual_finding_id"])
        for row in current_rows
        if row.get("review_status") == "rejected"
    ]

    verification = {
        "database": "isolated disposable Phase 1V fixture (read-only connection)",
        "run_id": run_id,
        "saved_findings": saved_checks,
        "all_saves_pass": all(
            c["present"]
            and c["status_accepted"]
            and c["revision_incremented"]
            and c["single_event"]
            and c["event_new_status"] == "accepted"
            and int(c["event_resulting_revision"] or 0) == 1
            and c["event_expected_revision"] is not None
            and int(c["event_expected_revision"]) == 0
            and c["event_note_expected"]
            and c["reviewed_by_present"]
            for c in saved_checks
        ),
        "stale_row": {
            "finding_id": stale_id,
            "present": bool(stale_row),
            "review_status": stale_row.get("review_status"),
            "review_revision": stale_row.get("review_revision"),
            "undecided": stale_row.get("review_status") == "unreviewed",
            "revision_zero": int(stale_row.get("review_revision") or 0) == 0,
            "event_count": len(stale_events),
            "no_events": len(stale_events) == 0,
        },
        "current_counts": {
            "total": len(current_rows),
            "accepted": len(current_accepted),
            "rejected": len(current_rejected),
            "undecided": len(current_undecided),
            "undecided_ids": sorted(current_undecided),
            "expected_remaining_undecided_ids": sorted(expected_remaining),
        },
        "stale_row_untouched": (
            bool(stale_row)
            and stale_row.get("review_status") == "unreviewed"
            and int(stale_row.get("review_revision") or 0) == 0
            and len(stale_events) == 0
        ),
    }
    verification["pass"] = (
        verification["all_saves_pass"]
        and verification["stale_row_untouched"]
        and verification["current_counts"]["accepted"] == 3
        and verification["current_counts"]["rejected"] == 1
        and verification["current_counts"]["undecided"] == 1
        and verification["current_counts"]["undecided_ids"]
        == verification["current_counts"]["expected_remaining_undecided_ids"]
    )

    native_path = Path(args.native).resolve()
    native = json.loads(native_path.read_text(encoding="utf-8"))
    native["db_verification"] = verification
    native["summary"]["db_verification_pass"] = verification["pass"]
    native["summary"]["all_checks_passed"] = bool(
        native["summary"]["all_recorded_checks_passed"] and verification["pass"]
    )
    native_path.write_text(json.dumps(native, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(verification, indent=2, ensure_ascii=False))
    return 0 if verification["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
