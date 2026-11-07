"""Sanitized measurement of the GENERALIZATION-4G view-reference projection.

The source database is read-only. Output uses snapshot-local ``SHEET-NNN``
labels and never a client drawing number, title, file name or path.

Usage:
    python snapshots/generalization_4g/tools/measure_view_references.py \
        --db <isolated bim_review.sqlite3> --out <sanitized.json>
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import build_view_reference_graph  # noqa: E402


def _sheet_labels(db: Database, run_id: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    rows = db.conn.execute(
        "SELECT rp.page_uid FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    for rank, row in enumerate(rows, start=1):
        labels[row[0]] = f"SHEET-{rank:03d}"
    return labels


def measure(db_path: str) -> dict:
    db = Database(db_path)
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs").fetchone()[0]
        labels = _sheet_labels(db, run_id)
        projection = build_view_reference_graph(db, IndexStore(db), run_id)
    finally:
        db.close()

    admitted = [link for link in projection.links if link.admitted]
    by_source = collections.Counter(labels.get(link.source_page_uid) for link in admitted)
    by_target = collections.Counter(labels.get(link.target_page_uid) for link in admitted)
    by_pair = collections.Counter(
        (labels.get(link.source_page_uid), labels.get(link.target_page_uid))
        for link in admitted
    )
    basis = collections.Counter(link.relationship_basis for link in admitted)
    revision = collections.Counter(link.revision_relationship for link in admitted)
    reciprocal = collections.Counter(
        bool(link.reciprocal_page_reference) for link in admitted
    )
    headings = collections.Counter()
    for link in admitted:
        resolution = link.target_view_resolution
        view = resolution.target_view if resolution else None
        headings[view.heading if view else None] += 1
    representatives = []
    for link in admitted:
        resolution = link.target_view_resolution
        target = resolution.target_view if resolution else None
        source = link.source_view
        representatives.append(
            {
                "source_sheet": labels.get(link.source_page_uid),
                "target_sheet": labels.get(link.target_page_uid),
                "printed_marker_label": link.printed_marker_label,
                "source_heading": source.heading if source else None,
                "target_heading": target.heading if target else None,
                "source_revision": link.source_revision,
                "target_revision": link.target_revision,
                "revision_relationship": link.revision_relationship,
                "revision_difference_accepted": link.revision_difference_accepted,
                "reciprocal_page_reference": link.reciprocal_page_reference,
                "target_heading_kind": link.target_heading_kind,
                "subject_link_status": link.subject_link_status,
                "comparison_status": link.comparison_status,
                "comparison_admitted": False,
            }
        )
    return {
        "scope": "GENERALIZATION-4G sanitized view-reference projection",
        "sanitization": (
            "Snapshot-local SHEET-NNN labels only. No drawing number, title, file "
            "name, path, project identifier or drawing content is recorded."
        ),
        "counts": dict(projection.counts),
        "by_status": dict(projection.by_status),
        "admitted_by_source_sheet": dict(sorted(by_source.items())),
        "admitted_by_target_sheet": dict(sorted(by_target.items())),
        "admitted_by_pair": {
            f"{source}->{target}": count
            for (source, target), count in sorted(by_pair.items())
        },
        "admitted_by_basis": dict(basis),
        "admitted_by_revision_relationship": dict(revision),
        "reciprocal_page_reference": dict(reciprocal),
        "target_headings": dict(headings),
        "representative_links": representatives,
        "stale_evidence": projection.stale_evidence,
        "stale_reasons": list(projection.stale_reasons),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    payload = measure(args.db)
    Path(args.out).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(payload["counts"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
