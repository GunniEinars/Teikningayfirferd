"""Verify the PHASE 3C-1 fixture database after the native UI probe.

Read-only. Confirms that the one-click confirm wrote exactly one normal review
event through the production review path, that the second candidate did too, and
that the needs-confirmation draft was never persisted.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from bim_engine import constants  # noqa: E402


def _events(db: sqlite3.Connection, run_id: str, finding_id: int) -> list[sqlite3.Row]:
    return list(
        db.execute(
            "SELECT * FROM review_events WHERE run_id = ? AND finding_id = ? "
            "AND finding_kind = ? ORDER BY event_id",
            (run_id, finding_id, constants.REVIEW_KIND_PHASE3),
        )
    )


def _finding(db: sqlite3.Connection, run_id: str, finding_id: int) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM findings WHERE run_id = ? AND finding_id = ?",
        (run_id, finding_id),
    ).fetchone()
    if row is None:
        raise SystemExit(f"finding {finding_id} missing from run {run_id}")
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--probe-result", default="")
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)

    fixture = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
    db_path = (
        Path(fixture["root"])
        / "engine"
        / fixture["project_id"]
        / "data"
        / "bim_review.sqlite3"
    )
    if not db_path.exists():
        raise SystemExit(f"database not found: {db_path}")
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        probe = (
            json.loads(Path(args.probe_result).read_text(encoding="utf-8"))
            if args.probe_result
            else None
        )
        expected = fixture["expected"]
        run_a = fixture["run_a"]
        run_b = fixture["run_b"]
        reviewer = fixture["reviewer"]

        checks: list[dict[str, object]] = []

        def check(name: str, condition: bool, detail: object = None) -> None:
            checks.append({"name": name, "pass": bool(condition), "detail": detail})

        status_labels = {"accepted": "Samþykkt", "deferred": "Frestað"}
        for label, status in (("accepted_candidate", "accepted"), ("deferred_candidate", "deferred")):
            info = expected[label]
            fid = int(info["finding_id"])
            row = _finding(db, run_b, fid)
            events = _events(db, run_b, fid)
            check(f"{label}:status", row["review_status"] == status, row["review_status"])
            check(f"{label}:revision", int(row["review_revision"] or 0) == 1, row["review_revision"])
            check(f"{label}:one_event", len(events) == 1, len(events))
            if events:
                event = events[-1]
                check(f"{label}:expected_revision", int(event["expected_revision"] or 0) == 0, event["expected_revision"])
                check(f"{label}:resulting_revision", int(event["resulting_revision"] or 0) == 1, event["resulting_revision"])
                check(f"{label}:new_status", event["new_status"] == status, event["new_status"])
                check(f"{label}:origin", event["origin"] == constants.REVIEW_ORIGIN_HUMAN_LOCAL, event["origin"])
                # The UI save is attributed to the current Windows reviewer,
                # not to the fixture's run-A reviewer name.
                check(f"{label}:reviewer_present", bool((event["reviewed_by"] or "").strip()), event["reviewed_by"])
            note = row["review_note"] or ""
            expected_note = info["note"]
            check(
                f"{label}:note_head",
                note.startswith(
                    "Staðfest eftir endurgreiningu. Fyrri ákvörðun: "
                    f"{status_labels[info['status']]} "
                ),
                note.split("\n")[0] if note else "",
            )
            check(f"{label}:note_records_previous", note.endswith("\n" + expected_note), note)
            if probe:
                ui_note = probe["journeys"]["1-accepted-candidate"]["saved_note"] if label == "accepted_candidate" else probe["journeys"]["2-deferred-candidate"]["saved_note"]
                check(f"{label}:db_matches_ui_note", note == ui_note, {"db": note, "ui": ui_note})

        rejected = expected["rejected_needs"]
        rid = int(rejected["finding_id"])
        rrow = _finding(db, run_b, rid)
        r_events_b = _events(db, run_b, rid)
        # Run A and Run B have independent finding ids; locate the run-A
        # occurrence by its rule identity rather than the run-B id.
        run_a_rejected = db.execute(
            "SELECT finding_id FROM findings WHERE run_id = ? AND rule_id = 'R-E1'",
            (run_a,),
        ).fetchone()
        r_events_a = _events(db, run_a, int(run_a_rejected["finding_id"])) if run_a_rejected else []
        check("rejected:still_unreviewed", rrow["review_status"] == "unreviewed", rrow["review_status"])
        check("rejected:revision_zero", int(rrow["review_revision"] or 0) == 0, rrow["review_revision"])
        check("rejected:no_run_b_event", len(r_events_b) == 0, len(r_events_b))
        check("rejected:run_a_event_preserved", len(r_events_a) == 1 and r_events_a[0]["new_status"] == "rejected", len(r_events_a))

        evidence = expected["evidence_changed_needs"]
        eid = int(evidence["finding_id"])
        erow = _finding(db, run_b, eid)
        e_events_b = _events(db, run_b, eid)
        check("evidence_changed:still_unreviewed", erow["review_status"] == "unreviewed", erow["review_status"])
        check("evidence_changed:no_run_b_event", len(e_events_b) == 0, len(e_events_b))

        # Run A's four human decisions are preserved and untouched.
        all_a = list(
            db.execute(
                "SELECT * FROM review_events WHERE run_id = ? ORDER BY event_id",
                (run_a,),
            )
        )
        check("run_a:four_events_preserved", len(all_a) == 4, len(all_a))

        passed = all(item["pass"] for item in checks)
        output = {
            "database": str(db_path),
            "run_a": run_a,
            "run_b": run_b,
            "checks": checks,
            "passed": sum(1 for item in checks if item["pass"]),
            "failed": [item for item in checks if not item["pass"]],
            "pass": passed,
        }
        rendered = json.dumps(output, indent=2, ensure_ascii=False)
        if args.out:
            Path(args.out).write_text(rendered, encoding="utf-8")
        print(rendered)
        return 0 if passed else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
