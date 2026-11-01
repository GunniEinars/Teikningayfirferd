"""CORE-Q4: compare the 44-sheet reference before/after and inspect the 15 rows.

Read-only over two disposable persisted reference runs. Reports:

* overall status/subject/comparison counts;
* every changed annotation row and its classification;
* for each of the 15 previously identified candidate-window rows: whether the
  footprint now reconstructs, whether it is re-verifiable by ``rectangle_at``,
  whether any eligible printed mark exists, and whether any subject/comparison
  changed.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.extraction import page_frame_size  # noqa: E402
from bim_engine.spatial_geometry import SpatialIndex  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def annotations(db, run_id):
    db.row_factory = sqlite3.Row
    return {
        row["annotation_key"]: dict(row)
        for row in db.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ?", (run_id,)
        )
    }


def run_id_of(db):
    return db.execute(
        "SELECT run_id FROM dimension_annotations LIMIT 1"
    ).fetchone()[0]


def mark_of(row):
    evidence = json.loads(row["evidence_json"] or "{}")
    return evidence.get("mark_association") or {}


def association_of(row):
    if not row["association_json"]:
        return None
    return json.loads(row["association_json"]) or None


def classify(before, after):
    b_assoc = association_of(before)
    a_assoc = association_of(after)
    b_status = before["property_status"]
    a_status = after["property_status"]
    if before["identity_scope"] != after["identity_scope"]:
        if before["identity_scope"] and not after["identity_scope"]:
            return "subject_lost"
        if not before["identity_scope"] and after["identity_scope"]:
            return "subject_gained"
        return "subject_changed"
    if b_status == "none" and a_status == "geometric_extent_only":
        return "footprint_recovered"
    if b_status == "none" and a_status == "ambiguous_geometry":
        return "footprint_recovered_ambiguous"
    if b_status == "ambiguous_geometry" and a_status == "geometric_extent_only":
        return "variant_ambiguity_resolved"
    if b_status == a_status and b_assoc and a_assoc:
        if b_assoc.get("footprint") != a_assoc.get("footprint"):
            return "footprint_bounds_refined"
    if b_status == a_status:
        return "no_engineering_change"
    return "other"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before-db", required=True)
    parser.add_argument("--after-db", required=True)
    parser.add_argument(
        "--truncation",
        default=str(REPO / "snapshots" / "core_q2" / "truncation-diagnostic.json"),
    )
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    before_db = Database(args.before_db)
    after_db = Database(args.after_db)
    before_db.conn.row_factory = sqlite3.Row
    after_db.conn.row_factory = sqlite3.Row
    run_before = run_id_of(before_db.conn)
    run_after = run_id_of(after_db.conn)
    rows_before = annotations(before_db.conn, run_before)
    rows_after = annotations(after_db.conn, run_after)
    assert set(rows_before) == set(rows_after)

    categories = {}
    changed = []
    for key in sorted(rows_before):
        b, a = rows_before[key], rows_after[key]
        category = classify(b, a)
        if category == "no_engineering_change":
            continue
        categories[category] = categories.get(category, 0) + 1
        changed.append(
            {
                "category": category,
                "page": b["page_uid"],
                "annotation_key": key,
                "value": b["printed_value"],
                "orientation": b["orientation"],
                "before": {
                    "status": b["status"],
                    "property_status": b["property_status"],
                    "identity_scope": b["identity_scope"],
                    "property_name": b["property_name"],
                    "footprint": (association_of(b) or {}).get("footprint"),
                    "association_status": (association_of(b) or {}).get("status"),
                    "mark": mark_of(b).get("subject_identifier"),
                },
                "after": {
                    "status": a["status"],
                    "property_status": a["property_status"],
                    "identity_scope": a["identity_scope"],
                    "property_name": a["property_name"],
                    "footprint": (association_of(a) or {}).get("footprint"),
                    "association_status": (association_of(a) or {}).get("status"),
                    "mark": mark_of(a).get("subject_identifier"),
                },
            }
        )

    # The 15 rows previously lost only to the candidate window.
    truncation = json.loads(Path(args.truncation).read_text(encoding="utf-8"))["rows"]
    page_cache: dict[str, SpatialIndex] = {}
    truncation_rows = []
    for row in truncation:
        prefix = row["page"]
        page = after_db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (prefix + "%",)
        ).fetchone()
        page_uid = str(page["page_uid"])
        match = [
            value
            for key, value in rows_after.items()
            if value["page_uid"] == page_uid
            and key.startswith(row["annotation_key"])
        ]
        assert len(match) == 1, (row, len(match))
        after = match[0]
        before = rows_before[after["annotation_key"]]
        if page_uid not in page_cache:
            page_cache[page_uid] = SpatialIndex(after_db.get_page_geometry(page_uid))
        index = page_cache[page_uid]
        association = association_of(after)
        footprint = (association or {}).get("footprint")
        reverified = None
        if footprint:
            reverified = (
                index.rectangle_at(*footprint, tolerance=1.0) is not None
            )
        truncation_rows.append(
            {
                "page": prefix,
                "value": row["value"],
                "orientation": row["orientation"],
                "q2_expected_footprint": row["footprint"],
                "before_property_status": before["property_status"],
                "after_property_status": after["property_status"],
                "after_footprint": footprint,
                "after_association_status": (association or {}).get("status"),
                "rectangle_at_reverifies": reverified,
                "subject": after["identity_scope"],
                "mark": mark_of(after).get("subject_identifier"),
                "recovered": before["property_status"] == "none"
                and after["property_status"] in
                ("geometric_extent_only", "ambiguous_geometry"),
            }
        )

    def counts(db, run_id):
        status = {
            row["status"]: row["n"]
            for row in db.conn.execute(
                "SELECT status, COUNT(*) n FROM dimension_annotations "
                "WHERE run_id=? GROUP BY status",
                (run_id,),
            )
        }
        scopes = {
            row["identity_scope"]: row["n"]
            for row in db.conn.execute(
                "SELECT identity_scope, COUNT(*) n FROM dimension_annotations "
                "WHERE run_id=? AND identity_scope IS NOT NULL "
                "GROUP BY identity_scope",
                (run_id,),
            )
        }
        comparisons = {
            row["comparison_state"]: row["n"]
            for row in db.conn.execute(
                "SELECT comparison_state, COUNT(*) n FROM visual_comparisons "
                "WHERE run_id=? GROUP BY comparison_state",
                (run_id,),
            )
        }
        return {
            "annotations": sum(status.values()),
            "status": status,
            "subjects": sum(scopes.values()),
            "subject_scopes": scopes,
            "comparisons": comparisons,
            "findings": db.conn.execute(
                "SELECT COUNT(*) n FROM visual_findings WHERE run_id=?", (run_id,)
            ).fetchone()["n"],
        }

    document = {
        "run_before": run_before,
        "run_after": run_after,
        "counts_before": counts(before_db, run_before),
        "counts_after": counts(after_db, run_after),
        "changed_rows": len(changed),
        "change_categories": categories,
        "changes": changed,
        "truncation_rows": truncation_rows,
        "truncation_summary": {
            "rows": len(truncation_rows),
            "recovered": sum(1 for row in truncation_rows if row["recovered"]),
            "reverified": sum(
                1 for row in truncation_rows if row["rectangle_at_reverifies"]
            ),
            "with_subject": sum(1 for row in truncation_rows if row["subject"]),
            "with_mark": sum(1 for row in truncation_rows if row["mark"]),
        },
    }
    Path(args.output).write_text(
        json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(
        {
            "counts_before": document["counts_before"],
            "counts_after": document["counts_after"],
            "changed_rows": document["changed_rows"],
            "change_categories": categories,
            "truncation_summary": document["truncation_summary"],
        },
        indent=1,
    ))
    before_db.close()
    after_db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
