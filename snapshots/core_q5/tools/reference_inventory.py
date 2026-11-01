r"""CORE-Q5 read-only real-reference inventory.

Reads a persisted analysis database (never writes) and reports exactly the
evidence CORE-Q5 relied on:

* native references by type and resolution status;
* admitted/ambiguous/refused printed view links and their target views;
* whether each admitted link has any independently admitted target subject;
* type-level subject annotations and their scopes;
* persisted comparisons and findings.

Usage (from the repository root, after a reference analysis run)::

    python snapshots/core_q5/tools/reference_inventory.py ^
        --db C:\path\to\bim_review.sqlite3 --json out.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import build_view_reference_graph  # noqa: E402


def _rows(conn, sql, params=()):
    return [dict(row) for row in conn.execute(sql, params)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()

    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    run_id = args.run_id or conn.execute(
        "SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1"
    ).fetchone()["run_id"]

    references = _rows(
        conn,
        "SELECT reference_type, resolution_status, COUNT(*) n, "
        "SUM(CASE WHEN is_self_reference=1 THEN 1 ELSE 0 END) self_reference "
        "FROM 'references' WHERE run_id=? GROUP BY 1,2 ORDER BY 1,2",
        (run_id,),
    )
    views = _rows(
        conn,
        "SELECT region_basis, scope_kind, scale_status, COUNT(*) n "
        "FROM drawing_views WHERE run_id=? GROUP BY 1,2,3 ORDER BY 4 DESC",
        (run_id,),
    )
    annotations = _rows(
        conn,
        "SELECT identity_scope, property_name, status, COUNT(*) n "
        "FROM dimension_annotations WHERE run_id=? AND identity_scope IS NOT NULL "
        "GROUP BY 1,2,3 ORDER BY 4 DESC",
        (run_id,),
    )
    subjects = conn.execute(
        "SELECT COUNT(*) FROM dimension_annotations WHERE run_id=? "
        "AND identity_scope IS NOT NULL",
        (run_id,),
    ).fetchone()[0]
    comparisons = _rows(
        conn,
        "SELECT comparison_state, outcome, COUNT(*) n FROM visual_comparisons "
        "WHERE run_id=? GROUP BY 1,2 ORDER BY 3 DESC",
        (run_id,),
    )
    findings = conn.execute(
        "SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    conn.close()

    store = Database(args.db)
    projection = build_view_reference_graph(store, IndexStore(store), run_id)
    admitted = [link for link in projection.links if link.admitted]
    target_views = []
    for link in admitted:
        target = link.target_view_resolution.target_view
        if target is None:
            continue
        target_views.append(
            {
                "source_page_uid": link.source_page_uid,
                "source_drawing_identifier": link.source_drawing_identifier,
                "source_view_heading": (
                    link.source_view.heading if link.source_view else None
                ),
                "callout_label": link.printed_marker_label,
                "target_drawing_identifier": link.target_drawing_identifier,
                "target_view_heading": target.heading,
                "target_view_region_basis": target.region_basis,
                "target_view_scope_kind": target.scope_kind,
                "target_subjects": len(link.target_subjects),
                "source_subjects": len(link.source_subjects),
                "comparison_status": link.comparison_status,
                "comparison_refusal_reason": link.comparison_refusal_reason,
                "missing_evidence": list(link.missing_evidence),
            }
        )

    payload = {
        "run_id": run_id,
        "references": references,
        "references_by_status": dict(
            Counter(
                {
                    f"{row['reference_type']}/{row['resolution_status']}": row["n"]
                    for row in references
                }
            )
        ),
        "drawing_views": views,
        "view_links": {
            "by_status": dict(projection.by_status),
            "counts": dict(projection.counts),
            "admitted_links_with_target_view": target_views,
            "admitted_links_with_independent_subject": sum(
                1
                for link in admitted
                if link.target_subjects or link.source_subjects
            ),
        },
        "subject_annotations": {
            "total": subjects,
            "by_scope_property_status": annotations,
        },
        "persisted_comparisons": comparisons,
        "persisted_findings": findings,
    }
    store.close()
    text = json.dumps(payload, indent=1, ensure_ascii=False)
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
